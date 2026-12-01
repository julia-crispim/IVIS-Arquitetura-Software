"""Testes do padrão Strategy na extração dos campos do OCR (PR 06)."""

import cv2
import numpy as np
import pytest
from casos_ocr import CASOS, linha

import ocr_processor as ocr
from ocr_processor import (
    EXTRACAO_PADRAO,
    ExtracaoCartucho,
    ExtracaoEmCadeia,
    ExtracaoPorLinhas,
)


def _algoritmo_anterior(resultados):
    """Cópia do trecho que existia dentro de processar_etiqueta antes do PR 06."""
    textos_validos = [t.strip() for _b, t, p in resultados if t.strip() and p > 0.0]
    lote, fabricacao, validade = ocr.extrair_por_linhas(resultados)
    if not (lote and fabricacao and validade):
        lote_a, fab_a, val_a = ocr.extrair_dados_cartucho(textos_validos)
        lote = lote or lote_a
        fabricacao = fabricacao or (ocr.corrigir_data(fab_a) if fab_a else None)
        validade = validade or (ocr.corrigir_data(val_a) if val_a else None)
        if fabricacao and validade and fabricacao == validade:
            validade = None
    return lote, fabricacao, validade


@pytest.mark.parametrize("nome", sorted(CASOS))
def test_estrategia_padrao_equivale_ao_algoritmo_anterior(nome):
    assert EXTRACAO_PADRAO.extrair(CASOS[nome]) == _algoritmo_anterior(CASOS[nome])


def test_por_linhas_le_rotulos():
    assert ExtracaoPorLinhas().extrair(CASOS["rotulos_normais"]) == ("100648", "JUL/25", "JUL/27")


def test_cartucho_ignora_textos_com_confianca_zero():
    lote, _fab, _val = ExtracaoCartucho().extrair(CASOS["prob_zero"])
    assert lote is None


class _Fixa:
    """Estratégia de teste que devolve valores fixos e conta as chamadas."""

    def __init__(self, campos, nome="fixa"):
        self.campos, self.nome, self.chamadas = campos, nome, 0

    def extrair(self, resultados):
        self.chamadas += 1
        return self.campos


def test_cadeia_nao_chama_reserva_quando_principal_completa():
    reserva = _Fixa(("X", "Y", "Z"))
    cadeia = ExtracaoEmCadeia([_Fixa(("1", "JAN/25", "JAN/27")), reserva])
    assert cadeia.extrair([]) == ("1", "JAN/25", "JAN/27")
    assert reserva.chamadas == 0


def test_cadeia_reserva_so_preenche_campos_vazios():
    cadeia = ExtracaoEmCadeia([_Fixa(("1", None, None)), _Fixa(("9", "JAN/25", "JAN/27"))])
    assert cadeia.extrair([]) == ("1", "JAN/25", "JAN/27")


def test_cadeia_para_na_primeira_reserva_que_completa():
    ultima = _Fixa(("8", "8", "8"))
    cadeia = ExtracaoEmCadeia([_Fixa((None, None, None)), _Fixa(("1", "A", "B")), ultima])
    assert cadeia.extrair([]) == ("1", "A", "B")
    assert ultima.chamadas == 0


def test_cadeia_descarta_validade_igual_a_fabricacao_vinda_da_reserva():
    cadeia = ExtracaoEmCadeia([_Fixa(("1", None, None)), _Fixa((None, "JUL/25", "JUL/25"))])
    assert cadeia.extrair([]) == ("1", "JUL/25", None)


def test_cadeia_exige_ao_menos_uma_estrategia():
    with pytest.raises(ValueError):
        ExtracaoEmCadeia([])


class _LeitorFalso:
    """Substitui o EasyOCR: devolve resultados prontos, sem carregar modelos."""

    def __init__(self, resultados):
        self.resultados = resultados

    def readtext(self, imagem, **_kwargs):
        return self.resultados


@pytest.fixture
def imagem(tmp_path):
    caminho = tmp_path / "recorte.png"
    cv2.imwrite(str(caminho), np.full((200, 300, 3), 255, dtype=np.uint8))
    return caminho


def test_processar_etiqueta_usa_estrategia_padrao(monkeypatch, imagem):
    monkeypatch.setattr(ocr, "obter_leitor", lambda: _LeitorFalso(CASOS["rotulos_normais"]))
    resultado = ocr.processar_etiqueta(imagem)
    assert (resultado["lote"], resultado["fabricacao"], resultado["validade"]) == (
        "100648",
        "JUL/25",
        "JUL/27",
    )
    assert resultado["campos_identificados"] is True


def test_processar_etiqueta_aceita_outra_estrategia(monkeypatch, imagem):
    monkeypatch.setattr(ocr, "obter_leitor", lambda: _LeitorFalso(linha(10, "qualquer")))
    resultado = ocr.processar_etiqueta(imagem, estrategia=_Fixa((None, "JAN/25", None)))
    assert resultado["fabricacao"] == "JAN/25"
    assert resultado["status_leitura"] == "Incompleta"
    assert [e["codigo"] for e in resultado["erros"]]
