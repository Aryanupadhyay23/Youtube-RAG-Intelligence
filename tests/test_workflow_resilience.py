import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from backend.core.workflow.nodes.evaluate_node import evaluate_retrieval, route_after_evaluation
from backend.core.workflow.nodes.retrieval_node import hybrid_retrieve_node
from backend.core.workflow.nodes.web_search_node import web_search


class TestWorkflowResilience(unittest.IsolatedAsyncioTestCase):
    async def test_retrieval_failure_returns_empty_results_for_fallback_routing(self):
        state = {"query": "question", "retrieval_attempt": 0}
        config = {"configurable": {"vector_store": object(), "bm25_retriever": object()}}

        with patch(
            "backend.core.workflow.nodes.retrieval_node.hybrid_retrieve",
            new=AsyncMock(side_effect=RuntimeError("temporary retrieval outage")),
        ):
            result = await hybrid_retrieve_node(state, config)

        self.assertEqual(
            result,
            {"retrieved_documents": [], "retrieval_attempt": 1, "retrieval_source": ""},
        )

    async def test_grader_failure_is_conservative_and_uses_retry_route(self):
        llm = SimpleNamespace(
            with_structured_output=lambda *args, **kwargs: SimpleNamespace(
                ainvoke=AsyncMock(side_effect=RuntimeError("grader unavailable"))
            )
        )
        state = {
            "query": "question",
            "rewritten_query": "question",
            "retrieved_documents": [SimpleNamespace(page_content="context")],
            "retrieval_attempt": 1,
        }

        result = await evaluate_retrieval(state, {"configurable": {"llm": llm}})

        self.assertEqual(result["retrieval_score"], "POOR")
        self.assertEqual(route_after_evaluation({**state, **result}), "correct_query")

    def test_router_uses_web_search_after_max_attempts(self):
        self.assertEqual(
            route_after_evaluation({"retrieval_score": "POOR", "retrieval_attempt": 2}),
            "web_search",
        )

    async def test_web_fallback_does_not_reuse_failed_transcript_chunks(self):
        state = {
            "query": "question",
            "rewritten_query": "question",
            "retrieved_documents": [SimpleNamespace(page_content="irrelevant transcript")],
        }
        with patch(
            "backend.core.workflow.nodes.web_search_node.fallback_web_search",
            new=AsyncMock(return_value="relevant web result"),
        ):
            result = await web_search(state)

        self.assertNotIn("irrelevant transcript", result["context"])
        self.assertIn("relevant web result", result["context"])

