# Update Log

## v2.2 — Richer Signatures, Fields & Accurate Metrics (2026-11-28)

### New Features
- **Class fields**: dataclass fields and class attributes are now listed under each class with their annotations and defaults (e.g. `status_code: int`, `headers: Optional[Dict] = None`). Only direct class-body statements are read — attributes assigned in `__init__` belong to the instance, not the class.
- **Default values in signatures**: parameter defaults are now rendered (`timeout: float = 30.0`, `max_retries: int = 3`).
- **Complete parameter kinds**: positional-only parameters (with the `/` marker), keyword-only parameters (with the `*` marker) and variadic parameters are all included. Previously only plain positional arguments were captured, so `def f(a, /, b, *, c)` silently lost `a` and `c`.
- **Accurate headline metrics**: the Overview inventory now lists only top-level functions, and the summary splits the counts into *Top-level Functions*, *Nested Functions* and *Methods* instead of one misleading "Functions" total.
- **Qualified static-analysis findings**: findings are reported against the owner (`APIClient.get`, `retry_on_failure.wrapper`) so same-named functions in different scopes are no longer indistinguishable.

### Improvements
- **Nested function heading hierarchy**: nested functions render at `####` instead of `###`, matching the parent/child relationship used for class methods.
- **No duplicated code**: a nested function's body is already printed verbatim inside its enclosing function's code block, so the nested entry now shows only its signature, docstring and a pointer to the enclosing block. This removes three copies of the same code from the typical decorator-heavy file.

### Files Changed
- **`py_to_md.py`** — all changes above
- **`README.md`** — output format section updated
- **`test_examples/complex.md`** — regenerated to match the new output format

---

## v2.1 — Bug Fixes & Consolidation (2026-11-27)

### Bug Fixes
- **Fixed unused-variable detection**: `visit_Name` recorded *every* name, including assignment targets, so a variable counted as "used" merely by being defined and never read as used. Only `Load`-context names now count as uses, so `config = {}` is correctly reported as unused.
- **Fixed `IndentationError` reporting**: `IndentationError` subclasses `SyntaxError`, so the `except SyntaxError` clause caught it first and the dedicated `INDENTATION_ERROR` branch was unreachable. The clauses are now ordered correctly.
- **Fixed GUI crash without tkinter**: the tkinterdnd2 fallback assigned `tk.Tk` at import time, raising `AttributeError` when tkinter itself was missing. The fallback is now `None` and handled by `launch_gui`.
- **Fixed tkinter access from a worker thread**: the GUI read `verbose_mode.get()` / `highlight_errors.get()` inside the conversion thread. Tkinter variables are not thread-safe — the values are now read on the main thread and passed to the worker.
- **Fixed overlapping GUI widgets**: the progress bar and the status label were both placed in grid row 6, so they overlapped. The status label moved to its own row (output area and button row shifted down accordingly).

### New Features
- **Nested function awareness**: a function defined inside another function is marked with the function it is nested in — `*(nested in `retry_on_failure`)*` — and is no longer misreported as a class method when the enclosing function is one.
- **`AugAssign` support**: module-level augmented assignments (`count += 1`) are now listed as globals, and the augmented target counts as a use so it is not falsely reported as unused.
- **`*args` / `**kwargs` exemption**: variadic parameters are no longer reported as "missing a type annotation".
- **Single version source**: `__version__ = "2.1"` in `py_to_md.py` now drives the GUI title and `--version` output.

### Files Changed
- **`py_to_md.py`** — bug fixes above; `__version__` constant added
- **`py_to_md_gui.py`** — rewritten as a thin launcher that calls `py_to_md.launch_gui()`; the old duplicate GUI implementation (which had drifted from the v2.0 one) is removed
- **`py_to_md.spec`** — `console=True` (it builds the *CLI*; a windowed build showed no output), `upx=False`
- **`py_to_md_gui.spec`** — `upx=False`
- **`README.md`** — Python 3.9+ floor, `--gui` flag documented, corrected example output, accurate token-count framing
- **`UPDATE_LOG.md`** — this entry
- **`test_examples/complex.md`** — regenerated to match the new output format
- **`.gitignore`** — added; `build/`, `dist/` and `__pycache__/` are no longer tracked

---

## v2.0 — Major Rewrite (2026-11-27)

