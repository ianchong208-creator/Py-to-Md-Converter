"""
Markdown rendering for the Python to Markdown Converter.

Takes the information extracted by :mod:`py_to_md.analyzer` and renders it
as markdown optimized for LLM consumption.
"""

import ast
import tokenize
from typing import Dict, List, Optional, Set

from .analyzer import ErrorType, PythonASTAnalyzer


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

        # Set by the most recent conversion so callers (notably the CLI) can
        # tell whether the file was parsed cleanly.
        self.last_error: Optional[ErrorType] = None
        self.last_error_message: Optional[str] = None
        self.last_read_error: Optional[str] = None

    def convert_file(self, file_path: str) -> str:
        """
        Convert a Python file to markdown.

        Args:
            file_path: Path to the Python file to convert

        Returns:
            Markdown formatted string
        """
        try:
            content = self._read_source(file_path)
        except FileNotFoundError:
            self.last_error = None
            self.last_error_message = self.last_read_error = f"File not found: {file_path}"
            return f"# Error: File not found - {file_path}\n"
        except (OSError, UnicodeError, SyntaxError, LookupError, ValueError) as e:
            self.last_error = None
            self.last_error_message = self.last_read_error = str(e)
            return f"# Error reading file: {e}\n"
        return self.convert_string(content, file_path)

    @staticmethod
    def _read_source(file_path: str) -> str:
        """Read a Python source file, honouring its encoding declaration.

        ``tokenize.open`` applies PEP 263 coding cookies and strips a UTF-8
        BOM. Invalid source bytes are reported rather than replaced.
        """
        with tokenize.open(file_path) as f:
            return f.read()

    def convert_string(self, content: str, filename: str = "<string>") -> str:
        """
        Convert Python source code string to markdown.

        Args:
            content: Python source code as string
            filename: Name of the file (for display purposes)

        Returns:
            Markdown formatted string
        """
        self.last_read_error = None
        # Try to parse the code
        try:
            tree = ast.parse(content)
            has_errors = False
            error_info = None
            self.last_error = None
            self.last_error_message = None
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
            self.last_error = ErrorType.INDENTATION_ERROR
            self.last_error_message = str(e)
        except SyntaxError as e:
            tree = None
            has_errors = True
            error_info = {
                'type': ErrorType.SYNTAX_ERROR,
                'message': str(e),
                'line': e.lineno,
                'text': e.text
            }
            self.last_error = ErrorType.SYNTAX_ERROR
            self.last_error_message = str(e)
        except Exception as e:
            tree = None
            has_errors = True
            error_info = {
                'type': ErrorType.OTHER_ERROR,
                'message': str(e),
                'line': getattr(e, 'lineno', None),
                'text': getattr(e, 'text', None)
            }
            self.last_error = ErrorType.OTHER_ERROR
            self.last_error_message = str(e)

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
        # Match Python's physical lines; splitlines() also splits Unicode
        # separators that can legally occur inside source strings.
        source_lines = content.replace('\r\n', '\n').replace('\r', '\n').split('\n')
        if not source_lines[-1]:
            source_lines.pop()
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

        # Module-level executable code (the __main__ guard and friends)
        markdown_lines.extend(self._format_module_level_code(
            analyzer.module_level_code
        ))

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

        # Entry point detection. The guard is detected from the AST, not from
        # the mere presence of the name `__name__` — a module that only calls
        # `logging.getLogger(__name__)` has no entry point.
        has_main_func = any(f['name'] == 'main'
                            for f in analyzer.top_level_functions)
        if has_main_func and analyzer.has_main_guard:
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

    def _format_module_level_code(self, blocks: List[str]) -> List[str]:
        """Format module-level executable code.

        Statements at module scope that are not imports, assignments,
        functions or classes — the `if __name__ == "__main__":` block,
        `try/except ImportError` guards — used to be dropped entirely,
        hiding the code that actually runs when the module is imported.
        """
        if not blocks:
            return []

        lines = ["## Module-Level Code", ""]
        for block in blocks:
            lines.append("```python")
            lines.append(block)
            lines.append("```")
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

                    # Docstring — rendered in full, exactly like a function's
                    # docstring, so the two are never inconsistent.
                    if method.get('docstring'):
                        lines.append(f"*{method['docstring']}*")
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
                              + " ".join(f"`@{d}`"
                                         for d in func['decorators']))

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

        # Unused variables and constants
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

        error_type = error_info['type']
        message = error_info['message']
        line_num = error_info['line']

        lines.extend([
            "## Syntax Analysis",
            f"### ⚠️ {error_type.value} Detected",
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

        # A tailored hint is more useful than the same generic sentence for
        # every kind of failure.
        if error_type == ErrorType.INDENTATION_ERROR:
            fix = ("Check the indentation of the line above — Python requires "
                   "consistent indentation within a block, and mixing tabs "
                   "with spaces raises an error")
        elif error_type == ErrorType.SYNTAX_ERROR:
            fix = ("Check for missing punctuation, mismatched brackets, or "
                   "an incomplete statement around the reported line")
        else:
            fix = ("Check for missing punctuation, mismatched brackets, or "
                   "incorrect indentation")

        lines.extend([
            f"- **Suggested Fix**: {fix}",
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
