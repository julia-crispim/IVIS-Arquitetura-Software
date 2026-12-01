"""Configuração comum dos testes: torna os módulos de backend/ importáveis."""

import os
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# Os testes nunca usam o banco real (backend/ivis.db): database.py lê esta
# variável no import, por isso ela é definida antes de qualquer import do backend.
os.environ["IVIS_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="ivis_testes_")) / "ivis.db")
