"""Salvado360 - prototipo demonstrativo de gestao de salvados."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from database import DatabaseUnavailable, fetch_all, fetch_one, get_connection
from attachment_storage import get_max_upload_bytes
from services import (
    add_document,
    add_evaluation,
    add_claim,
    add_document_attachment,
    assign_salvage_responsible,
    get_attachment_file,
    get_document_attachments,
    update_document,
)

st.set_page_config(
    page_title="Salvado360 | Gestão de Salvados",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.6rem; padding-bottom: 2.4rem;}
      [data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.18);}
      .s360-muted {color: #7c8492; font-size: .86rem;}
      div[data-testid="stMetric"] {background: rgba(128,128,128,.07); padding: 14px 16px; border-radius: 12px;}
    </style>
    """,
    unsafe_allow_html=True,
)


def check_database() -> bool:
    try:
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchone()
            # Verifica se o banco recebeu a estrutura da versão 0.3.
            cur.execute("SELECT 1 FROM anexos_documentos LIMIT 1")
            cur.fetchone()
            cur.close()
        finally:
            conn.close()
        return True
    except DatabaseUnavailable as exc:
        st.error(str(exc))
        return False
    except Exception as exc:  # pragma: no cover - exibicao de erro operacional
        if "anexos_documentos" in str(exc):
            st.error(
                "O banco ainda não está atualizado para a versão 0.3. "
                "Execute `migracao_v2_para_v3.sql` (ou `salvado360_v3.sql` em uma instalação nova)."
            )
        else:
            st.error(f"Não foi possível validar a conexão com o MySQL: {exc}")
        return False


def log_event(sinistro_id: int, tipo: str, descricao: str, salvado_id: int | None = None, responsavel: str | None = None) -> None:
    from database import execute

    execute(
        """INSERT INTO historico_eventos
           (sinistro_id, salvado_id, tipo_evento, descricao, responsavel)
           VALUES (%s, %s, %s, %s, %s)""",
        (sinistro_id, salvado_id, tipo, descricao, responsavel or None),
    )


def render_sidebar() -> str:
    with st.sidebar:
        st.markdown("# 🚘 Salvado360")
        st.caption("Gestão operacional de salvados")
        st.divider()
        page = st.radio(
            "Navegação",
            [
                "Dashboard",
                "Cadastro de sinistros",
                "Avaliação de danos",
                "Gestão de salvados",
                "Ficha do salvado",
                "Análise documental",
                "Histórico de processos",
            ],
            label_visibility="collapsed",
        )
        st.divider()
        st.caption("PROTÓTIPO · VERSÃO 0.3")
        st.caption("Dados fictícios para demonstração")
    return page


def render_dashboard() -> None:
    st.title("Visão geral")
    st.caption("Acompanhe os sinistros, as classificações e a situação documental dos salvados.")

    metrics = fetch_one(
        """SELECT
             (SELECT COUNT(*) FROM sinistros) AS total_sinistros,
             (SELECT COUNT(*) FROM sinistros WHERE status_sinistro = 'ABERTO') AS sinistros_abertos,
             (SELECT COUNT(*) FROM avaliacoes WHERE resultado = 'PT') AS total_pt,
             (SELECT COUNT(*) FROM avaliacoes WHERE resultado = 'REPARAVEL') AS total_reparaveis,
             (SELECT COUNT(*) FROM salvados) AS total_salvados,
             (SELECT COUNT(*) FROM salvados WHERE status_documental = 'PENDENCIA_DOCUMENTAL') AS com_pendencia,
             (SELECT COUNT(*) FROM anexos_documentos) AS total_anexos"""
    ) or {}

    cols = st.columns(3)
    cols[0].metric("Sinistros cadastrados", metrics.get("total_sinistros", 0))
    cols[1].metric("Em aberto", metrics.get("sinistros_abertos", 0))
    cols[2].metric("Salvados PT", metrics.get("total_salvados", 0))
    cols = st.columns(4)
    cols[0].metric("Classificados como PT", metrics.get("total_pt", 0))
    cols[1].metric("Reparáveis", metrics.get("total_reparaveis", 0))
    cols[2].metric("Com pendência documental", metrics.get("com_pendencia", 0))
    cols[3].metric("Anexos armazenados", metrics.get("total_anexos", 0))

    left, right = st.columns(2)
    with left:
        st.subheader("Classificação dos veículos")
        rows = fetch_all(
            "SELECT resultado, COUNT(*) AS quantidade FROM avaliacoes GROUP BY resultado ORDER BY resultado"
        )
        if rows:
            df = pd.DataFrame(rows).set_index("resultado")
            st.bar_chart(df, y="quantidade", height=260)
        else:
            st.info("Ainda não existem avaliações registradas.")
    with right:
        st.subheader("Situação documental")
        rows = fetch_all(
            "SELECT status_documental, COUNT(*) AS quantidade FROM salvados GROUP BY status_documental ORDER BY status_documental"
        )
        if rows:
            df = pd.DataFrame(rows).set_index("status_documental")
            st.bar_chart(df, y="quantidade", height=260)
        else:
            st.info("Ainda não existem salvados cadastrados.")

    st.subheader("Salvados recentes")
    recent = fetch_all(
        """SELECT numero_controle, numero_sinistro, marca, modelo, placa,
                  status_documental, data_entrada
           FROM vw_salvados_resumo ORDER BY data_entrada DESC LIMIT 10"""
    )
    if recent:
        st.dataframe(pd.DataFrame(recent), use_container_width=True, hide_index=True)
    else:
        st.info("Os salvados classificados como PT aparecerão aqui.")


