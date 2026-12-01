"""Testes dos módulos compartilhados criados no PR 10 (texto e imagens)."""

import numpy as np

from gabarito import normalizar_valor
from imagens import ler_imagem, salvar_imagem
from texto import normalizar_leitura, normalizar_lote, sem_acento, sem_prefixo_lote


def test_normalizacao_de_texto():
    assert sem_acento("Não Legível") == "Nao Legivel"
    assert normalizar_leitura(" mar / 26 ") == "MAR/26"
    assert normalizar_leitura(None) == ""
    assert normalizar_lote("l 2602347") == "2602347"
    assert sem_prefixo_lote("LOTE") == "LOTE"  # só remove o L antes de dígitos


def test_lote_igual_no_gabarito_e_na_inspecao():
    # As duas regras de lote agora vêm da mesma função.
    for valor in ("L2602347", "l 2602347", "2602347", "L25A"):
        assert normalizar_valor("lote", valor) == normalizar_lote(valor)


def test_ler_e_salvar_imagem_com_acento_no_caminho(tmp_path):
    caminho = tmp_path / "protótipo" / "recorte.png"
    caminho.parent.mkdir()
    imagem = np.full((8, 12, 3), 200, dtype=np.uint8)
    salvar_imagem(caminho, imagem)
    lida = ler_imagem(caminho)
    assert lida is not None and lida.shape == (8, 12, 3)
    assert ler_imagem(tmp_path / "nao_existe.png") is None
    (tmp_path / "vazio.png").write_bytes(b"")
    assert ler_imagem(tmp_path / "vazio.png") is None
