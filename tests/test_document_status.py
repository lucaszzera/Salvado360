"""Testes unitários das regras de status documental do Salvado360."""

import sys
import types
import unittest

# A lógica testada usa somente o cursor; não é necessário conectar ao MySQL.
if "database" not in sys.modules:
    database_stub = types.ModuleType("database")
    database_stub.get_connection = lambda: None
    sys.modules["database"] = database_stub

from services import _recalculate_document_status


class FakeCursor:
    def __init__(self, previous_status, documents):
        self.previous_status = previous_status
        self.documents = documents
        self.current_result = None
        self.executed = []

    def execute(self, query, params=()):
        self.executed.append((query, params))
        if "SELECT sinistro_id, status_documental" in query:
            self.current_result = {
                "sinistro_id": 123,
                "status_documental": self.previous_status,
            }
        elif "SELECT obrigatorio, status_documento" in query:
            self.current_result = self.documents
        else:
            self.current_result = None

    def fetchone(self):
        return self.current_result

    def fetchall(self):
        return self.current_result


class DocumentStatusTests(unittest.TestCase):
    def assert_status(self, previous, documents, expected):
        cursor = FakeCursor(previous, documents)
        _recalculate_document_status(cursor, 10, "Analista de Teste")
        updates = [
            params for query, params in cursor.executed
            if "UPDATE salvados" in query
        ]
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0][0], expected)
        return cursor

    def test_without_documents_waits_for_documents(self):
        self.assert_status("AGUARDANDO_DOCUMENTOS", [], "AGUARDANDO_DOCUMENTOS")

    def test_received_documents_wait_for_analysis(self):
        self.assert_status(
            "AGUARDANDO_DOCUMENTOS",
            [{"obrigatorio": 1, "status_documento": "RECEBIDO"}],
            "DOCUMENTOS_RECEBIDOS",
        )

    def test_document_in_analysis_sets_analysis_status(self):
        self.assert_status(
            "DOCUMENTOS_RECEBIDOS",
            [{"obrigatorio": 1, "status_documento": "EM_ANALISE"}],
            "EM_ANALISE",
        )

    def test_required_document_correction_creates_pendency(self):
        self.assert_status(
            "EM_ANALISE",
            [{"obrigatorio": 1, "status_documento": "NECESSITA_CORRECAO"}],
            "PENDENCIA_DOCUMENTAL",
        )

    def test_all_required_documents_validated_completes_documentary_review(self):
        self.assert_status(
            "EM_ANALISE",
            [
                {"obrigatorio": 1, "status_documento": "VALIDADO"},
                {"obrigatorio": 0, "status_documento": "RECEBIDO"},
            ],
            "DOCUMENTACAO_REGULAR",
        )

    def test_status_change_is_written_to_history(self):
        cursor = self.assert_status(
            "DOCUMENTOS_RECEBIDOS",
            [{"obrigatorio": 1, "status_documento": "EM_ANALISE"}],
            "EM_ANALISE",
        )
        self.assertTrue(
            any("STATUS_DOCUMENTAL_ATUALIZADO" in query for query, _ in cursor.executed)
        )

    def test_unchanged_status_does_not_duplicate_status_history(self):
        cursor = self.assert_status(
            "AGUARDANDO_DOCUMENTOS",
            [],
            "AGUARDANDO_DOCUMENTOS",
        )
        self.assertFalse(
            any("STATUS_DOCUMENTAL_ATUALIZADO" in query for query, _ in cursor.executed)
        )


if __name__ == "__main__":
    unittest.main()
