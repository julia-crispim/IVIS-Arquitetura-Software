"""Resultados sintéticos no formato do EasyOCR: (bbox, texto, confiança).

Não usam imagens nem modelos: permitem testar a extração sem GPU.
"""


def _caixa(y, x):
    return [[x, y], [x + 60, y], [x + 60, y + 20], [x, y + 20]]


def linha(y, *tokens, prob=0.9):
    return [(_caixa(y, 10 + 80 * i), texto, prob) for i, texto in enumerate(tokens)]


CASOS = {
    "rotulos_normais": linha(10, "L", "100648")
    + linha(50, "F", "JUL/25")
    + linha(90, "V", "JUL/27"),
    "rotulos_confusos": linha(10, "L100648") + linha(50, "6", "JUL/25") + linha(90, "Y", "JUL/27"),
    "rotulo_colado": linha(10, "L", "100648") + linha(50, "FMAR/26") + linha(90, "YA60/27"),
    "sem_rotulo": linha(10, "100648") + linha(50, "JUL/2027") + linha(90, "JUL/2025"),
    "mes_ruim": linha(10, "L", "100648") + linha(50, "F", "XQZ/25") + linha(90, "V", "5E7/27"),
    "vazio": [],
    "baixa_conf": linha(10, "L", "AB1234", prob=0.4)
    + linha(50, "F", "JAN/24")
    + linha(90, "V", "JAN/26"),
    "lote_alfa": linha(10, "LOTE", "A1B2C3")
    + linha(50, "FAB", "01/2025")
    + linha(90, "VAL", "01/2027"),
    "datas_iguais": linha(10, "100648") + linha(50, "JUL/25") + linha(90, "JUL/25"),
    "texto_unico": linha(10, "L 100648 F JUL/25 V JUL/27"),
    "prob_zero": linha(10, "L", "100648", prob=0.0) + linha(50, "F", "JUL/25"),
}
