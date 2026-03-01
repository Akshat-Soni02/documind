"""
Tests for packages/consolidation.py
Covers: group_diffs_by_file, sanitize_diff, normalize_file_lines, apply_hunks_to_lines
"""
import pytest
from unittest.mock import MagicMock
from packages.consolidation import (
    group_diffs_by_file,
    sanitize_diff,
    normalize_file_lines,
    apply_hunks_to_lines,
)


# ─── group_diffs_by_file ───────────────────────────────────────────────

class TestGroupDiffsByFile:
    def test_single_diff_single_file(self):
        diff = "--- a/foo.py\n+++ b/foo.py\n@@ -1,3 +1,3 @@\n-old\n+new\n"
        result = group_diffs_by_file([diff])
        assert "b/foo.py" in result
        assert len(result["b/foo.py"]) == 1

    def test_multiple_diffs_same_file(self):
        diff1 = "--- a/foo.py\n+++ b/foo.py\n@@ -1 +1 @@\n-a\n+b\n"
        diff2 = "--- a/foo.py\n+++ b/foo.py\n@@ -5 +5 @@\n-c\n+d\n"
        result = group_diffs_by_file([diff1, diff2])
        assert len(result["b/foo.py"]) == 2

    def test_multiple_diffs_different_files(self):
        diff1 = "--- a/foo.py\n+++ b/foo.py\n@@ -1 +1 @@\n-a\n+b\n"
        diff2 = "--- a/bar.py\n+++ b/bar.py\n@@ -1 +1 @@\n-c\n+d\n"
        result = group_diffs_by_file([diff1, diff2])
        assert "b/foo.py" in result
        assert "b/bar.py" in result

    def test_empty_diffs_list(self):
        result = group_diffs_by_file([])
        assert len(result) == 0

    def test_diff_without_plus_header_is_skipped(self):
        """A diff missing the +++ line cannot be grouped."""
        diff = "--- a/foo.py\nsome random content\n"
        result = group_diffs_by_file([diff])
        assert len(result) == 0

    def test_malformed_diff_does_not_crash(self):
        """Even totally garbage input should not raise."""
        result = group_diffs_by_file(["not a valid diff at all"])
        assert len(result) == 0


# ─── sanitize_diff ─────────────────────────────────────────────────────

class TestSanitizeDiff:
    def test_removes_no_newline_marker(self):
        diff = "some line\n\\ No newline at end of file\nanother line"
        result = sanitize_diff(diff)
        assert "\\ No newline at end of file" not in result
        assert "some line" in result
        assert "another line" in result

    def test_preserves_normal_lines(self):
        diff = "+added\n-removed\n context"
        result = sanitize_diff(diff)
        assert "+added" in result
        assert "-removed" in result
        assert " context" in result

    def test_result_ends_with_newline(self):
        diff = "content"
        result = sanitize_diff(diff)
        assert result.endswith("\n")

    def test_empty_diff(self):
        result = sanitize_diff("")
        # Should return just a newline
        assert result == "\n"


# ─── normalize_file_lines ──────────────────────────────────────────────

class TestNormalizeFileLines:
    def test_adds_newline_to_last_line_if_missing(self):
        lines = ["line1\n", "line2"]
        result = normalize_file_lines(lines)
        assert result[-1] == "line2\n"

    def test_does_not_double_newline(self):
        lines = ["line1\n", "line2\n"]
        result = normalize_file_lines(lines)
        assert result[-1] == "line2\n"

    def test_empty_list(self):
        result = normalize_file_lines([])
        assert result == []

    def test_single_line_without_newline(self):
        lines = ["only"]
        result = normalize_file_lines(lines)
        assert result == ["only\n"]


# ─── apply_hunks_to_lines ──────────────────────────────────────────────

def _make_mock_hunk(source_start, source_length, target_start, target_length, lines_data):
    """
    Helper: build a mock hunk object compatible with apply_hunks_to_lines.
    lines_data: list of (value, is_context, is_removed, is_added) tuples
    """
    hunk = MagicMock()
    hunk.source_start = source_start
    hunk.source_length = source_length
    hunk.target_start = target_start
    hunk.target_length = target_length

    mock_lines = []
    for value, is_ctx, is_rm, is_add in lines_data:
        ml = MagicMock()
        ml.value = value
        ml.is_context = is_ctx
        ml.is_removed = is_rm
        ml.is_added = is_add
        mock_lines.append(ml)

    hunk.__iter__ = lambda self: iter(mock_lines)
    return hunk


class TestApplyHunksToLines:
    def test_empty_hunks(self):
        lines = ["line1\n", "line2\n"]
        new_lines, rejected = apply_hunks_to_lines(lines, [])
        assert new_lines == lines
        assert rejected == []

    def test_hunk_beyond_file_is_rejected(self):
        """If hunk source_start is past the end of the file, it should be rejected."""
        lines = ["line1\n"]
        hunk = _make_mock_hunk(
            source_start=100, source_length=1,
            target_start=100, target_length=1,
            lines_data=[("line1\n", True, False, False)]
        )
        new_lines, rejected = apply_hunks_to_lines(lines, [hunk])
        assert len(rejected) == 1

    def test_context_mismatch_rejects_hunk(self):
        """Hunk whose expected context doesn't match the file content should be rejected."""
        lines = ["actual_content\n"]
        hunk = _make_mock_hunk(
            source_start=1, source_length=1,
            target_start=1, target_length=1,
            lines_data=[
                ("expected_different_content\n", False, True, False),
                ("replacement\n", False, False, True),
            ]
        )
        new_lines, rejected = apply_hunks_to_lines(lines, [hunk])
        assert len(rejected) == 1

    def test_successful_single_line_replacement(self):
        """Replace one line with another when context matches."""
        lines = ["old_line\n", "keep_me\n"]
        hunk = _make_mock_hunk(
            source_start=1, source_length=1,
            target_start=1, target_length=1,
            lines_data=[
                ("old_line\n", False, True, False),
                ("new_line\n", False, False, True),
            ]
        )
        new_lines, rejected = apply_hunks_to_lines(lines, [hunk])
        assert rejected == []
        assert new_lines[0] == "new_line\n"
        assert new_lines[1] == "keep_me\n"

    def test_empty_file_empty_hunks(self):
        new_lines, rejected = apply_hunks_to_lines([], [])
        assert new_lines == []
        assert rejected == []
