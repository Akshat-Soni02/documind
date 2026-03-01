import logging
import re
from collections import defaultdict
from typing import List, Dict
from unidiff import PatchSet
from pathlib import Path

logger = logging.getLogger('DocuMind_Server')

def group_diffs_by_file(diffs: List[str]) -> Dict[str, List[str]]:
    """
    Group diffs by file path.
    Each diff is assumed to start with ---/+++ lines (unified diff format).
    """
    logger.info(f"Grouping {len(diffs)} diffs by file...")
    grouped = defaultdict(list)
    
    for i, diff in enumerate(diffs):
        try:
            lines = diff.splitlines()
            file_found = False
            for line in lines:
                if line.startswith("+++ "):
                    current_file = line.split(' ', 1)[-1].strip()
                    if current_file:
                        grouped[current_file].append(diff)
                        logger.info(f"  - Diff #{i+1} assigned to file: {current_file}")
                        file_found = True
                        break
            if not file_found:
                logger.warning(f"  - Could not determine file for diff #{i+1}. Diff content (first 100 chars): {diff[:100]}")
        except Exception as e:
            logger.error(f"Error processing diff #{i+1}: {e}", exc_info=True)

    logger.info(f"Finished grouping diffs. Found {len(grouped)} unique files.")
    return grouped

def sanitize_diff(diff_text: str) -> str:
    """Remove problematic lines from the diff."""
    logger.info("Sanitizing diff...")
    logger.debug(f"Original diff for sanitization:\n{diff_text}")
    clean_lines = []
    for line in diff_text.splitlines():
        if not line.startswith(r"\ No newline at end of file"):
            clean_lines.append(line)
    sanitized = "\n".join(clean_lines) + "\n"
    logger.debug(f"Sanitized diff:\n{sanitized}")
    return sanitized

def normalize_file_lines(lines):
    """Ensure file ends with a newline."""
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    return lines

def apply_hunks_to_lines(lines, hunks):
    """Apply sorted and validated hunks to file lines."""
    logger.info(f"Applying {len(hunks)} hunks to file with {len(lines)} lines.")
    new_lines = lines[:]
    rejected_hunks = []
    offset = 0

    for i, hunk in enumerate(hunks):
        try:
            logger.info(f"Processing hunk #{i+1}/{len(hunks)}: {hunk.source_start},{hunk.source_length} -> {hunk.target_start},{hunk.target_length}")
            src_start = max(0, hunk.source_start - 1 + offset)
            src_len = hunk.source_length

            if src_start > len(new_lines):
                logger.warning(f"Rejecting hunk #{i+1}: start line {src_start+1} is beyond end of file ({len(new_lines)} lines).")
                rejected_hunks.append(hunk)
                continue

            target_lines = new_lines[src_start:src_start + src_len]
            expected_lines = [line.value for line in hunk if line.is_context or line.is_removed]

            context_matches = True
            if len(expected_lines) != len(target_lines):
                 logger.warning(f"Hunk #{i+1} context length mismatch. Expected {len(expected_lines)}, got {len(target_lines)}.")
                 context_matches = False

            if context_matches:
                for j, (hline, tline) in enumerate(zip(expected_lines, target_lines)):
                    if hline.rstrip("\n") != tline.rstrip("\n"):
                        logger.warning(f"Rejecting hunk #{i+1}: context mismatch at line {src_start+j+1}.")
                        logger.debug(f"Expected: '{hline.rstrip()}'")
                        logger.debug(f"Actual:   '{tline.rstrip()}'")
                        context_matches = False
                        break

            if not context_matches:
                rejected_hunks.append(hunk)
                continue

            logger.info(f"Hunk #{i+1} context matches. Applying changes.")
            insert_pos = src_start
            for line in hunk:
                if line.is_removed:
                    del new_lines[insert_pos]
                elif line.is_added:
                    line_value = line.value
                    if not line_value.endswith('\n'):
                        line_value += '\n'
                    new_lines.insert(insert_pos, line_value)
                    insert_pos += 1
                else: # context line
                    insert_pos += 1
            
            old_len = len(lines)
            new_len = len(new_lines)
            offset = new_len - old_len
            logger.info(f"Hunk #{i+1} applied. Line count changed from {old_len} to {new_len}. New offset is {offset}.")

        except Exception as e:
            logger.error(f"Error applying hunk #{i+1}: {e}", exc_info=True)
            rejected_hunks.append(hunk)
            continue

    logger.info(f"Finished applying hunks. {len(rejected_hunks)} rejected.")
    return new_lines, rejected_hunks


