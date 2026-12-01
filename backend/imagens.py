"""Leitura e gravação de imagens aceitando acentos no caminho.

cv2.imread e cv2.imwrite não garantem caminhos com acentos no Windows (ex.:
"IVIS-Protótipo"); por isso o arquivo é lido/gravado como bytes e decodificado
pelo OpenCV. Antes havia uma cópia desta leitura no detector e outra no OCR.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


def ler_imagem(caminho, flags=cv2.IMREAD_COLOR):
    """Lê imagem aceitando acentos no caminho; devolve None se não abrir."""
    try:
        dados = np.fromfile(str(caminho), dtype=np.uint8)
    except OSError:
        return None
    if dados.size == 0:
        return None
    return cv2.imdecode(dados, flags)


def salvar_imagem(caminho, imagem):
    caminho = Path(caminho)
    ok, buffer = cv2.imencode(caminho.suffix or ".jpg", imagem)
    if not ok:
        raise ValueError(f"Não foi possível salvar a imagem: {caminho}")
    buffer.tofile(str(caminho))
