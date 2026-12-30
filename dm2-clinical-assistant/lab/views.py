import json

import streamlit as st

from . import session
from .components import clinical_table, context_editor, json_copy, parameters, patient_selector, show_run, status_badge
from .comparison import prepare
from .contracts import LabError
from .context import SECTIONS
from .huggingface import Endpoint
from .review import decide
from .workflow import run_contextual_analysis

COST = "Uma chamada pode despertar o endpoint em scale-to-zero e gerar custos."


def dashboard():
    events = st.session_state.events
    st.caption("Visão geral da sessão de análise")
    for col, name, label in zip(st.columns(2), ("MCP", "HF"), ("Clinical MCP Server", "Qwen V6 · Hugging Face")):
        with col.container(border=True):
            st.subheader(label)
            history = [e for e in events if e["serviço"] == name]
            st.write(history[-1]["estado"] if history else "Ainda não consultado")
            st.metric("Operações na sessão", len(history))
            if history and history[-1]["ms"] is not None:
                st.caption(f"Última latência: {history[-1]['ms']} ms")
    a, b, c = st.columns(3)
    a.metric("Ferramentas disponíveis", len(st.session_state.tools))
    b.metric("Análises solicitadas", len(st.session_state.runs))
    c.metric("Revisões pendentes", sum(r["status"] == "Pendente de revisão" for r in st.session_state.reviews))
    if st.button("Testar MCP e descobrir ferramentas"):
        session.discover()
        st.rerun()
    if st.button("Consultar saúde do endpoint Qwen V6"):
        session.operation("HF", "GET /health", Endpoint.configured().request)
        st.rerun()
    samples = [e["ms"] for e in events[-50:] if e["ms"] is not None]
    if samples:
        st.subheader("Latência das operações recentes (ms)")
        st.line_chart(samples)
    st.caption(COST)


def patients():
    st.subheader("Todos os pacientes")
    st.caption("Lista completa dos pacientes sintéticos autorizados nesta sessão.")
    patient_selector(show_all=True)
    if st.session_state.patients:
        clinical_table(st.session_state.patients)


def records():
    patient = patient_selector()
    section = st.selectbox("Seção do prontuário", list(SECTIONS))
    tool = SECTIONS[section]
    offset = 0 if tool == "get_patient" else st.number_input("Deslocamento (20 registros por página)", 0, step=20)
    key = (patient, tool, offset)
    if st.button("Consultar seção", disabled=not patient):
        st.session_state.record = None
        args = {"patient_id": patient}
        if tool != "get_patient":
            args.update(limit=20, offset=offset)
        st.session_state.record = (key, session.call(tool, args))
    record = st.session_state.record
    if record and record[0] == key:
        data = record[1]
        st.caption(f"Fonte original: {tool}")
        if "items" in data:
            st.write(f"{data['count']} registros nesta página · {data['total']} no total")
            clinical_table(data["items"])
            if data.get("has_more"):
                st.warning("Existem registros adicionais não recuperados nesta página.")
        else:
            clinical_table([data])
        json_copy(data)


def _manual_mcp():
    state = st.session_state
    with st.expander("Ferramentas MCP autorizadas"):
        if st.button("Descobrir ferramentas", key="analysis_discover"):
            session.discover()
        if not state.tools:
            st.info("Descubra as ferramentas publicadas pelo servidor MCP.")
            return
        tools = {t["name"]: t for t in state.tools}
        name = st.selectbox("Ferramenta", tools.keys(), key="analysis_tool")
        spec = tools[name]
        st.caption(spec.get("description", "Ferramenta clínica somente leitura"))
        defaults = {"patient_id": state.patient or "", "code": "", "query": "DEMO"}
        example = {k: defaults.get(k) for k in spec["inputSchema"].get("required", [])}
        raw = st.text_area("Argumentos JSON", json.dumps(example, indent=2), key=f"analysis_args_{name}")
        if st.button("Executar ferramenta", key="analysis_execute"):
            try:
                args = json.loads(raw)
                if not isinstance(args, dict):
                    raise ValueError
            except ValueError:
                raise LabError("Informe um objeto JSON válido.") from None
            request = {"name": name, "arguments": args}
            try:
                data = session.call(name, args)
            except LabError:
                data = None
            state.last_mcp = (request, data, state.events[-1])
        if state.get("last_mcp"):
            req, data, event = state.last_mcp
            st.caption(f"{req['name']} · {event['ms']} ms")
            if data is None:
                st.error(event["estado"])
            else:
                clinical_table([data] if "items" not in data else data["items"])
                json_copy(data)


