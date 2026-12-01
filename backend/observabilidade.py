"""Observabilidade do backend IVIS: logs estruturados, request id, tempos e contadores.

Cada requisição recebe um identificador (cabeçalho X-Request-ID, gerado quando o
cliente não envia um). O identificador volta na resposta e aparece em todas as
linhas de log da requisição, o que permite seguir um envio de vídeo do início ao
fim. Ao final de cada requisição é registrada uma linha com método, caminho,
status e duração em milissegundos.
"""

from __future__ import annotations

import logging
import os
import time
from collections import Counter
from threading import Lock
from uuid import uuid4

from flask import g, has_request_context, request

CABECALHO_REQUEST_ID = "X-Request-ID"
logger = logging.getLogger("ivis")


class _FiltroRequestId(logging.Filter):
    """Acrescenta o request id da requisição atual a cada registro de log."""

    def filter(self, record):
        record.request_id = g.get("request_id", "-") if has_request_context() else "-"
        return True


class Metricas:
    """Contadores em memória do processo (zerados quando o backend reinicia)."""

    def __init__(self):
        self._lock = Lock()
        self._inicio = time.time()
        self._requisicoes = Counter()
        self._erros = 0

    def registrar(self, status):
        with self._lock:
            self._requisicoes[f"{status // 100}xx"] += 1
            if status >= 500:
                self._erros += 1

    def resumo(self):
        with self._lock:
            return {
                "uptime_s": round(time.time() - self._inicio, 1),
                "requisicoes": dict(self._requisicoes),
                "erros_servidor": self._erros,
            }


metricas = Metricas()


def configurar_observabilidade(app):
    """Liga logs, request id, tempo de resposta e contadores ao app Flask."""
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s")
        )
        handler.addFilter(_FiltroRequestId())
        logger.addHandler(handler)
    logger.setLevel(os.environ.get("IVIS_LOG_LEVEL", "INFO").upper())
    logger.propagate = False

    @app.before_request
    def _inicio_requisicao():
        recebido = request.headers.get(CABECALHO_REQUEST_ID, "").strip()
        g.request_id = recebido[:64] if recebido else uuid4().hex
        g.inicio = time.perf_counter()

    @app.after_request
    def _fim_requisicao(response):
        duracao_ms = (time.perf_counter() - g.get("inicio", time.perf_counter())) * 1000
        response.headers[CABECALHO_REQUEST_ID] = g.get("request_id", "-")
        metricas.registrar(response.status_code)
        logger.info(
            "%s %s -> %s em %.1f ms",
            request.method,
            request.path,
            response.status_code,
            duracao_ms,
        )
        return response


def medir(etapa):
    """Gerenciador de contexto que registra a duração de uma etapa no log."""
    return _Cronometro(etapa)


class _Cronometro:
    def __init__(self, etapa):
        self.etapa = etapa

    def __enter__(self):
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, tipo, valor, traceback):
        self.duracao_ms = (time.perf_counter() - self._t0) * 1000
        logger.info("etapa %s: %.1f ms", self.etapa, self.duracao_ms)
        return False