def render_claim_registration() -> None:
    st.title("Cadastro de sinistros")
    st.caption("Registre a ocorrência e os dados básicos do veículo para iniciar o fluxo.")

    with st.form("claim_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        numero = c1.text_input("Número do sinistro *", placeholder="Ex.: SIN-2026-0001")
        data_ocorrencia = c2.date_input("Data da ocorrência", value=date.today(), format="DD/MM/YYYY")
        c3, c4 = st.columns(2)
        segurado = c3.text_input("Nome do segurado", placeholder="Nome fictício")
        placa = c4.text_input("Placa", placeholder="ABC1D23", max_chars=10)
        c5, c6 = st.columns(2)
        marca = c5.text_input("Marca *", placeholder="Ex.: Honda")
        modelo = c6.text_input("Modelo *", placeholder="Ex.: Civic")
        c7, c8, c9 = st.columns(3)
        ano_fab = c7.number_input("Ano de fabricação", min_value=1900, max_value=2100, value=2022, step=1)
        ano_modelo = c8.number_input("Ano do modelo", min_value=1900, max_value=2100, value=2023, step=1)
        cor = c9.text_input("Cor", placeholder="Ex.: Prata")
        descricao = st.text_area("Descrição da ocorrência", placeholder="Descreva brevemente o evento e os danos relatados.")
        responsavel = st.text_input("Responsável pelo cadastro", placeholder="Nome do analista (opcional)")
        submitted = st.form_submit_button("Cadastrar sinistro", type="primary", use_container_width=True)

    if submitted:
        if not numero.strip() or not marca.strip() or not modelo.strip():
            st.error("Preencha os campos obrigatórios: número do sinistro, marca e modelo.")
            return
        try:
            claim_id = add_claim(
                numero_sinistro=numero.strip(),
                data_ocorrencia=data_ocorrencia,
                nome_segurado=segurado.strip() or None,
                descricao_ocorrencia=descricao.strip() or None,
                placa=placa.strip().upper() or None,
                marca=marca.strip(),
                modelo=modelo.strip(),
                ano_fabricacao=int(ano_fab) if ano_fab else None,
                ano_modelo=int(ano_modelo) if ano_modelo else None,
                cor=cor.strip() or None,
                responsavel=responsavel.strip() or None,
            )
            st.success(f"Sinistro {numero.strip()} cadastrado com sucesso. Código interno: {claim_id}.")
        except Exception as exc:
            st.error(f"Não foi possível cadastrar o sinistro: {exc}")


def render_evaluation() -> None:
    st.title("Avaliação de danos")
    st.caption("Registre o parecer técnico e classifique o veículo como reparável ou PT.")

    claims = fetch_all(
        """SELECT si.id, si.numero_sinistro, si.data_ocorrencia,
                  v.placa, v.marca, v.modelo, v.ano_modelo
           FROM sinistros si
           INNER JOIN veiculos v ON v.sinistro_id = si.id
           LEFT JOIN avaliacoes a ON a.sinistro_id = si.id
           WHERE a.id IS NULL AND si.status_sinistro <> 'ENCERRADO'
           ORDER BY si.data_ocorrencia DESC"""
    )
    if not claims:
        st.info("Não há sinistros aguardando avaliação. Cadastre um sinistro para começar.")
        return

    options = {
        f"{row['numero_sinistro']} · {row['marca']} {row['modelo']} · {row['placa'] or 'Sem placa'}": row
        for row in claims
    }
    selected_label = st.selectbox("Selecione o sinistro", list(options.keys()))
    selected = options[selected_label]
    with st.container(border=True):
        st.write(f"**Veículo:** {selected['marca']} {selected['modelo']} ({selected['ano_modelo'] or 'Ano não informado'})")
        st.write(f"**Placa:** {selected['placa'] or 'Não informada'}")
        st.write(f"**Data da ocorrência:** {selected['data_ocorrencia']}")

    with st.form("evaluation_form"):
        result = st.radio("Resultado da avaliação *", ["PT", "REPARAVEL"], format_func=lambda x: "Perda Total (PT)" if x == "PT" else "Reparável", horizontal=True)
        c1, c2 = st.columns(2)
        repair_value = c1.number_input("Valor estimado do reparo (R$)", min_value=0.0, value=0.0, step=100.0, disabled=(result == "PT"))
        evaluator = c2.text_input("Nome do avaliador")
        opinion = st.text_area("Parecer técnico", placeholder="Registre os fundamentos da avaliação.")
        submitted = st.form_submit_button("Salvar avaliação", type="primary", use_container_width=True)

    if submitted:
        try:
            salvage_number = add_evaluation(
                sinistro_id=int(selected["id"]),
                resultado=result,
                valor_estimado_reparo=repair_value if result == "REPARAVEL" and repair_value > 0 else None,
                parecer_tecnico=opinion.strip() or None,
                nome_avaliador=evaluator.strip() or None,
            )
            if result == "PT":
                st.success(f"Avaliação registrada. Salvado criado: {salvage_number}.")
            else:
                st.success("Avaliação registrada como reparável. O veículo não foi incluído no fluxo de salvados.")
        except Exception as exc:
            st.error(f"Não foi possível salvar a avaliação: {exc}")


def render_salvage_management() -> None:
    st.title("Gestão de salvados")
    st.caption("Consulte os veículos classificados como Perda Total e acompanhe sua situação documental.")
    rows = fetch_all(
        """SELECT salvado_id, numero_controle, numero_sinistro, data_ocorrencia,
                  placa, marca, modelo, ano_modelo, data_entrada, status_documental,
                  responsavel_atual, data_inicio_analise, data_conclusao_documental,
                  quantidade_documentos, quantidade_anexos, documentos_obrigatorios_pendentes
           FROM vw_salvados_resumo ORDER BY data_entrada DESC"""
    )
    if not rows:
        st.info("Nenhum salvado cadastrado. Registre uma avaliação com resultado PT para gerar o primeiro salvado.")
        return

    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.download_button(
        "Exportar listagem CSV",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name="salvado360_salvados.csv",
        mime="text/csv",
    )
    st.warning(
        "A conferência documental não substitui consultas aos órgãos e bases competentes. "
        "Restrições externas podem impedir ou atrasar a transferência do veículo para a seguradora; "
        "a verificação dessas restrições fica fora do escopo desta versão."
    )



def _format_datetime(value: Any) -> str:
    if value is None:
        return "—"
    if hasattr(value, "strftime"):
        return value.strftime("%d/%m/%Y %H:%M")
    return str(value)


def _format_date(value: Any) -> str:
    if value is None:
        return "—"
    if hasattr(value, "strftime"):
        return value.strftime("%d/%m/%Y")
    return str(value)


def render_salvage_detail() -> None:
    st.title("Ficha individual do salvado")
    st.caption("Consulte os dados do processo, a situação documental, os responsáveis, as datas e o histórico.")

    salvages = fetch_all(
        """SELECT s.id, s.numero_controle, s.data_entrada, s.status_documental,
                  s.responsavel_atual, s.responsavel_atribuido_em,
                  s.data_inicio_analise, s.data_conclusao_documental, s.atualizado_em,
                  si.numero_sinistro, si.data_ocorrencia, si.nome_segurado,
                  si.descricao_ocorrencia, v.placa, v.marca, v.modelo,
                  v.ano_fabricacao, v.ano_modelo, v.cor,
                  a.resultado, a.data_avaliacao, a.nome_avaliador, a.parecer_tecnico
           FROM salvados s
           INNER JOIN sinistros si ON si.id = s.sinistro_id
           INNER JOIN veiculos v ON v.sinistro_id = si.id
           LEFT JOIN avaliacoes a ON a.sinistro_id = si.id
           ORDER BY s.data_entrada DESC"""
    )
    if not salvages:
        st.info("Ainda não existem salvados. Um processo é criado quando um veículo é classificado como PT.")
        return

    options = {
        f"{row['numero_controle']} · {row['numero_sinistro']} · {row['marca']} {row['modelo']} · {row['placa'] or 'Sem placa'}": row
        for row in salvages
    }
    selected_label = st.selectbox("Selecione o processo", list(options.keys()))
    salvage = options[selected_label]

    status_labels = {
        "AGUARDANDO_DOCUMENTOS": "Aguardando documentos",
        "DOCUMENTOS_RECEBIDOS": "Documentos recebidos",
        "EM_ANALISE": "Em análise",
        "PENDENCIA_DOCUMENTAL": "Pendência documental",
        "DOCUMENTACAO_REGULAR": "Documentação regular",
    }
    st.subheader(f"Processo {salvage['numero_controle']}")
    st.caption(f"Última atualização do cadastro: {_format_datetime(salvage['atualizado_em'])}")
    status = status_labels.get(salvage["status_documental"], salvage["status_documental"])
    entry_date = salvage["data_entrada"]
    days_open = None
    if entry_date:
        entry_day = entry_date.date() if hasattr(entry_date, "date") else entry_date
        days_open = max((date.today() - entry_day).days, 0)

    metric_cols = st.columns(4)
    metric_cols[0].metric("Situação documental", status)
    metric_cols[1].metric("Responsável atual", salvage["responsavel_atual"] or "Não atribuído")
    metric_cols[2].metric("Dias desde a entrada", days_open if days_open is not None else "—")
    metric_cols[3].metric("Classificação", "Perda Total (PT)" if salvage["resultado"] == "PT" else (salvage["resultado"] or "—"))

    st.divider()
    left, right = st.columns(2)
    with left:
        st.markdown("#### Dados do sinistro")
        st.write(f"**Número:** {salvage['numero_sinistro']}")
        st.write(f"**Data da ocorrência:** {_format_date(salvage['data_ocorrencia'])}")
        st.write(f"**Segurado:** {salvage['nome_segurado'] or 'Não informado'}")
        st.write(f"**Descrição:** {salvage['descricao_ocorrencia'] or 'Não informada'}")
    with right:
        st.markdown("#### Identificação do veículo")
        st.write(f"**Veículo:** {salvage['marca']} {salvage['modelo']}")
        st.write(f"**Placa:** {salvage['placa'] or 'Não informada'}")
        st.write(f"**Ano fabricação/modelo:** {salvage['ano_fabricacao'] or '—'} / {salvage['ano_modelo'] or '—'}")
        st.write(f"**Cor:** {salvage['cor'] or 'Não informada'}")

    with st.expander("Avaliação técnica", expanded=False):
        st.write(f"**Data da avaliação:** {_format_datetime(salvage['data_avaliacao'])}")
        st.write(f"**Avaliador:** {salvage['nome_avaliador'] or 'Não informado'}")
        st.write(f"**Parecer:** {salvage['parecer_tecnico'] or 'Não informado'}")

    st.markdown("#### Responsável pelo processo")
    with st.form(f"responsavel_salvado_{salvage['id']}"):
        new_responsible = st.text_input(
            "Analista responsável",
            value=salvage["responsavel_atual"] or "",
            placeholder="Nome do responsável pelo acompanhamento",
        )
        st.caption(f"Última atribuição: {_format_datetime(salvage['responsavel_atribuido_em'])}")
        update_owner = st.form_submit_button("Atualizar responsável", type="primary")
    if update_owner:
        try:
            assign_salvage_responsible(int(salvage["id"]), new_responsible)
            st.success("Responsável atualizado e alteração registrada no histórico.")
            st.rerun()
        except Exception as exc:
            st.error(f"Não foi possível atualizar o responsável: {exc}")

    st.divider()
    st.markdown("#### Linha do tempo documental")
    date_cols = st.columns(3)
    date_cols[0].metric("Entrada do salvado", _format_datetime(salvage["data_entrada"]))
    date_cols[1].metric("Início da análise", _format_datetime(salvage["data_inicio_analise"]))
    date_cols[2].metric("Conclusão documental", _format_datetime(salvage["data_conclusao_documental"]))

    documents = fetch_all(
        """SELECT id, nome_documento, obrigatorio, status_documento,
                  data_recebimento, data_analise, responsavel_analise, observacao
           FROM documentos_salvado
           WHERE salvado_id = %s
           ORDER BY obrigatorio DESC, nome_documento""",
        (int(salvage["id"]),),
    )
    if documents:
        status_doc_labels = {
            "AGUARDANDO_RECEBIMENTO": "Aguardando recebimento",
            "RECEBIDO": "Recebido",
            "EM_ANALISE": "Em análise",
            "VALIDADO": "Validado",
            "NECESSITA_CORRECAO": "Necessita correção",
            "DISPENSADO": "Dispensado",
        }
        required_docs = [d for d in documents if d["obrigatorio"]]
        valid_required = sum(d["status_documento"] in {"VALIDADO", "DISPENSADO"} for d in required_docs)
        pending_required = sum(d["status_documento"] == "NECESSITA_CORRECAO" for d in required_docs)
        doc_cols = st.columns(3)
        doc_cols[0].metric("Documentos cadastrados", len(documents))
        doc_cols[1].metric("Obrigatórios concluídos", f"{valid_required}/{len(required_docs)}")
        doc_cols[2].metric("Pendências de correção", pending_required)
        detail_rows = [
            {
                "Documento": d["nome_documento"],
                "Tipo": "Obrigatório" if d["obrigatorio"] else "Opcional",
                "Status": status_doc_labels.get(d["status_documento"], d["status_documento"]),
                "Recebido em": _format_datetime(d["data_recebimento"]),
                "Analisado em": _format_datetime(d["data_analise"]),
                "Responsável": d["responsavel_analise"] or "—",
                "Observação": d["observacao"] or "—",
            }
            for d in documents
        ]
        st.dataframe(pd.DataFrame(detail_rows), use_container_width=True, hide_index=True)
        st.markdown("#### Anexos dos documentos")
        for document in documents:
            attachments = get_document_attachments(int(document["id"]))
            with st.expander(f"{document['nome_documento']} · {len(attachments)} anexo(s)", expanded=False):
                _render_attachment_downloads(int(salvage["id"]), attachments, preview_images=True)
    else:
        st.info("Nenhum documento foi incluído no checklist deste salvado.")

    with st.expander("Histórico completo do salvado", expanded=True):
        events = fetch_all(
            """SELECT ocorrido_em, tipo_evento, descricao, responsavel
               FROM historico_eventos
               WHERE salvado_id = %s
               ORDER BY ocorrido_em DESC, id DESC LIMIT 100""",
            (int(salvage["id"]),),
        )
        if not events:
            st.info("Ainda não há movimentações registradas para este salvado.")
        else:
            for event in events:
                with st.container(border=True):
                    st.write(f"**{event['descricao']}**")
                    responsible_label = event["responsavel"] or "Responsável não informado"
                    st.caption(
                        f"{_format_datetime(event['ocorrido_em'])} · "
                        f"{event['tipo_evento']} · {responsible_label}"
                    )

    st.warning(
        "A análise documental registra a conferência dos documentos cadastrados. "
        "Restrições externas podem impedir ou atrasar a transferência para a seguradora; "
        "a verificação dessas restrições permanece fora do escopo do protótipo."
    )


def _format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


def _render_attachment_downloads(
    salvado_id: int, attachments: list[dict[str, Any]], *, preview_images: bool = False
) -> None:
    if not attachments:
        st.caption("Nenhum arquivo anexado a este documento.")
        return

    for attachment in attachments:
        try:
            metadata, content = get_attachment_file(
                int(attachment["id"]), salvado_id
            )
        except Exception as exc:
            st.error(f"Não foi possível carregar {attachment['nome_original']}: {exc}")
            continue

        with st.container(border=True):
            left, right = st.columns([3, 1])
            with left:
                st.write(f"**{metadata['nome_original']}**")
                st.caption(
                    f"{_format_file_size(int(metadata['tamanho_bytes']))} · "
                    f"{_format_datetime(attachment.get('enviado_em'))} · "
                    f"Enviado por: {attachment.get('enviado_por') or 'Não informado'}"
                )
            with right:
                st.download_button(
                    "Baixar arquivo",
                    data=content,
                    file_name=metadata["nome_original"],
                    mime=metadata["tipo_mime"],
                    key=f"download_attachment_{salvado_id}_{attachment['id']}",
                    use_container_width=True,
                )
            if preview_images and metadata["tipo_mime"] in {"image/png", "image/jpeg"}:
                st.image(content, caption=metadata["nome_original"], width=360)
            elif preview_images and metadata["tipo_mime"] == "application/pdf":
                st.caption("PDF disponível para download.")


def _render_document_upload(salvado: dict[str, Any], document: dict[str, Any]) -> None:
    doc_id = int(document["id"])
    salvage_id = int(salvado["id"])
    uploaded = st.file_uploader(
        "Anexar arquivo (PDF, JPG ou PNG)",
        type=["pdf", "jpg", "jpeg", "png"],
        key=f"attachment_upload_{doc_id}",
        help=f"Até {get_max_upload_bytes() // (1024 * 1024)} MB por arquivo. O arquivo enviado ficará associado a este item do checklist.",
    )
    sender = st.text_input(
        "Enviado por",
        value=salvado.get("responsavel_atual") or "",
        key=f"attachment_sender_{doc_id}",
        placeholder="Nome do analista ou da pessoa que recebeu o documento",
    )
    if st.button(
        "Enviar anexo",
        key=f"attachment_submit_{doc_id}",
        type="primary",
        disabled=uploaded is None,
    ):
        try:
            add_document_attachment(
                document_id=doc_id,
                filename=uploaded.name,
                content=uploaded.getvalue(),
                uploaded_by=sender.strip() or None,
            )
            st.success("Arquivo anexado. O documento foi marcado como recebido e aguarda conferência.")
            st.rerun()
        except Exception as exc:
            st.error(f"Não foi possível anexar o arquivo: {exc}")

    attachments = get_document_attachments(doc_id)
    st.markdown("**Arquivos vinculados**")
    _render_attachment_downloads(salvage_id, attachments)


def render_documents() -> None:
    st.title("Análise documental")
    st.caption("Cadastre os documentos aplicáveis ao processo, confira cada item e registre pendências.")
    st.info("Anexos aceitos: PDF, JPG e PNG. Limite padrão de 10 MB por arquivo. Cada novo envio marca o documento como Recebido para nova conferência.")

    salvages = fetch_all(
        """SELECT s.id, s.numero_controle, si.numero_sinistro, v.marca, v.modelo,
                  s.status_documental, s.responsavel_atual
           FROM salvados s
           INNER JOIN sinistros si ON si.id = s.sinistro_id
           INNER JOIN veiculos v ON v.sinistro_id = si.id
           ORDER BY s.data_entrada DESC"""
    )
    if not salvages:
        st.info("Não existem salvados para análise documental. Classifique um sinistro como PT primeiro.")
        return

    options = {
        f"{row['numero_controle']} · {row['numero_sinistro']} · {row['marca']} {row['modelo']}": row
        for row in salvages
    }
    label = st.selectbox("Selecione o salvado", list(options.keys()))
    salvage = options[label]
    st.caption(f"Status atual: **{salvage['status_documental']}**")

    with st.expander("Adicionar documento ao checklist", expanded=True):
        with st.form("add_document_form", clear_on_submit=True):
            doc_name = st.text_input("Nome do documento *", placeholder="Ex.: CRLV-e")
            required = st.checkbox("Documento obrigatório", value=True)
            submitted = st.form_submit_button("Adicionar documento", type="primary")
        if submitted:
            if not doc_name.strip():
                st.error("Informe o nome do documento.")
            else:
                try:
                    add_document(int(salvage["id"]), doc_name.strip(), bool(required))
                    st.success("Documento adicionado ao checklist.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Não foi possível adicionar o documento: {exc}")

    docs = fetch_all(
        """SELECT id, nome_documento, obrigatorio, status_documento,
                  data_recebimento, data_analise, responsavel_analise, observacao
           FROM documentos_salvado WHERE salvado_id = %s ORDER BY criado_em, id""",
        (int(salvage["id"]),),
    )
    if not docs:
        st.info("Adicione os documentos que serão conferidos neste processo.")
        return

    status_labels = {
        "AGUARDANDO_RECEBIMENTO": "Aguardando recebimento",
        "RECEBIDO": "Recebido",
        "EM_ANALISE": "Em análise",
        "VALIDADO": "Validado",
        "NECESSITA_CORRECAO": "Necessita correção",
        "DISPENSADO": "Dispensado",
    }
    st.subheader("Checklist do processo")
    for doc in docs:
        with st.expander(f"{doc['nome_documento']} · {status_labels.get(doc['status_documento'], doc['status_documento'])}"):
            with st.form(f"doc_form_{doc['id']}"):
                c1, c2 = st.columns([2, 1])
                new_status = c1.selectbox(
                    "Situação do documento",
                    list(status_labels.keys()),
                    index=list(status_labels.keys()).index(doc["status_documento"]),
                    format_func=lambda value: status_labels[value],
                )
                responsible = c2.text_input("Responsável pela análise", value=doc["responsavel_analise"] or "")
                observation = st.text_area("Observação / pendência", value=doc["observacao"] or "")
                required_label = "Obrigatório" if doc["obrigatorio"] else "Opcional"
                st.caption(f"Tipo: {required_label}")
                save = st.form_submit_button("Salvar conferência", type="primary")
            if save:
                try:
                    update_document(
                        document_id=int(doc["id"]),
                        salvado_id=int(salvage["id"]),
                        status=new_status,
                        responsavel=responsible.strip() or None,
                        observacao=observation.strip() or None,
                    )
                    st.success("Conferência atualizada.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Não foi possível atualizar o documento: {exc}")

            st.divider()
            st.markdown("**Anexos e comprovantes**")
            _render_document_upload(salvage, doc)


def render_history() -> None:
    st.title("Histórico de processos")
    st.caption("Consulte as principais movimentações registradas no Salvado360.")
    events = fetch_all(
        """SELECT h.ocorrido_em, h.tipo_evento, h.descricao, h.responsavel,
                  si.numero_sinistro, s.numero_controle
           FROM historico_eventos h
           INNER JOIN sinistros si ON si.id = h.sinistro_id
           LEFT JOIN salvados s ON s.id = h.salvado_id
           ORDER BY h.ocorrido_em DESC LIMIT 200"""
    )
    if events:
        st.dataframe(pd.DataFrame(events), use_container_width=True, hide_index=True)
    else:
        st.info("Ainda não há movimentações registradas.")


def main() -> None:
    page = render_sidebar()
    if not check_database():
        st.info(
            "Configure as variáveis de conexão no arquivo `.env` e execute o script "
            "`salvado360_v3.sql` no MySQL para iniciar. Consulte o README do projeto."
        )
        st.stop()

    routes = {
        "Dashboard": render_dashboard,
        "Cadastro de sinistros": render_claim_registration,
        "Avaliação de danos": render_evaluation,
        "Gestão de salvados": render_salvage_management,
        "Ficha do salvado": render_salvage_detail,
        "Análise documental": render_documents,
        "Histórico de processos": render_history,
    }
    routes[page]()


if __name__ == "__main__":
    main()

