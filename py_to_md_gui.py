#!/usr/bin/env python3
"""
Python to Markdown Converter GUI — compatibility launcher.

The GUI itself lives in `py_to_md.py` (class `PythonToMarkdownGUI`, function
`launch_gui`). This file remains as the entry point used by
`py_to_md_gui.spec` and by anyone who launches the GUI by this name.
"""

from py_to_md import launch_gui


if __name__ == "__main__":
    launch_gui()