def process_llm_diffs(diff_text: str, repo_path: str):
    """
    Apply LLM-generated diff safely.
    Returns True if any changes applied, False otherwise.
    """
    logger.info(f"--- Starting process_llm_diffs for repo_path: {repo_path} ---")
    logger.debug(f"Received diff text:\n{diff_text}")

    try:
        diff_text = sanitize_diff(diff_text)

        if diff_text.strip().startswith("--- /dev/null"):
            logger.info("New file diff detected. Checking for malformed hunk header.")
            original_hunk = re.search(r"@@ -0,\d+", diff_text)
            if original_hunk:
                logger.info(f"Found malformed hunk: {original_hunk.group(0)}. Fixing to '@@ -0,0'.")
                diff_text = re.sub(r"@@ -0,\d+", "@@ -0,0", diff_text)
                logger.debug(f"Fixed diff text:\n{diff_text}")

        try:
            logger.info("Parsing diff text into PatchSet...")
            patch = PatchSet(diff_text.splitlines())
            logger.info(f"Successfully parsed diff. Found {len(patch)} patched file(s).")
        except Exception as e:
            logger.error("Failed to parse diff text with unidiff.PatchSet.", exc_info=True)
            logger.error(f"Problematic diff text was:\n{diff_text}")
            return False

        applied_files = []
        rejected_info = {}

        if not patch:
            logger.warning("PatchSet is empty. No files to process.")
            return False

        for patched_file in patch:
            try:
                logger.info(f"--- Processing patched file: {patched_file.path} ---")
                
                file_path = Path(patched_file.path)
                if file_path.parts and file_path.parts[0] in ("a", "b"):
                    file_path = Path(*file_path.parts[1:])
                
                logger.info(f"Normalized file path: {file_path}")

                local_path = Path(repo_path) / file_path
                logger.info(f"Constructed local file path: {local_path}")

                lines = []
                if patched_file.is_added_file:
                    logger.info("File is being added. Starting with empty content.")
                    if not local_path.parent.exists():
                        logger.info(f"Creating parent directory: {local_path.parent}")
                        local_path.parent.mkdir(parents=True, exist_ok=True)
                else:
                    try:
                        logger.info(f"Reading existing file: {local_path}")
                        with open(local_path, "r", encoding="utf-8") as f:
                            lines = f.readlines()
                        logger.info(f"Read {len(lines)} lines from file.")
                    except FileNotFoundError:
                        logger.error(f"File not found at {local_path}, but diff is not for a new file. Rejecting patch for this file.")
                        rejected_info[file_path] = "File not found for modification."
                        continue
                
                lines = normalize_file_lines(lines)

                hunks = sorted(patched_file, key=lambda h: h.source_start)
                logger.info(f"Sorted {len(hunks)} hunks by source line number.")

                new_lines, rejected_hunks = apply_hunks_to_lines(lines, hunks)

                if rejected_hunks:
                    rejected_info[file_path] = rejected_hunks
                    logger.warning(f"⚠ {len(rejected_hunks)} hunks were rejected for {file_path}")

                # Only write if there are changes
                if len(new_lines) != len(lines) or rejected_hunks:
                    try:
                        logger.info(f"Writing {len(new_lines)} lines to {local_path}")
                        with open(local_path, "w", encoding="utf-8") as f:
                            f.writelines(new_lines)
                        logger.info("Successfully wrote changes to file.")
                        applied_files.append(file_path)
                    except Exception as e:
                        logger.error(f"Failed to write changes to {local_path}", exc_info=True)
                        continue
                else:
                    logger.info("No changes to apply after processing hunks. Skipping file write.")

            except Exception as e:
                logger.error(f"An unexpected error occurred while processing patch for {patched_file.path}", exc_info=True)
                continue

        if rejected_info:
            logger.warning("\n--- Summary of Rejected Hunks/Files ---")
            for f, hunks in rejected_info.items():
                logger.warning(f"File: {f}, Rejections: {len(hunks) if isinstance(hunks, list) else hunks}")
            logger.warning("--- End of Summary ---")

        if applied_files:
            logger.info(f"✅ Successfully applied changes to {len(applied_files)} file(s).")
            return True
        else:
            logger.warning("No changes were applied to any files.")
            return False

    except Exception as e:
        logger.error("--- A critical error occurred in process_llm_diffs ---", exc_info=True)
        logger.debug(f"Original diff text was:\n{diff_text}")
        return False