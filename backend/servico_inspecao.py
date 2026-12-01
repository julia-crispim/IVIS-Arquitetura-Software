"""Facade da inspeção de vídeo do IVIS.

`InspecaoVideoFacade.inspecionar` oferece uma única operação para a rota HTTP e
esconde os subsistemas envolvidos: detecção e rastreamento (YOLO), OCR por
votação, definição do gabarito do processo, classificação e gravação no banco.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path

from database import get_connection
from gabarito import CAMPOS as CAMPOS_GABARITO, STATUS_DEFINIDO, classificar, definir_gabarito
from observabilidade import logger, medir
from ocr_processor import processar_embalagem
from yolo_detector import detect_video_packages

# Valor padronizado para campo que o OCR não conseguiu ler (nunca inventar).
NAO_IDENTIFICADO = "Não identificado"


def padronizar_campo(valor):
    texto = str(valor or "").strip()
    if normalizar_leitura(texto) in ("", "NAOIDENTIFICADO", "NAOLEGIVEL", "NONE"):
        return NAO_IDENTIFICADO
    return texto


def normalizar_leitura(valor):
    texto = str(valor or "").upper().strip()
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(char for char in texto if unicodedata.category(char) != "Mn")
    return "".join(texto.split())


def normalizar_lote(valor):
    texto = normalizar_leitura(valor)
    if texto.startswith("L") and texto[1:].isdigit():
        texto = texto[1:]
    return texto


VALOR_PENDENTE = "Pendente"


def hash_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def valor_esperado(gabarito, campo):
    return gabarito.get(campo) or VALOR_PENDENTE


def para_json(valor):
    return json.dumps(valor, ensure_ascii=False)


def registrar_evento(connection, gabarito_id, acao, anteriores, novos, observacao=None):
    connection.execute(
        """
        INSERT INTO gabarito_eventos (gabarito_id, acao, valores_anteriores, valores_novos, observacao)
        VALUES (?, ?, ?, ?, ?)
    """,
        (gabarito_id, acao, para_json(anteriores), para_json(novos), observacao),
    )


def inserir_gabarito(connection, process_id, definicao):
    # As chaves das referências são índices na ordem de entrada; no banco
    # guardamos o número de sequência da embalagem (1, 2, 3...).
    leituras = [
        {**{c: leitura[c] for c in CAMPOS_GABARITO}, "sequence": leitura["chave"] + 1}
        for leitura in definicao["leituras_referencia"]
    ]
    gabarito_id = connection.execute(
        """
        INSERT INTO gabaritos (process_id, lote, fabricacao, validade, status, origem,
                               motivo, divergencias, leituras_referencia)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
        (
            process_id,
            definicao["lote"],
            definicao["fabricacao"],
            definicao["validade"],
            definicao["status"],
            definicao["origem"],
            definicao["motivo"],
            para_json(definicao["divergencias"]),
            para_json(leituras),
        ),
    ).lastrowid
    registrar_evento(
        connection,
        gabarito_id,
        "Definição automática",
        None,
        {c: definicao[c] for c in CAMPOS_GABARITO} | {"status": definicao["status"]},
        definicao["motivo"],
    )
    return carregar_gabarito(connection, process_id)


def carregar_gabarito(connection, process_id):
    row = connection.execute(
        "SELECT * FROM gabaritos WHERE process_id = ?", (process_id,)
    ).fetchone()
    if row is None:
        return None
    gabarito = dict(row)
    gabarito["divergencias"] = json.loads(gabarito["divergencias"] or "[]")
    gabarito["leituras_referencia"] = json.loads(gabarito["leituras_referencia"] or "[]")
    return gabarito


def gabarito_publico(gabarito, inspections=None):
    """Gabarito com as 3 embalagens de referência ligadas às inspeções."""
    if gabarito is None:
        return None
    publico = dict(gabarito)
    if inspections is not None:
        por_sequencia = {i["sequence"]: i["id"] for i in inspections}
        for leitura in publico["leituras_referencia"]:
            leitura["inspection_id"] = por_sequencia.get(leitura["sequence"])
    publico["pendente"] = gabarito["status"] != STATUS_DEFINIDO
    return publico


class VideoJaProcessado(Exception):
    """O mesmo arquivo já gerou um processo e o reprocessamento não foi pedido."""

    def __init__(self, process_id):
        super().__init__(f"Vídeo já processado (processo #{process_id})")
        self.process_id = process_id


class NenhumaEmbalagemEncontrada(Exception):
    """O detector não encontrou nenhuma embalagem válida no vídeo."""


