"""Verification script for the 14 empirically-confirmed bugs.

Run from the repository root:  python verify_fixes.py
Each check prints PASS/FAIL and the script exits non-zero if any fail.
"""

import io
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from py_to_md import PythonToMarkdownConverter
from py_to_md.analyzer import PythonASTAnalyzer

PY = sys.executable
ROOT = os.path.dirname(os.path.abspath(__file__))
results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f"  -- {detail}" if detail and not condition else ""))


def analyze(src):
    tree = __import__("ast").parse(src)
    a = PythonASTAnalyzer(source_lines=src.splitlines())
    a.visit(tree)
    return a


# 1. stdin mode reads stdin instead of launching the GUI
proc = subprocess.run(
    [PY, os.path.join(ROOT, "py_to_md.py")],
    input="def f():\n    return 1\n",
    capture_output=True, encoding="utf-8", timeout=60,
)
check("1. stdin mode reads stdin (no GUI hang)",
      "Python File Analysis" in proc.stdout and proc.returncode == 0,
      f"rc={proc.returncode} out={proc.stdout[:120]!r}")

# 2. exit codes
proc = subprocess.run(
    [PY, os.path.join(ROOT, "py_to_md.py"), "does_not_exist.py"],
    capture_output=True, encoding="utf-8", timeout=60,
)
check("2a. missing file -> exit 2", proc.returncode == 2, f"rc={proc.returncode}")

with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False,
                                 encoding="utf-8") as f:
    f.write("def broken(:\n    pass\n")
    broken_path = f.name
proc = subprocess.run(
    [PY, os.path.join(ROOT, "py_to_md.py"), broken_path],
    capture_output=True, encoding="utf-8", timeout=60,
)
check("2b. syntax error -> exit 1", proc.returncode == 1, f"rc={proc.returncode}")

# 3. stdlib list is current
a = analyze("import tomllib\nimport zoneinfo\nimport importlib.metadata\nimport distutils\n")
stdlib = a.imports["Standard Library"]
expected = {"zoneinfo", "importlib"}
if sys.version_info >= (3, 11):
    expected.add("tomllib")
check("3. stdlib detection recognizes modules available on this Python",
      expected <= stdlib and ("tomllib" in stdlib) == (sys.version_info >= (3, 11)),
      f"got={sorted(stdlib)}")
check("3b. distutils is classified according to the Python version",
      ("distutils" in stdlib) == (sys.version_info < (3, 12)))

# 4. unused-import false positives
a = analyze("import os\nfrom typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n    from json import JSONDecoder\n"
            "x: 'JSONDecoder' = None\n"
            "print(os)\n")
check("4a. TYPE_CHECKING + string annotation import is not 'unused'",
      "JSONDecoder" not in a.get_unused_imports(),
      f"unused={a.get_unused_imports()}")

a = analyze("from collections import OrderedDict\n"
            "__all__ = ['OrderedDict']\n")
check("4b. __all__ export is not 'unused'",
      "OrderedDict" not in a.get_unused_imports(),
      f"unused={a.get_unused_imports()}")

a = analyze("from __future__ import annotations\n"
            "from dataclasses import dataclass\n"
            "@dataclass\nclass C:\n    x: int\n")
check("4c. `from __future__ import annotations` keeps dataclass used",
      "dataclass" not in a.get_unused_imports(),
      f"unused={a.get_unused_imports()}")

# 5. relative imports
a = analyze("from . import helper\nfrom .sub import thing\n")
local = a.imports["Local Modules"]
check("5a. `from . import helper` is recorded as a local import",
      any("helper" in x for x in local), f"local={sorted(local)}")
check("5b. `from .sub import thing` keeps the relative marker",
      any("sub" in x for x in local), f"local={sorted(local)}")

# 6. sys.stdout.reconfigure guard
converter = PythonToMarkdownConverter()
old_stdout = sys.stdout
try:
    sys.stdout = io.StringIO()
    out = converter.convert_string("x = 1\n", "t.py")
    captured = sys.stdout.getvalue()
finally:
    sys.stdout = old_stdout
check("6. convert_string works with a StringIO stdout", "Python File Analysis" in out)

# 7. unused constants detected
a = analyze("MAX_RETRIES = 3\ncounter = 0\n")
check("7. unused constants are detected",
      "MAX_RETRIES" in a.get_unused_variables(),
      f"unused={a.get_unused_variables()}")

# 8. `if __name__ == "__main__":` body appears in the output
md = PythonToMarkdownConverter().convert_string(
    "def main():\n    print('hi')\n\nif __name__ == '__main__':\n    main()\n",
    "t.py")
check("8. __main__ guard body appears in the output",
      "Module-Level Code" in md and "__main__" in md)

# 9. method and function docstrings render the same way
md = PythonToMarkdownConverter().convert_string(
    'class C:\n'
    '    def m(self):\n'
    '        """First line.\n\n'
    '        Second paragraph.\n'
    '        """\n'
    '        return 1\n'
    '\n'
    'def f():\n'
    '    """First line.\n\n'
    '    Second paragraph.\n'
    '    """\n'
    '    return 1\n', "t.py")
check("9. method docstring renders in full like a function docstring",
      md.count("Second paragraph.") == 2,
      f"count={md.count('Second paragraph.')}")

