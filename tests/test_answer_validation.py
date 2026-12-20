import unittest

from backend.core.workflow.nodes.validate_node import validate_answer


class TestAnswerValidation(unittest.TestCase):
    def test_empty_answer_gets_safe_fallback(self):
        result = validate_answer({"answer": "  "})
        self.assertTrue(result["answer"])

    def test_existing_answer_is_preserved(self):
        self.assertEqual(validate_answer({"answer": "Useful answer"})["answer"], "Useful answer")
