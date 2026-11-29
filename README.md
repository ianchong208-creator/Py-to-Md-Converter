# Python to Markdown Converter

A tool that converts Python source code into structured markdown optimized for LLM consumption — helping AI models understand your code, suggest improvements, and catch errors. The markdown keeps every function body, so an LLM can review actual logic instead of guessing from signatures.

## Screenshots

![Python to Markdown Converter GUI](The%20GUI.png)

![Conversion complete](shot_gui_done.png)

## Features

- **Code Body Inclusion**: Function and method bodies are preserved in fenced code blocks so LLMs can actually review your logic
- **Overview Section**: Module summary with entry point detection, class/function inventory, and dependency list
- **Structured Output**: Well-organized markdown with clear sections for imports, classes, functions, constants, and variables
- **AI-Friendly Format**: Hierarchical structure that's easy for LLMs to parse and understand
- **Static Analysis** (verbose mode): Detects unused imports, unused variables and constants, missing type annotations, and missing docstrings
- **Token Efficiency Comparison** (verbose mode): Shows approximate token counts for original vs markdown output
- **Error Detection**: Gracefully handles syntax errors and indentation errors with clear reporting, context, and suggested fixes
- **Type Annotation Support**: Full rendering of argument and return type annotations (using `ast.unparse`)
- **Default Values**: Parameter defaults, positional-only (`/`), keyword-only (`*`) and variadic parameters are shown in signatures
- **Class Fields**: Dataclass fields and class attributes are listed with their annotations and defaults
- **Module-Level Code**: The `if __name__ == "__main__":` block and other executable module-level statements are included, not dropped
- **Async Support**: Handles `async def` functions and methods
- **Nested Function Awareness**: Functions defined inside another function are marked with the function they are nested in, rendered one heading level deeper, and their body is not duplicated
- **Accurate Metrics**: Top-level functions, nested functions and methods are counted separately
- **Comprehensive Stdlib Detection**: Standard library modules are identified from the running interpreter, so the list is always current
- **Command-Line Interface**: Simple CLI with meaningful exit codes for easy integration into workflows
- **Graphical User Interface**: Optional GUI with drag-and-drop support for easy file conversion
- **Zero Core Dependencies**: Converter uses only Python standard library (requires Python 3.9+)

## Why Use This?

When working with LLMs to review or improve your code:

1. **Structured context** — LLMs get organized metadata (imports, class hierarchy, function signatures) instead of parsing raw syntax
2. **Code review ready** — Function bodies are included so the LLM can spot bugs, suggest improvements, and understand logic
3. **Static analysis included** — Unused imports, missing type hints, and missing docstrings are flagged before you even ask
4. **Code summary** — Get a quick overview of what the code does rather than blindly trusting LLM-generated code
5. **Error detection** — Syntax errors are caught and reported with context, so you know what's broken before sending to an LLM

> **On token counts:** the markdown includes every function body, so it is roughly the same size as the source (sometimes slightly larger). The value is in *structure* — an LLM reads the hierarchy, signatures and metadata directly instead of re-parsing raw syntax. Run with `-v` to see the actual comparison for your file.

## Installation

No installation required for the command-line interface! The core converter uses only Python standard library modules.

For the graphical user interface with drag-and-drop support, you need to install the optional dependency:

```bash
# Make sure you have Python 3.9+
python --version

# Install tkinterdnd2 for drag-and-drop support in the GUI
pip install tkinterdnd2
```

## Usage

### Command-Line Interface

```bash
# Convert a Python file to markdown (output to stdout)
python py_to_md.py my_script.py

# Convert with static analysis and token comparison
python py_to_md.py -v my_script.py

# Convert and save to a file
python py_to_md.py my_script.py -o my_script.md

# Read from stdin (piped input is detected automatically)
cat my_script.py | python py_to_md.py

# Read from stdin explicitly
python py_to_md.py - < my_script.py
```

### Graphical User Interface

```bash
# Launch the GUI
python py_to_md_gui.py
```

The GUI supports:
- **Browse** to select a Python file
- **Drag and drop** a `.py` file onto the drop area
- **Verbose mode** checkbox for static analysis and token comparison
- **Copy to clipboard** or **Save** the markdown output

### Options

- `-o, --output FILE`: Write output to FILE instead of stdout
- `-v, --verbose`: Show static analysis (unused imports/variables/constants, missing annotations/docstrings) and token efficiency comparison
- `--no-error-highlighting`: Disable error highlighting and reporting
- `--gui`: Launch the graphical user interface
- `--version`: Show version information

Running `python py_to_md.py` with **no arguments** launches the GUI — unless
input is piped in, in which case stdin is converted. Use `-` to read stdin
explicitly.

### Exit Codes

The CLI returns a meaningful exit code so it can be used in scripts and CI:

| Code | Meaning |
|------|---------|
| `0` | Conversion succeeded |
| `1` | The source file has a syntax error (the error report is still written to the output) |
| `2` | The file could not be read, or the output file could not be written |

## Output Format

The converter produces markdown with the following sections:

