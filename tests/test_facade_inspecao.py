"""Testes da Facade de inspeção de vídeo (PR 08).

O detector e o OCR são substituídos por funções falsas; o banco é o SQLite
temporário definido no conftest (IVIS_DB_PATH). Nenhum teste usa YOLO ou EasyOCR.
"""

import io

import pytest

import app as modulo_app
import servico_inspecao
from database import get_connection
from servico_inspecao import InspecaoVideoFacade, NenhumaEmbalagemEncontrada, VideoJaProcessado

LEITURA_OK = {"lote": "2602347", "fabricacao": "MAR/26", "validade": "SET/27"}


def _embalagem(track_id, primeiro_quadro):
    return {
        "track_id": track_id,
        "first_frame": primeiro_quadro,
        "frame": primeiro_quadro + 3,
        "timestamp_s": (primeiro_quadro + 3) / 10,
        "confidence": 0.88,
        "quality_score": 0.9,
        "crop_image": f"/tmp/video_crop_{track_id}.jpg",
        "ocr_crops": [f"/tmp/video_crop_{track_id}.jpg"],
        "annotated_image": f"/tmp/video_frame_{track_id}.jpg",
    }


def _leitor(leituras_por_crop):
    def ler(caminhos):
        base = leituras_por_crop.get(caminhos[0], LEITURA_OK)
        return {**base, "erros": [], "avisos": [], "leituras": [base]}

    return ler


@pytest.fixture
def video(tmp_path):
    def criar(conteudo=b"video-falso"):
        caminho = tmp_path / f"v_{abs(hash(conteudo))}.mp4"
        caminho.write_bytes(conteudo)
        return caminho

    return criar


def _facade(embalagens, leituras=None):
    return InspecaoVideoFacade(
        detectar_embalagens=lambda caminho: list(embalagens),
        ler_embalagem=_leitor(leituras or {}),
    )


# --- Facade -----------------------------------------------------------------


def test_facade_ordena_por_entrada_define_gabarito_e_classifica(video):
    # Entregues fora de ordem: a Facade ordena pelo primeiro quadro.
    embalagens = [_embalagem(9, 50), _embalagem(2, 0), _embalagem(5, 20), _embalagem(7, 35)]
    divergente = {"lote": "2515390", "fabricacao": "FEV/26", "validade": "AGO/27"}
    resultado = _facade(embalagens, {"/tmp/video_crop_9.jpg": divergente}).inspecionar(
        video(b"a"), "linha1.mp4"
    )

    assert resultado["total_inspecoes"] == 4
    assert [i["track_id"] for i in resultado["inspections"]] == [2, 5, 7, 9]
    assert [i["is_reference"] for i in resultado["inspections"]] == [True, True, True, False]
    assert resultado["gabarito"]["lote"] == "2602347"
    assert resultado["gabarito"]["pendente"] is False
    status = {i["track_id"]: i["ai_status"] for i in resultado["inspections"]}
    assert status[2] == status[5] == status[7] == "Conforme"
    assert status[9] == "Não Conforme"


def test_facade_grava_processo_gabarito_e_inspecoes(video):
    resultado = _facade([_embalagem(1, 0), _embalagem(2, 10), _embalagem(3, 20)]).inspecionar(
        video(b"b"), "linha2.mp4"
    )
    conexao = get_connection()
    try:
        processo = conexao.execute(
            "SELECT * FROM processes WHERE id = ?", (resultado["process_id"],)
        ).fetchone()
        inspecoes = conexao.execute(
            "SELECT image_path, lot_read, crop_image FROM inspections WHERE process_id = ? "
            "ORDER BY sequence",
            (resultado["process_id"],),
        ).fetchall()
        eventos = conexao.execute(
            "SELECT acao FROM gabarito_eventos e JOIN gabaritos g ON g.id = e.gabarito_id "
            "WHERE g.process_id = ?",
            (resultado["process_id"],),
        ).fetchall()
    finally:
        conexao.close()

    assert processo["video_name"] == "linha2.mp4" and processo["total_packages"] == 3
    assert [r["image_path"] for r in inspecoes] == [
        "video:linha2.mp4#track:1",
        "video:linha2.mp4#track:2",
        "video:linha2.mp4#track:3",
    ]
    assert inspecoes[0]["crop_image"] == "video_crop_1.jpg"
    assert [e["acao"] for e in eventos] == ["Definição automática"]


