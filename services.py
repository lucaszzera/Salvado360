"""Regras de negócio e operações transacionais do Salvado360."""

from __future__ import annotations

from datetime import date
from typing import Any

from database import get_connection
from attachment_storage import read_attachment, remove_attachment_file, store_attachment


def add_claim(
    *,
    numero_sinistro: str,
    data_ocorrencia: date,
    nome_segurado: str | None,
    descricao_ocorrencia: str | None,
    placa: str | None,
    marca: str,
    modelo: str,
    ano_fabricacao: int | None,
    ano_modelo: int | None,
    cor: str | None,
    responsavel: str | None,
) -> int:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO sinistros
               (numero_sinistro, data_ocorrencia, nome_segurado, descricao_ocorrencia)
               VALUES (%s, %s, %s, %s)""",
            (numero_sinistro, data_ocorrencia, nome_segurado, descricao_ocorrencia),
        )
        claim_id = int(cur.lastrowid)
        cur.execute(
            """INSERT INTO veiculos
               (sinistro_id, placa, marca, modelo, ano_fabricacao, ano_modelo, cor)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (claim_id, placa, marca, modelo, ano_fabricacao, ano_modelo, cor),
        )
        cur.execute(
            """INSERT INTO historico_eventos
               (sinistro_id, tipo_evento, descricao, responsavel)
               VALUES (%s, 'SINISTRO_CADASTRADO', %s, %s)""",
            (claim_id, f"Sinistro {numero_sinistro} cadastrado no Salvado360.", responsavel),
        )
        conn.commit()
        return claim_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def add_evaluation(
    *,
    sinistro_id: int,
    resultado: str,
    valor_estimado_reparo: float | None,
    parecer_tecnico: str | None,
    nome_avaliador: str | None,
) -> str | None:
    if resultado not in {"PT", "REPARAVEL"}:
        raise ValueError("Resultado de avaliação inválido.")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO avaliacoes
               (sinistro_id, resultado, valor_estimado_reparo, parecer_tecnico, nome_avaliador)
               VALUES (%s, %s, %s, %s, %s)""",
            (sinistro_id, resultado, valor_estimado_reparo, parecer_tecnico, nome_avaliador),
        )
        cur.execute(
            "UPDATE sinistros SET status_sinistro = 'CLASSIFICADO' WHERE id = %s",
            (sinistro_id,),
        )

        salvage_number: str | None = None
        if resultado == "PT":
            salvage_number = f"SLV-{date.today().year}-{sinistro_id:06d}"
            cur.execute(
                """INSERT INTO salvados (sinistro_id, numero_controle)
                   VALUES (%s, %s)""",
                (sinistro_id, salvage_number),
            )
            salvage_id = int(cur.lastrowid)
            description = f"Veículo classificado como PT. Processo de salvado {salvage_number} criado."
            cur.execute(
                """INSERT INTO historico_eventos
                   (sinistro_id, salvado_id, tipo_evento, descricao, responsavel)
                   VALUES (%s, %s, 'AVALIACAO_PT', %s, %s)""",
                (sinistro_id, salvage_id, description, nome_avaliador),
            )
        else:
            description = "Veículo classificado como reparável. Não foi criado processo de salvado."
            cur.execute(
                """INSERT INTO historico_eventos
                   (sinistro_id, tipo_evento, descricao, responsavel)
                   VALUES (%s, 'AVALIACAO_REPARAVEL', %s, %s)""",
                (sinistro_id, description, nome_avaliador),
            )
        conn.commit()
        return salvage_number
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def add_document(salvado_id: int, nome_documento: str, obrigatorio: bool) -> int:
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            "INSERT INTO documentos_salvado (salvado_id, nome_documento, obrigatorio) VALUES (%s, %s, %s)",
            (salvado_id, nome_documento, obrigatorio),
        )
        document_id = int(cur.lastrowid)
        cur.execute("SELECT sinistro_id FROM salvados WHERE id = %s", (salvado_id,))
        claim_row = cur.fetchone()
        if not claim_row:
            raise ValueError("Salvado não encontrado.")
        cur.execute(
            """INSERT INTO historico_eventos
               (sinistro_id, salvado_id, tipo_evento, descricao)
               VALUES (%s, %s, 'DOCUMENTO_ADICIONADO', %s)""",
            (claim_row["sinistro_id"], salvado_id, f"Documento '{nome_documento}' adicionado ao checklist."),
        )
        _recalculate_document_status(cur, salvado_id)
        conn.commit()
        return document_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()



def add_document_attachment(
    *,
    document_id: int,
    filename: str,
    content: bytes,
    uploaded_by: str | None,
) -> int:
    """Armazena o arquivo e registra seus metadados e o evento de auditoria."""
    uploaded_by = uploaded_by.strip() if uploaded_by and uploaded_by.strip() else None
    conn = get_connection()
    stored: dict[str, Any] | None = None
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """SELECT d.id, d.nome_documento, d.salvado_id, s.sinistro_id
               FROM documentos_salvado d
               INNER JOIN salvados s ON s.id = d.salvado_id
               WHERE d.id = %s""",
            (document_id,),
        )
        document = cur.fetchone()
        if not document:
            raise ValueError("Documento não encontrado para anexar o arquivo.")

        stored = store_attachment(filename, content)
        cur.execute(
            """INSERT INTO anexos_documentos
               (documento_id, nome_original, caminho_armazenamento, tipo_mime,
                tamanho_bytes, sha256, enviado_por)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
                document_id, stored["original_name"], stored["storage_path"],
                stored["content_type"], stored["size_bytes"], stored["sha256"], uploaded_by,
            ),
        )
        attachment_id = int(cur.lastrowid)
        # Todo novo arquivo coloca o documento novamente em RECEBIDO,
        # exigindo nova conferência mesmo quando uma versão anterior já foi validada.
        cur.execute(
            """UPDATE documentos_salvado
               SET status_documento = 'RECEBIDO',
                   data_recebimento = CURRENT_TIMESTAMP,
                   data_analise = NULL,
                   responsavel_analise = NULL
               WHERE id = %s""",
            (document_id,),
        )
        cur.execute(
            """INSERT INTO historico_eventos
               (sinistro_id, salvado_id, tipo_evento, descricao, responsavel)
               VALUES (%s, %s, 'ANEXO_ADICIONADO', %s, %s)""",
            (
                document["sinistro_id"], document["salvado_id"],
                f"Arquivo '{stored['original_name']}' anexado ao documento '{document['nome_documento']}'. Documento marcado como RECEBIDO para conferência.",
                uploaded_by,
            ),
        )
        _recalculate_document_status(cur, int(document["salvado_id"]), uploaded_by)
        conn.commit()
        return attachment_id
    except Exception as exc:
        conn.rollback()
        if stored and stored.get("storage_path"):
            try:
                remove_attachment_file(stored["storage_path"])
            except OSError:
                pass
        if "Duplicate entry" in str(exc):
            raise ValueError("Este mesmo arquivo já está anexado a este documento.") from exc
        raise
    finally:
        conn.close()


