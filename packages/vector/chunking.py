"""
Standard chunking strategies: Fixed-size overlapping chunks and Regex-based semantic chunking.
Provides fallback mechanisms when AST parsing is unavailable.
"""

import re
import logging
from typing import List, Dict, Optional
from config import Config

logger = logging.getLogger('DocuMind_Server')


class FixedSizeChunker:
    """
    Splits text into chunks of a fixed character length with configurable overlap.
    Optimized for general text and non-structured code.
    """
    
    def __init__(self, chunk_size: int = 2000, overlap: int = 200):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk(self, text: str) -> List[str]:
        """
        Processes text into overlapping windows, attempting to break at newlines.
        """
        if not text:
            return []
        
        chunks = []
        start = 0
        limit = len(text)
        
        while start < limit:
            end = start + self.chunk_size
            chunk = text[start:end]
            
            # Smart break: try to end the chunk at a newline
            if end < limit and '\n' in chunk:
                last_nl = chunk.rfind('\n')
                # Only snap to newline if it's reasonably close to the chunk end
                if last_nl > self.chunk_size // 2:
                    chunk = chunk[:last_nl]
                    end = start + last_nl
            
            if chunk.strip():
                chunks.append(chunk)
            
            start = end - self.overlap if end < limit else limit
        
        return chunks


class SemanticChunker:
    """
    Uses Regex patterns to identify code boundaries like functions and classes.
    Useful for languages not yet covered by the AST parser.
    """
    
    def __init__(self):
        # Patterns for high-level code structure detection
        self.patterns = {
            'python': r'^(?:class|def|async def)\s+\w+.*?(?=^(?:class|def|async def)|\Z)',
            'javascript': r'(?:^|\n)(?:export\s+)?(?:function|class|const|let|var)\s+\w+.*?(?=\n(?:export\s+)?(?:function|class|const|let|var)|\Z)',
            'c_style': r'(?:^|\n)(?:\w+\s+)*\w+\s+\w+\s*\([^)]*\)\s*\{[^}]*\}',
            'markdown': r'^#{1,6}\s+.+$'
        }

    def chunk(self, text: str, ext: str) -> List[str]:
        """Routes text to the appropriate scanner based on file extension."""
        if ext == '.py':
            return self._scan(text, self.patterns['python'], re.MULTILINE | re.DOTALL)
        
        if ext in ['.js', '.jsx', '.ts', '.tsx']:
            return self._scan(text, self.patterns['javascript'], re.DOTALL)
        
        if ext in ['.java', '.cpp', '.c', '.h']:
            return self._scan(text, self.patterns['c_style'], re.MULTILINE | re.DOTALL)
        
        if ext == '.md':
            return self._chunk_markdown(text)
            
        return self._chunk_generic(text)

    def _scan(self, text: str, pattern: str, flags: int) -> List[str]:
        """Utility for pattern matching and cleaning."""
        chunks = re.findall(pattern, text, flags)
        return [c.strip() for c in chunks if c.strip()] or self._chunk_generic(text)

    def _chunk_markdown(self, text: str) -> List[str]:
        """Splits Markdown into sections delimited by headers."""
        headers = re.findall(self.patterns['markdown'], text, flags=re.MULTILINE)
        sections = re.split(self.patterns['markdown'], text, flags=re.MULTILINE)
        
        # Merge headers back with their following content
        results = []
        for i, section in enumerate(sections):
            if i > 0 and i - 1 < len(headers):
                block = f"{headers[i-1]}\n{section}"
            else:
                block = section
            
            if block.strip():
                results.append(block.strip())
        
        return results or self._chunk_generic(text)

    def _chunk_generic(self, text: str) -> List[str]:
        """Standard paragraph-based splitting for unstructured text."""
        # Split by empty lines
        parts = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]
        
        if not parts:
            return [text]

        # Combine small fragments into reasonably sized blocks
        blocks = []
        buffer = []
        buf_size = 0
        limit = Config.MAX_CHUNK_SIZE if hasattr(Config, 'MAX_CHUNK_SIZE') else 1500

        for p in parts:
            if buf_size + len(p) > limit and buffer:
                blocks.append("\n\n".join(buffer))
                buffer, buf_size = [], 0
            buffer.append(p)
            buf_size += len(p)

        if buffer:
            blocks.append("\n\n".join(buffer))

        return blocks