### Overview
Summary of the module including:
- Module docstring (first line)
- Entry point detection (`main()` with `if __name__` guard)
- Class and top-level function inventory
- Nested function count
- Dependencies list

### File Metadata
Basic information: filename, size, line count, parse status.

### Static Analysis (verbose mode)
- ⚠️ Unused imports
- ⚠️ Unused variables and constants
- 💡 Missing type annotations
- 📝 Missing docstrings

Findings are qualified with their owner, so `APIClient.get` and
`retry_on_failure.wrapper` are never confused with each other. A name that
is only referenced in a string annotation, inside an `if TYPE_CHECKING:`
block, or listed in `__all__` is not reported as unused.

### Import Statements
Categorized into:
- **Standard Library**: Modules recognized by the running interpreter
- **Third-Party Packages**: External libraries
- **Local Modules**: Project-specific imports, including relative imports
  such as `from . import helper`

### Global Constants & Variables
- **Constants**: UPPER_CASE named variables with values
- **Variables**: Other module-level assignments with values

### Module-Level Code
Executable statements at module scope that have no other home in the output:
the `if __name__ == "__main__":` block, `try`/`except ImportError` guards,
and similar. These used to be dropped entirely, hiding the code that
actually runs when the module is imported.

### Class Definitions
Each class with:
- Inheritance information
- Decorators
- Docstring
- **Fields**: class attributes and dataclass fields with annotations and defaults
- Methods with full signatures (type annotations, defaults, return types, decorators)
- **Method bodies** in fenced code blocks

### Function Definitions
Standalone functions with:
- Full signatures (type annotations, defaults, return types)
- Decorators
- Docstrings
- **Function bodies** in fenced code blocks

Functions defined inside another function are listed here too, at a deeper
heading level, marked with the function they are nested in (e.g.
`*(nested in `retry_on_failure`)*`). Their body is not repeated — it already
appears verbatim inside the enclosing function's code block.

### Code Structure Summary
Counts of classes, top-level functions, nested functions, methods, imports,
constants, and variables.

### Token Efficiency (verbose mode)
Comparison of approximate token counts between the original Python file and the markdown output.

### Syntax Analysis (when errors are present)
Clear error reporting with:
- Error type and message (`SyntaxError` or `IndentationError`)
- Problematic line number
- Context showing surrounding code with line numbers
- Suggested fixes

## Example

Input (`hello.py`):
```python
"""A simple greeting module."""

def greet(name: str) -> str:
    """Say hello to someone."""
    return f"Hello, {name}!"

if __name__ == "__main__":
    print(greet("World"))
```

Output:
```markdown
# Python File Analysis: `hello.py`

## Overview
**A simple greeting module.**

- **Functions**: `greet`

## File Metadata
- **Filename**: `hello.py`
- **Size**: 177 bytes
- **Lines**: 8 lines
- **Status**: Successfully parsed

## Import Statements
*No imports found*

## Global Constants & Variables
*No constants or variables found*

## Module-Level Code
```python
if __name__ == "__main__":
    print(greet("World"))
```

## Class Definitions
*No classes found*

## Function Definitions
### `greet(name: str) -> str`
*Say hello to someone.*

```python
return f"Hello, {name}!"
```

## Code Structure Summary
- **Classes**: 0
- **Top-level Functions**: 1
- **Nested Functions**: 0
- **Methods**: 0
- **Imports**: 0
- **Constants**: 0
- **Variables**: 0
```

## How It Helps AI Models

The structured markdown output helps AI models by:

1. **Clear Hierarchy**: Code organization is explicit through markdown headings
2. **Full Code Bodies**: Function and method implementations are included for actual code review
3. **Semantic Grouping**: Related elements (imports, functions, classes) are grouped together
4. **Static Analysis**: Common issues are pre-identified, giving the LLM a head start
5. **Error Visibility**: Syntax problems are clearly marked and explained
6. **Context Preservation**: Type annotations, docstrings, decorators, and signatures are all maintained
7. **Predictable Format**: Consistent output structure allows LLMs to develop understanding patterns

## Requirements

- Python 3.9+ (`ast.unparse`, used for annotations, decorators and values, requires 3.9)
- Core converter: No external dependencies (uses only Python standard library)
- GUI drag-and-drop feature: Requires `tkinterdnd2` (install via `pip install tkinterdnd2`)

On Python 3.10 and newer the standard library module list is read from the
running interpreter (`sys.stdlib_module_names`), so classification stays
accurate across Python versions. Python 3.9 falls back to a bundled list.

## Project Layout

```
py_to_md/
    __init__.py    Public API exports
    __main__.py    Enables `python -m py_to_md`
    version.py     Version constant
    analyzer.py    AST analysis and static checks
    converter.py   Markdown rendering
    cli.py         Command-line interface
    gui.py         Graphical user interface
py_to_md.py        Thin launcher -> py_to_md.cli.main
py_to_md_gui.py    Thin launcher -> py_to_md.launch_gui
```

Both launchers and the PyInstaller spec files (`py_to_md.spec`,
`py_to_md_gui.spec`) work exactly as before.

## License

MIT License - feel free to use, modify, and distribute as needed.
