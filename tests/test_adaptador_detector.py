"""Testes do Adapter do detector (PR 07).

Nenhum teste carrega o modelo YOLO: o detector é substituído por um objeto
que segue a interface DetectorEmbalagens, e o adaptador é testado com um
modelo falso que imita a API do ultralytics (Results/Boxes).
"""

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

import yolo_detector as yd
from yolo_detector import AdaptadorYolo, Deteccao, ResultadoDeteccao

BACKEND = Path(__file__).resolve().parents[1] / "backend"

# --- Detector falso (segue DetectorEmbalagens) -----------------------------


class _DetectorFixo:
    def __init__(self, deteccoes=None, por_quadro=None):
        self.deteccoes = deteccoes or []
        self.por_quadro = por_quadro or (lambda indice: [])
        self.chamadas_rastrear = []

    def detectar(self, imagem, conf):
        anotada = imagem.copy() if self.deteccoes else None
        return ResultadoDeteccao(deteccoes=list(self.deteccoes), imagem_anotada=anotada)

    def rastrear(self, quadro, conf, imgsz, reiniciar):
        indice = len(self.chamadas_rastrear)
        self.chamadas_rastrear.append(reiniciar)
        return self.por_quadro(indice)


def _imagem(tmp_path, nome="img.jpg", largura=640, altura=480):
    imagem = np.full((altura, largura, 3), 200, dtype=np.uint8)
    caminho = tmp_path / nome
    cv2.imwrite(str(caminho), imagem)
    return caminho


def _video(tmp_path, quadros=10, largura=640, altura=480):
    caminho = tmp_path / "video.avi"
    escritor = cv2.VideoWriter(str(caminho), cv2.VideoWriter_fourcc(*"MJPG"), 5, (largura, altura))
    gerador = np.random.default_rng(0)
    for _ in range(quadros):
        # Ruído dá nitidez (variância do Laplaciano) ao recorte avaliado.
        escritor.write(gerador.integers(0, 255, (altura, largura, 3), dtype=np.uint8))
    escritor.release()
    return caminho


@pytest.fixture(autouse=True)
def _saida_temporaria(tmp_path, monkeypatch):
    saida = tmp_path / "processed"
    saida.mkdir()
    monkeypatch.setattr(yd, "OUTPUT_DIR", saida)
    return saida


# --- Import sem efeitos colaterais -----------------------------------------


def test_import_nao_carrega_ultralytics_nem_easyocr():
    # Processo separado: outros testes do mesmo processo não interferem.
    codigo = (
        "import sys, yolo_detector, ocr_processor; "
        "print('ultralytics' in sys.modules, 'easyocr' in sys.modules)"
    )
    saida = subprocess.run(
        [sys.executable, "-c", codigo],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=True,
    )
    assert saida.stdout.split() == ["False", "False"]


def test_adaptador_nao_le_o_modelo_no_construtor(tmp_path):
    adaptador = AdaptadorYolo(tmp_path / "inexistente.pt")
    assert adaptador._modelo is None


def test_adaptador_avisa_quando_o_modelo_nao_existe(tmp_path):
    adaptador = AdaptadorYolo(tmp_path / "inexistente.pt")
    with pytest.raises(FileNotFoundError, match="Modelo YOLO não encontrado"):
        adaptador.detectar(np.zeros((10, 10, 3), dtype=np.uint8), conf=0.25)


# --- Adaptador: tradução da API do ultralytics -----------------------------


class _Tensor:
    def __init__(self, valores):
        self.valores = np.asarray(valores)

    def cpu(self):
        return self

    def numpy(self):
        return self.valores

    def int(self):
        return _Tensor(self.valores.astype(int))

    def tolist(self):
        return self.valores.tolist()


class _Boxes:
    def __init__(self, xyxy, conf, ids=None):
        self.xyxy = _Tensor(xyxy)
        self.conf = _Tensor(conf)
        self.id = None if ids is None else _Tensor(ids)

    def __len__(self):
        return len(self.conf.valores)


class _Resultado:
    def __init__(self, boxes):
        self.boxes = boxes

    def plot(self):
        return "anotada"


class _ModeloFalso:
    def __init__(self, boxes):
        self.boxes = boxes
        self.argumentos_track = None

    def predict(self, **kwargs):
        return [_Resultado(self.boxes)]

    def track(self, **kwargs):
        self.argumentos_track = kwargs
        return [_Resultado(self.boxes)]


def _adaptador_com(boxes):
    adaptador = AdaptadorYolo()
    adaptador._modelo = _ModeloFalso(boxes)
    return adaptador


def test_adaptador_converte_predict_em_deteccoes():
    adaptador = _adaptador_com(_Boxes([[1, 2, 30, 40], [5, 6, 7, 8]], [0.9, 0.4]))
    resultado = adaptador.detectar(None, conf=0.25)
    assert resultado.deteccoes == [
        Deteccao(caixa=(1.0, 2.0, 30.0, 40.0), confianca=pytest.approx(0.9)),
        Deteccao(caixa=(5.0, 6.0, 7.0, 8.0), confianca=pytest.approx(0.4)),
    ]
    assert resultado.imagem_anotada == "anotada"


