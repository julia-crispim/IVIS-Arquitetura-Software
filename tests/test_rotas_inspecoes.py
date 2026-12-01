"""Testes das rotas de inspeções, feedbacks e indicadores (PR 10).

Foram escritos antes da extração do repositório e rodaram no código antigo:
garantem que as respostas das rotas continuam as mesmas depois da refatoração.
Usam o banco temporário do conftest (IVIS_DB_PATH).
"""

import pytest

import app as modulo_app
from database import get_connection


@pytest.fixture
def cliente():
    conexao = get_connection()
    conexao.execute("DELETE FROM feedbacks")
    conexao.execute("DELETE FROM inspections WHERE process_id IS NULL")
    conexao.commit()
    conexao.close()
    return modulo_app.app.test_client()


def _criar(cliente, **extra):
    dados = {"product": "Paracetamol 750mg", "ai_status": "Conforme", "lot_read": "2602347"}
    dados.update(extra)
    resposta = cliente.post("/api/inspections", json=dados)
    assert resposta.status_code == 201
    return resposta.get_json()


def test_criar_inspecao_validacoes(cliente):
    assert cliente.post("/api/inspections", json={}).get_json() == {"error": "Dados não enviados"}
    resposta = cliente.post("/api/inspections", json={"product": "X"})
    assert resposta.status_code == 400
    assert resposta.get_json() == {"error": "Produto e classificação da IA são obrigatórios"}


def test_criar_e_consultar_inspecao(cliente):
    criado = _criar(cliente)
    assert criado["message"] == "Inspeção registrada com sucesso"
    assert criado["feedback_id"] is None

    inspecao = cliente.get(f"/api/inspections/{criado['id']}").get_json()
    assert inspecao["lot_read"] == "2602347"
    assert inspecao["operator_status"] is None and inspecao["reviewed_at"] is None
    assert cliente.get("/api/inspections/999999").status_code == 404
    ids = [i["id"] for i in cliente.get("/api/inspections").get_json()]
    assert ids == sorted(ids, reverse=True) and criado["id"] in ids


def test_criar_com_correcao_grava_feedback_na_mesma_operacao(cliente):
    criado = _criar(cliente, corrected_status="Não Conforme", correction_note="lote borrado")
    assert criado["feedback_id"] is not None
    inspecao = cliente.get(f"/api/inspections/{criado['id']}").get_json()
    assert inspecao["operator_status"] == "Não Conforme"
    assert inspecao["operator_action"] == "Corrigido pelo operador"
    feedback = cliente.get("/api/feedbacks").get_json()[0]
    assert feedback["inspection_id"] == criado["id"]
    assert feedback["original_status"] == "Conforme"
    assert feedback["product"] == "Paracetamol 750mg"


def test_confirmar_inspecao(cliente):
    criado = _criar(cliente)
    url = f"/api/inspections/{criado['id']}/confirm"
    assert cliente.post(url, json={"operator_status": "Talvez"}).status_code == 400
    resposta = cliente.post(url, json={})
    assert resposta.status_code == 200
    assert resposta.get_json() == {
        "message": "Inspeção confirmada com sucesso",
        "inspection_id": criado["id"],
        "operator_status": "Conforme",
    }
    assert cliente.post(url, json={}).status_code == 409
    assert cliente.post("/api/inspections/999999/confirm", json={}).status_code == 404


def test_feedback_de_inspecao(cliente):
    criado = _criar(cliente)
    url = f"/api/inspections/{criado['id']}/feedback"
    assert cliente.post(url, json={}).status_code == 400
    assert (
        cliente.post("/api/inspections/999999/feedback", json={"corrected_status": "X"}).status_code
        == 404
    )
    resposta = cliente.post(url, json={"corrected_status": "Não Conforme", "corrected_lot": "1"})
    assert resposta.status_code == 201
    corpo = resposta.get_json()
    assert corpo["message"] == "Correção registrada com sucesso"
    assert corpo["inspection_id"] == criado["id"]
    inspecao = cliente.get(f"/api/inspections/{criado['id']}").get_json()
    assert inspecao["operator_status"] == "Não Conforme"


def test_indicadores(cliente):
    antes = cliente.get("/api/stats").get_json()
    a = _criar(cliente)
    _criar(cliente, ai_status="Não Conforme")
    cliente.post(f"/api/inspections/{a['id']}/feedback", json={"corrected_status": "Não Conforme"})
    depois = cliente.get("/api/stats").get_json()
    assert depois["total"] == antes["total"] + 2
    assert depois["conformes"] == antes["conformes"]
    assert depois["nao_conformes"] == antes["nao_conformes"] + 2
    assert depois["pendentes"] == antes["pendentes"] + 1
