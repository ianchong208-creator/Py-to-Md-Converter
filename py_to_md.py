"""
Python to Markdown Converter
Converts Python source code to structured markdown format optimized for LLM consumption.
"""

import ast
import os
import sys
import textwrap
from enum import Enum
from typing import List, Optional, Set, Dict, Tuple
import keyword
import builtins

__version__ = "2.2"


class ErrorType(Enum):
    """Types of errors that can be detected during parsing."""
    SYNTAX_ERROR = "SyntaxError"
    INDENTATION_ERROR = "IndentationError"
    OTHER_ERROR = "OtherError"


class PythonToMarkdownConverter:
    """Converts Python source code to structured markdown format."""

    def __init__(self, show_details: bool = False, highlight_errors: bool = True):
        """
        Initialize the converter.

        Args:
            show_details: Whether to show static analysis, token comparison, and
                          detailed overview
            highlight_errors: Whether to highlight and report syntax errors
        """
        self.show_details = show_details
        self.highlight_errors = highlight_errors

    def convert_file(self, file_path: str) -> str:
        """
        Convert a Python file to markdown.

        Args:
            file_path: Path to the Python file to convert

        Returns:
            Markdown formatted string
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            return self.convert_string(content, file_path)
        except FileNotFoundError:
            return f"# Error: File not found - {file_path}\n"
        except Exception as e:
            return f"# Error reading file: {str(e)}\n"

    def convert_string(self, content: str, filename: str = "<string>") -> str:
        """
        Convert Python source code string to markdown.

        Args:
            content: Python source code as string
            filename: Name of the file (for display purposes)

        Returns:
            Markdown formatted string
        """
        # Try to parse the code
        try:
            tree = ast.parse(content)
            has_errors = False
            error_info = None
        except IndentationError as e:
            # IndentationError is a subclass of SyntaxError, so it must be
            # caught first to be reported as its own error type.
            tree = None
            has_errors = True
            error_info = {
                'type': ErrorType.INDENTATION_ERROR,
                'message': str(e),
                'line': e.lineno,
                'text': e.text
            }
        except SyntaxError as e:
            tree = None
            has_errors = True
            error_info = {
                'type': ErrorType.SYNTAX_ERROR,
                'message': str(e),
                'line': e.lineno,
                'text': e.text
            }
        except Exception as e:
            tree = None
            has_errors = True
            error_info = {
                'type': ErrorType.OTHER_ERROR,
                'message': str(e),
                'line': getattr(e, 'lineno', None),
                'text': getattr(e, 'text', None)
            }

        # Start building markdown output
        markdown_lines = []

        # File header
        markdown_lines.append(f"# Python File Analysis: `{filename}`")
        markdown_lines.append("")

        if has_errors and self.highlight_errors and error_info:
            # Add metadata with error status
            lines_count = len(content.splitlines())
            size_bytes = len(content.encode('utf-8'))
            markdown_lines.append("## File Metadata")
            markdown_lines.append(f"- **Filename**: `{filename}`")
            markdown_lines.append(f"- **Size**: {size_bytes} bytes")
            markdown_lines.append(f"- **Lines**: {lines_count} lines")
            markdown_lines.append(f"- **Status**: Parsed with errors detected")
            markdown_lines.append("")
            markdown_lines.extend(self._format_error_analysis(error_info, content))
            return "\n".join(markdown_lines)

        if tree is None:
            # If we couldn't parse at all, just return what we have
            lines_count = len(content.splitlines())
            size_bytes = len(content.encode('utf-8'))
            markdown_lines.append("## File Metadata")
            markdown_lines.append(f"- **Filename**: `{filename}`")
            markdown_lines.append(f"- **Size**: {size_bytes} bytes")
            markdown_lines.append(f"- **Lines**: {lines_count} lines")
            markdown_lines.append(f"- **Status**: Failed to parse")
            markdown_lines.append("")
            return "\n".join(markdown_lines)

        # Analyze the AST
        source_lines = content.splitlines()
        analyzer = PythonASTAnalyzer(
            source_lines=source_lines,
            show_details=self.show_details,
            highlight_errors=self.highlight_errors
        )
        analyzer.visit(tree)

        # Extract module docstring
        module_docstring = ast.get_docstring(tree)

        # Overview section
        markdown_lines.extend(self._format_overview(
            analyzer, filename, content, module_docstring
        ))

        # File metadata
        lines_count = len(source_lines)
        size_bytes = len(content.encode('utf-8'))
        markdown_lines.append("## File Metadata")
        markdown_lines.append(f"- **Filename**: `{filename}`")
        markdown_lines.append(f"- **Size**: {size_bytes} bytes")
        markdown_lines.append(f"- **Lines**: {lines_count} lines")
        markdown_lines.append(f"- **Status**: Successfully parsed")
        markdown_lines.append("")

        # Static analysis (when show_details is enabled)
        if self.show_details:
            markdown_lines.extend(self._format_static_analysis(analyzer))

        # Import statements
        markdown_lines.extend(self._format_imports(analyzer.imports))

        # Global constants and variables
        markdown_lines.extend(self._format_globals(analyzer.constants, analyzer.variables))

        # Class definitions (with method bodies)
        markdown_lines.extend(self._format_classes(analyzer.classes))

        # Function definitions (with bodies)
        markdown_lines.extend(self._format_functions(analyzer.functions))

        # Code structure summary
        markdown_lines.extend(self._format_summary(
            len(analyzer.classes),
            len(analyzer.top_level_functions),
            len(analyzer.nested_functions),
            sum(len(c.get('methods', [])) for c in analyzer.classes),
            len(analyzer.imports['Standard Library']) +
            len(analyzer.imports['Third-Party Packages']) +
            len(analyzer.imports['Local Modules']),
            len(analyzer.constants),
            len(analyzer.variables)
        ))

        # Token comparison (when show_details is enabled)
        markdown_output = "\n".join(markdown_lines)
        if self.show_details:
            token_lines = self._format_token_comparison(content, markdown_output)
            markdown_output += "\n" + "\n".join(token_lines)

        return markdown_output

    def _format_overview(self, analyzer, filename: str, content: str,
                         module_docstring: Optional[str]) -> List[str]:
        """Format the overview section."""
        lines = ["## Overview"]

        if module_docstring:
            # Use first line of docstring as description
            first_line = module_docstring.strip().split('\n')[0]
            lines.append(f"**{first_line}**")
            lines.append("")

        # Entry point detection
        has_main_func = any(f['name'] == 'main'
                            for f in analyzer.top_level_functions)
        has_name_guard = '__name__' in analyzer.used_names
        if has_main_func and has_name_guard:
            lines.append("- **Entry point**: `main()` (guarded by "
                         "`if __name__ == \"__main__\"`)")
        elif has_main_func:
            lines.append("- **Entry point**: `main()`")

        # Inventory — only top-level functions, so the counts here match
        # the headline metrics in the summary.
        class_names = [c['name'] for c in analyzer.classes]
        func_names = [f['name'] for f in analyzer.top_level_functions]

        if class_names:
            formatted = ', '.join(f'`{c}`' for c in class_names)
            lines.append(f"- **Classes**: {formatted}")
        if func_names:
            formatted = ', '.join(f'`{f}`' for f in func_names)
            lines.append(f"- **Functions**: {formatted}")
        if analyzer.nested_functions:
            lines.append(f"- **Nested Functions**: "
                         f"{len(analyzer.nested_functions)}")

        # Dependencies summary
        all_imports = set()
        for category, imp_set in analyzer.imports.items():
            all_imports.update(imp_set)
        if all_imports:
            formatted = ', '.join(f'`{i}`' for i in sorted(all_imports))
            lines.append(f"- **Dependencies**: {formatted}")

        lines.append("")
        return lines

    def _format_imports(self, imports: Dict[str, Set[str]]) -> List[str]:
        """Format import statements section."""
        lines = ["## Import Statements"]

        has_imports = False
        for category, imp_list in imports.items():
            if imp_list:
                has_imports = True
                lines.append(f"- **{category}**:")
                for imp in sorted(imp_list):
                    lines.append(f"  - `{imp}`")

        if not has_imports:
            lines.append("*No imports found*")

        lines.append("")
        return lines

    def _format_globals(self, constants: Dict[str, str],
                        variables: Dict[str, str]) -> List[str]:
        """Format global constants and variables section."""
        lines = ["## Global Constants & Variables"]

        has_globals = False

        if constants:
            has_globals = True
            lines.append("- **Constants**:")
            for name, value in sorted(constants.items()):
                lines.append(f"  - `{name}` = `{value}`")

        if variables:
            has_globals = True
            lines.append("- **Variables**:")
            for name, value in sorted(variables.items()):
                lines.append(f"  - `{name}` = `{value}`")

        if not has_globals:
            lines.append("*No constants or variables found*")

        lines.append("")
        return lines

    def _format_classes(self, classes: List[Dict]) -> List[str]:
        """Format class definitions section with method bodies."""
        if not classes:
            return ["## Class Definitions", "*No classes found*", ""]

        lines = ["## Class Definitions"]
        for cls in classes:
            # Class header with inheritance
            inheritance = cls.get('inheritance', '')
            lines.append(f"### `class {cls['name']}{inheritance}`")

            # Docstring
            if cls.get('docstring'):
                lines.append(f"**Description**: {cls['docstring']}")
                lines.append("")

            # Decorators
            if cls.get('decorators'):
                formatted = ', '.join(f'`@{d}`' for d in cls['decorators'])
                lines.append(f"**Decorators**: {formatted}")
                lines.append("")

            # Fields / class attributes
            if cls.get('fields'):
                lines.append("**Fields**:")
                lines.append("")
                for field in cls['fields']:
                    parts = [f"`{field['name']}`"]
                    if field.get('annotation'):
                        parts.append(f": `{field['annotation']}`")
                    if field.get('default') is not None:
                        parts.append(f" = `{field['default']}`")
                    lines.append("- " + "".join(parts))
                lines.append("")

            if cls.get('methods'):
                lines.append("**Methods**:")
                lines.append("")
                for method in cls['methods']:
                    sig = self._format_signature(
                        method['args'], method.get('returns')
                    )
                    async_prefix = "async " if method.get('is_async') else ""
                    decorators = ""
                    if method.get('decorators'):
                        decorators = (" "
                                      + " ".join(f"`@{d}`"
                                                 for d in method['decorators']))
                    lines.append(
                        f"#### `{async_prefix}{method['name']}{sig}`{decorators}"
                    )

                    if method.get('docstring'):
                        first_line = method['docstring'].split('\n')[0]
                        lines.append(f"*{first_line}*")
                        lines.append("")

                    # Method body
                    if method.get('body') and method['body'] != 'pass':
                        lines.append("```python")
                        lines.append(method['body'])
                        lines.append("```")
                    lines.append("")
            else:
                lines.append("**Methods**: *None*")
                lines.append("")

        # Remove extra blank line at end and add one
        if lines[-1] == "":
            lines.pop()
        lines.append("")
        return lines

    def _format_functions(self, functions: List[Dict]) -> List[str]:
        """Format function definitions section with bodies."""
        if not functions:
            return ["## Function Definitions", "*No functions found*", ""]

        lines = ["## Function Definitions"]
        for func in functions:
            sig = self._format_signature(func['args'], func.get('returns'))
            async_prefix = "async " if func.get('is_async') else ""
            decorators = ""
            if func.get('decorators'):
                decorators = (" "
                              + " ".join(f"`@{d}`" for d in func['decorators']))

            # Nested functions are rendered one heading level deeper so the
            # parent/child relationship is visible.
            nested_in = func.get('nested_in')
            heading = "####" if nested_in else "###"
            lines.append(
                f"{heading} `{async_prefix}{func['name']}{sig}`{decorators}"
            )

            # Mark functions that are defined inside another function
            if nested_in:
                lines.append(f"*(nested in `{nested_in}`)*")
                lines.append("")

            if func.get('docstring'):
                lines.append(f"*{func['docstring']}*")
                lines.append("")

            # Function body. A nested function's body is already shown
            # verbatim inside its parent's code block, so repeating it here
            # would duplicate the same code for no extra information.
            if nested_in:
                lines.append("*Body shown in the enclosing function above.*")
            elif func.get('body') and func['body'] != 'pass':
                lines.append("```python")
                lines.append(func['body'])
                lines.append("```")
            lines.append("")

        return lines

    def _format_static_analysis(self, analyzer) -> List[str]:
        """Format static analysis findings."""
        lines = ["## Static Analysis"]

        findings = []

        # Unused imports
        unused_imports = analyzer.get_unused_imports()
        for imp in unused_imports:
            findings.append(f"⚠️ `{imp}` is imported but never used within this file")

        # Unused variables
        unused_vars = analyzer.get_unused_variables()
        for var in unused_vars:
            findings.append(
                f"⚠️ `{var}` is defined but never used within this file"
            )

        # Missing type annotations
        missing_annotations = analyzer.get_missing_annotations()
        for name, missing in missing_annotations:
            if missing == 'return':
                findings.append(
                    f"💡 `{name}()` is missing a return type annotation"
                )
            else:
                findings.append(
                    f"💡 `{name}()` parameter `{missing}` is missing "
                    f"a type annotation"
                )

        # Missing docstrings
        missing_docs = analyzer.get_missing_docstrings()
        for name, kind in missing_docs:
            findings.append(f"📝 {kind} `{name}` is missing a docstring")

        if findings:
            for finding in findings:
                lines.append(f"- {finding}")
        else:
            lines.append("✅ No issues found")

        lines.append("")
        return lines

    def _format_summary(self, class_count: int, func_count: int,
                        nested_func_count: int, method_count: int,
                        import_count: int, const_count: int,
                        var_count: int) -> List[str]:
        """Format code structure summary section."""
        lines = [
            "## Code Structure Summary",
            f"- **Classes**: {class_count}",
            f"- **Top-level Functions**: {func_count}",
            f"- **Nested Functions**: {nested_func_count}",
            f"- **Methods**: {method_count}",
            f"- **Imports**: {import_count}",
            f"- **Constants**: {const_count}",
            f"- **Variables**: {var_count}",
            ""
        ]
        return lines

    def _format_token_comparison(self, original: str, markdown: str) -> List[str]:
        """Format token efficiency comparison section."""
        original_tokens = self._estimate_tokens(original)
        markdown_tokens = self._estimate_tokens(markdown)

        if original_tokens > 0:
            if markdown_tokens <= original_tokens:
                savings_pct = (
                    (original_tokens - markdown_tokens) / original_tokens
                ) * 100
                comparison = f"~{savings_pct:.0f}% fewer tokens"
            else:
                overhead_pct = (
                    (markdown_tokens - original_tokens) / original_tokens
                ) * 100
                comparison = (
                    f"~{overhead_pct:.0f}% more tokens (includes structural "
                    f"metadata and analysis)"
                )
        else:
            comparison = "N/A"

        lines = [
            "## Token Efficiency",
            f"- **Original Python file**: ~{original_tokens} tokens "
            f"({len(original.encode('utf-8'))} bytes)",
            f"- **This markdown**: ~{markdown_tokens} tokens "
            f"({len(markdown.encode('utf-8'))} bytes)",
            f"- **Comparison**: {comparison}",
            f"- **Added value**: Structured metadata, type annotations, "
            f"code organization, and static analysis included",
            ""
        ]
        return lines

    def _format_error_analysis(self, error_info: dict, content: str) -> List[str]:
        """Format syntax error analysis section."""
        lines = []

        error_type = error_info['type'].value
        message = error_info['message']
        line_num = error_info['line']

        lines.extend([
            "## Syntax Analysis",
            f"### ⚠️ {error_type} Detected",
            f"- **Message**: `{message}`",
            f"- **Line**: {line_num}"
        ])

        if line_num is not None:
            # Show context around the error
            content_lines = content.splitlines()
            start_line = max(0, line_num - 3)  # Show 2 lines before
            end_line = min(len(content_lines), line_num + 2)  # Show 2 lines after

            lines.append("- **Context**:")
            lines.append("  ```")
            for i in range(start_line, end_line):
                line_num_actual = i + 1
                marker = ">>> " if line_num_actual == line_num else "    "
                lines.append(
                    f"  {marker}{line_num_actual:3}: {content_lines[i]}"
                )
            lines.append("  ```")

        lines.extend([
            "- **Suggested Fix**: Check for missing punctuation, mismatched "
            "brackets, or incorrect indentation",
            ""
        ])

        return lines

    def _format_signature(self, args: List, returns: Optional[str]) -> str:
        """Format a function signature with type annotations and defaults."""
        if args:
            arg_parts = []
            for arg in args:
                if isinstance(arg, dict):
                    name = arg['name']
                    if arg.get('marker'):
                        # Positional-only `/` or keyword-only `*` separator
                        arg_parts.append(name)
                        continue
                    annotation = arg.get('annotation')
                    default = arg.get('default')
                    if annotation:
                        part = f"{name}: {annotation}"
                    else:
                        part = name
                    if default is not None:
                        part += f" = {default}"
                    arg_parts.append(part)
                else:
                    # Backward compatibility with plain string args
                    arg_parts.append(str(arg))
            args_str = ", ".join(arg_parts)
        else:
            args_str = ""

        returns_str = f" -> {returns}" if returns else ""
        return f"({args_str}){returns_str}"

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count using a simple heuristic.

        Rough approximation: ~1 token per 4 characters for English/code.
        This is a simplification but sufficient for comparison purposes.
        """
        if not text:
            return 0
        return max(1, len(text) // 4)


class PythonASTAnalyzer(ast.NodeVisitor):
    """AST visitor to extract information from Python code."""

    # Comprehensive standard library module list
    STDLIB_MODULES = {
        'abc', 'aifc', 'argparse', 'array', 'ast', 'asyncio', 'atexit',
        'base64', 'bdb', 'binascii', 'binhex', 'bisect', 'builtins',
        'bz2', 'calendar', 'cgi', 'cgitb', 'chunk', 'cmath', 'cmd',
        'code', 'codecs', 'codeop', 'collections', 'colorsys', 'compileall',
        'concurrent', 'configparser', 'contextlib', 'contextvars', 'copy',
        'copyreg', 'cProfile', 'crypt', 'csv', 'ctypes', 'curses',
        'dataclasses', 'datetime', 'dbm', 'decimal', 'difflib', 'dis',
        'distutils', 'doctest', 'email', 'encodings', 'enum', 'errno',
        'faulthandler', 'fcntl', 'filecmp', 'fileinput', 'fnmatch',
        'fractions', 'ftplib', 'functools', 'gc', 'getopt', 'getpass',
        'gettext', 'glob', 'graphlib', 'grp', 'gzip', 'hashlib', 'heapq',
        'hmac', 'html', 'http', 'idlelib', 'imaplib', 'imghdr', 'imp',
        'importlib', 'inspect', 'io', 'ipaddress', 'itertools', 'json',
        'keyword', 'lib2to3', 'linecache', 'locale', 'logging', 'lzma',
        'mailbox', 'mailcap', 'marshal', 'math', 'mimetypes', 'mmap',
        'modulefinder', 'multiprocessing', 'netrc', 'nis', 'nntplib',
        'numbers', 'operator', 'optparse', 'os', 'ossaudiodev',
        'pathlib', 'pdb', 'pickle', 'pickletools', 'pipes', 'pkgutil',
        'platform', 'plistlib', 'poplib', 'posix', 'posixpath', 'pprint',
        'profile', 'pstats', 'pty', 'pwd', 'py_compile', 'pyclbr',
        'pydoc', 'queue', 'quopri', 'random', 're', 'readline', 'reprlib',
        'resource', 'rlcompleter', 'runpy', 'sched', 'secrets', 'select',
        'selectors', 'shelve', 'shlex', 'shutil', 'signal', 'site',
        'smtpd', 'smtplib', 'sndhdr', 'socket', 'socketserver', 'sqlite3',
        'ssl', 'stat', 'statistics', 'string', 'stringprep', 'struct',
        'subprocess', 'sunau', 'symtable', 'sys', 'sysconfig', 'syslog',
        'tabnanny', 'tarfile', 'telnetlib', 'tempfile', 'termios', 'test',
        'textwrap', 'threading', 'time', 'timeit', 'tkinter', 'token',
        'tokenize', 'tomllib', 'trace', 'traceback', 'tracemalloc',
        'tty', 'turtle', 'turtledemo', 'types', 'typing', 'unicodedata',
        'unittest', 'urllib', 'uu', 'uuid', 'venv', 'warnings', 'wave',
        'weakref', 'webbrowser', 'winreg', 'winsound', 'wsgiref',
        'xdrlib', 'xml', 'xmlrpc', 'zipapp', 'zipfile', 'zipimport',
        'zlib', 'zoneinfo',
        # Underscore-prefixed internals
        '_thread', '__future__',
    }

    def __init__(self, source_lines: List[str], show_details: bool = False,
                 highlight_errors: bool = True):
        self.source_lines = source_lines
        self.show_details = show_details
        self.highlight_errors = highlight_errors

        # Built-in functions and types
        self.builtins = set(dir(builtins))

        # Keywords
        self.keywords = set(keyword.kwlist)

        # Storage for extracted information
        self.imports = {
            'Standard Library': set(),
            'Third-Party Packages': set(),
            'Local Modules': set()
        }
        self.imported_names = {}   # {local_name: module_name} for unused detection
        self.constants = {}        # UPPER_CASE variables
        self.variables = {}        # other variables
        self.classes = []          # class definitions
        self.functions = []        # all function definitions (top-level + nested)
        self.top_level_functions = []  # functions defined at module scope
        self.nested_functions = []     # functions defined inside another function
        self.used_names = set()    # all Name node references in the code

        # Track current context
        self.current_class = None
        # Stack of enclosing function display labels, used to mark nested
        # functions with the function they are defined in.
        self.function_stack = []

        # Track parent nodes for module-level assignment detection
        self.parent_map = {}

    def visit(self, node):
        """Visit a node and set up parent tracking."""
        for child in ast.iter_child_nodes(node):
            self.parent_map[child] = node
        super().visit(node)

    def visit_Name(self, node):
        """Track name *references* for unused detection.

        Only Load-context names count as "used". An assignment target is a
        Store, so a variable that is defined but never read is correctly
        reported as unused instead of counting itself as a use.
        """
        if isinstance(node.ctx, ast.Load):
            self.used_names.add(node.id)
        self.generic_visit(node)

    def visit_Import(self, node):
        """Handle import statements."""
        for alias in node.names:
            module_name = alias.name.split('.')[0]  # Get top-level module
            local_name = alias.asname if alias.asname else alias.name.split('.')[0]
            self._categorize_import(module_name)
            self.imported_names[local_name] = module_name
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        """Handle from ... import ... statements."""
        module = node.module or ""
        if module:
            module_name = module.split('.')[0]  # Get top-level module
            self._categorize_import(module_name)
        for alias in node.names:
            local_name = alias.asname if alias.asname else alias.name
            self.imported_names[local_name] = (
                f"{module}.{alias.name}" if module else alias.name
            )
        self.generic_visit(node)

    def _categorize_import(self, module_name: str):
        """Categorize an import as stdlib, third-party, or local."""
        if module_name in self.STDLIB_MODULES:
            self.imports['Standard Library'].add(module_name)
        elif module_name in self.builtins or module_name in self.keywords:
            # Built-in or keyword, treat as stdlib
            self.imports['Standard Library'].add(module_name)
        else:
            # Check against known third-party packages
            known_third_party = {
                'django', 'flask', 'numpy', 'pandas', 'requests',
                'matplotlib', 'scipy', 'sklearn', 'tensorflow',
                'torch', 'keras', 'bs4', 'lxml', 'pytest', 'pip',
                'setuptools', 'wheel', 'poetry', 'black', 'mypy',
                'pylint', 'flake8', 'isort', 'pydantic', 'fastapi',
                'starlette', 'uvicorn', 'celery', 'redis', 'sqlalchemy',
                'alembic', 'boto3', 'botocore', 'docker', 'yaml',
                'toml', 'click', 'rich', 'httpx', 'aiohttp',
                'PIL', 'cv2', 'tqdm', 'regex', 'attr', 'attrs',
                'streamlit', 'gradio', 'transformers', 'huggingface_hub',
                'openai', 'anthropic', 'langchain', 'tiktoken',
                'pyinstaller', 'tkinterdnd2', 'customtkinter',
            }
            if module_name in known_third_party:
                self.imports['Third-Party Packages'].add(module_name)
            else:
                # Assume local module if we can't categorize it
                self.imports['Local Modules'].add(module_name)

    def visit_Assign(self, node):
        """Handle assignment statements (module-level only)."""
        parent = self.parent_map.get(node)
        if isinstance(parent, ast.Module):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    var_name = target.id
                    value = self._get_value_repr(node.value)
                    if var_name.isupper() and len(var_name) > 1:
                        # Likely a constant
                        self.constants[var_name] = value
                    else:
                        # Regular variable
                        self.variables[var_name] = value
        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        """Handle annotated assignments such as `MAX: int = 5`."""
        parent = self.parent_map.get(node)
        if isinstance(parent, ast.Module) and isinstance(node.target, ast.Name):
            var_name = node.target.id
            value = (self._get_value_repr(node.value)
                     if node.value is not None else None)
            if var_name.isupper() and len(var_name) > 1:
                self.constants[var_name] = value
            else:
                self.variables[var_name] = value
        self.generic_visit(node)

    def visit_AugAssign(self, node):
        """Handle augmented assignments such as `count += 1`."""
        parent = self.parent_map.get(node)
        if isinstance(parent, ast.Module) and isinstance(node.target, ast.Name):
            var_name = node.target.id
            value = self._get_value_repr(node.value)
            if var_name.isupper() and len(var_name) > 1:
                self.constants[var_name] = value
            else:
                self.variables[var_name] = value

        # An augmented assignment reads the previous value, so treat the
        # target as a use to avoid a false "unused variable" report.
        if isinstance(node.target, ast.Name):
            self.used_names.add(node.target.id)

        self.generic_visit(node)

    def _handle_function_def(self, node, is_async: bool = False):
        """Handle function/async function definitions."""
        func_info = self._extract_function_info(node)
        func_info['is_async'] = is_async

        if self.function_stack:
            # Defined inside another function: a nested function. It is
            # reported in the Function Definitions section but marked with
            # the function it is nested in — even when the enclosing
            # function is a method, a nested function is not a method.
            parent_label = self.function_stack[-1]
            func_info['nested_in'] = parent_label
            func_info['qualified_name'] = f"{parent_label}.{func_info['name']}"
            self.functions.append(func_info)
            self.nested_functions.append(func_info)
            # Deeper nesting extends the path, so a function nested two
            # levels down reads `outer.middle.inner`.
            label = func_info['qualified_name']
        elif self.current_class is not None:
            # It's a method
            if 'methods' not in self.current_class:
                self.current_class['methods'] = []
            self.current_class['methods'].append(func_info)
            label = f"{self.current_class['name']}.{func_info['name']}"
            func_info['qualified_name'] = label
        else:
            # It's a standalone function
            self.functions.append(func_info)
            self.top_level_functions.append(func_info)
            label = func_info['name']
            func_info['qualified_name'] = func_info['name']

        # Process the body so nested definitions are discovered, keeping
        # track of the enclosing function.
        self.function_stack.append(label)
        try:
            self.generic_visit(node)
        finally:
            self.function_stack.pop()

    def visit_FunctionDef(self, node):
        """Handle function definitions."""
        self._handle_function_def(node, is_async=False)

    def visit_AsyncFunctionDef(self, node):
        """Handle async function definitions."""
        self._handle_function_def(node, is_async=True)

    def visit_ClassDef(self, node):
        """Handle class definitions."""
        class_info = self._extract_class_info(node)

        # Save current context
        prev_class = self.current_class
        self.current_class = class_info

        # Process the class body
        self.generic_visit(node)

        # Restore context
        self.current_class = prev_class

        # Add to classes list
        self.classes.append(class_info)

    def _extract_function_info(self, node) -> dict:
        """Extract information from a function definition."""
        # Get function name
        name = node.name

        # Get arguments with type annotations and default values.
        # Covers positional-only, positional, *args, keyword-only and
        # **kwargs, in signature order.
        args = []

        def _annotation_of(arg):
            if arg.annotation:
                try:
                    return ast.unparse(arg.annotation)
                except Exception:
                    return None
            return None

        def _default_of(default_node):
            if default_node is None:
                return None
            return self._get_value_repr(default_node)

        def _add_arg(arg, default_node=None, prefix=''):
            args.append({
                'name': f'{prefix}{arg.arg}',
                'annotation': _annotation_of(arg),
                'default': _default_of(default_node)
            })

        # Positional defaults are stored as a flat list aligned with the
        # *tail* of the positional parameters.
        positional = list(node.args.posonlyargs) + list(node.args.args)
        defaults = list(node.args.defaults)
        default_offset = len(positional) - len(defaults)
        positional_defaults = {}
        for i, default_node in enumerate(defaults):
            positional_defaults[default_offset + i] = default_node

        # Positional-only parameters, followed by the `/` marker
        for i, arg in enumerate(node.args.posonlyargs):
            _add_arg(arg, positional_defaults.get(i))
        if node.args.posonlyargs:
            args.append({'name': '/', 'annotation': None, 'default': None,
                         'marker': True})

        # Regular positional parameters
        for i, arg in enumerate(node.args.args, start=len(node.args.posonlyargs)):
            _add_arg(arg, positional_defaults.get(i))

        # *args
        if node.args.vararg:
            _add_arg(node.args.vararg, prefix='*')

        # Keyword-only parameters — preceded by `*` when there is no *args
        if node.args.kwonlyargs and not node.args.vararg:
            args.append({'name': '*', 'annotation': None, 'default': None,
                         'marker': True})
        for arg, default_node in zip(node.args.kwonlyargs,
                                     node.args.kw_defaults):
            _add_arg(arg, default_node)

        # **kwargs
        if node.args.kwarg:
            _add_arg(node.args.kwarg, prefix='**')

        # Get return type annotation
        returns = None
        if node.returns:
            try:
                returns = ast.unparse(node.returns)
            except Exception:
                returns = None

        # Get decorators
        decorators = []
        for decorator in node.decorator_list:
            try:
                decorators.append(ast.unparse(decorator))
            except Exception:
                decorators.append('?')

        # Get docstring
        docstring = ast.get_docstring(node)

        # Get body source code
        body = self._extract_body_source(node)

        return {
            'name': name,
            'args': args,
            'returns': returns,
            'decorators': decorators,
            'docstring': docstring,
            'body': body,
            'is_async': False,  # Will be set by _handle_function_def
        }

    def _extract_class_info(self, node) -> dict:
        """Extract information from a class definition."""
        # Get class name
        name = node.name

        # Get inheritance
        inheritance = ""
        if node.bases:
            base_names = []
            for base in node.bases:
                try:
                    base_names.append(ast.unparse(base))
                except Exception:
                    base_names.append('?')
            if base_names:
                inheritance = f"({', '.join(base_names)})"

        # Get decorators
        decorators = []
        for decorator in node.decorator_list:
            try:
                decorators.append(ast.unparse(decorator))
            except Exception:
                decorators.append('?')

        # Get docstring
        docstring = ast.get_docstring(node)

        return {
            'name': name,
            'inheritance': inheritance,
            'decorators': decorators,
            'docstring': docstring,
            'fields': self._extract_class_fields(node),
            'methods': []  # Will be populated as we visit methods
        }

    def _extract_class_fields(self, node) -> List[Dict]:
        """Extract class-level fields and attributes.

        Covers annotated fields (dataclass fields, `x: int = 5`) as well as
        plain class attributes (`MAX = 10`). Only direct class-body
        statements are considered — attributes assigned inside `__init__`
        belong to the instance, not the class.
        """
        fields = []

        for stmt in node.body:
            if isinstance(stmt, ast.AnnAssign):
                if not isinstance(stmt.target, ast.Name):
                    continue
                annotation = None
                if stmt.annotation:
                    try:
                        annotation = ast.unparse(stmt.annotation)
                    except Exception:
                        annotation = None
                default = None
                if stmt.value is not None:
                    default = self._get_value_repr(stmt.value)
                fields.append({
                    'name': stmt.target.id,
                    'annotation': annotation,
                    'default': default
                })
            elif isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    if isinstance(target, ast.Name):
                        fields.append({
                            'name': target.id,
                            'annotation': None,
                            'default': self._get_value_repr(stmt.value)
                        })

        return fields

    def _extract_body_source(self, node) -> str:
        """Extract function body source code, excluding the docstring."""
        if not node.body:
            return "pass"

        body_nodes = list(node.body)

        # Check if first node is a docstring
        has_docstring = (
            body_nodes
            and isinstance(body_nodes[0], ast.Expr)
            and isinstance(body_nodes[0].value, ast.Constant)
            and isinstance(body_nodes[0].value.value, str)
        )

        if has_docstring:
            remaining = body_nodes[1:]
        else:
            remaining = body_nodes

        if not remaining:
            return "pass"

        start_line = remaining[0].lineno
        end_line = remaining[-1].end_lineno

        if end_line is None:
            end_line = start_line

        # Check if body is on the same line as def (single-line function)
        if start_line == node.lineno:
            # Single-line function body — use ast.unparse for clean output
            try:
                parts = [ast.unparse(stmt) for stmt in remaining]
                return '; '.join(parts)
            except Exception:
                return "<could not extract body>"

        # Multi-line body — extract from source for original formatting
        body_lines = self.source_lines[start_line - 1:end_line]
        return textwrap.dedent('\n'.join(body_lines)).strip()

    def _get_value_repr(self, node) -> str:
        """Get a string representation of an AST value node."""
        try:
            return ast.unparse(node)
        except Exception:
            return "<complex expression>"

    # --- Static Analysis Methods ---

    def get_unused_imports(self) -> List[str]:
        """Find imports that are never referenced within this file."""
        unused = []
        for local_name, module in self.imported_names.items():
            # Skip __future__ imports and star imports
            if local_name.startswith('__') or local_name == '*':
                continue
            if local_name not in self.used_names:
                unused.append(local_name)
        return sorted(unused)

    def get_unused_variables(self) -> List[str]:
        """Find module-level variables that are never referenced within this file."""
        unused = []
        for var_name in self.variables:
            # Convention: underscore prefix means intentionally unused
            if var_name.startswith('_'):
                continue
            if var_name not in self.used_names:
                unused.append(var_name)
        return sorted(unused)

    def get_missing_annotations(self) -> List[Tuple[str, str]]:
        """Find functions/methods missing type annotations."""
        missing = []

        for func in self.functions:
            name = func.get('qualified_name', func['name'])
            # Skip dunder methods for annotation checks
            if func['name'].startswith('__') and func['name'].endswith('__'):
                continue

            # Check return type
            if not func.get('returns'):
                missing.append((name, 'return'))

            # Check arg annotations (skip 'self' and 'cls')
            for arg in func.get('args', []):
                arg_name = arg['name']
                if arg_name in ('self', 'cls'):
                    continue
                # *args / **kwargs are variadic by design — not annotating
                # them is a style choice, not a missing annotation.
                if arg_name.startswith('*'):
                    continue
                if not arg.get('annotation'):
                    missing.append((name, arg_name))

        for cls in self.classes:
            for method in cls.get('methods', []):
                name = f"{cls['name']}.{method['name']}"
                if method['name'].startswith('__') and \
                        method['name'].endswith('__'):
                    continue

                if not method.get('returns'):
                    missing.append((name, 'return'))

                for arg in method.get('args', []):
                    arg_name = arg['name']
                    if arg_name in ('self', 'cls'):
                        continue
                    if arg_name.startswith('*'):
                        continue
                    if not arg.get('annotation'):
                        missing.append((name, arg_name))

        return missing

    def get_missing_docstrings(self) -> List[Tuple[str, str]]:
        """Find functions and classes missing docstrings."""
        missing = []

        for func in self.functions:
            if not func.get('docstring') and not func['name'].startswith('_'):
                name = func.get('qualified_name', func['name'])
                kind = 'Nested function' if func.get('nested_in') else 'Function'
                missing.append((name, kind))

        for cls in self.classes:
            if not cls.get('docstring'):
                missing.append((cls['name'], 'Class'))
            for method in cls.get('methods', []):
                if (not method.get('docstring')
                        and not method['name'].startswith('_')):
                    missing.append(
                        (f"{cls['name']}.{method['name']}", 'Method')
                    )

        return missing


# ---------------------------------------------------------------------------
# GUI Application (v2.0)
# ---------------------------------------------------------------------------

class PythonToMarkdownGUI:
    """Main GUI application class for Python to Markdown Converter."""

    def __init__(self, root):
        self.root = root
        self.root.title(f"Python to Markdown Converter v{__version__}")
        self.root.geometry("900x750")
        self.root.minsize(750, 650)

        # Try to import tkinter modules
        import tkinter.scrolledtext as scrolledtext
        self.scrolledtext = scrolledtext

        # Variables
        self.input_file_path = tk.StringVar()
        self.verbose_mode = tk.BooleanVar(value=False)
        self.highlight_errors = tk.BooleanVar(value=True)
        self.is_converting = False

        # Setup the GUI
        self._setup_gui()

        # Register drag and drop if available
        if TKDND_AVAILABLE and DND_FILES:
            self.drop_area.drop_target_register(DND_FILES)
            self.drop_area.dnd_bind('<<Drop>>', self._on_drop)
            self._update_drop_text("🐍 Drag a Python file here\nor click Browse")
        else:
            self._update_drop_text("Drag & drop not available\nClick Browse to select a file")

    def _setup_gui(self):
        """Build the GUI layout."""
        from tkinter import ttk

        # Style
        style = ttk.Style()
        try:
            style.theme_use('clam')
        except Exception:
            pass

        # Main frame
        main_frame = ttk.Frame(self.root, padding="12")
        main_frame.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(8, weight=1)  # Output area gets stretch

        # Title
        title = ttk.Label(main_frame,
                          text=f"Python to Markdown Converter v{__version__}",
                          font=("Arial", 16, "bold"))
        title.grid(row=0, column=0, columnspan=3, pady=(0, 4))

        subtitle = ttk.Label(main_frame,
                             text="Convert Python code to structured markdown for LLM review",
                             font=("Arial", 9))
        subtitle.grid(row=1, column=0, columnspan=3, pady=(0, 12))

        # --- Input file row ---
        ttk.Label(main_frame, text="Python File:").grid(
            row=2, column=0, sticky="w", pady=5)

        input_frame = ttk.Frame(main_frame)
        input_frame.grid(row=2, column=1, columnspan=2, sticky="ew", pady=5)
        input_frame.columnconfigure(0, weight=1)

        self.input_entry = ttk.Entry(input_frame, textvariable=self.input_file_path,
                                     font=("Arial", 10))
        self.input_entry.grid(row=0, column=0, sticky="ew", padx=(0, 5))

        browse_btn = ttk.Button(input_frame, text="Browse...",
                                command=self._browse_file)
        browse_btn.grid(row=0, column=1)

        # --- Drag-and-drop area ---
        self.drop_area = tk.Label(
            main_frame,
            text="🐍 Drag a Python file here\nor click Browse",
            relief="groove", bg="#e8f0fe", fg="#1a73e8",
            height=3, font=("Arial", 10), cursor="hand2"
        )
        self.drop_area.grid(row=3, column=0, columnspan=3, sticky="ew",
                            pady=(5, 10))
        self.drop_area.bind("<Button-1>", lambda e: self._browse_file())

        # --- Options ---
        options_frame = ttk.LabelFrame(main_frame, text="Options", padding="8")
        options_frame.grid(row=4, column=0, columnspan=3, sticky="ew", pady=5)

        ttk.Checkbutton(
            options_frame,
            text="Verbose mode (static analysis, token comparison, detailed overview)",
            variable=self.verbose_mode
        ).grid(row=0, column=0, sticky="w", pady=2)

        ttk.Checkbutton(
            options_frame,
            text="Highlight syntax errors",
            variable=self.highlight_errors
        ).grid(row=1, column=0, sticky="w", pady=2)

        # --- Convert button ---
        self.convert_btn = ttk.Button(main_frame, text="⚡ Convert to Markdown",
                                      command=self._start_conversion)
        self.convert_btn.grid(row=5, column=0, columnspan=3, pady=10)

        # --- Progress + status ---
        self.progress = ttk.Progressbar(main_frame, mode='indeterminate')
        self.progress.grid(row=6, column=0, columnspan=3, sticky="ew", pady=2)

        self.status_label = ttk.Label(main_frame, text="Ready",
                                      font=("Arial", 9))
        self.status_label.grid(row=7, column=0, columnspan=3, sticky="e",
                               padx=5, pady=2)

        # --- Output area ---
        output_frame = ttk.LabelFrame(main_frame, text="Markdown Output",
                                      padding="5")
        output_frame.grid(row=8, column=0, columnspan=3, sticky="nsew",
                          pady=(5, 5))
        output_frame.columnconfigure(0, weight=1)
        output_frame.rowconfigure(0, weight=1)

        self.output_text = self.scrolledtext.ScrolledText(
            output_frame, wrap=tk.WORD, font=("Consolas", 10))
        self.output_text.grid(row=0, column=0, sticky="nsew")

        # --- Bottom buttons ---
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=9, column=0, columnspan=3, sticky="ew", pady=(5, 0))
        btn_frame.columnconfigure(1, weight=1)

        self.save_btn = ttk.Button(btn_frame, text="💾 Save Markdown...",
                                   command=self._save_output, state=tk.DISABLED)
        self.save_btn.grid(row=0, column=0, padx=(0, 5))

        self.copy_btn = ttk.Button(btn_frame, text="📋 Copy to Clipboard",
                                   command=self._copy_to_clipboard,
                                   state=tk.DISABLED)
        self.copy_btn.grid(row=0, column=1, sticky="w")

        clear_btn = ttk.Button(btn_frame, text="Clear", command=self._clear_all)
        clear_btn.grid(row=0, column=2, sticky="e")

    # --- File handling ---

    def _browse_file(self):
        """Open file dialog to select a Python file."""
        from tkinter import filedialog
        filename = filedialog.askopenfilename(
            title="Select Python File",
            filetypes=[("Python files", "*.py"), ("All files", "*.*")],
            defaultextension=".py"
        )
        if filename:
            self.input_file_path.set(filename)
            self._update_drop_text(f"✅ {os.path.basename(filename)}")

    def _on_drop(self, event):
        """Handle drag-and-drop event."""
        try:
            file_list = self.root.tk.splitlist(event.data)
            if not file_list:
                self._update_drop_text("No files dropped")
                return
            # Find first .py file
            file_path = None
            for f in file_list:
                if f.lower().endswith('.py') and os.path.isfile(f):
                    file_path = f
                    break
            if file_path is None:
                self._update_drop_text("⚠️ Please drop a .py file")
                return
            self.input_file_path.set(file_path)
            self._update_drop_text(f"✅ {os.path.basename(file_path)}")
        except Exception as e:
            self._update_drop_text(f"Drop error: {e}")

    def _update_drop_text(self, text):
        """Update the drop area label."""
        self.drop_area.config(text=text)

    # --- Conversion ---

    def _start_conversion(self):
        """Start conversion in a background thread."""
        if self.is_converting:
            return

        input_file = self.input_file_path.get().strip()
        if not input_file:
            from tkinter import messagebox
            messagebox.showwarning("Warning", "Please select a Python file first.")
            return
        if not os.path.exists(input_file):
            from tkinter import messagebox
            messagebox.showerror("Error", f"File not found: {input_file}")
            return

        self.is_converting = True
        self.convert_btn.config(state=tk.DISABLED)
        self.save_btn.config(state=tk.DISABLED)
        self.copy_btn.config(state=tk.DISABLED)
        self.progress.start()
        self.status_label.config(text="Converting...")
        self.output_text.delete("1.0", tk.END)

        # Read the option variables here, on the main thread — tkinter
        # variables must not be accessed from a worker thread.
        verbose = self.verbose_mode.get()
        highlight = self.highlight_errors.get()

        import threading
        thread = threading.Thread(target=self._perform_conversion,
                                  args=(input_file, verbose, highlight),
                                  daemon=True)
        thread.start()

    def _perform_conversion(self, input_file, verbose, highlight):
        """Run conversion in background thread."""
        try:
            converter = PythonToMarkdownConverter(
                show_details=verbose,
                highlight_errors=highlight
            )
            markdown_output = converter.convert_file(input_file)
            self.root.after(0, self._conversion_done, markdown_output)
        except Exception as e:
            self.root.after(0, self._conversion_error, str(e))

    def _conversion_done(self, markdown_output):
        """Handle successful conversion."""
        self.is_converting = False
        self.progress.stop()
        self.convert_btn.config(state=tk.NORMAL)
        self.save_btn.config(state=tk.NORMAL)
        self.copy_btn.config(state=tk.NORMAL)
        self.status_label.config(text="✅ Conversion complete")
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert(tk.END, markdown_output)

    def _conversion_error(self, error_msg):
        """Handle conversion error."""
        from tkinter import messagebox
        self.is_converting = False
        self.progress.stop()
        self.convert_btn.config(state=tk.NORMAL)
        self.status_label.config(text="❌ Conversion failed")
        messagebox.showerror("Conversion Error", error_msg)
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert(tk.END, f"Error: {error_msg}")

    # --- Output actions ---

    def _save_output(self):
        """Save markdown output to a file."""
        from tkinter import filedialog, messagebox
        content = self.output_text.get("1.0", tk.END).strip()
        if not content or content.startswith("Error:"):
            messagebox.showwarning("Warning", "No valid output to save.")
            return

        # Suggest filename based on input
        input_name = os.path.basename(self.input_file_path.get())
        suggested = os.path.splitext(input_name)[0] + ".md" if input_name else "output.md"

        filename = filedialog.asksaveasfilename(
            title="Save Markdown File",
            filetypes=[("Markdown files", "*.md"), ("Text files", "*.txt"),
                       ("All files", "*.*")],
            defaultextension=".md",
            initialfile=suggested
        )
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(content)
                from tkinter import messagebox
                self.status_label.config(
                    text=f"💾 Saved to {os.path.basename(filename)}")
                messagebox.showinfo("Success",
                                    f"Markdown saved to:\n{filename}")
            except Exception as e:
                messagebox.showerror("Save Error",
                                     f"Failed to save:\n{str(e)}")

    def _copy_to_clipboard(self):
        """Copy markdown output to clipboard."""
        from tkinter import messagebox
        content = self.output_text.get("1.0", tk.END).strip()
        if not content or content.startswith("Error:"):
            messagebox.showwarning("Warning", "No valid output to copy.")
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            self.root.update()
            self.status_label.config(text="📋 Copied to clipboard")
        except Exception as e:
            messagebox.showerror("Copy Error",
                                 f"Failed to copy:\n{str(e)}")

    def _clear_all(self):
        """Reset the interface."""
        self.input_file_path.set("")
        self.verbose_mode.set(False)
        self.highlight_errors.set(True)
        self.output_text.delete("1.0", tk.END)
        self.save_btn.config(state=tk.DISABLED)
        self.copy_btn.config(state=tk.DISABLED)
        self.status_label.config(text="Ready")
        if TKDND_AVAILABLE and DND_FILES:
            self._update_drop_text("🐍 Drag a Python file here\nor click Browse")
        else:
            self._update_drop_text("Drag & drop not available\n"
                                   "Click Browse to select a file")


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

