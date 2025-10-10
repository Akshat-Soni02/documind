import os
import logging
import fnmatch
from pathlib import Path
from typing import List, Dict, Set
from langchain_core.documents import Document
from .ast_chunker import ASTChunker
from .chunking import FixedSizeChunker, SemanticChunker

logger = logging.getLogger('DocuMind_Server')

class CodebaseLoader:
    """Loads and processes codebase files into vector-ready documents."""
    
    def __init__(self, chunking_strategy: str = "ast"):
        self.chunking_strategy = chunking_strategy
        self.ast_chunker = ASTChunker()
        self.fixed_chunker = FixedSizeChunker()
        # self.semantic_chunker = SemanticChunker()  # Commented out as requested
        
        # File extensions to process
        self.code_extensions = {
            '.py', '.js', '.jsx', '.ts', '.tsx', '.java', '.go', '.c', '.cpp', 
            '.cc', '.cxx', '.h', '.hpp', '.rs', '.rb', '.php', '.swift', 
            '.cs', '.kt', '.scala', '.r', '.m', '.mm', '.sh', '.bash', '.zsh',
            '.sql', '.html', '.css', '.scss', '.sass', '.less', '.xml', '.json',
            '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf', '.md', '.txt',
            '.rst', '.tex', '.dockerfile', '.dockerignore', '.gitignore'
        }
        
        # Directories to ignore
        self.ignore_dirs = {
            '.git', 'node_modules', '__pycache__', 'venv', 'env', 'build', 'dist',
            '.next', '.nuxt', 'coverage', 'migrations', 'static', 'media', 'uploads',
            '.vscode', '.idea', 'target', 'bin', 'obj', '.gradle', '.mvn'
        }
        
        # File patterns to ignore (supports wildcards)
        self.ignore_patterns = {
            '*.log', '*.tmp', '*.temp', '*.cache', '*.pid', '*.seed', '*.pid.lock',
            '*.DS_Store', '*.swp', '*.swo', '*~', '*.bak', '*.backup',
            '*.min.js', '*.min.css', '*.bundle.js', '*.chunk.js',
            'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml',
            '*.pyc', '*.pyo', '*.pyd', '__pycache__/*',
            '*.class', '*.jar', '*.war', '*.ear',
            '*.o', '*.so', '*.dylib', '*.dll', '*.exe',
            '*.zip', '*.tar', '*.gz', '*.rar', '*.7z',
            '*.pdf', '*.doc', '*.docx', '*.xls', '*.xlsx', '*.ppt', '*.pptx',
            '*.jpg', '*.jpeg', '*.png', '*.gif', '*.bmp', '*.svg', '*.ico',
            '*.mp3', '*.mp4', '*.avi', '*.mov', '*.wav', '*.flac'
        }
        
        # Maximum file size (in bytes) - 1MB default
        self.max_file_size = 1024 * 1024  # 1MB
        
        # Load .gitignore patterns
        self.gitignore_patterns = set()
        
        # Statistics for ignored files
        self.ignored_files = {
            'by_directory': 0,
            'by_pattern': 0,
            'by_gitignore': 0,
            'by_size': 0,
            'total_ignored': 0
        }
    
    def _load_gitignore(self, repo_path: str) -> None:
        """Load .gitignore patterns from repository."""
        gitignore_path = Path(repo_path) / '.gitignore'
        if gitignore_path.exists():
            try:
                with open(gitignore_path, 'r', encoding='utf-8', errors='ignore') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            # Handle directory patterns (ending with /)
                            if line.endswith('/'):
                                line = line[:-1]
                            self.gitignore_patterns.add(line)
                logger.info(f"📋 Loaded {len(self.gitignore_patterns)} .gitignore patterns")
            except Exception as e:
                logger.warning(f"⚠️ Failed to load .gitignore: {e}")
    
    def _should_ignore_file(self, file_path: Path, repo_path: str) -> bool:
        """Check if a file should be ignored based on various criteria."""
        relative_path = file_path.relative_to(Path(repo_path))
        relative_str = str(relative_path)
        
        # Check file size
        try:
            if file_path.stat().st_size > self.max_file_size:
                logger.debug(f"📏 Skipping large file: {relative_str} ({file_path.stat().st_size} bytes)")
                self.ignored_files['by_size'] += 1
                self.ignored_files['total_ignored'] += 1
                return True
        except OSError:
            logger.debug(f"📏 Cannot access file size: {relative_str}")
            self.ignored_files['by_size'] += 1
            self.ignored_files['total_ignored'] += 1
            return True
        
        # Check directory ignore list
        if any(ignore_dir in file_path.parts for ignore_dir in self.ignore_dirs):
            logger.debug(f"📁 Skipping ignored directory: {relative_str}")
            self.ignored_files['by_directory'] += 1
            self.ignored_files['total_ignored'] += 1
            return True
        
        # Check file pattern ignore list
        for pattern in self.ignore_patterns:
            if fnmatch.fnmatch(file_path.name, pattern) or fnmatch.fnmatch(relative_str, pattern):
                logger.debug(f"📄 Skipping ignored pattern: {relative_str} (matches {pattern})")
                self.ignored_files['by_pattern'] += 1
                self.ignored_files['total_ignored'] += 1
                return True
        
        # Check .gitignore patterns
        for pattern in self.gitignore_patterns:
            if fnmatch.fnmatch(relative_str, pattern) or fnmatch.fnmatch(file_path.name, pattern):
                logger.debug(f"🚫 Skipping .gitignore pattern: {relative_str} (matches {pattern})")
                self.ignored_files['by_gitignore'] += 1
                self.ignored_files['total_ignored'] += 1
                return True
        
        return False
    
    def load_codebase(self, repo_path: str) -> List[Document]:
        """
        Load and process all code files in the repository.
        
        Args:
            repo_path: Path to the repository root
            
        Returns:
            List of Document objects ready for vectorization
        """
        logger.info(f"🔍 Loading codebase from: {repo_path}")
        
        if not os.path.exists(repo_path):
            logger.error(f"❌ Repository path does not exist: {repo_path}")
            return []
        
        # Load .gitignore patterns
        self._load_gitignore(repo_path)

        logger.info("loaded gitignore, loading code files...")
        
        documents = []
        file_count = 0
        
        for file_path in self._get_code_files(repo_path):
            try:
                file_docs = self._process_file(file_path, repo_path)
                documents.extend(file_docs)
                file_count += 1
                
                if file_count % 100 == 0:
                    logger.info(f"📄 Processed {file_count} files, {len(documents)} chunks so far...")
                    
            except Exception as e:
                logger.error(f"❌ Error processing file {file_path}: {e}")
                continue
        
        # Log ignore statistics
        if self.ignored_files['total_ignored'] > 0:
            logger.info(f"📊 Ignore Statistics:")
            logger.info(f"  📁 By directory: {self.ignored_files['by_directory']} files")
            logger.info(f"  📄 By pattern: {self.ignored_files['by_pattern']} files")
            logger.info(f"  🚫 By .gitignore: {self.ignored_files['by_gitignore']} files")
            logger.info(f"  📏 By size: {self.ignored_files['by_size']} files")
            logger.info(f"  📊 Total ignored: {self.ignored_files['total_ignored']} files")
        
        logger.info(f"✅ Codebase loading complete: {file_count} files, {len(documents)} chunks")
        return documents
    
    def _get_code_files(self, repo_path: str) -> List[Path]:
        """Get all code files in the repository."""
        code_files = []
        repo_path = Path(repo_path).resolve()
        
        for file_path in repo_path.rglob('*'):
            if file_path.is_file():
                # Check if file should be ignored
                if self._should_ignore_file(file_path, repo_path):
                    continue
                
                # Check if file has a code extension
                if file_path.suffix.lower() in self.code_extensions:
                    code_files.append(file_path)
        
        return code_files
    
    def _process_file(self, file_path: Path, repo_path: str) -> List[Document]:
        """Process a single file into document chunks."""
        try:
            # Read file content
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            if not content.strip():
                logger.debug(f"📄 Skipping empty file: {file_path.name}")
                return []
            
            # Get relative path from repo root - handle both absolute and relative paths
            try:
                relative_path = file_path.relative_to(Path(repo_path))
                filename = str(relative_path)
            except ValueError:
                # If file_path is absolute and repo_path is relative, or vice versa
                repo_path_abs = Path(repo_path).resolve()
                file_path_abs = file_path.resolve()
                try:
                    relative_path = file_path_abs.relative_to(repo_path_abs)
                    filename = str(relative_path)
                except ValueError:
                    # Fallback: use just the filename
                    filename = file_path.name
            
            # Determine language
            language = self._get_language_from_extension(file_path.suffix)
            
            logger.info(f"📄 Processing file: {filename} (Language: {language}, Size: {len(content)} chars)")
            
            # Choose chunking strategy
            if self.chunking_strategy == "ast":
                chunks = self._chunk_with_ast(content, filename, file_path.suffix)
            elif self.chunking_strategy == "semantic":
                chunks = self._chunk_with_semantic(content, filename, file_path.suffix)
            else:  # simple text-based
                chunks = self._chunk_with_fixed_size(content, filename, file_path.suffix)
            
            # Log detailed chunk information
            if chunks:
                logger.info(f"✅ Generated {len(chunks)} chunks for {filename}")
                for i, chunk in enumerate(chunks):
                    metadata = chunk.metadata
                    logger.info(f"  📦 Chunk {i+1}: {metadata.get('chunk_type', 'unknown')} "
                              f"(lines {metadata.get('start_line', '?')}-{metadata.get('end_line', '?')}, "
                              f"size: {len(chunk.page_content)} chars)")
                    logger.debug(f"    Content preview: {chunk.page_content[:100]}...")
            else:
                logger.warning(f"⚠️ No chunks generated for {filename}")
            
            return chunks
                
        except Exception as e:
            logger.error(f"❌ Error processing file {file_path}: {e}")
            return []
    
    def _chunk_with_ast(self, content: str, filename: str, file_extension: str) -> List[Document]:
        """
        Chunk using AST parsing, with a fallback to fixed-size chunking if no 
        chunks are produced.
        """
        try:
            chunks_with_metadata = self.ast_chunker.chunk_with_metadata(
                content, file_extension, filename
            )
            
            # --- MODIFICATION START ---
            # If the AST chunker successfully runs but finds no chunkable nodes,
            # it will return an empty list. We should handle this case.
            if not chunks_with_metadata:
                logger.warning(
                    f"⚠️ AST chunker returned no chunks for {filename}. "
                    f"Falling back to fixed-size chunking."
                )
                return self._chunk_with_fixed_size(content, filename, file_extension)
            # --- MODIFICATION END ---

            documents = []
            for chunk_data in chunks_with_metadata:
                doc = Document(
                    page_content=chunk_data['content'],
                    metadata=chunk_data['metadata']
                )
                # This logging is good for debugging, but you might want to 
                # change it to logger.debug for production to avoid overly verbose logs.
                logger.debug(f"Creating Document from chunk: {doc}") 
                documents.append(doc)
            return documents
            
        except Exception as e:
            logger.error(f"❌ AST chunking failed for {filename} with an exception: {e}")
            return self._chunk_with_fixed_size(content, filename, file_extension)
    
    def _chunk_with_semantic(self, content: str, filename: str, file_extension: str) -> List[Document]:
        """Chunk using semantic chunking (commented out as requested)."""
        # This would use semantic chunking if enabled
        # For now, fall back to fixed size
        return self._chunk_with_fixed_size(content, filename, file_extension)
    
    def _chunk_with_fixed_size(self, content: str, filename: str, file_extension: str) -> List[Document]:
        """Chunk using fixed-size chunking."""
        try:
            chunks = self.fixed_chunker.chunk(content)
            
            documents = []
            for i, chunk in enumerate(chunks):
                # Calculate line numbers for fixed-size chunks
                lines = content.split('\n')
                chunk_lines = chunk.split('\n')
                
                # Find start and end line numbers
                start_line = 1
                end_line = len(chunk_lines)
                
                # Try to find the actual line numbers in the original content
                for j, line in enumerate(lines):
                    if line.strip() == chunk_lines[0].strip():
                        start_line = j + 1
                        end_line = start_line + len(chunk_lines) - 1
                        break
                
                doc = Document(
                    page_content=chunk,
                    metadata={
                        'filename': filename,
                        'language': self._get_language_from_extension(file_extension),
                        'chunk_type': 'fixed_size',
                        'start_line': start_line,
                        'end_line': end_line,
                        'chunk_index': i,
                        'total_chunks': len(chunks),
                        'chunk_size': len(chunk),
                        'full_file_path': filename
                    }
                )
                documents.append(doc)
            
            return documents
            
        except Exception as e:
            logger.error(f"❌ Fixed-size chunking failed for {filename}: {e}")
            return []
    
    def _get_language_from_extension(self, extension: str) -> str:
        """Get programming language from file extension."""
        language_map = {
            '.py': 'python',
            '.js': 'javascript',
            '.jsx': 'javascript',
            '.ts': 'typescript',
            '.tsx': 'typescript',
            '.java': 'java',
            '.go': 'go',
            '.c': 'c',
            '.cpp': 'cpp',
            '.cc': 'cpp',
            '.cxx': 'cpp',
            '.h': 'c',
            '.hpp': 'cpp',
            '.rs': 'rust',
            '.rb': 'ruby',
            '.php': 'php',
            '.swift': 'swift',
            '.cs': 'csharp',
            '.kt': 'kotlin',
            '.scala': 'scala',
            '.r': 'r',
            '.m': 'objective-c',
            '.mm': 'objective-cpp',
            '.sh': 'bash',
            '.bash': 'bash',
            '.zsh': 'zsh',
            '.sql': 'sql',
            '.html': 'html',
            '.css': 'css',
            '.scss': 'scss',
            '.sass': 'sass',
            '.less': 'less',
            '.xml': 'xml',
            '.json': 'json',
            '.yaml': 'yaml',
            '.yml': 'yaml',
            '.toml': 'toml',
            '.ini': 'ini',
            '.cfg': 'ini',
            '.conf': 'ini',
            '.md': 'markdown',
            '.txt': 'text',
            '.rst': 'rst',
            '.tex': 'latex',
            '.dockerfile': 'dockerfile',
            '.dockerignore': 'text',
            '.gitignore': 'text'
        }
        
        return language_map.get(extension.lower(), 'unknown')
    
    def load_single_file(self, file_path: str, content: str) -> List[Document]:
        """
        Load and process a single file content.
        
        Args:
            file_path: Path to the file
            content: File content
            
        Returns:
            List of Document objects ready for vectorization
        """
        try:
            file_path = Path(file_path)
            filename = file_path.name
            file_extension = file_path.suffix
            
            if self.chunking_strategy == "ast":
                return self._chunk_with_ast(content, filename, file_extension)
            elif self.chunking_strategy == "semantic":
                return self._chunk_with_semantic(content, filename, file_extension)
            else:
                return self._chunk_with_fixed_size(content, filename, file_extension)
                
        except Exception as e:
            logger.error(f"❌ Error processing single file {file_path}: {e}")
            return []
