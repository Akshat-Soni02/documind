"""
Tests for packages/vector/chunking.py
Covers: FixedSizeChunker, SemanticChunker regex-based chunking
"""
import pytest
from packages.vector.chunking import FixedSizeChunker, SemanticChunker


# ─── FixedSizeChunker ──────────────────────────────────────────────────

class TestFixedSizeChunker:
    def setup_method(self):
        self.chunker = FixedSizeChunker(chunk_size=50, overlap=10)

    def test_empty_string_returns_empty(self):
        assert self.chunker.chunk("") == []

    def test_none_returns_empty(self):
        assert self.chunker.chunk(None) == []

    def test_short_text_single_chunk(self):
        text = "hello world"
        chunks = self.chunker.chunk(text)
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_text_longer_than_chunk_size_produces_multiple(self):
        text = "a" * 120
        chunks = self.chunker.chunk(text)
        assert len(chunks) > 1

    def test_overlap_creates_redundancy(self):
        """Consecutive chunks should share some content due to overlap."""
        text = "abcdefghij" * 12  # 120 chars
        chunks = self.chunker.chunk(text)
        if len(chunks) >= 2:
            # The end of chunk 0 should overlap with the start of chunk 1
            tail_of_first = chunks[0][-10:]
            head_of_second = chunks[1][:10]
            assert tail_of_first == head_of_second

    def test_full_content_is_covered(self):
        """All characters from the original text appear in at least one chunk."""
        text = "The quick brown fox jumps over the lazy dog. " * 5
        chunks = self.chunker.chunk(text)
        reconstructed = set()
        for chunk in chunks:
            for ch in chunk:
                reconstructed.add(ch)
        for ch in text:
            assert ch in reconstructed

    def test_custom_sizes(self):
        chunker = FixedSizeChunker(chunk_size=10, overlap=0)
        text = "1234567890" * 3  # 30 chars
        chunks = chunker.chunk(text)
        assert len(chunks) == 3

    def test_prefers_newline_break(self):
        """When a newline exists in the latter half of a chunk, chunk should break there."""
        chunker = FixedSizeChunker(chunk_size=40, overlap=0)
        text = "a" * 30 + "\n" + "b" * 20
        chunks = chunker.chunk(text)
        # First chunk should end at the newline
        assert chunks[0].endswith("a" * 30)


# ─── SemanticChunker ───────────────────────────────────────────────────

class TestSemanticChunkerPython:
    def setup_method(self):
        self.chunker = SemanticChunker()

    def test_chunks_python_functions(self):
        code = (
            "def foo():\n    pass\n\n"
            "def bar():\n    return 1\n\n"
            "class Baz:\n    def method(self):\n        pass\n"
        )
        chunks = self.chunker._chunk_python(code)
        assert len(chunks) >= 2

    def test_python_no_functions_falls_back(self):
        """Code with no def/class should fall back to generic chunking."""
        code = "x = 1\ny = 2\nprint(x + y)"
        chunks = self.chunker._chunk_python(code)
        assert len(chunks) >= 1

    def test_async_def_is_captured(self):
        code = "async def handler():\n    await something()\n"
        chunks = self.chunker._chunk_python(code)
        assert any("async def handler" in c for c in chunks)


class TestSemanticChunkerMarkdown:
    def setup_method(self):
        self.chunker = SemanticChunker()

    def test_chunks_by_headers(self):
        md = "# Intro\nSome text\n\n## Section\nMore text\n\n### Sub\nDetails\n"
        chunks = self.chunker._chunk_markdown(md)
        assert len(chunks) >= 2

    def test_no_headers_falls_back(self):
        md = "Just a plain paragraph with no headers."
        chunks = self.chunker._chunk_markdown(md)
        assert len(chunks) >= 1


class TestSemanticChunkerGeneric:
    def setup_method(self):
        self.chunker = SemanticChunker()

    def test_splits_on_double_newline(self):
        # Use long paragraphs so they exceed the 1500-char combine threshold
        text = ("a" * 800 + "\n\n" + "b" * 800 + "\n\n" + "c" * 800)
        chunks = self.chunker._chunk_generic(text)
        assert len(chunks) >= 2

    def test_single_paragraph(self):
        text = "Short text."
        chunks = self.chunker._chunk_generic(text)
        assert len(chunks) == 1

    def test_empty_text_returns_text(self):
        chunks = self.chunker._chunk_generic("")
        # Should return at least the original text
        assert len(chunks) >= 1


class TestSemanticChunkerDispatch:
    """Tests for the main chunk() dispatch method."""

    def setup_method(self):
        self.chunker = SemanticChunker()

    def test_python_dispatch(self):
        code = "def foo():\n    pass\n"
        chunks = self.chunker.chunk(code, ".py")
        assert len(chunks) >= 1

    def test_markdown_dispatch(self):
        md = "# Title\nContent\n"
        chunks = self.chunker.chunk(md, ".md")
        assert len(chunks) >= 1

    def test_unknown_extension_falls_back(self):
        text = "some content"
        chunks = self.chunker.chunk(text, ".xyz")
        assert len(chunks) >= 1
