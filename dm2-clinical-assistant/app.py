import streamlit as st

from lab import session, views
from lab.contracts import LabError

st.set_page_config(page_title="DM2 Clinical Assistant", page_icon="🩺", layout="wide")
session.initialize()
session.collect()
pages = {"Dashboard": views.dashboard, "Pacientes": views.patients, "Prontuários": views.records,
         "Análise clínica": views.inference, "Histórico de análises": views.history}
st.sidebar.title("DM2 Clinical Assistant")
page = st.sidebar.radio("Navegação", list(pages))
st.caption("FIAP · DM2 CLINICAL ASSISTANT")
st.title(page)
st.info("Uso exclusivamente acadêmico · Dados sintéticos · Sem validação clínica · As respostas não substituem a avaliação humana.")


@st.fragment(run_every="1s")
def monitor():
    session.collect()
    if not st.session_state.pending:
        st.rerun()
    st.write("Aguardando resposta do endpoint…")
    if st.button("Interromper espera local"):
        session.collect(stop=True)
        st.rerun()
    st.caption("O processamento remoto pode continuar após a interrupção.")


if st.session_state.pending:
    monitor()
try:
    pages[page]()
except LabError as exc:
    st.error(str(exc))
