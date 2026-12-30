from datetime import datetime, timezone
from time import perf_counter

from langchain_core.runnables import RunnableLambda

from .budget import check_budget
from .contracts import LabError, repeated, validate
from .context import make_prompt


def prepare(question, parameters, context, compare):
    modes = [("Contextualizada", context)] if context is not None else [("Direta", None)]
    if compare:
        if context is None:
            raise LabError("Prepare o contexto antes da comparação.")
        modes.insert(0, ("Direta", None))
    validate(parameters)
    cases = []
    for mode, data in modes:
        prompt = make_prompt(question, data)
        used, overhead = check_budget(prompt, parameters["max_new_tokens"])
        cases.append(dict(mode=mode, question=question, inputs=prompt, sources=list(data or {}),
                          parameters=dict(parameters), input_tokens=used, handler_reserve=overhead))
    return cases


def measure(service, operation, function, *args, **kwargs):
    start = perf_counter()
    event = {"serviço": service, "operação": operation,
             "hora UTC": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        value = function(*args, **kwargs)
        event["estado"] = "Disponível"
    except LabError as exc:
        event["estado"] = str(exc)
        value = None
    event["ms"] = round((perf_counter() - start) * 1000, 1)
    return event, value


def run_case(endpoint, case):
    invoke = RunnableLambda(lambda payload: endpoint.infer(payload[0], payload[1]))
    event, answer = measure("HF", case["mode"], invoke.invoke, (case["inputs"], case["parameters"]))
    return dict(case, event=event, answer=answer, repetition=repeated(answer) if answer else None)