# Try to import tkinter and tkinterdnd2 at module level for GUI support
try:
    import tkinter as tk
    TK_AVAILABLE = True
except ImportError:
    TK_AVAILABLE = False
    tk = None

try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    TKDND_AVAILABLE = True
except ImportError:
    TKDND_AVAILABLE = False
    # tkinterdnd2 is optional: the GUI falls back to plain tkinter.
    # (Never touch `tk.Tk` here — `tk` is None when tkinter is missing.)
    TkinterDnD = None
    DND_FILES = None


def launch_gui():
    """Launch the graphical user interface."""
    if not TK_AVAILABLE:
        print("Error: tkinter is not available. Cannot launch GUI.")
        print("Use command-line mode instead: python py_to_md.py <file>")
        sys.exit(1)

    if TKDND_AVAILABLE:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()

    app = PythonToMarkdownGUI(root)

    def on_closing():
        if app.is_converting:
            from tkinter import messagebox
            if messagebox.askokcancel("Quit",
                                      "Conversion in progress. Quit anyway?"):
                root.destroy()
        else:
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()


def main():
    """Main entry point — launches GUI if no arguments, CLI otherwise."""
    # If no command-line arguments, launch GUI
    if len(sys.argv) == 1:
        launch_gui()
        return

    import argparse

    parser = argparse.ArgumentParser(
        description="Convert Python source code to structured markdown format. "
                    "Run without arguments to launch the GUI."
    )
    parser.add_argument(
        'file',
        nargs='?',
        help='Python file to convert (if omitted, launches GUI)'
    )
    parser.add_argument(
        '-o', '--output',
        help='Write output to FILE instead of stdout'
    )
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Show detailed output including static analysis and token comparison'
    )
    parser.add_argument(
        '--no-error-highlighting',
        action='store_true',
        help='Disable error highlighting and reporting'
    )
    parser.add_argument(
        '--gui',
        action='store_true',
        help='Launch the graphical user interface'
    )
    parser.add_argument(
        '--version',
        action='store_true',
        help='Show version information'
    )

    args = parser.parse_args()

    if args.version:
        print(f"Python to Markdown Converter v{__version__}")
        return

    if args.gui or not args.file:
        launch_gui()
        return

    converter = PythonToMarkdownConverter(
        show_details=args.verbose,
        highlight_errors=not args.no_error_highlighting
    )

    markdown_output = converter.convert_file(args.file)

    # Output to file or stdout
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(markdown_output)
        print(f"Output written to {args.output}")
    else:
        # Force utf-8 for Windows console compatibility (emojis in output)
        sys.stdout.reconfigure(encoding='utf-8')
        print(markdown_output)


if __name__ == "__main__":
    main()
