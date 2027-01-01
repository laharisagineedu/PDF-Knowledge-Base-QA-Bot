import unittest
from qa_bot import chunk_text, load_documents, retrieve, build_index

class QABotTests(unittest.TestCase):
    def test_loads_four_documents(self):
        self.assertEqual(len(load_documents()), 4)

    def test_chunk_overlap_offsets(self):
        chunks = chunk_text(" ".join(f"w{i}" for i in range(100)), window=40, overlap=10)
        self.assertEqual([c["start_offset"] for c in chunks], [0, 30, 60])
        self.assertEqual(chunks[0]["end_offset"], 40)
        self.assertEqual(chunks[1]["start_offset"], 30)

    def test_retrieval_finds_leave_policy(self):
        rows = build_index(load_documents())
        hits = retrieve("staff leave request manager", rows)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["source_id"], "TXT-003")

    def test_retrieval_finds_exam_rules(self):
        rows = build_index(load_documents())
        hits = retrieve("student examination identity card", rows)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["source_id"], "TXT-002")

    def test_unknown_query_returns_no_hits(self):
        rows = build_index(load_documents())
        self.assertEqual(retrieve("quantum telescope warranty", rows), [])

if __name__ == "__main__":
    unittest.main()
