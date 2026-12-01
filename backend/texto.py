"""Normalização de textos lidos pelo OCR, compartilhada pelo backend.

Antes havia duas cópias da remoção de acentos (gabarito.py e servico_inspecao.py)
e duas regras para o prefixo "L" do lote. Agora existe uma única implementação.
"""

from __future__ import annotations

import unicodedata


def sem_acento(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def sem_prefixo_lote(texto: str) -> str:
    """'L2602347' -> '2602347' (o OCR lê o 'L' impresso antes do número do lote)."""
    if texto.startswith("L") and texto[1:].isdigit():
        return texto[1:]
    return texto


def normalizar_leitura(valor) -> str:
    """Maiúsculas, sem acentos e sem espaços: forma usada para comparar leituras."""
    texto = sem_acento(str(valor or "").upper().strip())
    return "".join(texto.split())


def normalizar_lote(valor) -> str:
    return sem_prefixo_lote(normalizar_leitura(valor))
