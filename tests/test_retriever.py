"""文档读取、切分、TF-IDF 检索和来源标注测试。"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.retriever import (
    build_index,
    clear_index_cache,
    load_documents,
    search_materials,
    split_text,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class SplitTextTests(unittest.TestCase):
    def test_chunks_have_size_limit_and_overlap(self):
        text = "字" * 450
        chunks = split_text(text, chunk_size=200, overlap=40)
        self.assertEqual([len(chunk) for chunk in chunks], [200, 200, 130])
        for previous, following in zip(chunks, chunks[1:]):
            self.assertEqual(previous[-40:], following[:40])

    def test_chunks_end_at_sentence_boundary(self):
        text = "一二三。四五六。七八九。"
        chunks = split_text(text, chunk_size=6, overlap=0)
        self.assertEqual(chunks, ["一二三。", "四五六。", "七八九。"])

    def test_blank_text_returns_no_chunks(self):
        self.assertEqual(split_text("  \n\n "), [])

    def test_invalid_chunk_options(self):
        with self.assertRaises(ValueError):
            split_text("abc", chunk_size=0)
        with self.assertRaises(ValueError):
            split_text("abc", chunk_size=10, overlap=10)
        with self.assertRaises(ValueError):
            split_text("abc", chunk_size=True)
        with self.assertRaises(ValueError):
            split_text("abc", chunk_size=10, overlap=-1)


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / "attention.md").write_text(
            "# 注意力\n\n缩放系数为 1 / sqrt(d_k)。当 d_k = 64 时，缩放系数为 0.125。",
            encoding="utf-8",
        )
        (self.root / "nested").mkdir()
        (self.root / "nested" / "softmax.txt").write_text(
            "温度越高，softmax 分布越平坦。温度越低，分布越尖锐。",
            encoding="utf-8",
        )
        (self.root / "notes.json").write_text('{"ignored": true}', encoding="utf-8")
        (self.root / ".hidden.md").write_text("隐藏文件不应被索引", encoding="utf-8")

    def tearDown(self):
        clear_index_cache()
        self.temporary.cleanup()

    def test_build_index_and_search_include_source(self):
        index = build_index(self.root)
        self.assertEqual(index.num_sources, 2)
        self.assertEqual(len(index.chunks), 2)

        hits = index.search("缩放系数", top_k=1)
        self.assertEqual(len(hits), 1)
        self.assertEqual(
            set(hits[0]), {"text", "source", "page", "chunk_id", "score"}
        )
        self.assertEqual(hits[0]["source"], "attention.md")
        self.assertIsNone(hits[0]["page"])
        self.assertIn("0.125", hits[0]["text"])
        self.assertGreater(hits[0]["score"], 0)
        self.assertEqual(hits[0]["chunk_id"], "attention.md#chunk-1")

    def test_nested_source_is_relative_and_sorted(self):
        documents = load_documents(self.root)
        self.assertEqual([document["source"] for document in documents],
                         ["attention.md", "nested/softmax.txt"])
        self.assertTrue(all(document["page"] is None for document in documents))

    def test_unmatched_query_returns_empty_list(self):
        index = build_index(self.root)
        self.assertEqual(index.search("完全不存在的术语zzz", top_k=3), [])

    def test_top_k_and_query_validation(self):
        index = build_index(self.root)
        with self.assertRaises(ValueError):
            index.search("", 3)
        with self.assertRaises(ValueError):
            index.search("温度", 0)
        with self.assertRaises(ValueError):
            index.search("温度", 11)
        with self.assertRaises(ValueError):
            index.search("温度", True)
        self.assertLessEqual(len(index.search("温度", 10)), len(index.chunks))

    def test_search_materials_uses_requested_directory(self):
        hits = search_materials("温度", top_k=1, data_dir=self.root)
        self.assertEqual(hits[0]["source"], "nested/softmax.txt")

    def test_search_materials_honors_environment_variable(self):
        old = os.environ.get("COURSE_DATA_DIR")
        try:
            with patch.dict(os.environ, {"COURSE_DATA_DIR": str(self.root)}):
                hits = search_materials("缩放系数", top_k=1)
            self.assertEqual(hits[0]["source"], "attention.md")
        finally:
            clear_index_cache()
            if old is not None:
                os.environ["COURSE_DATA_DIR"] = old
            else:
                os.environ.pop("COURSE_DATA_DIR", None)

    def test_missing_directory_raises(self):
        with self.assertRaises(FileNotFoundError):
            build_index(self.root / "missing")

    def test_index_cache_rebuilds_after_file_changes(self):
        first = search_materials("苹果", data_dir=self.root)
        self.assertEqual(first, [])

        (self.root / "fruit.md").write_text("香蕉是黄色的水果，苹果是红色的水果。", encoding="utf-8")
        second = search_materials("苹果", data_dir=self.root)
        self.assertTrue(second)
        self.assertEqual(second[0]["source"], "fruit.md")

        (self.root / "fruit.md").write_text("这里只有香蕉，没有别的信息。", encoding="utf-8")
        third = search_materials("苹果", data_dir=self.root)
        self.assertEqual(third, [])

    def test_pdf_page_and_chinese_text_are_preserved(self):
        index = build_index(FIXTURES)
        self.assertEqual(index.num_sources, 1)
        hits = index.search("缩放系数", top_k=1)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["source"], "sample.pdf")
        self.assertEqual(hits[0]["page"], 1)
        self.assertIn("缩放系数", hits[0]["text"])
        self.assertEqual(hits[0]["chunk_id"], "sample.pdf#page-1-chunk-1")
        self.assertIn("#page-1", hits[0]["chunk_id"])


if __name__ == "__main__":
    unittest.main()