def test_adaptador_sem_caixas_devolve_lista_vazia():
    assert _adaptador_com(None).detectar(None, conf=0.25).deteccoes == []
    assert _adaptador_com(_Boxes(np.empty((0, 4)), [])).detectar(None, 0.25).deteccoes == []


def test_adaptador_rastrear_traz_track_id_e_repassa_parametros():
    adaptador = _adaptador_com(_Boxes([[1, 2, 3, 4]], [0.7], ids=[12]))
    deteccoes = adaptador.rastrear("quadro", conf=0.1, imgsz=512, reiniciar=True)
    assert deteccoes[0].track_id == 12
    args = adaptador._modelo.argumentos_track
    assert args["persist"] is False
    assert args["tracker"] == "bytetrack.yaml"
    assert args["conf"] == 0.1 and args["imgsz"] == 512


def test_adaptador_rastrear_sem_ids_ignora_quadro():
    adaptador = _adaptador_com(_Boxes([[1, 2, 3, 4]], [0.7], ids=None))
    assert adaptador.rastrear("quadro", conf=0.1, imgsz=512, reiniciar=False) == []


# --- detect_image com detector injetado ------------------------------------


def test_detect_image_sem_deteccao(tmp_path):
    resultado = yd.detect_image(_imagem(tmp_path), detector=_DetectorFixo())
    assert resultado == {
        "detected": False,
        "message": "Nenhuma etiqueta foi identificada.",
        "confidence": None,
        "coordinates": None,
        "annotated_image": None,
        "crop_image": None,
    }


def test_detect_image_escolhe_a_maior_confianca_e_salva_arquivos(tmp_path):
    detector = _DetectorFixo(
        [
            Deteccao(caixa=(10, 10, 50, 50), confianca=0.40),
            Deteccao(caixa=(100.7, 120.2, 300.9, 400.1), confianca=0.876543),
        ]
    )
    resultado = yd.detect_image(_imagem(tmp_path), detector=detector)
    assert resultado["detected"] is True
    assert resultado["confidence"] == 0.8765
    assert resultado["coordinates"] == {"x1": 100, "y1": 120, "x2": 300, "y2": 400}
    recorte = cv2.imread(resultado["crop_image"])
    assert recorte.shape[:2] == (280, 200)
    assert cv2.imread(resultado["annotated_image"]) is not None


def test_detect_image_regiao_invalida(tmp_path):
    detector = _DetectorFixo([Deteccao(caixa=(50, 50, 50, 80), confianca=0.9)])
    with pytest.raises(ValueError, match="região detectada é inválida"):
        yd.detect_image(_imagem(tmp_path), detector=detector)


# --- detect_video_packages com detector injetado ---------------------------


def test_video_reinicia_rastreador_so_no_primeiro_quadro(tmp_path):
    detector = _DetectorFixo()
    assert yd.detect_video_packages(_video(tmp_path), sample_fps=5, detector=detector) == []
    assert detector.chamadas_rastrear[0] is True
    assert not any(detector.chamadas_rastrear[1:])
    assert len(detector.chamadas_rastrear) == 10


def test_video_gera_uma_inspecao_por_embalagem(tmp_path):
    def por_quadro(indice):
        x = 150 + indice * 5
        return [
            Deteccao(caixa=(x, 150, x + 160, 300), confianca=0.85, track_id=7),
            # Caixa grande demais (fundo): nunca vira candidata.
            Deteccao(caixa=(20, 20, 620, 460), confianca=0.45, track_id=9),
        ]

    detector = _DetectorFixo(por_quadro=por_quadro)
    inspecoes = yd.detect_video_packages(_video(tmp_path), sample_fps=5, detector=detector)

    assert [i["track_id"] for i in inspecoes] == [7]
    inspecao = inspecoes[0]
    assert inspecao["merged_track_ids"] == [7]
    assert inspecao["first_frame"] == 0 and inspecao["last_frame"] == 9
    assert len(inspecao["ocr_crops"]) == 1 + yd.OCR_EXTRA_FRAMES
    for caminho in [inspecao["crop_image"], inspecao["annotated_image"], *inspecao["ocr_crops"]]:
        assert cv2.imread(caminho) is not None


def test_video_une_ids_trocados_pelo_rastreador(tmp_path):
    def por_quadro(indice):
        if indice == 5:
            return []  # um quadro sem detecção
        track_id = 1 if indice < 5 else 2
        x = 150 + indice * 5
        return [Deteccao(caixa=(x, 150, x + 160, 300), confianca=0.8, track_id=track_id)]

    inspecoes = yd.detect_video_packages(
        _video(tmp_path), sample_fps=5, detector=_DetectorFixo(por_quadro=por_quadro)
    )
    assert len(inspecoes) == 1
    assert inspecoes[0]["merged_track_ids"] == [1, 2]
