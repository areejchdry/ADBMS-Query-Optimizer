"""
main_gui.py — ADBMS Lab GUI  (Enhanced v2)
============================================
Fixes:
  • Chart panel now ALWAYS visible (fixed bottom section, never squished)
  • Chart opens in a POPUP window too for full-size view
  • Pillow optional — matplotlib inline fallback via canvas embedding
  • Full redesign: vivid gradient-style header, neon accents, animated status bar
  • Proper resizable layout using grid geometry manager
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
import sys
import os
import re
import traceback
import importlib
import time

# ── Pillow (optional — for PNG display) ──
try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# ── Matplotlib canvas embedding (no Pillow needed) ──
try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    import matplotlib.pyplot as plt
    MPL_AVAILABLE = True
except Exception:
    MPL_AVAILABLE = False

# ════════════════════════════════════════════════════
# THEME
# ════════════════════════════════════════════════════
C = {
    "bg":          "#0d1117",   # main background
    "panel":       "#161b22",   # panel background
    "border":      "#21262d",   # borders
    "header_bg":   "#0d1117",
    "cyan":        "#00d4ff",
    "green":       "#39ff14",   # neon green
    "yellow":      "#ffd700",
    "orange":      "#ff6b35",
    "pink":        "#ff3cac",
    "purple":      "#a855f7",
    "text":        "#e6edf3",
    "muted":       "#8b949e",
    "code_bg":     "#0d1117",
    "code_fg":     "#c9d1d9",
    "output_bg":   "#0d1117",
    "output_fg":   "#3ddc84",
    "err_fg":      "#ff6b6b",
    "info_fg":     "#79c0ff",
    "warn_fg":     "#ffd700",
}

TASK_CONFIG = [
    ("1", "CAP Theorem\nSimulation",    "#00d4ff", "#003d4d", "task1_cap.py",               "⬡"),
    ("2", "MongoDB\nReplication",       "#39ff14", "#0d3d00", "task2_mongo_replica.py",      "⬡"),
    ("3", "Indexing\nTechniques",       "#a855f7", "#2d1057", "task3_indexing.py",           "⬡"),
    ("4", "Query\nOptimization",        "#ff6b35", "#4d1a00", "task4_query_optimization.py", "⬡"),
    ("5", "Concurrency\nControl",       "#ff3cac", "#4d0026", "task5_concurrency.py",        "⬡"),
    ("6", "Data Warehousing\n& Mining", "#ffd700", "#4d3d00", "task6_mining.py",             "⬡"),
]

CHARTS = {
    "task3_indexing.py":           "task3_index_chart.png",
    "task4_query_optimization.py": "task4_optimization_chart.png",
    "task6_mining.py":             "task6_mining_chart.png",
}

KW_COLORS = {
    "kw":      "#ff79c6",
    "builtin": "#8be9fd",
    "string":  "#f1fa8c",
    "comment": "#6272a4",
    "number":  "#bd93f9",
    "defname": "#50fa7b",
}


# ════════════════════════════════════════════════════
# Stdout redirector
# ════════════════════════════════════════════════════
class RedirectText:
    def __init__(self, widget, tag="output"):
        self.widget = widget
        self.tag = tag

    def write(self, text):
        try:
            self.widget.configure(state="normal")
            self.widget.insert(tk.END, text, (self.tag,))
            self.widget.see(tk.END)
            self.widget.configure(state="disabled")
            self.widget.update_idletasks()
        except Exception:
            pass

    def flush(self):
        pass


# ════════════════════════════════════════════════════
# Hover effect helper
# ════════════════════════════════════════════════════
def add_hover(btn, normal_bg, hover_bg, normal_fg="white", hover_fg="white"):
    btn.bind("<Enter>", lambda e: btn.config(bg=hover_bg, fg=hover_fg))
    btn.bind("<Leave>", lambda e: btn.config(bg=normal_bg, fg=normal_fg))


# ════════════════════════════════════════════════════
# Main Application
# ════════════════════════════════════════════════════
class ADBMSApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ADBMS Lab — Advanced Database Management Systems")
        self.geometry("1400x900")
        self.minsize(1100, 700)
        self.configure(bg=C["bg"])

        self._current_task_file = None
        self._active_btn = None
        self._task_btns = []
        self._chart_images = {}   # keep PIL refs alive
        self._pulse_state = False

        self._style_ttk()
        self._build_ui()
        self._pulse_status()

    # ─────────────────────────────────────────────
    # TTK style
    # ─────────────────────────────────────────────
    def _style_ttk(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TPanedwindow", background=C["bg"])
        s.configure("Sash", sashthickness=5, background=C["cyan"])

    # ─────────────────────────────────────────────
    # Build UI — grid-based so chart is always visible
    # ─────────────────────────────────────────────
    def _build_ui(self):
        self.grid_rowconfigure(0, weight=0)   # header
        self.grid_rowconfigure(1, weight=0)   # task buttons
        self.grid_rowconfigure(2, weight=1)   # main content (stretches)
        self.grid_rowconfigure(3, weight=0)   # status bar
        self.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_task_bar()
        self._build_main_area()
        self._build_status_bar()

    # ── Header ──────────────────────────────────
    def _build_header(self):
        hf = tk.Frame(self, bg="#0a0e1a", pady=0)
        hf.grid(row=0, column=0, sticky="ew")

        # Accent top stripe
        stripe = tk.Frame(hf, bg=C["cyan"], height=3)
        stripe.pack(fill=tk.X)

        inner = tk.Frame(hf, bg="#0a0e1a", pady=12)
        inner.pack(fill=tk.X)

        tk.Label(inner,
                 text="◈  ADBMS Open-Ended Lab  ◈",
                 font=("Consolas", 22, "bold"),
                 bg="#0a0e1a", fg=C["cyan"]).pack()

        tk.Label(inner,
                 text="E-Commerce Database Infrastructure Upgrade   |   "
                      "CAP  ·  Replication  ·  Indexing  ·  Query Opt  ·  Concurrency  ·  Mining",
                 font=("Consolas", 9),
                 bg="#0a0e1a", fg=C["muted"]).pack(pady=(2, 0))

        bottom_stripe = tk.Frame(hf, bg=C["purple"], height=2)
        bottom_stripe.pack(fill=tk.X)

    # ── Task button bar ──────────────────────────
    def _build_task_bar(self):
        bar = tk.Frame(self, bg=C["panel"], pady=8, padx=8)
        bar.grid(row=1, column=0, sticky="ew")

        # Separator line top
        tk.Frame(bar, bg=C["border"], height=1).pack(fill=tk.X, pady=(0, 8))

        btn_row = tk.Frame(bar, bg=C["panel"])
        btn_row.pack(fill=tk.X)

        for i, (num, desc, fg_color, hover_bg, fname, icon) in enumerate(TASK_CONFIG):
            frame = tk.Frame(btn_row, bg=C["panel"])
            frame.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=3)

            btn = tk.Button(
                frame,
                text=f"Task {num}\n{desc}",
                bg=C["border"],
                fg=fg_color,
                font=("Consolas", 9, "bold"),
                activebackground=hover_bg,
                activeforeground=fg_color,
                relief=tk.FLAT, bd=0,
                padx=4, pady=10,
                cursor="hand2",
                wraplength=150,
                command=lambda f=fname, b_idx=i: self._select_task(f, b_idx)
            )
            btn.pack(fill=tk.X)
            btn._normal_bg = C["border"]
            btn._active_bg = hover_bg
            btn._fg = fg_color
            add_hover(btn, C["border"], hover_bg, fg_color, fg_color)
            self._task_btns.append(btn)

        # Run All button
        sep = tk.Frame(btn_row, bg=C["border"], width=2)
        sep.pack(side=tk.LEFT, fill=tk.Y, padx=6)

        run_all = tk.Button(
            btn_row, text="▶▶\nRun All",
            bg="#ffd700", fg="#0a0e1a",
            font=("Consolas", 9, "bold"),
            relief=tk.FLAT, bd=0, padx=14, pady=10,
            cursor="hand2",
            command=self._run_all
        )
        run_all.pack(side=tk.LEFT, padx=3)
        add_hover(run_all, "#ffd700", "#ffec6e", "#0a0e1a", "#0a0e1a")

        tk.Frame(bar, bg=C["border"], height=1).pack(fill=tk.X, pady=(8, 0))

    # ── Main area ────────────────────────────────
    def _build_main_area(self):
        """
        Layout (grid inside main_frame):
          col 0 (weight=4): Code viewer
          col 1 (weight=6): Right side → output (top) + chart (bottom, fixed 260px)
        """
        main = tk.Frame(self, bg=C["bg"])
        main.grid(row=2, column=0, sticky="nsew", padx=6, pady=4)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=4)
        main.grid_columnconfigure(1, weight=6)

        self._build_code_panel(main)
        self._build_right_panel(main)

    def _build_code_panel(self, parent):
        frame = tk.Frame(parent, bg=C["panel"], bd=0)
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 3))
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Header bar
        hdr = tk.Frame(frame, bg="#1c2333", pady=6)
        hdr.grid(row=0, column=0, sticky="ew")
        tk.Label(hdr, text="◉  SOURCE CODE",
                 font=("Consolas", 10, "bold"),
                 bg="#1c2333", fg=C["cyan"]).pack(side=tk.LEFT, padx=10)
        self._code_file_label = tk.Label(hdr, text="— no file loaded —",
                                          font=("Consolas", 9),
                                          bg="#1c2333", fg=C["muted"])
        self._code_file_label.pack(side=tk.LEFT, padx=4)

        # Code text widget
        self.code_text = scrolledtext.ScrolledText(
            frame,
            bg=C["code_bg"], fg=C["code_fg"],
            font=("Consolas", 9),
            insertbackground=C["cyan"],
            selectbackground=C["purple"],
            selectforeground="white",
            state="disabled",
            wrap=tk.NONE,
            relief=tk.FLAT, bd=0,
        )
        self.code_text.grid(row=1, column=0, sticky="nsew")
        self._setup_code_tags()

    def _build_right_panel(self, parent):
        right = tk.Frame(parent, bg=C["bg"])
        right.grid(row=0, column=1, sticky="nsew", padx=(3, 0))
        # row 0 = output (stretches), row 1 = chart (fixed 280px)
        right.grid_rowconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=0)
        right.grid_columnconfigure(0, weight=1)

        self._build_output_panel(right)
        self._build_chart_panel(right)

    def _build_output_panel(self, parent):
        frame = tk.Frame(parent, bg=C["panel"])
        frame.grid(row=0, column=0, sticky="nsew", pady=(0, 4))
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Toolbar
        toolbar = tk.Frame(frame, bg="#1c2333", pady=5)
        toolbar.grid(row=0, column=0, sticky="ew")

        tk.Label(toolbar, text="◉  CONSOLE OUTPUT",
                 font=("Consolas", 10, "bold"),
                 bg="#1c2333", fg=C["green"]).pack(side=tk.LEFT, padx=10)

        # Run button
        self._run_btn = tk.Button(
            toolbar, text="▶  Run Task",
            bg=C["green"], fg="#0a0e1a",
            font=("Consolas", 9, "bold"),
            relief=tk.FLAT, bd=0, padx=10, pady=3,
            cursor="hand2", command=self._run_current_task
        )
        self._run_btn.pack(side=tk.RIGHT, padx=4)
        add_hover(self._run_btn, C["green"], "#6bff47", "#0a0e1a", "#0a0e1a")

        clear_btn = tk.Button(
            toolbar, text="⬜  Clear",
            bg=C["border"], fg=C["muted"],
            font=("Consolas", 9, "bold"),
            relief=tk.FLAT, bd=0, padx=10, pady=3,
            cursor="hand2", command=self._clear_output
        )
        clear_btn.pack(side=tk.RIGHT, padx=2)
        add_hover(clear_btn, C["border"], "#2d333b", C["muted"], C["text"])

        # Output text
        self.output_text = scrolledtext.ScrolledText(
            frame,
            bg=C["output_bg"], fg=C["output_fg"],
            font=("Consolas", 9),
            state="disabled",
            wrap=tk.WORD,
            relief=tk.FLAT, bd=0,
            selectbackground=C["purple"],
        )
        self.output_text.grid(row=1, column=0, sticky="nsew")
        self.output_text.tag_config("output", foreground=C["output_fg"])
        self.output_text.tag_config("error",  foreground=C["err_fg"])
        self.output_text.tag_config("info",   foreground=C["info_fg"])
        self.output_text.tag_config("warn",   foreground=C["warn_fg"])
        self.output_text.tag_config("head",   foreground=C["cyan"],
                                    font=("Consolas", 9, "bold"))

    def _build_chart_panel(self, parent):
        """Fixed-height chart panel — always visible at bottom."""
        outer = tk.Frame(parent, bg=C["panel"], height=280)
        outer.grid(row=1, column=0, sticky="ew")
        outer.grid_propagate(False)   # ← KEY: locks height to 280px
        outer.grid_rowconfigure(1, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        # Header
        hdr = tk.Frame(outer, bg="#1c2333", pady=5)
        hdr.grid(row=0, column=0, sticky="ew")
        tk.Label(hdr, text="◉  PERFORMANCE CHART",
                 font=("Consolas", 10, "bold"),
                 bg="#1c2333", fg=C["yellow"]).pack(side=tk.LEFT, padx=10)

        self._popup_btn = tk.Button(
            hdr, text="⤢ Expand",
            bg=C["border"], fg=C["yellow"],
            font=("Consolas", 8, "bold"),
            relief=tk.FLAT, bd=0, padx=8, pady=2,
            cursor="hand2",
            command=self._popup_chart
        )
        self._popup_btn.pack(side=tk.RIGHT, padx=6)

        self._chart_status = tk.Label(
            hdr, text="Run Task 3, 4, or 6 to see chart",
            font=("Consolas", 8), bg="#1c2333", fg=C["muted"]
        )
        self._chart_status.pack(side=tk.LEFT, padx=6)

        # Chart container
        self._chart_container = tk.Frame(outer, bg=C["code_bg"])
        self._chart_container.grid(row=1, column=0, sticky="nsew")

        # Placeholder
        self._chart_placeholder = tk.Label(
            self._chart_container,
            text=(
                "📊  Performance charts will appear here\n\n"
                "Task 3 → Index benchmark (B+Tree vs Hash)\n"
                "Task 4 → Query optimization (before vs after)\n"
                "Task 6 → Data warehouse + mining charts"
            ),
            font=("Consolas", 10),
            bg=C["code_bg"], fg=C["muted"],
            justify=tk.CENTER
        )
        self._chart_placeholder.pack(expand=True)

        self._chart_container_ref = outer
        self._current_chart_path = None

    # ── Status bar ───────────────────────────────
    def _build_status_bar(self):
        bar = tk.Frame(self, bg="#0a0e1a", pady=4)
        bar.grid(row=3, column=0, sticky="ew")
        tk.Frame(bar, bg=C["border"], height=1).pack(fill=tk.X)

        inner = tk.Frame(bar, bg="#0a0e1a")
        inner.pack(fill=tk.X, padx=10, pady=3)

        self._dot = tk.Label(inner, text="●", font=("Consolas", 11),
                             bg="#0a0e1a", fg=C["green"])
        self._dot.pack(side=tk.LEFT)

        self.status_label = tk.Label(inner,
                                     text="Ready — select a task to begin",
                                     font=("Consolas", 9),
                                     bg="#0a0e1a", fg=C["muted"])
        self.status_label.pack(side=tk.LEFT, padx=6)

        right_info = tk.Label(inner,
                              text="ADBMS Lab  |  UET Lahore  |  SQLite + MongoDB",
                              font=("Consolas", 8),
                              bg="#0a0e1a", fg=C["border"])
        right_info.pack(side=tk.RIGHT)

    # ─────────────────────────────────────────────
    # Syntax highlighting tags
    # ─────────────────────────────────────────────
    def _setup_code_tags(self):
        self.code_text.tag_config("kw",      foreground=KW_COLORS["kw"])
        self.code_text.tag_config("builtin", foreground=KW_COLORS["builtin"])
        self.code_text.tag_config("string",  foreground=KW_COLORS["string"])
        self.code_text.tag_config("comment", foreground=KW_COLORS["comment"],
                                  font=("Consolas", 9, "italic"))
        self.code_text.tag_config("number",  foreground=KW_COLORS["number"])
        self.code_text.tag_config("defname", foreground=KW_COLORS["defname"],
                                  font=("Consolas", 9, "bold"))

    def _highlight_code(self):
        w = self.code_text
        w.configure(state="normal")
        content = w.get("1.0", tk.END)

        patterns = [
            ("kw",      r'\b(def|class|import|from|return|if|else|elif|for|while|'
                        r'try|except|with|as|True|False|None|and|or|not|in|is|'
                        r'lambda|yield|pass|break|continue|raise|global|nonlocal)\b'),
            ("builtin", r'\b(print|len|range|int|str|float|list|dict|set|tuple|'
                        r'open|type|isinstance|enumerate|zip|map|filter|sorted|'
                        r'min|max|sum|abs|round)\b'),
            ("string",  r'("""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"[^"\n]*"|\'[^\'\n]*\')'),
            ("comment", r'#[^\n]*'),
            ("number",  r'\b\d+(\.\d+)?\b'),
            ("defname", r'(?<=def )\w+'),
        ]

        for tag, pattern in patterns:
            for m in re.finditer(pattern, content):
                start = f"1.0 + {m.start()} chars"
                end   = f"1.0 + {m.end()} chars"
                w.tag_add(tag, start, end)

        w.configure(state="disabled")

    # ─────────────────────────────────────────────
    # Task selection
    # ─────────────────────────────────────────────
    def _select_task(self, fname, btn_idx):
        # Reset previous active button
        if self._active_btn is not None:
            old = self._task_btns[self._active_btn]
            old.config(bg=C["border"], relief=tk.FLAT)

        # Highlight new active button
        btn = self._task_btns[btn_idx]
        btn.config(bg=btn._active_bg, relief=tk.FLAT)
        self._active_btn = btn_idx

        self._load_task(fname)

    def _load_task(self, fname):
        self._current_task_file = fname
        self._set_status(f"Loaded: {fname}", C["cyan"])
        self._code_file_label.config(text=fname, fg=C["yellow"])

        path = fname
        if not os.path.exists(path):
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), fname)

        try:
            with open(path, "r", encoding="utf-8") as f:
                code = f.read()
        except FileNotFoundError:
            code = f"# ⚠️  File not found: {path}\n# Make sure all task files are in the same folder as main_gui.py"

        self.code_text.configure(state="normal")
        self.code_text.delete("1.0", tk.END)
        self.code_text.insert(tk.END, code)
        self._highlight_code()

    # ─────────────────────────────────────────────
    # Task execution
    # ─────────────────────────────────────────────
    def _run_current_task(self):
        if not self._current_task_file:
            self._append_output("⚠️  Please click a task button first, then Run Task.\n", "warn")
            return
        self._run_task_file(self._current_task_file)

    def _run_task_file(self, fname):
        module_name = fname.replace(".py", "")
        self._set_status(f"⟳  Running {fname}...", C["yellow"])
        self._run_btn.config(state="disabled", text="⟳  Running...")

        def worker():
            redirector = RedirectText(self.output_text, "output")
            old_stdout = sys.stdout
            sys.stdout = redirector
            try:
                self._append_output(
                    f"\n{'━'*60}\n  ▶  {fname}\n{'━'*60}\n", "head"
                )
                mod = importlib.import_module(module_name)
                importlib.reload(mod)
                mod.run_demo()
                self._append_output(f"\n  ✅  {fname} completed successfully.\n", "info")
                self._set_status(f"✅  Done: {fname}", C["green"])

                # Load chart if available
                chart_file = CHARTS.get(fname)
                if chart_file and os.path.exists(chart_file):
                    self._current_chart_path = chart_file
                    self.after(200, lambda cf=chart_file: self._show_chart(cf))

            except Exception:
                self._append_output(
                    f"\n  ❌  Error in {fname}:\n{traceback.format_exc()}\n", "error"
                )
                self._set_status(f"❌  Error in {fname}", C["err_fg"])
            finally:
                sys.stdout = old_stdout
                self.after(0, lambda: self._run_btn.config(state="normal", text="▶  Run Task"))

        threading.Thread(target=worker, daemon=True).start()

    def _run_all(self):
        def worker():
            for _, _, _, _, fname, _ in TASK_CONFIG:
                self._run_task_file(fname)
                time.sleep(1.0)
        threading.Thread(target=worker, daemon=True).start()

    # ─────────────────────────────────────────────
    # Chart display
    # ─────────────────────────────────────────────
    def _show_chart(self, chart_path):
        """Embed chart directly in the chart panel — works with or without Pillow."""
        # Clear placeholder
        self._chart_placeholder.pack_forget()
        for widget in self._chart_container.winfo_children():
            widget.destroy()

        self._chart_status.config(text=f"  {os.path.basename(chart_path)}", fg=C["yellow"])

        if PIL_AVAILABLE:
            self._show_chart_pil(chart_path)
        elif MPL_AVAILABLE:
            self._show_chart_mpl(chart_path)
        else:
            lbl = tk.Label(
                self._chart_container,
                text=f"Chart saved: {chart_path}\n\n"
                     "Install Pillow for inline display:\n"
                     "pip install Pillow",
                font=("Consolas", 10),
                bg=C["code_bg"], fg=C["warn_fg"],
                justify=tk.CENTER
            )
            lbl.pack(expand=True)

    def _show_chart_pil(self, chart_path):
        """Use Pillow to display PNG in the panel."""
        try:
            self.update_idletasks()
            w = max(self._chart_container.winfo_width() - 4, 500)
            h = max(self._chart_container.winfo_height() - 4, 240)

            img = Image.open(chart_path)
            # Scale to fit while preserving aspect ratio
            ratio = min(w / img.width, h / img.height)
            new_w = int(img.width * ratio)
            new_h = int(img.height * ratio)
            img = img.resize((new_w, new_h), Image.LANCZOS)

            photo = ImageTk.PhotoImage(img)
            lbl = tk.Label(self._chart_container, image=photo,
                           bg=C["code_bg"])
            lbl.image = photo   # keep reference
            lbl.pack(expand=True)
            self._chart_images[chart_path] = photo

            # Also bind double-click to popup
            lbl.bind("<Double-Button-1>", lambda e: self._popup_chart())
            lbl.config(cursor="hand2")
        except Exception as ex:
            tk.Label(self._chart_container,
                     text=f"Could not display chart:\n{ex}",
                     font=("Consolas", 9),
                     bg=C["code_bg"], fg=C["err_fg"]).pack(expand=True)

    def _show_chart_mpl(self, chart_path):
        """Embed using matplotlib's TkAgg backend (no Pillow needed)."""
        try:
            fig = plt.figure(figsize=(8, 3), facecolor=C["code_bg"])
            ax = fig.add_subplot(111)
            img = plt.imread(chart_path)
            ax.imshow(img)
            ax.axis("off")
            fig.tight_layout(pad=0)

            canvas = FigureCanvasTkAgg(fig, master=self._chart_container)
            canvas.draw()
            canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
            plt.close(fig)
        except Exception as ex:
            tk.Label(self._chart_container,
                     text=f"Could not display chart:\n{ex}",
                     font=("Consolas", 9),
                     bg=C["code_bg"], fg=C["err_fg"]).pack(expand=True)

    def _popup_chart(self):
        """Open chart in a large popup window."""
        path = self._current_chart_path
        if not path or not os.path.exists(path):
            self._set_status("No chart to expand yet.", C["warn_fg"])
            return

        popup = tk.Toplevel(self)
        popup.title(f"Chart — {os.path.basename(path)}")
        popup.configure(bg=C["bg"])
        popup.geometry("1100x600")

        tk.Label(popup,
                 text=f"◈  {os.path.basename(path)}",
                 font=("Consolas", 12, "bold"),
                 bg=C["bg"], fg=C["yellow"]).pack(pady=8)

        if PIL_AVAILABLE:
            try:
                img = Image.open(path)
                img = img.resize((1060, 520), Image.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                lbl = tk.Label(popup, image=photo, bg=C["bg"])
                lbl.image = photo
                lbl.pack(expand=True)
            except Exception as ex:
                tk.Label(popup, text=str(ex), bg=C["bg"], fg=C["err_fg"]).pack()
        elif MPL_AVAILABLE:
            fig = plt.figure(figsize=(13, 6), facecolor=C["bg"])
            ax = fig.add_subplot(111)
            img = plt.imread(path)
            ax.imshow(img); ax.axis("off")
            fig.tight_layout(pad=0)
            canvas = FigureCanvasTkAgg(fig, master=popup)
            canvas.draw()
            canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
            plt.close(fig)
        else:
            tk.Label(popup,
                     text=f"Install Pillow for chart display:\npip install Pillow",
                     font=("Consolas", 11),
                     bg=C["bg"], fg=C["warn_fg"]).pack(expand=True)

        tk.Button(popup, text="✕  Close", command=popup.destroy,
                  bg=C["err_fg"], fg="white",
                  font=("Consolas", 9, "bold"),
                  relief=tk.FLAT, padx=16, pady=4,
                  cursor="hand2").pack(pady=8)

    # ─────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────
    def _clear_output(self):
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", tk.END)
        self.output_text.configure(state="disabled")

    def _append_output(self, text, tag="output"):
        try:
            self.output_text.configure(state="normal")
            self.output_text.insert(tk.END, text, (tag,))
            self.output_text.see(tk.END)
            self.output_text.configure(state="disabled")
        except Exception:
            pass

    def _set_status(self, msg, color=None):
        self.status_label.config(text=msg, fg=color or C["muted"])

    def _pulse_status(self):
        """Animate the status dot."""
        self._pulse_state = not self._pulse_state
        color = C["green"] if self._pulse_state else C["border"]
        try:
            self._dot.config(fg=color)
        except Exception:
            pass
        self.after(800, self._pulse_status)


# ════════════════════════════════════════════════════
# Entry point
# ════════════════════════════════════════════════════
if __name__ == "__main__":
    app = ADBMSApp()
    app.mainloop()