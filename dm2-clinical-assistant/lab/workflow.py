import os
from typing import Any, TypedDict

from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph

from .budget import check_budget
from .comparison import measure
from .context import SECTIONS, make_prompt, retrieve
from .contracts import LabError, generated_text, validate
from .review import pending_review


class AnalysisState(TypedDict, total=False):
    question: str
    patient_id: str | None
    patient_profile: dict[str, Any] | None
    sections: list[str]
    limit: int
    parameters: dict[str, Any]
    call: Any
    endpoint: Any
    context: dict[str, Any]
    prompt: str
    input_tokens: int
    handler_reserve: int
    qwen_answer: str
    refined_answer: str | None
    refinement_status: str
    validation_warnings: list[str]
    review: dict[str, Any]


def select_authorized_tools(state: AnalysisState):
    requested = state.get("sections") or []
    unknown = [section for section in requested if section not in SECTIONS]
    if unknown:
        raise LabError("Fonte clínica não autorizada.")
    return {"authorized_tools": [SECTIONS[section] for section in requested]}


def retrieve_patient_context(state: AnalysisState):
    if not state.get("patient_id"):
        raise LabError("Selecione um paciente para a análise contextualizada.")
    if not state.get("sections"):
        raise LabError("Selecione ao menos uma fonte clínica autorizada.")
    return {"context": retrieve(state["call"], state["patient_id"], state["sections"], state.get("limit", 3))}


def build_context(state: AnalysisState):
    prompt = make_prompt(state["question"], state.get("context"))
    used, overhead = check_budget(prompt, state["parameters"]["max_new_tokens"])
    return {"prompt": prompt, "input_tokens": used, "handler_reserve": overhead}


def infer_qwen(state: AnalysisState):
    invoke = RunnableLambda(
        lambda payload: state["endpoint"].infer(payload[0], payload[1])
    )
    event, answer = measure("HF", "Qwen V6", invoke.invoke, (state["prompt"], state["parameters"]))
    if answer is None:
        raise LabError(event["estado"])
    return {"qwen_answer": generated_text({"generated_text": answer}), "qwen_event": event}


def refine_with_openai(state: AnalysisState):
    """Review wording with OpenAI when configured; never replace Qwen as specialist."""
    if not os.getenv("OPENAI_API_KEY"):
        return {"refined_answer": None, "refinement_status": "OpenAI não configurado; revisão pendente"}
    try:
        from langchain_openai import ChatOpenAI

        model = ChatOpenAI(model=os.getenv("OPENAI_REVIEW_MODEL", "gpt-4o-mini"), temperature=0)
        response = model.invoke(
            "Revise clareza e ressalvas desta resposta acadêmica. Não diagnostique, prescreva "
            "ou altere a conclusão especializada. Responda somente com a versão revisada.\n\n"
            + state["qwen_answer"]
        )
        refined = getattr(response, "text", None) or str(response.content)
        if not refined.strip():
            raise ValueError("empty response")
        return {"refined_answer": refined.strip(), "refinement_status": "Refinada pela OpenAI"}
    except Exception:
        return {"refined_answer": None, "refinement_status": "OpenAI indisponível; resposta Qwen preservada"}


def validate_analysis(state: AnalysisState):
    warnings = []
    answer = state["refined_answer"] or state["qwen_answer"]
    lowered = answer.casefold()
    if any(term in lowered for term in ("prescreva", "prescrição", "diagnóstico definitivo")):
        warnings.append("A resposta contém linguagem que exige revisão humana.")
    if len(answer) < 10:
        warnings.append("A resposta gerada é muito curta para revisão.")
    return {"validation_warnings": warnings}


def forward_to_human_review(state: AnalysisState):
    return {"review": pending_review(
        state["qwen_answer"], state.get("refined_answer"), question=state["question"],
        sources=list((state.get("context") or {}).keys()),
        patient=state.get("patient_profile"),
    )}


def build_graph():
    builder = StateGraph(AnalysisState)
    builder.add_node("select_authorized_tools", select_authorized_tools)
    builder.add_node("retrieve_patient_context", retrieve_patient_context)
    builder.add_node("build_context", build_context)
    builder.add_node("infer_qwen", infer_qwen)
    builder.add_node("refine_with_openai", refine_with_openai)
    builder.add_node("validate_analysis", validate_analysis)
    builder.add_node("forward_to_human_review", forward_to_human_review)
    builder.add_edge(START, "select_authorized_tools")
    builder.add_edge("select_authorized_tools", "retrieve_patient_context")
    builder.add_edge("retrieve_patient_context", "build_context")
    builder.add_edge("build_context", "infer_qwen")
    builder.add_edge("infer_qwen", "refine_with_openai")
    builder.add_edge("refine_with_openai", "validate_analysis")
    builder.add_edge("validate_analysis", "forward_to_human_review")
    builder.add_edge("forward_to_human_review", END)
    return builder.compile()


def run_contextual_analysis(*, question, patient_id, sections, limit, parameters, call, endpoint,
                            patient_profile=None):
    validate(parameters)
    return build_graph().invoke({
        "question": question, "patient_id": patient_id, "sections": sections, "limit": limit,
        "parameters": parameters, "call": call, "endpoint": endpoint, "patient_profile": patient_profile,
    })


def direct_analysis(*, question, parameters, endpoint):
    validate(parameters)
    prompt = make_prompt(question, None)
    used, overhead = check_budget(prompt, parameters["max_new_tokens"])
    answer = RunnableLambda(lambda text: endpoint.infer(text, parameters)).invoke(prompt)
    return {
        "question": question, "prompt": prompt, "input_tokens": used, "handler_reserve": overhead,
        "qwen_answer": generated_text({"generated_text": answer}), "refined_answer": None,
        "refinement_status": "Não aplicada ao modo direto", "validation_warnings": [],
        "review": pending_review(answer, question=question, model="Qwen V6"),
    }
