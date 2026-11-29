"""
Python to Markdown Converter — command-line entry point.

The implementation lives in the ``py_to_md`` package next to this file:

    py_to_md/
        analyzer.py   AST analysis
        converter.py  markdown rendering
        cli.py        command-line interface
        gui.py        graphical user interface
        version.py    version constant

This module is kept so that ``python py_to_md.py <file>`` and the
PyInstaller spec files continue to work unchanged.
"""

import sys

from py_to_md.cli import main
from py_to_md.version import __version__

__all__ = ["main", "__version__"]


if __name__ == "__main__":
    sys.exit(main())
