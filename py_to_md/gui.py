"""
Graphical user interface for the Python to Markdown Converter.

tkinter is optional — the GUI falls back to plain tkinter when
``tkinterdnd2`` (drag-and-drop) is not installed.
"""

import os
import sys

from .converter import PythonToMarkdownConverter
from .version import __version__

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
            failed = converter.last_error is not None or converter.last_read_error is not None
            self.root.after(0, self._conversion_done, markdown_output, failed)
        except Exception as e:
            self.root.after(0, self._conversion_error, str(e))

    def _conversion_done(self, markdown_output, failed):
        """Display the conversion result."""
        self.is_converting = False
        self.progress.stop()
        self.convert_btn.config(state=tk.NORMAL)

        # A conversion that produced an error report is not a valid
        # document — do not offer to save or copy it.
        if failed:
            self.save_btn.config(state=tk.DISABLED)
            self.copy_btn.config(state=tk.DISABLED)
            self.status_label.config(text="❌ Conversion failed")
            self.output_text.delete("1.0", tk.END)
            self.output_text.insert(tk.END, markdown_output)
            return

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
