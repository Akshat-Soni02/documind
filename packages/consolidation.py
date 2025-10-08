from gitlab_client import GitLabClient
import difflib
from collections import defaultdict
from typing import List, Dict
from unidiff import PatchSet
from pathlib import Path

gitlab_client = GitLabClient()

repo_path = "mygroup/myproject"
file_path = "src/app/main.py"
ref = "main"

local_file = gitlab_client.download_file(repo_path, file_path, ref)
print(f"File saved at: {local_file}")


def apply_patch(original: str, diff: str) -> str:
    """
    Apply a unified diff to the original file content.
    """
    patched = list(difflib.restore(diff.splitlines(), 1))
    return "\n".join(patched)

def group_diffs_by_file(diffs: List[str]) -> Dict[str, List[str]]:
    """
    Group diffs by file path.
    Each diff is assumed to start with ---/+++ lines (unified diff format).
    """
    grouped = defaultdict(list)
    current_file = None
    
    for diff in diffs:
        lines = diff.splitlines()
        for line in lines:
            if line.startswith("+++ "):
                current_file = line.replace("+++ b/", "").strip()
                grouped[current_file].append(diff)
                break
    
    return grouped

def detect_conflicts(diffs: List[str]) -> bool:
    """
    Naive conflict detection: 
    if multiple diffs exist for the same file and they modify overlapping hunks.
    """
    # For simplicity, treat multiple diffs for one file as potential conflict
    return len(diffs) > 1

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
    patch = PatchSet(diff_text.splitlines())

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







