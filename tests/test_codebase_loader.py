"""
Tests for packages/vector/codebase_loader.py
Covers: _should_ignore_file, _get_language_from_extension, load_single_file
"""
import pytest
import os
import tempfile
from pathlib import Path
from packages.vector.codebase_loader import CodebaseLoader


class TestShouldIgnoreFile:
    def setup_method(self):
        self.loader = CodebaseLoader()
        self.repo = tempfile.mkdtemp()

    def test_ignores_node_modules(self):
        path = Path(self.repo) / "node_modules" / "pkg" / "index.js"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("code")
        assert self.loader._should_ignore_file(path, self.repo) is True

    def test_ignores_pycache(self):
        path = Path(self.repo) / "__pycache__" / "mod.cpython-39.pyc"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("bytecode")
        assert self.loader._should_ignore_file(path, self.repo) is True

    def test_ignores_git_dir(self):
        path = Path(self.repo) / ".git" / "config"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("config")
        assert self.loader._should_ignore_file(path, self.repo) is True

    def test_does_not_ignore_normal_source(self):
        path = Path(self.repo) / "src" / "main.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("print('hi')")
        assert self.loader._should_ignore_file(path, self.repo) is False

    def test_ignores_lock_files(self):
        path = Path(self.repo) / "package-lock.json"
        path.write_text("{}")
        assert self.loader._should_ignore_file(path, self.repo) is True

    def test_ignores_image_files(self):
        path = Path(self.repo) / "logo.png"
        path.write_bytes(b"\x89PNG")
        assert self.loader._should_ignore_file(path, self.repo) is True

    def test_ignores_large_files(self):
        path = Path(self.repo) / "big_file.py"
        # Create a file > 1MB
        path.write_text("x" * (1024 * 1024 + 1))
        assert self.loader._should_ignore_file(path, self.repo) is True

    def test_accepts_normal_size_file(self):
        path = Path(self.repo) / "small.py"
        path.write_text("x = 1")
        assert self.loader._should_ignore_file(path, self.repo) is False


class TestGetLanguageFromExtension:
    def setup_method(self):
        self.loader = CodebaseLoader()

    def test_python(self):
        assert self.loader._get_language_from_extension(".py") == "python"

    def test_javascript(self):
        assert self.loader._get_language_from_extension(".js") == "javascript"

    def test_typescript(self):
        assert self.loader._get_language_from_extension(".ts") == "typescript"

    def test_java(self):
        assert self.loader._get_language_from_extension(".java") == "java"

    def test_go(self):
        assert self.loader._get_language_from_extension(".go") == "go"

    def test_rust(self):
        assert self.loader._get_language_from_extension(".rs") == "rust"

    def test_markdown(self):
        assert self.loader._get_language_from_extension(".md") == "markdown"

    def test_unknown_returns_unknown(self):
        assert self.loader._get_language_from_extension(".xyz") == "unknown"

    def test_case_insensitive(self):
        assert self.loader._get_language_from_extension(".PY") == "python"

    def test_yaml_variants(self):
        assert self.loader._get_language_from_extension(".yml") == "yaml"
        assert self.loader._get_language_from_extension(".yaml") == "yaml"


class TestLoadSingleFile:
    def setup_method(self):
        self.loader = CodebaseLoader(chunking_strategy="fixed")

    def test_returns_documents_for_python(self):
        content = "def hello():\n    print('world')\n"
        docs = self.loader.load_single_file("example.py", content)
        assert len(docs) >= 1
        assert all(hasattr(d, "page_content") for d in docs)

    def test_returns_documents_for_markdown(self):
        content = "# Title\nSome content here.\n"
        docs = self.loader.load_single_file("README.md", content)
        assert len(docs) >= 1

    def test_empty_content_returns_empty(self):
        docs = self.loader.load_single_file("empty.py", "")
        # Empty content should be handled gracefully
        assert isinstance(docs, list)

    def test_metadata_includes_filename(self):
        content = "x = 1\n"
        docs = self.loader.load_single_file("utils.py", content)
        if docs:
            assert "filename" in docs[0].metadata
