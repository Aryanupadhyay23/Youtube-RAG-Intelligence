import logging

from backend.core.workflow.state import RAGState

logger = logging.getLogger(__name__)
_EMPTY_ANSWER = "I couldn't find enough information to answer that question."


def validate_answer(state: RAGState) -> dict:
    """Guarantee that every successful workflow branch returns usable output."""
    answer = str(state.get("answer") or "").strip()
    if not answer:
        logger.warning("Workflow produced an empty answer; applying safe fallback")
        return {"answer": _EMPTY_ANSWER}
    return {"answer": answer}