def test_facade_recusa_video_repetido_e_aceita_reprocessar(video):
    caminho = video(b"repetido")
    facade = _facade([_embalagem(1, 0)])
    primeiro = facade.inspecionar(caminho, "rep.mp4")
    with pytest.raises(VideoJaProcessado) as erro:
        facade.inspecionar(caminho, "rep.mp4")
    assert erro.value.process_id == primeiro["process_id"]
    assert (
        facade.inspecionar(caminho, "rep.mp4", reprocessar=True)["process_id"]
        > (primeiro["process_id"])
    )


def test_facade_sem_embalagens(video):
    with pytest.raises(NenhumaEmbalagemEncontrada):
        _facade([]).inspecionar(video(b"vazio"), "vazio.mp4")


def test_facade_desfaz_gravacao_quando_falha(video):
    def ler_com_falha(caminhos):
        return {"lote": None, "fabricacao": None, "validade": None}

    embalagem_sem_quadro = _embalagem(1, 0)
    del embalagem_sem_quadro["annotated_image"]  # provoca KeyError no meio da gravação
    facade = InspecaoVideoFacade(lambda c: [embalagem_sem_quadro], ler_com_falha)
    conexao = get_connection()
    antes = conexao.execute("SELECT COUNT(*) FROM processes").fetchone()[0]
    conexao.close()

    with pytest.raises(KeyError):
        facade.inspecionar(video(b"falha"), "falha.mp4")

    conexao = get_connection()
    depois = conexao.execute("SELECT COUNT(*) FROM processes").fetchone()[0]
    conexao.close()
    assert depois == antes


# --- Rota HTTP (fina) ---------------------------------------------------------


@pytest.fixture
def cliente(monkeypatch):
    original = InspecaoVideoFacade.__init__

    def init_falso(self, detectar_embalagens=None, ler_embalagem=None, conectar=None):
        original(
            self,
            detectar_embalagens=lambda c: [_embalagem(1, 0), _embalagem(2, 10)],
            ler_embalagem=_leitor({}),
        )

    monkeypatch.setattr(servico_inspecao.InspecaoVideoFacade, "__init__", init_falso)
    return modulo_app.app.test_client()


def _enviar(cliente, conteudo, nome="lote.mp4", **form):
    dados = {"video": (io.BytesIO(conteudo), nome), **form}
    return cliente.post("/api/detect-video", data=dados, content_type="multipart/form-data")


def test_rota_responde_como_antes(cliente):
    resposta = _enviar(cliente, b"rota-1")
    corpo = resposta.get_json()
    assert resposta.status_code == 200
    assert set(corpo) == {"message", "process_id", "gabarito", "total_inspecoes", "inspections"}
    assert corpo["message"] == "Vídeo processado com sucesso"
    assert corpo["total_inspecoes"] == 2


def test_rota_video_duplicado_409(cliente):
    _enviar(cliente, b"rota-2")
    resposta = _enviar(cliente, b"rota-2")
    corpo = resposta.get_json()
    assert resposta.status_code == 409
    assert corpo["duplicate"] is True
    assert corpo["error"].startswith(
        f"Este vídeo já foi processado (processo #{corpo['process_id']})"
    )
    assert _enviar(cliente, b"rota-2", reprocessar="1").status_code == 200


def test_rota_validacoes_de_entrada(cliente):
    assert cliente.post("/api/detect-video").status_code == 400
    assert _enviar(cliente, b"x", nome="foto.png").get_json() == {
        "error": "Formato de vídeo não suportado"
    }


def test_rota_sem_embalagens_422(monkeypatch):
    monkeypatch.setattr(
        servico_inspecao.InspecaoVideoFacade,
        "inspecionar",
        lambda self, *a, **k: (_ for _ in ()).throw(NenhumaEmbalagemEncontrada()),
    )
    resposta = _enviar(modulo_app.app.test_client(), b"rota-3")
    assert resposta.status_code == 422
    assert resposta.get_json() == {"error": "Nenhuma embalagem foi identificada no vídeo."}


def test_rota_apaga_o_upload(cliente):
    _enviar(cliente, b"rota-4")
    assert not any(modulo_app.UPLOAD_DIR.glob("*_lote.mp4"))
