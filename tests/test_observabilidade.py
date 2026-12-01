"""Testes da observabilidade do backend (PR 09): request id, logs, tempos e health."""

import logging

import pytest

import app as modulo_app
import observabilidade
from observabilidade import CABECALHO_REQUEST_ID, Metricas, medir


@pytest.fixture
def cliente():
    return modulo_app.app.test_client()


@pytest.fixture
def logs(caplog):
    # O logger "ivis" não propaga para o root; o caplog é ligado direto nele.
    observabilidade.logger.addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger="ivis")
    yield caplog
    observabilidade.logger.removeHandler(caplog.handler)


def test_resposta_traz_request_id_gerado(cliente):
    resposta = cliente.get("/api/stats")
    request_id = resposta.headers[CABECALHO_REQUEST_ID]
    assert len(request_id) == 32
    assert cliente.get("/api/stats").headers[CABECALHO_REQUEST_ID] != request_id


def test_request_id_do_cliente_e_preservado(cliente):
    resposta = cliente.get("/api/stats", headers={CABECALHO_REQUEST_ID: "abc-123"})
    assert resposta.headers[CABECALHO_REQUEST_ID] == "abc-123"


def test_log_de_acesso_com_metodo_status_tempo_e_request_id(cliente, logs):
    cliente.get("/api/inspections/999999", headers={CABECALHO_REQUEST_ID: "rid-log"})
    acesso = [r for r in logs.records if "/api/inspections/999999" in r.getMessage()]
    assert len(acesso) == 1
    assert acesso[0].getMessage().startswith("GET /api/inspections/999999 -> 404 em ")
    assert acesso[0].getMessage().endswith(" ms")
    assert acesso[0].request_id == "rid-log"


def test_health_verifica_banco_e_mostra_metricas(cliente):
    resposta = cliente.get("/api/health")
    corpo = resposta.get_json()
    assert resposta.status_code == 200
    assert corpo["status"] == "online" and corpo["database"] == "ok"
    assert corpo["system"] == "IVIS"
    assert set(corpo["metricas"]) == {"uptime_s", "requisicoes", "erros_servidor"}


def test_health_banco_indisponivel_503(cliente, monkeypatch):
    def falhar():
        raise OSError("disco indisponível")

    monkeypatch.setattr(modulo_app, "get_connection", falhar)
    resposta = cliente.get("/api/health")
    assert resposta.status_code == 503
    assert resposta.get_json()["database"] == "indisponivel"


def test_metricas_contam_por_classe_de_status():
    m = Metricas()
    for status in (200, 201, 404, 500, 503):
        m.registrar(status)
    resumo = m.resumo()
    assert resumo["requisicoes"] == {"2xx": 2, "4xx": 1, "5xx": 2}
    assert resumo["erros_servidor"] == 2


def test_medir_registra_duracao_da_etapa(logs):
    with medir("teste") as cronometro:
        pass
    assert cronometro.duracao_ms >= 0
    assert any(r.getMessage().startswith("etapa teste: ") for r in logs.records)


def test_erro_500_no_video_e_registrado_com_traceback(cliente, logs, monkeypatch):
    import io

    import servico_inspecao

    def explodir(self, *a, **k):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(servico_inspecao.InspecaoVideoFacade, "inspecionar", explodir)
    resposta = cliente.post(
        "/api/detect-video",
        data={"video": (io.BytesIO(b"x"), "erro.mp4")},
        content_type="multipart/form-data",
    )
    assert resposta.status_code == 500
    assert resposta.get_json() == {"error": "falha simulada"}
    erros = [r for r in logs.records if r.levelno == logging.ERROR]
    assert erros and erros[0].exc_info is not None
