import logging
from langchain_core.runnables import RunnableConfig

from backend.core.workflow.state import RAGState
from backend.core.prompts import GRADER_PROMPT, GradeResult
from backend.utils.constants import MAX_RETRIEVAL_ATTEMPTS

logger = logging.getLogger(__name__)


async def evaluate_retrieval(state: RAGState, config: RunnableConfig) -> dict:
    """Grade retrieved document relevance to decide between answer generation or corrective action."""
    docs = state.get("retrieved_documents", [])
    if not docs:
        return {"retrieval_score": "POOR"}

    query = state.get("rewritten_query", state["query"])
    # Grade against top 3 chunks combined so an introductory first chunk doesn't falsely cause POOR grading
    combined_content = "\n\n---\n\n".join(d.page_content for d in docs[:3])
    messages = GRADER_PROMPT.format_messages(question=query, document=combined_content)
    try:
        response = (
            await config["configurable"]["llm"]
            .with_structured_output(GradeResult, method="function_calling")
            .ainvoke(messages)
        )
        raw_relevant = getattr(response, "relevant", False)
        if isinstance(raw_relevant, str):
            is_rel = raw_relevant.strip().lower() in {"true", "yes", "1", "relevant"}
        else:
            is_rel = bool(raw_relevant)
        score = getattr(response, "score", None)
        if score is not None:
            try:
                if float(score) <= 0:
                    is_rel = False
            except (TypeError, ValueError):
                logger.warning("Ignoring non-numeric retrieval grade score: %r", score)
        grade = "GOOD" if is_rel else "POOR"
    except Exception as e:
        # A failed grader cannot establish relevance.  Treating this as GOOD
        # risks grounding the answer on unrelated transcript chunks; the graph
        # can safely retry retrieval and eventually use web search instead.
        logger.warning("Retrieval grading failed; routing through fallback path: %s", e)
        grade = "POOR"

    logger.info(f"Retrieval graded as: {grade}")
    return {"retrieval_score": grade}


def route_after_evaluation(state: RAGState) -> str:
    """Conditional edge router following retrieval evaluation."""
    if state.get("retrieval_score") == "GOOD":
        return "generate_answer"
    attempt = state.get("retrieval_attempt", 0)
    return "correct_query" if attempt < MAX_RETRIEVAL_ATTEMPTS else "web_search"
