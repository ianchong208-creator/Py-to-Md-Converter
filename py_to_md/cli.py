"""
Command-line interface for the Python to Markdown Converter.

Exit codes:
    0 — conversion succeeded
    1 — the source file has a syntax error (the error report is still written)
    2 — the file could not be read or the output could not be written
"""

import argparse
import io
import sys
import tokenize

from .converter import PythonToMarkdownConverter
from .version import __version__

# Exit codes
EXIT_OK = 0
EXIT_SYNTAX_ERROR = 1
EXIT_FILE_ERROR = 2

STDIN_LABEL = "<stdin>"


def _stdin_is_piped() -> bool:
    """Return True when stdin carries piped/redirected input.

    ``sys.stdin`` is ``None`` in a windowed (pythonw) build, and has no
    ``isatty`` when it has been replaced by a plain object.
    """
    stream = sys.stdin
    if stream is None:
        return False
    try:
        return not stream.isatty()
    except Exception:
        return False


def _reconfigure_stream(stream):
    """Force UTF-8 on a text stream for Windows console compatibility.

    ``sys.stdout`` is not always a ``TextIOWrapper`` — it can be a
    ``StringIO`` under a test runner, or replaced entirely — and
    ``reconfigure`` does not exist on those. Guard the call so the CLI
    never dies with an ``AttributeError`` at the very last step.
    """
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is None:
        return
    try:
        reconfigure(encoding="utf-8")
    except Exception:
        # Encoding cannot be changed on this stream — carry on and let the
        # stream's own encoding deal with the output.
        pass


def _reconfigure_streams():
    """Reconfigure both stdout and stderr up front."""
    _reconfigure_stream(sys.stdout)
    _reconfigure_stream(sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        description="Convert Python source code to structured markdown format. "
                    "Run without arguments to launch the GUI."
    )
    parser.add_argument(
        'file',
        nargs='?',
        help='Python file to convert. Use "-" to read from stdin. '
             'If omitted, reads stdin when input is piped, otherwise '
             'launches the GUI.'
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
    return parser


def main(argv=None) -> int:
    """Main entry point — launches GUI if no arguments, CLI otherwise.

    Returns a process exit code.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    _reconfigure_streams()

    if args.version:
        print(f"Python to Markdown Converter v{__version__}")
        return EXIT_OK

    if args.gui:
        from .gui import launch_gui
        launch_gui()
        return EXIT_OK

    # Decide where the source comes from.
    use_stdin = False
    source_name = args.file

    if args.file is None:
        # No file given: read piped stdin, or fall back to the GUI.
        if _stdin_is_piped():
            use_stdin = True
        else:
            from .gui import launch_gui
            launch_gui()
            return EXIT_OK
    elif args.file == "-":
        use_stdin = True
        source_name = STDIN_LABEL

    converter = PythonToMarkdownConverter(
        show_details=args.verbose,
        highlight_errors=not args.no_error_highlighting
    )

    if use_stdin:
        try:
            content = _read_stdin()
        except (OSError, UnicodeError, SyntaxError, LookupError, ValueError) as e:
            print(f"Error: could not read {source_name}: {e}", file=sys.stderr)
            return EXIT_FILE_ERROR
        markdown_output = converter.convert_string(content, source_name)
    else:
        markdown_output = converter.convert_file(source_name)
        if converter.last_read_error is not None:
            print(f"Error: could not read {source_name}: {converter.last_read_error}",
                  file=sys.stderr)
            return EXIT_FILE_ERROR

    # Output to file or stdout
    if args.output:
        try:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(markdown_output)
        except OSError as e:
            print(f"Error: could not write to {args.output}: {e}",
                  file=sys.stderr)
            return EXIT_FILE_ERROR
        print(f"Output written to {args.output}")
    else:
        print(markdown_output)

    # A syntax error is reported in the markdown, but the exit code still
    # signals failure so the CLI can be used in a pipeline.
    if converter.last_error is not None:
        print(f"Error: {converter.last_error.value} detected in "
              f"{source_name}", file=sys.stderr)
        return EXIT_SYNTAX_ERROR

    return EXIT_OK


def _read_stdin() -> str:
    """Decode piped Python source according to its own encoding declaration."""
    if sys.stdin is None:
        raise OSError("stdin is unavailable")
    stream = getattr(sys.stdin, "buffer", None)
    if stream is None:
        return sys.stdin.read()
    data = stream.read()
    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    return data.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")


if __name__ == "__main__":
    sys.exit(main())