class InspecaoVideoFacade:
    """Facade: uma chamada para todo o fluxo de inspeção de um vídeo.

    As dependências podem ser trocadas (testes); por padrão são as do projeto.
    """

    def __init__(self, detectar_embalagens=None, ler_embalagem=None, conectar=None):
        self._detectar = detectar_embalagens or detect_video_packages
        self._ler = ler_embalagem or processar_embalagem
        self._conectar = conectar or get_connection

    def inspecionar(self, caminho_video, nome_video, reprocessar=False):
        """Processa o vídeo e devolve process_id, gabarito, total e inspeções.

        Lança VideoJaProcessado ou NenhumaEmbalagemEncontrada.
        """
        # O mesmo arquivo enviado de novo geraria inspeções duplicadas.
        # Só reprocessa se o operador pedir explicitamente (reprocessar=1).
        video_hash = hash_arquivo(caminho_video)
        if not reprocessar:
            connection = self._conectar()
            existente = connection.execute(
                "SELECT id, created_at FROM processes WHERE video_hash = ? ORDER BY id DESC LIMIT 1",
                (video_hash,),
            ).fetchone()
            connection.close()
            if existente:
                raise VideoJaProcessado(existente["id"])

        with medir("deteccao_rastreamento"):
            detected_packages = self._detectar(caminho_video)

        if not detected_packages:
            raise NenhumaEmbalagemEncontrada()

        # Ordem de entrada na cena: define quem são as 3 primeiras embalagens.
        detected_packages = sorted(
            detected_packages,
            key=lambda p: (p.get("first_frame", p.get("frame", 0)), p["track_id"]),
        )

        # 1) OCR de cada embalagem, isoladamente.
        leituras = []
        with medir("ocr"):
            for package in detected_packages:
                crop_path = package["crop_image"]
                # OCR só com recortes desta embalagem (melhor quadro + extras).
                ocr = self._ler(package.get("ocr_crops") or [crop_path])
                ocr["lote"] = normalizar_lote(ocr.get("lote"))
                leituras.append(ocr)

        # 2) Gabarito deste processo, a partir das 3 primeiras embalagens válidas.
        definicao = definir_gabarito(
            [
                {"chave": i, **{c: leituras[i].get(c) for c in CAMPOS_GABARITO}}
                for i in range(len(leituras))
            ]
        )
        referencias = set(definicao["referencias"])

        inspections = []
        connection = self._conectar()

        try:
            process_id = connection.execute(
                "INSERT INTO processes (video_name, total_packages, video_hash) VALUES (?, ?, ?)",
                (nome_video, len(detected_packages), video_hash),
            ).lastrowid
            gabarito = inserir_gabarito(connection, process_id, definicao)

            for sequence, (package, ocr) in enumerate(zip(detected_packages, leituras), start=1):
                crop_path = package["crop_image"]

                # 3) Cada embalagem é comparada só com o gabarito do seu processo.
                ai_status, finding = classificar(ocr, gabarito)

                lot = padronizar_campo(ocr.get("lote"))
                manufacturing = padronizar_campo(ocr.get("fabricacao"))
                expiry = padronizar_campo(ocr.get("validade"))
                # Erros bloqueantes e avisos de qualidade ficam juntos no histórico.
                ocr_errors = ocr.get("erros", []) + ocr.get("avisos", [])

                crop_name = Path(crop_path).name
                annotated_name = Path(package["annotated_image"]).name

                image_path = f"video:{nome_video}#track:{package['track_id']}"

                cursor = connection.execute(
                    """
                    INSERT INTO inspections (
                        product,
                        lot_read,
                        expected_lot,
                        expiry_read,
                        expected_expiry,
                        ai_status,
                        ai_finding,
                        image_path,
                        operator_status,
                        operator_action,
                        manufacturing_read,
                        expected_manufacturing,
                        annotated_image,
                        crop_image,
                        ocr_errors,
                        detected,
                        process_id,
                        sequence,
                        track_id,
                        selected_frame,
                        selected_time_s,
                        quality_score,
                        is_reference
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?,
                        NULL, NULL, ?, ?, ?, ?, ?, 1,
                        ?, ?, ?, ?, ?, ?, ?
                    )
                """,
                    (
                        "Paracetamol 750mg",
                        lot,
                        valor_esperado(gabarito, "lote"),
                        expiry,
                        valor_esperado(gabarito, "validade"),
                        ai_status,
                        finding,
                        image_path,
                        manufacturing,
                        valor_esperado(gabarito, "fabricacao"),
                        annotated_name,
                        crop_name,
                        json.dumps(ocr_errors, ensure_ascii=False),
                        process_id,
                        sequence,
                        package["track_id"],
                        package.get("frame"),
                        package.get("timestamp_s"),
                        package.get("quality_score"),
                        1 if (sequence - 1) in referencias else 0,
                    ),
                )

                inspections.append(
                    {
                        "id": cursor.lastrowid,
                        "process_id": process_id,
                        "sequence": sequence,
                        "is_reference": (sequence - 1) in referencias,
                        "track_id": package["track_id"],
                        "lot_read": lot,
                        "manufacturing_read": manufacturing,
                        "expiry_read": expiry,
                        "ai_status": ai_status,
                        "ai_finding": finding,
                        "confidence": package["confidence"],
                        "quality_score": package.get("quality_score"),
                        "frame": package.get("frame"),
                        "timestamp_s": package.get("timestamp_s"),
                        "ocr_readings": ocr.get("leituras", []),
                        "ocr_warnings": ocr.get("avisos", []),
                        "annotated_image": annotated_name,
                        "crop_image": crop_name,
                    }
                )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

        logger.info(
            "inspeção concluída: processo #%s, %s embalagens, gabarito %s",
            process_id,
            len(inspections),
            gabarito["status"],
        )
        return {
            "process_id": process_id,
            "gabarito": gabarito_publico(gabarito, inspections),
            "total_inspecoes": len(inspections),
            "inspections": inspections,
        }