# 10. golden file matches actual output
# The golden file records the path it was generated with, so regenerate it
# from the repository root with the same relative, forward-slash path.
os.chdir(ROOT)
golden_path = os.path.join("test_examples", "complex.md")
src_path = "test_examples/complex.py"
converter = PythonToMarkdownConverter(show_details=True)
actual = converter.convert_file(src_path)
with open(golden_path, "r", encoding="utf-8") as f:
    golden = f.read()
check("10. golden file matches actual output", golden.strip() == actual.strip(),
      "regenerate the golden file")

# 11. entry point detection
a = analyze("import logging\nlog = logging.getLogger(__name__)\n")
check("11a. __name__ alone does not imply a __main__ guard",
      a.has_main_guard is False)
a = analyze("if __name__ == '__main__':\n    pass\n")
check("11b. a real __main__ guard is detected", a.has_main_guard is True)

# 12. module-level compound statements are kept
md = PythonToMarkdownConverter().convert_string(
    "try:\n    import json\nexcept ImportError:\n    json = None\n", "t.py")
check("12. module-level try/except appears in the output",
      "Module-Level Code" in md and "except ImportError" in md)

# 13. unwritable output path produces a clean error, not a traceback
with tempfile.TemporaryDirectory() as tmp:
    bad_path = os.path.join(tmp, "no_such_dir", "out.md")
    proc = subprocess.run(
        [PY, os.path.join(ROOT, "py_to_md.py"), "test_examples/simple.py",
         "-o", bad_path],
        capture_output=True, encoding="utf-8", timeout=60,
    )
check("13. unwritable -o path gives a clean error",
      proc.returncode == 2 and "Traceback" not in proc.stderr,
      f"rc={proc.returncode} err={proc.stderr[:200]!r}")

# 14. known third-party set is hoisted to a class constant
check("14. known third-party packages are a class constant",
      isinstance(PythonASTAnalyzer.KNOWN_THIRD_PARTY, frozenset)
      and "flask" in PythonASTAnalyzer.KNOWN_THIRD_PARTY)

# --- extra checks -----------------------------------------------------------
# Source files with a non-UTF-8 encoding declaration are read correctly.
with tempfile.TemporaryDirectory() as tmp:
    latin_path = os.path.join(tmp, "latin.py")
    with open(latin_path, "wb") as f:
        f.write(b"# -*- coding: latin-1 -*-\nNAME = 'caf\xe9'\n")
    md = PythonToMarkdownConverter().convert_file(latin_path)
check("15. latin-1 source file is decoded correctly",
      "café" in md or "caf\\xe9" in md,
      "expected the latin-1 literal to survive")

# The GUI launcher still imports cleanly.
proc = subprocess.run(
    [PY, "-c", "from py_to_md import launch_gui; print('ok')"],
    capture_output=True, encoding="utf-8", timeout=60, cwd=ROOT,
)
check("16. `from py_to_md import launch_gui` still works",
      proc.returncode == 0 and "ok" in proc.stdout,
      f"err={proc.stderr[:200]!r}")

# The standalone GUI script still imports cleanly.
proc = subprocess.run(
    [PY, "-c",
     "import runpy, sys; sys.argv=['py_to_md_gui.py']; "
     "import py_to_md_gui; print('ok')"],
    capture_output=True, encoding="utf-8", timeout=60, cwd=ROOT,
)
check("17. py_to_md_gui.py still imports cleanly",
      proc.returncode == 0 and "ok" in proc.stdout,
      f"err={proc.stderr[:200]!r}")

with tempfile.TemporaryDirectory() as tmp:
    bad_source = os.path.join(tmp, 'bad.py')
    with open(bad_source, 'wb') as f:
        f.write(b'# coding: no_such_codec\nprint(1)\n')
    proc = subprocess.run(
        [PY, os.path.join(ROOT, 'py_to_md.py'), bad_source],
        capture_output=True, encoding='utf-8', timeout=60,
    )
    check('18. decoding errors exit 2', proc.returncode == 2 and not proc.stdout)

proc = subprocess.run(
    [PY, os.path.join(ROOT, 'py_to_md.py'), '-'],
    input=b"# coding: latin-1\nname = 'caf\xe9'\n",
    capture_output=True, timeout=60,
)
check('19. stdin respects source coding cookies',
      proc.returncode == 0 and 'café' in proc.stdout.decode('utf-8'))

a = analyze("from __future__ import annotations\nfrom mod import T, Export\n"
            "def f(x: list['T']): pass\n__all__ = ['Export']\n")
check('20. future directives, nested forward references and exports are not unused',
      not a.get_unused_imports() and a.variables.get('__all__') == "['Export']")

a = analyze("from . import helper\nx, y = 1, 2\ncafé = 1; print(café); print(2)\n")
check('21. module blocks preserve statement boundaries and unpacking',
      a.module_level_code == ['x, y = 1, 2', 'print(café)', 'print(2)'])
check('22. relative imports do not add a phantom package',
      a.imports['Local Modules'] == {'.helper'})

try:
    os.unlink(broken_path)
except OSError:
    pass

failed = [n for n, ok, _ in results if not ok]
print()
print(f"{len(results) - len(failed)}/{len(results)} checks passed")
if failed:
    print("FAILED:")
    for n in failed:
        print(f"  - {n}")
    sys.exit(1)
sys.exit(0)