def _render_review(review):
    st.subheader("Revisão humana")
    status_badge(review["status"])
    if review.get("patient"):
        st.markdown("**Paciente analisado**")
        clinical_table([review["patient"]])
    st.write(review.get("refined_answer") or review["qwen_answer"])
    st.caption("A resposta gerada não é aprovação clínica.")
    if review["status"] == "Pendente de revisão":
        with st.form(f"review_{review['id']}"):
            reviewer = st.text_input("Responsável pela decisão")
            decision = st.selectbox("Decisão", ["Aprovada", "Rejeitada", "Revisão solicitada"])
            comment = st.text_area("Comentário do responsável")
            if st.form_submit_button("Registrar decisão"):
                try:
                    decide(review, decision, reviewer, comment)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.rerun()
    elif review.get("reviewer"):
        st.caption(f"Decisão por {review['reviewer']} em {review['reviewed_at']}")
        if review.get("comment"):
            st.info(review["comment"])


def inference(compare=False):
    st.caption("Qwen V6 é o modelo especializado principal; toda saída requer revisão humana.")
    compare = st.checkbox("Comparar inferência direta e contextualizada", value=compare)
    contextual = st.radio("Modo de inferência", ["Contextualizada", "Direta"], index=0,
                          horizontal=True, key="analysis_mode") == "Contextualizada"
    data = context_editor() if contextual else None
    question = st.text_area("Pergunta de análise clínica", key="analysis_question")
    params = parameters()
    cases = []
    if question.strip() and (not contextual or data is not None):
        try:
            cases = prepare(question.strip(), params, data, compare)
        except LabError as exc:
            st.warning(str(exc))
        for case in cases:
            st.caption(f"{case['mode']} · {case['input_tokens']} entrada + {case['handler_reserve']} reserva + "
                       f"{params['max_new_tokens']} saída · limite 2.048")
    if compare:
        if st.button("Revisar comparação", type="primary", disabled=not cases):
            st.session_state.draft = cases
        if st.session_state.get("draft") == cases and cases:
            st.warning("Confirme o envio das duas chamadas de inferência.")
            if st.button("Confirmar e enviar as duas chamadas"):
                session.launch(Endpoint.configured(), cases)
                st.session_state.draft = None
                st.rerun()
            if st.button("Descartar comparação"):
                st.session_state.draft = None
                st.rerun()
    elif contextual and st.button("Enviar inferência contextualizada", disabled=not cases):
        session.launch(Endpoint.configured(), cases)
        st.rerun()
    elif contextual and st.button("Executar fluxo automatizado", type="primary", disabled=not cases):
        try:
            selected_sections = [section for section, tool in SECTIONS.items() if tool in data]
            result = session.operation(
                "LangGraph", "automated_analysis", run_contextual_analysis,
                question=question.strip(), patient_id=st.session_state.patient,
                sections=selected_sections, limit=3, parameters=params,
                call=session.call, endpoint=Endpoint.configured(),
                patient_profile=next((patient for patient in st.session_state.patients
                                      if patient["id"] == st.session_state.patient), None),
            )
            if result.get("qwen_event"):
                st.session_state.events.append(result["qwen_event"])
            session.save_review(result["review"])
            st.session_state.last_analysis = result
            st.rerun()
        except LabError as exc:
            st.error(str(exc))
    elif not contextual and st.button("Enviar inferência direta", type="primary", disabled=not cases):
        session.launch(Endpoint.configured(), cases)
        st.rerun()
    last = st.session_state.get("last_analysis")
    if last:
        st.subheader("Resposta da análise")
        st.write(last.get("refined_answer") or last["qwen_answer"])
        st.caption(last.get("refinement_status", "Qwen V6"))
        for warning in last.get("validation_warnings", []):
            st.warning(warning)
        _render_review(next(r for r in st.session_state.reviews if r["id"] == last["review"]["id"]))
        technical = {key: value for key, value in last.items()
                     if key not in {"call", "endpoint", "context", "review"}}
        json_copy(technical, "Detalhes técnicos da execução")
    if st.session_state.runs:
        show_run(st.session_state.runs[-1])
    st.caption(COST)


def history():
    if not st.session_state.events and not st.session_state.reviews:
        st.info("Nenhuma análise executada nesta sessão.")
        return
    operations, results = st.tabs(["Operações", "Análises e revisões"])
    with operations:
        clinical_table(list(reversed(st.session_state.events)))
    with results:
        for review in reversed(st.session_state.reviews):
            _render_review(review)
            st.divider()