def get_document_attachments(document_id: int) -> list[dict[str, Any]]:
    """Lista somente os metadados dos anexos vinculados a um documento."""
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """SELECT id, documento_id, nome_original, tipo_mime, tamanho_bytes,
                      enviado_por, enviado_em
               FROM anexos_documentos
               WHERE documento_id = %s
               ORDER BY enviado_em DESC, id DESC""",
            (document_id,),
        )
        return cur.fetchall()
    finally:
        conn.close()


def get_attachment_file(attachment_id: int, salvado_id: int) -> tuple[dict[str, Any], bytes]:
    """Retorna arquivo somente quando ele pertence ao salvado selecionado."""
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """SELECT a.id, a.nome_original, a.caminho_armazenamento, a.tipo_mime,
                      a.tamanho_bytes, d.salvado_id
               FROM anexos_documentos a
               INNER JOIN documentos_salvado d ON d.id = a.documento_id
               WHERE a.id = %s AND d.salvado_id = %s""",
            (attachment_id, salvado_id),
        )
        attachment = cur.fetchone()
        if not attachment:
            raise ValueError("Anexo não encontrado para este salvado.")
        content = read_attachment(attachment["caminho_armazenamento"])
        return attachment, content
    finally:
        conn.close()

def assign_salvage_responsible(salvado_id: int, responsavel: str | None) -> None:
    """Atualiza o analista responsável e registra a atribuição no histórico."""
    normalized = responsavel.strip() if responsavel and responsavel.strip() else None
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            "SELECT sinistro_id, responsavel_atual FROM salvados WHERE id = %s",
            (salvado_id,),
        )
        salvage = cur.fetchone()
        if not salvage:
            raise ValueError("Salvado não encontrado.")

        previous = salvage["responsavel_atual"]
        if previous == normalized:
            conn.commit()
            return

        cur.execute(
            """UPDATE salvados
               SET responsavel_atual = %s,
                   responsavel_atribuido_em = CASE
                       WHEN %s IS NULL THEN NULL ELSE CURRENT_TIMESTAMP END
               WHERE id = %s""",
            (normalized, normalized, salvado_id),
        )
        old_label = previous or "não atribuído"
        new_label = normalized or "não atribuído"
        cur.execute(
            """INSERT INTO historico_eventos
               (sinistro_id, salvado_id, tipo_evento, descricao, responsavel)
               VALUES (%s, %s, 'RESPONSAVEL_ATUALIZADO', %s, %s)""",
            (
                salvage["sinistro_id"],
                salvado_id,
                f"Responsável do salvado alterado de '{old_label}' para '{new_label}'.",
                normalized,
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_document(
    *,
    document_id: int,
    salvado_id: int,
    status: str,
    responsavel: str | None,
    observacao: str | None,
) -> None:
    allowed = {
        "AGUARDANDO_RECEBIMENTO", "RECEBIDO", "EM_ANALISE", "VALIDADO",
        "NECESSITA_CORRECAO", "DISPENSADO",
    }
    if status not in allowed:
        raise ValueError("Status documental inválido.")

    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """SELECT id, nome_documento, status_documento, responsavel_analise
               FROM documentos_salvado
               WHERE id = %s AND salvado_id = %s""",
            (document_id, salvado_id),
        )
        document = cur.fetchone()
        if not document:
            raise ValueError("Documento não encontrado para este salvado.")

        cur.execute(
            """UPDATE documentos_salvado
               SET status_documento = %s,
                   data_recebimento = CASE
                       WHEN %s IN ('RECEBIDO', 'EM_ANALISE', 'VALIDADO', 'NECESSITA_CORRECAO')
                       THEN COALESCE(data_recebimento, CURRENT_TIMESTAMP)
                       ELSE data_recebimento END,
                   data_analise = CASE
                       WHEN %s IN ('EM_ANALISE', 'VALIDADO', 'NECESSITA_CORRECAO')
                       THEN CURRENT_TIMESTAMP ELSE data_analise END,
                   responsavel_analise = %s,
                   observacao = %s
               WHERE id = %s AND salvado_id = %s""",
            (status, status, status, responsavel, observacao, document_id, salvado_id),
        )
        cur.execute("SELECT sinistro_id FROM salvados WHERE id = %s", (salvado_id,))
        claim_row = cur.fetchone()
        if not claim_row:
            raise ValueError("Salvado não encontrado.")

        old_status = document["status_documento"]
        description = (
            f"Documento '{document['nome_documento']}' atualizado: "
            f"{old_status} → {status}."
        )
        if observacao:
            description += f" Observação: {observacao}"
        cur.execute(
            """INSERT INTO historico_eventos
               (sinistro_id, salvado_id, tipo_evento, descricao, responsavel)
               VALUES (%s, %s, 'DOCUMENTO_ATUALIZADO', %s, %s)""",
            (claim_row["sinistro_id"], salvado_id, description, responsavel),
        )
        _recalculate_document_status(cur, salvado_id, responsavel)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _recalculate_document_status(
    cursor: Any, salvado_id: int, responsavel: str | None = None
) -> None:
    """Recalcula o andamento documental e registra mudanças de situação."""
    cursor.execute(
        "SELECT sinistro_id, status_documental FROM salvados WHERE id = %s",
        (salvado_id,),
    )
    salvage_row = cursor.fetchone()
    if not salvage_row:
        raise ValueError("Salvado não encontrado.")
    previous_status = salvage_row["status_documental"]
    cursor.execute(
        """SELECT obrigatorio, status_documento
           FROM documentos_salvado WHERE salvado_id = %s""",
        (salvado_id,),
    )
    docs = cursor.fetchall()

    if not docs or all(doc["status_documento"] == "AGUARDANDO_RECEBIMENTO" for doc in docs):
        new_status = "AGUARDANDO_DOCUMENTOS"
    elif any(
        doc["obrigatorio"] and doc["status_documento"] == "NECESSITA_CORRECAO"
        for doc in docs
    ):
        new_status = "PENDENCIA_DOCUMENTAL"
    elif all(
        (not doc["obrigatorio"]) or doc["status_documento"] in {"VALIDADO", "DISPENSADO"}
        for doc in docs
    ):
        new_status = "DOCUMENTACAO_REGULAR"
    elif any(doc["status_documento"] == "EM_ANALISE" for doc in docs):
        new_status = "EM_ANALISE"
    else:
        new_status = "DOCUMENTOS_RECEBIDOS"

    cursor.execute(
        """UPDATE salvados
           SET status_documental = %s,
               data_inicio_analise = CASE
                   WHEN %s IN ('EM_ANALISE', 'PENDENCIA_DOCUMENTAL', 'DOCUMENTACAO_REGULAR')
                   THEN COALESCE(data_inicio_analise, CURRENT_TIMESTAMP)
                   ELSE data_inicio_analise END,
               data_conclusao_documental = CASE
                   WHEN %s = 'DOCUMENTACAO_REGULAR'
                   THEN COALESCE(data_conclusao_documental, CURRENT_TIMESTAMP)
                   ELSE NULL END
           WHERE id = %s""",
        (new_status, new_status, new_status, salvado_id),
    )
    if previous_status != new_status:
        cursor.execute(
            """INSERT INTO historico_eventos
               (sinistro_id, salvado_id, tipo_evento, descricao, responsavel)
               VALUES (%s, %s, 'STATUS_DOCUMENTAL_ATUALIZADO', %s, %s)""",
            (
                salvage_row["sinistro_id"],
                salvado_id,
                f"Situação documental alterada de {previous_status} para {new_status}.",
                responsavel,
            ),
        )
