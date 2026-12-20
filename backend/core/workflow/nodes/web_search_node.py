import logging

from backend.core.workflow.state import RAGState
from backend.services.search import fallback_web_search

logger = logging.getLogger(__name__)


async def web_search(state: RAGState) -> dict:
    """Fallback web search when video retrieval attempts are exhausted."""
    query = state.get("rewritten_query", state["query"])
    results = await fallback_web_search(query)
    logger.info("Web search used as supplementary/fallback context.")
    # Do not pass the last failed retrieval into the answer prompt. Those
    # chunks were explicitly judged irrelevant and could contaminate a web
    # fallback answer because transcript evidence has higher prompt priority.
    return {"context": f"[WEB SEARCH RESULTS]\n{results}", "retrieval_source": "web"}
