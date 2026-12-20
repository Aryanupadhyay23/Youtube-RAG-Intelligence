import logging
from langchain_core.runnables import RunnableConfig

from backend.core.workflow.state import RAGState
from backend.core.ingestion import hybrid_retrieve

logger = logging.getLogger(__name__)


async def hybrid_retrieve_node(state: RAGState, config: RunnableConfig) -> dict:
    """Execute hybrid dense + sparse retrieval (Qdrant + BM25 with RRF)."""
    query = state.get("rewritten_query", state["query"])
    vector_store = config["configurable"]["vector_store"]
    bm25 = config["configurable"]["bm25_retriever"]
    attempt = state.get("retrieval_attempt", 0) + 1

    # Retrieval is a recoverable stage.  A transient vector/BM25 failure should
    # still allow the graph to use its corrective-query and web-search paths.
    try:
        docs = await hybrid_retrieve(query, vector_store, bm25)
    except Exception:
        logger.exception("Retrieval attempt %s failed for query %r", attempt, query)
        docs = []

    logger.info(f"Retrieval attempt {attempt}: found {len(docs)} documents.")
    return {
        "retrieved_documents": docs,
        "retrieval_attempt": attempt,
        "retrieval_source": "transcript" if docs else "",
    }
