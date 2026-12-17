import unittest
from unittest.mock import patch

from services import auth, rag


class AuthAndRagTests(unittest.TestCase):
    def test_email_domain_validation(self):
        self.assertTrue(auth.is_ece_email("student@ece.fr"))
        self.assertTrue(auth.is_ece_email("student@edu.ece.fr"))
        self.assertFalse(auth.is_ece_email("student@example.com"))
        self.assertFalse(auth.is_ece_email("invalid-email"))

    def test_rag_retrieval_keeps_existing_score_filter(self):
        hits = [
            {"text": "Passage utile", "score": 0.82},
            {"text": "Passage faible", "score": 0.21},
        ]
        with (
            patch("services.rag.embeddings.embed_query", return_value=[0.1, 0.2]),
            patch("services.rag.vectorstore.search", return_value=hits),
        ):
            result = rag.retrieve("question", k=5, min_score=0.5)
        self.assertEqual(result, [hits[0]])


if __name__ == "__main__":
    unittest.main()