### New Features
- **Code body inclusion**: Function and method bodies are now included in fenced `python` code blocks in the markdown output — the critical missing feature for LLM code review
- **Overview section**: Module docstring summary, entry point detection (`main()` with `if __name__` guard), class/function inventory, and dependencies list
- **Static analysis** (verbose mode): Detects unused imports, unused variables, missing type annotations, and missing docstrings
- **Token efficiency comparison** (verbose mode): Shows approximate token counts for original Python vs markdown output
- **Async function support**: `async def` functions and methods are now handled via `visit_AsyncFunctionDef`
- **Name reference tracking**: All `Name` node references are tracked via `visit_Name` for unused import/variable detection

### Bug Fixes
- **Fixed `-> Subscript` bug**: Type annotations like `List[Dict]` now render correctly instead of showing `-> Subscript`. Replaced manual `_annotation_to_string()` with `ast.unparse()` throughout
- **Fixed stdlib classification**: `typing`, `enum`, `abc`, `dataclasses`, and many other standard library modules were previously misclassified as third-party. Replaced incomplete hardcoded set with comprehensive `STDLIB_MODULES` class variable (~200 modules)

### Improvements
- **Argument type annotations**: Function/method args now stored as `{'name': str, 'annotation': str|None}` dicts instead of plain strings, enabling full type annotation rendering in signatures
- **Decorator rendering**: Uses `ast.unparse()` for accurate decorator display including arguments (e.g., `@retry_on_failure(max_retries=3)`)
- **Value representation**: Module-level constants and variables now use `ast.unparse()` for accurate value display
- **Windows console fix**: `sys.stdout.reconfigure(encoding='utf-8')` for emoji support in static analysis output on Windows
- **Backward-compatible API**: `PythonToMarkdownConverter(show_details, highlight_errors)` and `.convert_file()` unchanged — GUI works without modification

### Internal Changes
- `PythonASTAnalyzer` now takes `source_lines` as first parameter for body extraction
- Added `_extract_body_source()` method: handles multi-line (source extraction + dedent) and single-line (ast.unparse fallback) functions, skips docstrings
- Added `_get_value_repr()` method using `ast.unparse()`, replacing old `_get_simple_value()`
- Removed old `_annotation_to_string()` method (replaced by `ast.unparse()`)
- Added `imported_names` dict for tracking import local names
- Added `used_names` set for tracking all Name node references
- Added static analysis methods: `get_unused_imports()`, `get_unused_variables()`, `get_missing_annotations()`, `get_missing_docstrings()`
- Version bumped to v2.0 in CLI `--version`

### Files Changed
- **`py_to_md.py`** — Full rewrite of the backend converter

---

## v1.1 — Drag and Drop Implementation

### Files Updated

1. **requirements.txt**
   - Added: `tkinterdnd2` (for drag-and-drop support)

2. **README.md**
   - Updated Features section: Added "Graphical User Interface: Optional GUI with drag-and-drop support"
   - Updated Installation section: Added instructions to install tkinterdnd2 for GUI drag-and-drop
   - Updated Requirements section: Split into core converter (no external deps) and GUI drag-and-drop (requires tkinterdnd2)

3. **BUILD_EXE_INSTRUCTIONS.md**
   - Updated Prerequisites: Added step to install tkinterdnd2
   - Updated Step 1 (Install Dependencies): Changed to `pip install pyinstaller tkinterdnd2`
   - Updated Step 3 (Build the Executable): Added `--hidden-import=tkinterdnd2` to the pyinstaller command
   - Updated Section 4 (Locate the Generated Executable): Confirmed drag-and-drop functionality
   - Updated Section 5 (Distribute the Executable): Added "Drag and drop Python files onto it" to capabilities

4. **py_to_md_gui.py**
   - Added conditional import of tkinterdnd2 with fallback to standard Tk
   - Modified __init__ to conditionally register drop_target_register and dnd_bind
   - Rewrote on_drop method to use `self.root.tk.splitlist(event.data)` for proper file path handling
   - Updated update_drop_area_text calls to reflect DnD availability
   - Cleaned up unused imports (sys, pathlib.Path, ErrorType)

5. **py_to_md_gui.spec**
   - Confirmed hiddenimports includes 'tkinterdnd2'

### To Rebuild Executable
Follow the updated instructions in BUILD_EXE_INSTRUCTIONS.md:
```bash
pip install pyinstaller tkinterdnd2
cd C:\Personal Projects\Py_to_MD
pyinstaller --onefile --windowed --hidden-import=tkinterdnd2 py_to_md_gui.py
```

The resulting `dist\py_to_md_gui.exe` will support drag-and-drop of Python files.
