from concurrent.futures import ThreadPoolExecutor

import streamlit as st

from . import mcp_client
from .comparison import measure, run_case
from .contracts import LabError


@st.cache_resource
def pool():
    return ThreadPoolExecutor(max_workers=8, thread_name_prefix="lab-inference")


def initialize():
    for key, value in dict(events=[], tools=[], patients=[], patients_loaded=False, runs=[], pending=[], reviews=[],
                           patient=None, record=None, prepared=None, last_mcp=None).items():
        st.session_state.setdefault(key, value)


def operation(service, label, function, *args, **kwargs):
    event, value = measure(service, label, function, *args, **kwargs)
    st.session_state.events.append(event)
    if value is None:
        raise LabError(event["estado"])
    return value


def call(name, args):
    return operation("MCP", name, mcp_client.execute, name, args)


def discover():
    st.session_state.tools = []
    st.session_state.tools = operation("MCP", "tools/list", mcp_client.execute)


def launch(endpoint, cases):
    state = st.session_state
    if state.pending:
        raise LabError("Há um teste em andamento.")
    run = []
    state.runs.append(run)
    for case in cases:
        event = {"serviço": "HF", "operação": case["mode"], "estado": "Aguardando", "ms": None}
        state.events.append(event)
        entry = dict(case, event=event, answer=None, repetition=None)
        run.append(entry)
        state.pending.append((pool().submit(run_case, endpoint, case), entry))


def collect(stop=False):
    pending = []
    for future, entry in st.session_state.pending:
        if future.done():
            try:
                result = future.result()
                entry["event"].update(result.pop("event"))
                entry.update(result)
            except Exception:
                entry["event"]["estado"] = "Falha na execução local."
        elif stop:
            cancelled = future.cancel()
            entry["event"]["estado"] = "Cancelada antes do envio" if cancelled else "Espera interrompida localmente"
        else:
            pending.append((future, entry))
    st.session_state.pending = pending


def save_review(review):
    st.session_state.reviews.append(review)
    return review
