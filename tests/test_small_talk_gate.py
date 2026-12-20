import unittest

from backend.core.workflow.nodes.small_talk_node import (
    direct_small_talk_answer,
    is_small_talk,
    route_after_small_talk,
)


class TestSmallTalkGate(unittest.TestCase):
    def test_standalone_greetings_bypass_rag(self):
        for query in ("hi", "hello!", "Hey there", " good morning "):
            self.assertTrue(is_small_talk(query))
            self.assertEqual(route_after_small_talk({"query": query}), "direct_answer")

    def test_video_question_is_not_small_talk(self):
        self.assertFalse(is_small_talk("hello, what is RAG?"))
        self.assertEqual(route_after_small_talk({"query": "hello, what is RAG?"}), "rewrite_query")

    def test_casual_conversation_bypasses_rag(self):
        for query in ("how are you", "how's it going?", "what's up"):
            self.assertTrue(is_small_talk(query))
            self.assertEqual(route_after_small_talk({"query": query}), "direct_answer")

    def test_direct_answer_updates_memory_without_retrieval(self):
        result = direct_small_talk_answer({"query": "hi", "chat_history": []})
        self.assertEqual(result["answer"], "Hello! How can I help you with this video?")
        self.assertEqual(result["chat_history"][-1]["user"], "hi")

    def test_how_are_you_gets_a_casual_response(self):
        result = direct_small_talk_answer({"query": "how are you", "chat_history": []})
        self.assertIn("doing well", result["answer"])
