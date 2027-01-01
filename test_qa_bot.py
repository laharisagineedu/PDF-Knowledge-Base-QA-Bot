import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qa_bot

class TestKnowledgeBaseBot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = qa_bot.build_store()

    def test_leave_query_retrieves_handbook(self):
        hits = qa_bot.retrieve("How many working days of planned leave need HOD approval?", self.records)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["source_id"], "HR-003")

    def test_exam_query_retrieves_exam_rules(self):
        hits = qa_bot.retrieve("What should I bring to the examination hall?", self.records)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["source_id"], "EXAM-002")

    def test_empty_query_no_result(self):
        self.assertEqual(qa_bot.retrieve("", self.records), [])

    def test_single_word_query(self):
        self.assertTrue(qa_bot.retrieve("library", self.records))

    def test_chunking_offsets_and_overlap(self):
        sample = " ".join(f"word{i}" for i in range(1, 101))
        chunks = qa_bot.chunk_words(sample, 40, 10)
        self.assertEqual([c["start_offset"] for c in chunks], [0, 30, 60])
        self.assertEqual(len(chunks[0]["text"].split()), 40)
        self.assertEqual(chunks[0]["text"].split()[-10:], chunks[1]["text"].split()[:10])

    def test_invalid_chunk_parameters(self):
        with self.assertRaises(ValueError):
            qa_bot.chunk_words("a b", 0, 0)
        with self.assertRaises(ValueError):
            qa_bot.chunk_words("a b", 10, 10)

    def test_duplicate_words_embedding(self):
        vector = qa_bot.embed("book book library")
        self.assertGreater(vector["book"], vector["library"])

    def test_unknown_question_is_not_invented(self):
        response, hits = qa_bot.answer("What is the quantum telescope warranty?", self.records)
        self.assertFalse(hits)
        self.assertIn("could not find", response)

if __name__ == "__main__":
    unittest.main()
