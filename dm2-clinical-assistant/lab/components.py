import json
from datetime import datetime

import streamlit as st

from . import session
from .contracts import DEFAULTS, RANGES
from .context import SECTIONS, retrieve


def json_copy(value, title="Detalhes técnicos"):
    value = _json_safe(value)
    with st.expander(title):
        st.code(json.dumps(value, indent=2, ensure_ascii=False), language="json")


def _json_safe(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()
                if key not in {"call", "endpoint"}}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    return f"<{type(value).__name__} não serializado>"


LABELS = {
    "id": "Identificador", "full_name": "Nome completo", "medical_record_number": "Prontuário",
    "birth_date": "Nascimento", "age": "Idade", "sex": "Sexo", "code": "Código",
    "description": "Descrição", "clinical_status": "Status clínico", "status": "Status",
    "started_on": "Início", "ended_on": "Fim", "dosage": "Dosagem", "frequency": "Frequência",
    "administration_route": "Via de administração", "substance": "Substância", "allergy_type": "Tipo",
    "category": "Categoria", "reactions": "Reações", "encounter_type": "Tipo de consulta",
    "performed_at": "Realizado em", "title": "Título", "content": "Conteúdo",
    "recorded_at": "Registrado em", "value_raw": "Resultado", "value_numeric": "Valor",
    "unit": "Unidade", "observed_at": "Observado em", "exam_code": "Código do exame",
    "exam_name": "Exame", "requested_at": "Solicitado em", "scheduled_at": "Agendado para",
    "completed_at": "Concluído em", "notes": "Observações", "source_record_key": "Fonte original",
}


def _value(value):
    if value is None or value == "":
        return "Não informado"
    if isinstance(value, (dict, list)):
        return f"{len(value)} registros" if isinstance(value, list) else "Informação estruturada"
    if isinstance(value, str) and ("T" in value or value.count("-") >= 2):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d/%m/%Y %H:%M")
        except ValueError:
            pass
    return value


def clinical_table(rows):
    if not rows:
        st.info("Não informado")
        return
    st.dataframe([
        {LABELS.get(key, key.replace("_", " ").title()): _value(value) for key, value in row.items()}
        for row in rows
    ], hide_index=True, use_container_width=True)


def status_badge(status):
    st.markdown(f"`{status}`")


def patient_selector(show_all=False):
    state = st.session_state
    if show_all and not state.patients and not state.patients_loaded:
        state.patients = session.call("search_patients", {"query": "DEMO", "limit": 100})["items"]
        state.patients_loaded = True
    with st.form("patient_search"):
        query = st.text_input("Nome ou número do prontuário", placeholder="DEMO-DM2-001", max_chars=200)
        search = st.form_submit_button("Pesquisar pacientes")
    if search and query.strip():
        state.patients = []
        state.patients_loaded = True
        state.patient = state.record = state.prepared = None
        state.patients = session.call("search_patients", {"query": query.strip(), "limit": 100})["items"]
        if not state.patients:
            st.info("Nenhum paciente encontrado.")
    if state.patients:
        rows = {p["id"]: p for p in state.patients}
        choices = list(rows)
        selected = st.selectbox("Paciente", choices, index=choices.index(state.patient) if state.patient in rows else 0,
                                format_func=lambda k: f"{rows[k]['medical_record_number']} · {rows[k]['full_name']}")
        if selected != state.patient:
            state.patient = selected
            state.record = state.prepared = None
    return state.patient


def context_editor():
    patient = patient_selector()
    sections = st.multiselect("Fontes a encaminhar", list(SECTIONS), default=["Resultados laboratoriais"])
    limit = st.number_input("Máximo de registros por fonte", 1, 10, 3)
    signature = (patient, tuple(sections), limit)
    if st.button("Recuperar contexto MCP", disabled=not patient or not sections):
        st.session_state.prepared = None
        data = retrieve(session.call, patient, sections, limit)
        st.session_state.prepared = (signature, data)
    prepared = st.session_state.prepared
    if prepared and prepared[0] == signature:
        with st.expander("Contexto preparado", expanded=True):
            for source, payload in prepared[1].items():
                st.markdown(f"**{source.replace('_', ' ').title()}** · {payload['total']} registros")
                clinical_table(payload["records"])
            json_copy(prepared[1], "Detalhes técnicos do contexto")
        return prepared[1]
    return None


def parameters():
    with st.expander("Parâmetros de geração"):
        values = {}
        for key in ("max_new_tokens", "repetition_penalty", "no_repeat_ngram_size"):
            values[key] = st.number_input(key.replace("_", " ").title(), *RANGES[key], DEFAULTS[key], key=f"param_{key}")
        values["do_sample"] = st.checkbox("do_sample")
        for key, default in (("temperature", 0.7), ("top_p", 0.9), ("top_k", 40)):
            value = st.number_input(key.replace("_", " ").title(), *RANGES[key], default,
                                    disabled=not values["do_sample"], key=f"param_{key}")
            if values["do_sample"]:
                values[key] = value
        return values


def show_run(run):
    for column, item in zip(st.columns(len(run)), run):
        with column:
            st.subheader(item["mode"])
            st.caption("Resultado experimental · sem aprovação clínica")
            st.text(item["question"])
            if item["answer"] is not None:
                st.write(item["answer"])
                st.caption("Repetição de 8 palavras (3× ou mais): " + ("sim" if item["repetition"] else "não"))
            st.write(item["event"]["estado"])
            if item["event"]["ms"] is not None:
                st.caption(f"Latência: {item['event']['ms']} ms")
            st.caption("Fontes MCP: " + (", ".join(item["sources"]) or "nenhuma"))
            with st.expander("Requisição enviada ou programada"):
                json_copy({"inputs": item["inputs"], "parameters": item["parameters"]})
