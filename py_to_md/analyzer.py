"""
AST analysis for the Python to Markdown Converter.

Extracts imports, module-level globals, classes, functions, docstrings,
signatures and bodies from a parsed Python module, and performs the static
analysis (unused imports/variables, missing annotations, missing docstrings).
"""

import ast
import builtins
import keyword
import sys
import textwrap
from enum import Enum
from typing import Dict, List, Tuple


class ErrorType(Enum):
    """Types of errors that can be detected during parsing."""
    SYNTAX_ERROR = "SyntaxError"
    INDENTATION_ERROR = "IndentationError"
    OTHER_ERROR = "OtherError"


class PythonASTAnalyzer(ast.NodeVisitor):
    """AST visitor to extract information from Python code."""

    # Standard library module names.
    #
    # `sys.stdlib_module_names` (Python 3.10+) is authoritative and tracks
    # removals across versions — Python 3.12 dropped `distutils`, `imp` and
    # `smtpd`, and the previous hand-maintained list kept calling them
    # standard library. The static list below is only used on Python 3.9,
    # which has no `sys.stdlib_module_names`.
    _STDLIB_MODULES_FALLBACK = frozenset({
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
        'tokenize', 'trace', 'traceback', 'tracemalloc',
        'tty', 'turtle', 'turtledemo', 'types', 'typing', 'unicodedata',
        'unittest', 'urllib', 'uu', 'uuid', 'venv', 'warnings', 'wave',
        'weakref', 'webbrowser', 'winreg', 'winsound', 'wsgiref',
        'xdrlib', 'xml', 'xmlrpc', 'zipapp', 'zipfile', 'zipimport',
        'zlib', 'zoneinfo',
        # Underscore-prefixed internals
        '_thread', '__future__',
    })

    STDLIB_MODULES = (
        frozenset(sys.stdlib_module_names)
        if hasattr(sys, 'stdlib_module_names')
        else _STDLIB_MODULES_FALLBACK
    )

    # Packages that are not part of the standard library but are common
    # enough to be worth naming explicitly. Anything unknown is treated as
    # a local module.
    KNOWN_THIRD_PARTY = frozenset({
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
    })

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
        self.exported_names = set()  # names listed in __all__

        # Top-level statements that are not otherwise represented in the
        # output — the `if __name__ == "__main__":` block, try/except import
        # guards, and similar executable module-level code.
        self.module_level_code: List[str] = []

        # Whether the module has a real `if __name__ == "__main__":` guard.
        self.has_main_guard = False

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

    def visit_Module(self, node):
        """Record module-level executable code that has no other home.

        Imports, assignments, functions and classes are all rendered in their
        own sections. Everything else at module scope — the `__main__` guard,
        `try: import x / except ImportError:` fallbacks, `match` statements —
        would otherwise be dropped entirely, hiding the code that actually
        runs when the module is imported.
        """
        handled = (
            ast.Import, ast.ImportFrom, ast.FunctionDef,
            ast.AsyncFunctionDef, ast.ClassDef,
        )
        # The module docstring is a bare string expression, not executable
        # code — it is already reported in the Overview section.
        body = list(node.body)
        if (body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            body = body[1:]
        for stmt in body:
            if isinstance(stmt, handled):
                continue
            if isinstance(stmt, ast.Assign) and all(
                    isinstance(target, ast.Name) for target in stmt.targets):
                continue
            if isinstance(stmt, (ast.AnnAssign, ast.AugAssign)) and isinstance(
                    stmt.target, ast.Name):
                continue
            source = self._statement_source(stmt)
            if source:
                self.module_level_code.append(source)
        self.generic_visit(node)

    def _statement_source(self, stmt) -> str:
        """Extract the source text of a statement from the original file."""
        start = stmt.lineno - 1
        end = stmt.end_lineno or stmt.lineno
        if start < 0 or end > len(self.source_lines):
            return ""
        lines = self.source_lines[start:end]
        # AST column offsets are UTF-8 byte offsets, not character indices.
        if len(lines) == 1:
            return lines[0].encode('utf-8')[stmt.col_offset:stmt.end_col_offset].decode('utf-8')
        lines[0] = lines[0].encode('utf-8')[stmt.col_offset:].decode('utf-8')
        lines[-1] = lines[-1].encode('utf-8')[:stmt.end_col_offset].decode('utf-8')
        return '\n'.join(lines)

    def visit_Name(self, node):
        """Track name *references* for unused detection.

        Only Load-context names count as "used". An assignment target is a
        Store, so a variable that is defined but never read is correctly
        reported as unused instead of counting itself as a use.
        """
        if isinstance(node.ctx, ast.Load):
            self.used_names.add(node.id)
        self.generic_visit(node)

    def visit_arg(self, node):
        """Track names referenced by string annotations.

        With `from __future__ import annotations` — and for any explicitly
        quoted annotation such as `x: "Bar"` — the annotation is a plain
        string rather than a Name node, so the referenced name would never
        be seen as "used" and its import would be reported as unused.
        """
        self._record_annotation_names(node.annotation)
        self.generic_visit(node)

    def _record_annotation_names(self, annotation):
        """Record names referenced inside an annotation node."""
        if annotation is None:
            return
        if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
            try:
                parsed = ast.parse(annotation.value, mode='eval')
            except SyntaxError:
                return
            self.used_names.update(sub.id for sub in ast.walk(parsed)
                                   if isinstance(sub, ast.Name))
            self._record_annotation_names(parsed.body)
        elif isinstance(annotation, ast.Subscript):
            self._record_annotation_names(annotation.value)
            args = (annotation.slice.elts if isinstance(annotation.slice, ast.Tuple)
                    else [annotation.slice])
            origin = annotation.value
            name = getattr(origin, 'id', getattr(origin, 'attr', ''))
            binding = self.imported_names.get(name, name)
            kind = binding.rsplit('.', 1)[-1]
            if kind == 'Literal':
                return
            if kind == 'Annotated':
                args = args[:1]
            for arg in args:
                self._record_annotation_names(arg)
        elif isinstance(annotation, (ast.Tuple, ast.List)):
            for item in annotation.elts:
                self._record_annotation_names(item)
        elif isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
            self._record_annotation_names(annotation.left)
            self._record_annotation_names(annotation.right)

    def visit_If(self, node):
        """Detect the `if __name__ == "__main__":` guard.

        The previous implementation inferred the guard from the mere
        presence of the name `__name__` anywhere in the file, so a module
        that merely called `logging.getLogger(__name__)` was reported as
        having an entry point.
        """
        if isinstance(self.parent_map.get(node), ast.Module) and \
                self._is_main_guard(node.test):
            self.has_main_guard = True
        self.generic_visit(node)

    @staticmethod
    def _is_main_guard(test) -> bool:
        """Return True if the test compares `__name__` to `"__main__"`."""
        if not isinstance(test, ast.Compare) or len(test.ops) != 1:
            return False
        if not isinstance(test.ops[0], ast.Eq):
            return False
        left, right = test.left, test.comparators[0]
        pairs = (
            (left, right),
            (right, left),
        )
        for name_node, value_node in pairs:
            if (isinstance(name_node, ast.Name)
                    and name_node.id == '__name__'
                    and isinstance(value_node, ast.Constant)
                    and value_node.value == '__main__'):
                return True
        return False

    def visit_Import(self, node):
        """Handle import statements."""
        for alias in node.names:
            module_name = alias.name.split('.')[0]  # Get top-level module
            local_name = alias.asname if alias.asname else alias.name.split('.')[0]
            self._categorize_import(module_name)
            self.imported_names[local_name] = module_name
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        """Handle from ... import ... statements.

        Relative imports (`from . import x`, `from .foo import bar`) carry a
        `level` and have no absolute module path. They are always local to
        the current package, and `from . import x` imports a submodule, so
        the imported name itself is a local module.
        """
        module = node.module or ""

        if node.level and node.level > 0:
            # Relative import — always local to the current package.
            base = "." * node.level + module
            if module or any(alias.name == '*' for alias in node.names):
                self.imports['Local Modules'].add(base)
            for alias in node.names:
                local_name = alias.asname if alias.asname else alias.name
                if not module and alias.name != '*':
                    # `from . import x` — `x` is a submodule of this package.
                    self.imports['Local Modules'].add(
                        "." * node.level + alias.name)
                self.imported_names[local_name] = (
                    f"{base}.{alias.name}" if module
                    else f"{'.' * node.level}{alias.name}"
                )
            self.generic_visit(node)
            return

        if module:
            module_name = module.split('.')[0]  # Get top-level module
            self._categorize_import(module_name)
        if module == '__future__':
            return  # Compiler directives do not require a reference.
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
        elif module_name in self.KNOWN_THIRD_PARTY:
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
                    if target.id == '__all__':
                        self._record_dunder_all(node.value)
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
        self._record_annotation_names(node.annotation)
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

    def _record_dunder_all(self, value_node):
        """Record the names exported through `__all__`.

        A name listed in `__all__` is part of the module's public interface
        even if nothing inside the file references it, so it must not be
        reported as unused.
        """
        if isinstance(value_node, (ast.List, ast.Tuple, ast.Set)):
            for element in value_node.elts:
                if isinstance(element, ast.Constant) and \
                        isinstance(element.value, str):
                    self.exported_names.add(element.value)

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
        self._record_annotation_names(node.returns)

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
            # A name exported through `__all__` is used by other modules.
            if local_name in self.exported_names:
                continue
            if local_name not in self.used_names:
                unused.append(local_name)
        return sorted(unused)

    def get_unused_variables(self) -> List[str]:
        """Find module-level variables and constants never referenced.

        Constants were previously never checked, so an unused `MAX_RETRIES`
        was silently accepted while an unused `counter` was reported.
        """
        unused = []
        for var_name in list(self.variables) + list(self.constants):
            # Convention: underscore prefix means intentionally unused
            if var_name.startswith('_'):
                continue
            # A name exported through `__all__` is used by other modules.
            if var_name in self.exported_names:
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
