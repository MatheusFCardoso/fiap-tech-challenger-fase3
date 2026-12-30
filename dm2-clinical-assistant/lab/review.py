from datetime import datetime, timezone
from uuid import uuid4


def pending_review(answer, refined_answer=None, *, question="", sources=None, model="Qwen V6",
                   patient=None):
    """Create an explicit human-review record; generated text is never approval."""
    return {
        "id": str(uuid4()),
        "question": question,
        "patient": patient,
        "qwen_answer": answer,
        "refined_answer": refined_answer,
        "sources": list(sources or []),
        "model": model,
        "status": "Pendente de revisão",
        "reviewer": None,
        "reviewed_at": None,
        "comment": None,
        "changes": [],
    }


def decide(record, status, reviewer, comment=""):
    if status not in {"Aprovada", "Rejeitada", "Revisão solicitada"}:
        raise ValueError("Decisão de revisão inválida.")
    reviewer = reviewer.strip()
    if not reviewer:
        raise ValueError("Informe o responsável pela decisão.")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    previous = {key: record.get(key) for key in ("status", "reviewer", "reviewed_at", "comment")}
    record.update(status=status, reviewer=reviewer, reviewed_at=now, comment=comment.strip())
    record.setdefault("changes", []).append({"at": now, "by": reviewer, "before": previous, "after": status})
    return record
