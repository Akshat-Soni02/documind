"""
AST-based code chunking using Tree-Sitter.
Extracts meaningful structures like functions, classes, and interfaces 
across multiple programming languages.
"""

import logging
from typing import List, Dict, Optional, Any
from tree_sitter import Language, Parser
import tree_sitter_python
import tree_sitter_javascript
import tree_sitter_typescript
import tree_sitter_java
import tree_sitter_go
import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_rust
import tree_sitter_ruby
import tree_sitter_php
import tree_sitter_swift

from packages.utils.language_utils import get_language_from_extension
from packages.enums import CodeStructureTypeEnum

logger = logging.getLogger('DocuMind_Server')


class ASTChunker:
    """
    Analyzes source code using Abstract Syntax Trees (AST) to generate
    meaningful code snippets with semantic context.
    """

    # Mapping of node types to our internal structure categories
    LANGUAGE_STRUCTURE_MAP = {
        'python': {
            'function_definition': CodeStructureTypeEnum.FUNCTIONS.value,
            'async_function_definition': CodeStructureTypeEnum.FUNCTIONS.value,
            'class_definition': CodeStructureTypeEnum.CLASSES.value,
            'import_statement': CodeStructureTypeEnum.IMPORTS.value,
            'import_from_statement': CodeStructureTypeEnum.IMPORTS.value,
            'comment': CodeStructureTypeEnum.COMMENTS.value,
            'module': CodeStructureTypeEnum.MODULES.value
        },
        'javascript': {
            'function_declaration': CodeStructureTypeEnum.FUNCTIONS.value,
            'function_expression': CodeStructureTypeEnum.FUNCTIONS.value,
            'arrow_function': CodeStructureTypeEnum.FUNCTIONS.value,
            'method_definition': CodeStructureTypeEnum.FUNCTIONS.value,
            'class_declaration': CodeStructureTypeEnum.CLASSES.value,
            'class_expression': CodeStructureTypeEnum.CLASSES.value,
            'import_statement': CodeStructureTypeEnum.IMPORTS.value,
            'export_statement': CodeStructureTypeEnum.IMPORTS.value,
            'comment': CodeStructureTypeEnum.COMMENTS.value,
            'program': CodeStructureTypeEnum.MODULES.value
        },
        'java': {
            'method_declaration': CodeStructureTypeEnum.FUNCTIONS.value,
            'constructor_declaration': CodeStructureTypeEnum.FUNCTIONS.value,
            'class_declaration': CodeStructureTypeEnum.CLASSES.value,
            'interface_declaration': CodeStructureTypeEnum.CLASSES.value,
            'enum_declaration': CodeStructureTypeEnum.CLASSES.value,
            'import_declaration': CodeStructureTypeEnum.IMPORTS.value,
            'comment': CodeStructureTypeEnum.COMMENTS.value,
            'program': CodeStructureTypeEnum.MODULES.value
        },
        'go': {
            'function_declaration': CodeStructureTypeEnum.FUNCTIONS.value,
            'method_declaration': CodeStructureTypeEnum.FUNCTIONS.value,
            'type_declaration': CodeStructureTypeEnum.CLASSES.value,
            'struct_type': CodeStructureTypeEnum.CLASSES.value,
            'interface_type': CodeStructureTypeEnum.CLASSES.value,
            'import_declaration': CodeStructureTypeEnum.IMPORTS.value,
            'comment': CodeStructureTypeEnum.COMMENTS.value,
            'source_file': CodeStructureTypeEnum.MODULES.value
        }
    }

    # Default structures to catch if language-specific map is missing
    DEFAULT_STRUCTURES = [
        'function_definition', 'class_definition', 'function_declaration', 
        'class_declaration', 'method_declaration', 'method_definition'
    ]

    def __init__(self):
        """Initializes all available Tree-Sitter parsers."""
        self.parsers = self._init_language_parsers()
        logger.info(f"ASTChunker initialized with {len(self.parsers)} parsers.")

    def _init_language_parsers(self) -> Dict[str, Parser]:
        """Loads and configures parsers for supported file extensions."""
        parsers = {}
        
        configs = [
            ('.py', tree_sitter_python, 'python'),
            ('.js', tree_sitter_javascript, 'javascript'),
            ('.jsx', tree_sitter_javascript, 'javascript'),
            ('.ts', tree_sitter_typescript, 'typescript'),
            ('.tsx', tree_sitter_typescript, 'typescript'),
            ('.java', tree_sitter_java, 'java'),
            ('.go', tree_sitter_go, 'go'),
            ('.c', tree_sitter_c, 'c'),
            ('.cpp', tree_sitter_cpp, 'cpp'),
            ('.cc', tree_sitter_cpp, 'cpp'),
            ('.cxx', tree_sitter_cpp, 'cpp'),
            ('.h', tree_sitter_c, 'c'),
            ('.hpp', tree_sitter_cpp, 'cpp'),
            ('.rs', tree_sitter_rust, 'rust'),
            ('.rb', tree_sitter_ruby, 'ruby'),
            ('.swift', tree_sitter_swift, 'swift'),
            ('.php', tree_sitter_php, 'php'),
        ]

        for ext, module, _ in configs:
            try:
                lang = self._get_ts_language(module, ext)
                if lang:
                    parsers[ext] = Parser(lang)
            except Exception as e:
                logger.warning(f"Failed to load parser for {ext}: {e}")
        
        return parsers

    def _get_ts_language(self, module: Any, ext: str) -> Optional[Language]:
        """Handles variations in tree-sitter module API structures."""
        if hasattr(module, 'language'):
            return Language(module.language())
        if hasattr(module, 'language_builder'):
            return Language(module.language_builder())
        if hasattr(module, 'language_typescript') and ext in ['.ts', '.tsx']:
            if ext == '.tsx':
                return Language(module.language_tsx())
            return Language(module.language_typescript())
        try:
            return Language(module())
        except (TypeError, Exception):
            return None

    def chunk_with_metadata(self, content: str, ext: str, filename: str) -> List[Dict]:
        """
        Public entry point: splits code into chunks with metadata (lines, type, etc).
        """
        if not content.strip():
            return []

        if ext in self.parsers:
            try:
                return self._process_ast_chunks(content, ext, filename)
            except Exception as e:
                logger.error(f"AST parsing failed for {filename}: {e}")
                
        return self._process_fallback_chunks(content, ext, filename)

    def _process_ast_chunks(self, content: str, ext: str, filename: str) -> List[Dict]:
        """Main AST processing logic."""
        parser = self.parsers[ext]
        tree = parser.parse(bytes(content, "utf8"))
        lang_name = get_language_from_extension(ext)
        
        # Get flattened list of meaningful structures
        structures = self._extract_ast_nodes(tree.root_node, content, lang_name)
        
        chunks = []
        for i, node in enumerate(structures):
            chunk_text = self._format_chunk_display(node, node['type'])
            chunks.append({
                'content': chunk_text,
                'metadata': self._create_metadata(node, filename, lang_name, i, len(structures))
            })
        
        return chunks

    def _extract_ast_nodes(self, root, content: str, language: str) -> List[Dict]:
        """DFS traversal to collect nodes matching our target code structures."""
        nodes = []
        lines = content.split('\n')
        
        # Determine targets based on language map or default list
        lang_targets = self.LANGUAGE_STRUCTURE_MAP.get(language, {})
        target_types = list(lang_targets.keys()) if lang_targets else self.DEFAULT_STRUCTURES

        def traverse(node):
            if node.type in target_types:
                s_line = node.start_point[0] + 1
                e_line = node.end_point[0] + 1
                text = '\n'.join(lines[s_line-1 : e_line])
                
                if text.strip():
                    nodes.append({
                        'type': lang_targets.get(node.type, node.type),
                        'text': text,
                        'start_line': s_line,
                        'end_line': e_line
                    })
            
            for child in node.children:
                traverse(child)

        traverse(root)
        return nodes

    def _process_fallback_chunks(self, content: str, ext: str, filename: str) -> List[Dict]:
        """Simple line-based chunking for unsupported or broken parsers."""
        lines = content.split('\n')
        chunks = []
        max_lines = 60
        lang = get_language_from_extension(ext)

        for i in range(0, len(lines), max_lines):
            chunk_lines = lines[i : i + max_lines]
            chunk_text = '\n'.join(chunk_lines)
            
            if not chunk_text.strip():
                continue

            s_line = i + 1
            e_line = i + len(chunk_lines)
            
            chunks.append({
                'content': f"// Fallback [{lang}] lines {s_line}-{e_line}\n{chunk_text}",
                'metadata': {
                    'filename': filename,
                    'language': lang,
                    'chunk_type': CodeStructureTypeEnum.FALLBACK.value,
                    'start_line': s_line,
                    'end_line': e_line,
                    'chunk_index': len(chunks)
                }
            })
            
        # Update total count
        total = len(chunks)
        for c in chunks:
            c['metadata']['total_chunks'] = total
            
        return chunks

    def _format_chunk_display(self, node: Dict, node_type: str) -> str:
        """Adds visual headers and trailers to code chunks for model clarity."""
        header = f"// {node_type.upper()}: Lines {node['start_line']}-{node['end_line']}\n"
        footer = f"\n// End of {node_type}"
        return f"{header}{node['text']}{footer}"

    def _create_metadata(self, node: Dict, filename: str, lang: str, idx: int, total: int) -> Dict:
        """Standardizes chunk metadata across all strategies."""
        return {
            'filename': filename,
            'language': lang,
            'chunk_type': node['type'],
            'start_line': node['start_line'],
            'end_line': node['end_line'],
            'chunk_index': idx,
            'total_chunks': total,
            'full_file_path': filename
        }
