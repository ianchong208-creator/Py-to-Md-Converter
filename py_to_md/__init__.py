"""
Python to Markdown Converter.

Converts Python source code into structured markdown optimized for LLM
consumption.

Public API::

    from py_to_md import PythonToMarkdownConverter

    converter = PythonToMarkdownConverter(show_details=True)
    markdown = converter.convert_file("my_script.py")

The GUI entry point (``launch_gui``) is imported lazily so that using the
converter never requires tkinter to be present.
"""

from .analyzer import ErrorType, PythonASTAnalyzer
from .converter import PythonToMarkdownConverter
from .version import __version__

__all__ = [
    "ErrorType",
    "PythonASTAnalyzer",
    "PythonToMarkdownConverter",
    "launch_gui",
    "__version__",
]


def __getattr__(name):
    """Lazily expose the GUI entry point.

    ``launch_gui`` pulls in tkinter, which is an optional dependency — the
    core converter must work without it.
    """
    if name == "launch_gui":
        from .gui import launch_gui
        return launch_gui
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
