"""Repositório de inspeções e feedbacks do IVIS.

Concentra o SQL das rotas de consulta e revisão de inspeções. As rotas cuidam só do
HTTP (validar a entrada e montar a resposta) e pedem os dados a esta classe.
"""

from __future__ import annotations

from contextlib import contextmanager

from database import get_connection

ACAO_CORRIGIDO = "Corrigido pelo operador"
ACAO_CONFIRMADO = "Resultado confirmado pelo operador"


class RepositorioInspecoes:
    """Acesso a dados das tabelas inspections e feedbacks."""

    def __init__(self, conectar=None):
        self._conectar = conectar or get_connection

    @contextmanager
    def _conexao(self):
        connection = self._conectar()
        try:
            yield connection
        finally:
            connection.close()

    # --- Consultas ------------------------------------------------------------

    def listar(self):
        with self._conexao() as connection:
            rows = connection.execute("SELECT * FROM inspections ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]

    def buscar(self, inspection_id):
        with self._conexao() as connection:
            row = connection.execute(
                "SELECT * FROM inspections WHERE id = ?", (inspection_id,)
            ).fetchone()
        return dict(row) if row else None

    def listar_feedbacks(self):
        with self._conexao() as connection:
            rows = connection.execute("""
                SELECT
                    feedbacks.*,
                    inspections.product,
                    inspections.ai_finding
                FROM feedbacks
                INNER JOIN inspections
                    ON inspections.id = feedbacks.inspection_id
                ORDER BY feedbacks.id DESC
            """).fetchall()
        return [dict(row) for row in rows]

    def indicadores(self):
        with self._conexao() as connection:

            def contar(where=""):
                return connection.execute(f"SELECT COUNT(*) FROM inspections {where}").fetchone()[0]

            return {
                "total": contar(),
                "conformes": contar("WHERE COALESCE(operator_status, ai_status) = 'Conforme'"),
                "nao_conformes": contar(
                    "WHERE COALESCE(operator_status, ai_status) = 'Não Conforme'"
                ),
                "pendentes": contar("WHERE operator_status IS NULL"),
            }

    # --- Gravações ------------------------------------------------------------

    def criar(self, dados):
        """Grava uma inspeção e, se houver correção, o feedback na mesma transação.

        Devolve (inspection_id, feedback_id).
        """
        with self._conexao() as connection:
            inspection_id = connection.execute(
                """
                INSERT INTO inspections (
                    product, lot_read, expected_lot, expiry_read, expected_expiry,
                    ai_status, ai_finding, image_path, operator_status,
                    operator_action, reviewed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        CASE WHEN ? IS NOT NULL THEN CURRENT_TIMESTAMP ELSE NULL END)
            """,
                (
                    dados.get("product"),
                    dados.get("lot_read"),
                    dados.get("expected_lot"),
                    dados.get("expiry_read"),
                    dados.get("expected_expiry"),
                    dados.get("ai_status"),
                    dados.get("ai_finding"),
                    dados.get("image_path"),
                    dados.get("operator_status"),
                    dados.get("operator_action"),
                    dados.get("operator_status"),
                ),
            ).lastrowid

            feedback_id = None
            if dados.get("corrected_status"):
                feedback_id = self._registrar_correcao(
                    connection, inspection_id, dados.get("ai_status"), dados
                )
            connection.commit()
        return inspection_id, feedback_id

    def confirmar(self, inspection_id, operator_status):
        with self._conexao() as connection:
            connection.execute(
                """
                UPDATE inspections
                SET operator_status = ?,
                    operator_action = ?,
                    reviewed_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """,
                (operator_status, ACAO_CONFIRMADO, inspection_id),
            )
            connection.commit()

    def registrar_feedback(self, inspection_id, status_original, dados):
        """Grava a correção do operador e atualiza a inspeção. Devolve o feedback_id."""
        with self._conexao() as connection:
            feedback_id = self._registrar_correcao(
                connection, inspection_id, status_original, dados
            )
            connection.commit()
        return feedback_id

    @staticmethod
    def _registrar_correcao(connection, inspection_id, status_original, dados):
        feedback_id = connection.execute(
            """
            INSERT INTO feedbacks (
                inspection_id, original_status, corrected_status,
                corrected_lot, corrected_expiry, correction_note,
                corrected_manufacturing
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
            (
                inspection_id,
                status_original,
                dados["corrected_status"],
                dados.get("corrected_lot"),
                dados.get("corrected_expiry"),
                dados.get("correction_note"),
                dados.get("corrected_manufacturing"),
            ),
        ).lastrowid
        connection.execute(
            """
            UPDATE inspections
            SET operator_status = ?, operator_action = ?, reviewed_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (dados["corrected_status"], ACAO_CORRIGIDO, inspection_id),
        )
        return feedback_id
