"""
Codebase Loader: Traverses local repositories and transforms source files into vector documents.
Handles filtering of ignored files and applies various chunking strategies.
"""

import os
import logging
import fnmatch
from pathlib import Path
from typing import List, Dict, Set, Optional

from langchain_core.documents import Document
from packages.utils.language_utils import get_language_from_extension
from packages.enums import ChunkingStrategyEnum
from .ast_chunker import ASTChunker
from .chunking import FixedSizeChunker
from .constants import CODE_EXTENSIONS, IGNORE_DIRS, IGNORE_PATTERNS, MAX_FILE_SIZE

logger = logging.getLogger('DocuMind_Server')


class CodebaseLoader:
    """
    Orchestrates the loading, filtering, and chunking of codebases.
    """
    
    def __init__(self, strategy: str = ChunkingStrategyEnum.AST.value):
        """
        Initializes the loader with a specified chunking strategy.
        """
        self.strategy = strategy
        self.ast_chunker = ASTChunker()
        self.fixed_chunker = FixedSizeChunker()
        self.gitignore_patterns: Set[str] = set()
        
        # Statistics for tracking processed vs ignored files
        self.stats = {
            'by_directory': 0,
            'by_pattern': 0,
            'by_gitignore': 0,
            'by_size': 0,
            'total_ignored': 0,
            'processed': 0
        }

    def load_codebase(self, repo_path: str) -> List[Document]:
        """
        Recursively scans a repository and returns a list of chunked documents.
        """
        logger.info(f"Loading codebase: {repo_path}")
        
        repo_root = Path(repo_path)
        if not repo_root.exists():
            logger.error(f"Path not found: {repo_path}")
            return []
        
        self._load_gitignore(repo_root)
        
        documents = []
        for file_path in self._get_list_of_files(repo_root):
            file_docs = self._process_file_content(file_path, repo_root)
            documents.extend(file_docs)
            self.stats['processed'] += 1
            
            if self.stats['processed'] % 100 == 0:
                logger.info(f"Progress: {self.stats['processed']} files, {len(documents)} chunks...")

        self._log_summary()
        return documents

    def load_single_file(self, file_path_str: str, content: str) -> List[Document]:
        """
        Processes a single file's content into chunks (used for real-time updates).
        """
        path = Path(file_path_str)
        return self._chunk_content(content, path.name, path.suffix)

    # --- Internal Helpers ---

    def _load_gitignore(self, root: Path) -> None:
        """Parses .gitignore if present to enhance filtering."""
        gi_path = root / '.gitignore'
        if gi_path.exists():
            try:
                content = gi_path.read_text(encoding='utf-8', errors='ignore')
                lines = [l.strip() for l in content.splitlines() if l.strip() and not l.startswith('#')]
                self.gitignore_patterns.update([l[:-1] if l.endswith('/') else l for l in lines])
            except Exception as e:
                logger.warning(f"Could not read .gitignore: {e}")

    def _get_list_of_files(self, root: Path) -> List[Path]:
        """Iterates through all files and applies global ignore rules."""
        valid_files = []
        for p in root.rglob('*'):
            if p.is_file() and not self._should_ignore(p, root):
                if p.suffix.lower() in CODE_EXTENSIONS:
                    valid_files.append(p)
        return valid_files

    def _should_ignore(self, path: Path, root: Path) -> bool:
        """Centralized logic for file exclusion."""
        rel_str = str(path.relative_to(root))
        
        # 1. Size Check
        if path.stat().st_size > MAX_FILE_SIZE:
            self._update_stat('by_size')
            return True
            
        # 2. Hardcoded Directory Check
        if any(d in path.parts for d in IGNORE_DIRS):
            self._update_stat('by_directory')
            return True
            
        # 3. Global Patterns
        for pat in IGNORE_PATTERNS:
            if fnmatch.fnmatch(path.name, pat) or fnmatch.fnmatch(rel_str, pat):
                self._update_stat('by_pattern')
                return True
                
        # 4. Gitignore Check
        for pat in self.gitignore_patterns:
            if fnmatch.fnmatch(rel_str, pat) or fnmatch.fnmatch(path.name, pat):
                self._update_stat('by_gitignore')
                return True
                
        return False

    def _update_stat(self, category: str):
        """Helper to increment ignore statistics."""
        self.stats[category] += 1
        self.stats['total_ignored'] += 1

    def _process_file_content(self, path: Path, root_path: Path) -> List[Document]:
        """Reads file and handles chunking logic based on strategy."""
        try:
            content = path.read_text(encoding='utf-8', errors='ignore')
            if not content.strip():
                return []
            
            rel_name = str(path.relative_to(root_path))
            return self._chunk_content(content, rel_name, path.suffix)
        except Exception as e:
            logger.error(f"Error processing {path.name}: {e}")
            return []

    def _chunk_content(self, content: str, filename: str, ext: str) -> List[Document]:
        """Applies the selected chunking algorithm and returns Document objects."""
        if self.strategy == ChunkingStrategyEnum.AST.value:
            chunks = self.ast_chunker.chunk_with_metadata(content, ext, filename)
            # Fallback to fixed size if AST yields nothing
            if not chunks:
                return self._process_fixed_chunks(content, filename, ext)
            
            return [Document(page_content=c['content'], metadata=c['metadata']) for c in chunks]
        
        return self._process_fixed_chunks(content, filename, ext)

    def _process_fixed_chunks(self, content: str, filename: str, ext: str) -> List[Document]:
        """Calculates rough line numbers for fixed-size fallback chunks."""
        raw_chunks = self.fixed_chunker.chunk(content)
        docs = []
        lines = content.splitlines()

        for idx, chunk in enumerate(raw_chunks):
            # Heuristic line matching
            start_line = 1
            chunk_lines = chunk.splitlines()
            first_line = chunk_lines[0].strip() if chunk_lines else ""
            
            for j, line in enumerate(lines):
                if first_line and line.strip() == first_line:
                    start_line = j + 1
                    break
            
            docs.append(Document(
                page_content=chunk,
                metadata={
                    'filename': filename,
                    'language': get_language_from_extension(ext),
                    'chunk_type': 'fixed_size',
                    'start_line': start_line,
                    'end_line': start_line + len(chunk_lines) - 1,
                    'chunk_index': idx,
                    'total_chunks': len(raw_chunks)
                }
            ))
        return docs

    def _log_summary(self):
        """Prints a final report of the loading process."""
        s = self.stats
        if s['total_ignored'] > 0:
            logger.info(f"Summary: Processed {s['processed']} files. Ignored {s['total_ignored']} "
                        f"(Dir: {s['by_directory']}, Pat: {s['by_pattern']}, GI: {s['by_gitignore']}, Size: {s['by_size']})")
