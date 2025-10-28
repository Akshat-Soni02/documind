from unidiff import PatchSet, UnidiffParseError
from pathlib import Path
import re
from io import StringIO

def fetch_file_from_git(file_path: str) -> str:
    """Dummy placeholder - replace with your real Git fetch"""
    return ""

def commit_files(file_paths, message):
    """Dummy placeholder - replace with your commit function"""
    print(f"Committing {file_paths} with message: {message}")

# -------------------------
# Helper functions
# -------------------------

def sanitize_diff(diff_text: str) -> str:
    """Remove problematic lines from the diff."""
    clean_lines = []
    for line in diff_text.splitlines():
        if not line.startswith("\\ No newline at end of file"):
            clean_lines.append(line)
    return "\n".join(clean_lines) + "\n"

def normalize_file_lines(lines):
    """Ensure file ends with a newline."""
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    return lines

def apply_hunks_to_lines(lines, hunks):
    """Apply sorted and validated hunks to file lines."""
    new_lines = lines[:]
    rejected_hunks = []

    # Offset tracks line number changes as we insert/delete lines
    offset = 0

    for hunk in hunks:
        src_start = hunk.source_start - 1 + offset  # convert 1-based to 0-based
        src_len = hunk.source_length

        # Validate hunk
        if src_start > len(new_lines):
            rejected_hunks.append(hunk)
            continue

        # Extract current lines for comparison
        target_lines = new_lines[src_start:src_start + src_len]

        # Build hunk's expected lines
        expected_lines = [line.value for line in hunk if line.is_context or line.is_removed]

        # Compare context lines
        context_matches = True
        for hline, tline in zip(expected_lines, target_lines):
            if hline.rstrip("\n") != tline.rstrip("\n"):
                context_matches = False
                break

        if not context_matches:
            rejected_hunks.append(hunk)
            continue

        # Apply hunk
        insert_pos = src_start
        for line in hunk:
            if line.is_removed:
                del new_lines[insert_pos]
            elif line.is_added:
                new_lines.insert(insert_pos, line.value)
                insert_pos += 1
            else:  # context line
                insert_pos += 1

        # Update offset for subsequent hunks
        offset = len(new_lines) - len(lines)

    return new_lines, rejected_hunks

# -------------------------
# Main LLM Patch Processor
# -------------------------

def process_llm_diffs(diff_text: str):
    """
    Apply LLM-generated diff safely.
    Returns True if any changes applied, False otherwise.
    """
    diff_text = sanitize_diff(diff_text)
    patch = safe_parse_patchset(diff_text)

    applied_files = []
    rejected_info = {}

    for patched_file in patch:
        file_path = Path(patched_file.path)
        print(f"\nProcessing file: {file_path}")

        # Fetch file if missing
        if not file_path.exists():
            # content = fetch_file_from_git(patched_file.path)
            content = "print('Hello')\n"  # Dummy content for example
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, "w") as f:
                f.write(content)

        # Read and normalize file
        with open(file_path, "r") as f:
            lines = f.readlines()
        lines = normalize_file_lines(lines)

        # Sort hunks by source_start
        hunks = sorted(patched_file, key=lambda h: h.source_start)

        # Apply hunks safely
        new_lines, rejected_hunks = apply_hunks_to_lines(lines, hunks)

        if rejected_hunks:
            rejected_info[file_path] = rejected_hunks
            print(f"⚠ {len(rejected_hunks)} hunks rejected for {file_path}")

        # Write patched file
        with open(file_path, "w") as f:
            f.writelines(new_lines)

        applied_files.append(file_path)

    # Commit only if at least one file changed
    # if applied_files:
    #     commit_files([str(f) for f in applied_files], "Applied LLM-generated patch")

    if rejected_info:
        print("\nSummary of rejected hunks:")
        for f, hunks in rejected_info.items():
            print(f"{f}: {len(hunks)} hunks rejected")
        return False

    print("✅ All hunks applied successfully!")
    return True


def repair_diff(diff_text: str) -> str:
    """
    Attempt to fix malformed hunks by trimming incomplete ones.
    This prevents 'Hunk is shorter than expected' errors.
    """
    lines = diff_text.splitlines(keepends=True)
    repaired = []
    current_hunk = []
    expected_lines = 0
    inside_hunk = False

    for line in lines:
        if line.startswith('@@'):
            # Finalize previous hunk if incomplete
            if inside_hunk and len(current_hunk) < expected_lines:
                current_hunk.clear()
            repaired.extend(current_hunk)
            current_hunk = [line]
            inside_hunk = True

            # Extract expected line count
            m = re.match(r'@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@', line)
            if m:
                old_count = int(m.group(1) or 1)
                new_count = int(m.group(2) or 1)
                expected_lines = max(old_count, new_count)
            else:
                expected_lines = 0

        elif inside_hunk:
            if line.startswith((' ', '+', '-')):
                current_hunk.append(line)
            else:
                inside_hunk = False
                repaired.extend(current_hunk)
                current_hunk = [line]
        else:
            repaired.append(line)

    repaired.extend(current_hunk)
    return ''.join(repaired)

def safe_parse_patchset(diff_text: str):
    """Safely parse unified diff, repairing malformed hunks if needed."""
    try:
        return PatchSet(StringIO(diff_text))
    except UnidiffParseError as e:
        print(f"⚠ Warning: {e} — attempting auto-repair")
        repaired = repair_diff(diff_text)
        return PatchSet(StringIO(repaired))


llm_diff_text = """--- example.py
+++ example.py
@@ -1,2 +1,3 @@
 print("Hello")
 print("World")
+print("!!!")
@@ -3,0 +4,2 @@
+print("New Section")
+print("Done")
"""

process_llm_diffs(llm_diff_text)

