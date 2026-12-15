#!/usr/bin/env python3
import tkinter as tk
import struct, zlib, os, re

# ── Plus/minus PNG icon generator ─────────────────────────────────────────────

def _make_dot_icon():
    SIZE   = 64
    YELLOW = (255, 215, 0, 255)
    DARK   = (45,  45,  45, 255)
    TRANS  = (0,   0,   0,   0)

    MARGIN = 3
    CORNER = 8
    x0, y0, x1, y1 = MARGIN, MARGIN, SIZE - MARGIN - 1, SIZE - MARGIN - 1

    def in_roundrect(x, y):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        for cx2, cy2 in [(x0+CORNER, y0+CORNER), (x1-CORNER, y0+CORNER),
                         (x0+CORNER, y1-CORNER), (x1-CORNER, y1-CORNER)]:
            if x < x0+CORNER and y < y0+CORNER and (x,y)==(x,y):
                pass
        # corner check
        if x < x0+CORNER and y < y0+CORNER:
            return (x-(x0+CORNER))**2 + (y-(y0+CORNER))**2 <= CORNER**2
        if x > x1-CORNER and y < y0+CORNER:
            return (x-(x1-CORNER))**2 + (y-(y0+CORNER))**2 <= CORNER**2
        if x < x0+CORNER and y > y1-CORNER:
            return (x-(x0+CORNER))**2 + (y-(y1-CORNER))**2 <= CORNER**2
        if x > x1-CORNER and y > y1-CORNER:
            return (x-(x1-CORNER))**2 + (y-(y1-CORNER))**2 <= CORNER**2
        return True

    # Plus center (18, 32), Minus center (46, 32)
    BAR_LEN = 6   # half-length of bar
    BAR_THK = 2   # half-thickness of bar

    def in_plus(x, y):
        px, py = 18, 32
        h = (px-BAR_LEN <= x <= px+BAR_LEN) and (py-BAR_THK <= y <= py+BAR_THK)
        v = (px-BAR_THK <= x <= px+BAR_THK) and (py-BAR_LEN <= y <= py+BAR_LEN)
        return h or v

    def in_minus(x, y):
        px, py = 46, 32
        return (px-BAR_LEN <= x <= px+BAR_LEN) and (py-BAR_THK <= y <= py+BAR_THK)

    rows_data = []
    for y in range(SIZE):
        row = bytearray([0])  # PNG filter byte: None
        for x in range(SIZE):
            if in_roundrect(x, y):
                row.extend(YELLOW if (in_plus(x, y) or in_minus(x, y)) else DARK)
            else:
                row.extend(TRANS)
        rows_data.append(bytes(row))

    raw        = b''.join(rows_data)
    compressed = zlib.compress(raw, 9)

    def chunk(name, data):
        crc = zlib.crc32(name + data) & 0xffffffff
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', crc)

    ihdr      = struct.pack('>IIBBBBB', SIZE, SIZE, 8, 6, 0, 0, 0)  # colour type 6 = RGBA
    png_bytes = (
        b'\x89PNG\r\n\x1a\n' +
        chunk(b'IHDR', ihdr) +
        chunk(b'IDAT', compressed) +
        chunk(b'IEND', b'')
    )

    for size in ('48x48', '64x64', '128x128'):
        icon_dir = os.path.expanduser(f'~/.local/share/icons/hicolor/{size}/apps')
        os.makedirs(icon_dir, exist_ok=True)
        with open(os.path.join(icon_dir, 'pirate_calc.png'), 'wb') as f:
            f.write(png_bytes)

    return os.path.expanduser('~/.local/share/icons/hicolor/64x64/apps/pirate_calc.png')


# ── Calculator ────────────────────────────────────────────────────────────────

class Calculator:
    def __init__(self, root):
        self.root = root
        self.root.title("☠ Pirate Calc")
        self.root.resizable(False, False)
        self.root.configure(bg="#1e1e1e")

        # Set yellow dot icon
        try:
            icon_path = _make_dot_icon()
            self._icon = tk.PhotoImage(file=icon_path)
            root.iconphoto(True, self._icon)
        except Exception:
            pass

        self.C = {
            "bg":         "#1e1e1e",
            "display_bg": "#111111",
            "history_bg": "#161616",
            "btn":        "#2e2e2e",
            "btn_fg":     "#f0f0f0",
            "op":         "#0a84ff",
            "eq":         "#ff9f0a",
            "clear":      "#ff453a",
            "back":       "#444444",
            "ms":         "#5e3a8a",
            "mr":         "#1a5276",
            "mem_fg":     "#cccccc",
            "mem_val":    "#888888",
            "hist_white": "#ffffff",
            "hist_new":   "#ffd700",
        }

        self.expression = ""
        self.result_displayed = False
        self.memories = [0.0] * 6

        self.left = tk.Frame(self.root, bg=self.C["bg"])
        self.left.grid(row=0, column=0, sticky="nsew", padx=(10, 4), pady=10)

        self.right = tk.Frame(self.root, bg=self.C["history_bg"])
        self.right.grid(row=0, column=1, sticky="nsew", padx=(4, 10), pady=10)

        self._build_display()
        self._build_memory()
        self._build_buttons()
        self._build_history()

        self.root.bind("<Key>", self._key_press)

    # ── Display ───────────────────────────────────────────────────────────────

    def _build_display(self):
        f = tk.Frame(self.left, bg=self.C["display_bg"], padx=12, pady=8)
        f.pack(fill="x", pady=(0, 6))

        self.expr_var   = tk.StringVar(value="")
        self.result_var = tk.StringVar(value="0")

        tk.Label(f, textvariable=self.expr_var,
                 bg=self.C["display_bg"], fg="#666666",
                 font=("Monospace", 10), anchor="e", width=26
                 ).pack(fill="x")

        tk.Label(f, textvariable=self.result_var,
                 bg=self.C["display_bg"], fg="#ffffff",
                 font=("Monospace", 22, "bold"), anchor="e", width=26
                 ).pack(fill="x")

    # ── Memory ────────────────────────────────────────────────────────────────

    def _build_memory(self):
        outer = tk.Frame(self.left, bg=self.C["bg"])
        outer.pack(fill="x", pady=(0, 4))

        for i in range(6):
            outer.columnconfigure(i, weight=1)

        self.mem_val_labels = []
        for i in range(6):
            col = tk.Frame(outer, bg=self.C["bg"])
            col.grid(row=0, column=i, padx=2, sticky="ew")

            tk.Button(col, text=f"MS{i+1}",
                      bg=self.C["ms"], fg=self.C["mem_fg"],
                      font=("Sans", 8, "bold"), height=1,
                      relief="flat", cursor="hand2",
                      command=lambda idx=i: self._mem_save(idx)
                      ).pack(fill="x", pady=(0, 2))

            tk.Button(col, text=f"MR{i+1}",
                      bg=self.C["mr"], fg=self.C["mem_fg"],
                      font=("Sans", 8, "bold"), height=1,
                      relief="flat", cursor="hand2",
                      command=lambda idx=i: self._mem_recall(idx)
                      ).pack(fill="x", pady=(0, 1))

            lbl = tk.Label(col, text="0",
                           bg=self.C["bg"], fg=self.C["mem_val"],
                           font=("Monospace", 7), anchor="center")
            lbl.pack(fill="x")
            self.mem_val_labels.append(lbl)

    # ── Main buttons ──────────────────────────────────────────────────────────

    def _build_buttons(self):
        f = tk.Frame(self.left, bg=self.C["bg"])
        f.pack(fill="x", anchor="e")

        for i in range(4):
            f.columnconfigure(i, weight=1)

        layout = [
            [("C",  "clear", "clear",   1), ("⌫",  "back", "back",    1),
             ("%",  "btn",   "percent", 1), ("√",  "op",   "sqrt",    1)],
            [("(",  "btn",   "(",       1), (")",  "btn",  ")",       1),
             ("x²", "btn",   "sq",      1), ("÷",  "op",   "/",       1)],
            [("7",  "btn",   "7",       1), ("8",  "btn",  "8",       1),
             ("9",  "btn",   "9",       1), ("×",  "op",   "*",       1)],
            [("4",  "btn",   "4",       1), ("5",  "btn",  "5",       1),
             ("6",  "btn",   "6",       1), ("−",  "op",   "-",       1)],
            [("1",  "btn",   "1",       1), ("2",  "btn",  "2",       1),
             ("3",  "btn",   "3",       1), ("+",  "op",   "+",       1)],
            [("±",  "btn",   "negate",  1), ("0",  "btn",  "0",       1),
             (".",  "btn",   ".",       1), ("=",  "eq",   "=",       1)],
        ]

        for r, row in enumerate(layout):
            c = 0
            for label, color_key, action, span in row:
                tk.Button(f, text=label,
                          bg=self.C[color_key], fg=self.C["btn_fg"],
                          font=("Sans", 13, "bold"),
                          height=2,
                          relief="flat", cursor="hand2",
                          command=lambda a=action: self._press(a)
                          ).grid(row=r, column=c, columnspan=span,
                                 padx=2, pady=2, sticky="ew")
                c += span

    # ── History panel ─────────────────────────────────────────────────────────

    def _build_history(self):
        tk.Label(self.right, text="History",
                 bg=self.C["history_bg"], fg="#444444",
                 font=("Sans", 9, "bold"), anchor="w"
                 ).pack(fill="x", padx=8, pady=(6, 2))

        self.history_text = tk.Text(
            self.right,
            bg=self.C["history_bg"], fg=self.C["hist_white"],
            font=("Monospace", 10),
            width=22, height=20,
            relief="flat", state="disabled",
            wrap="none", cursor="arrow",
            selectbackground=self.C["history_bg"],
        )
        self.history_text.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.history_text.tag_config("white", foreground=self.C["hist_white"])
        self.history_text.tag_config("new",   foreground=self.C["hist_new"])

    def _add_history(self, expr, result):
        t = self.history_text
        t.config(state="normal")

        # Previous newest line → white
        t.tag_remove("new", "1.0", "end")
        t.tag_add("white", "1.0", "end")

        # Insert new line at top in yellow
        line = f"{expr} = {result}\n"
        t.insert("1.0", line, "new")

        t.config(state="disabled")

    # ── Button logic ──────────────────────────────────────────────────────────

    def _press(self, action):
        if action == "clear":
            self.expression = ""
            self.expr_var.set("")
            self.result_var.set("0")
            self.result_displayed = False

        elif action == "back":
            if self.result_displayed:
                self.expression = ""
                self.result_var.set("0")
                self.result_displayed = False
            else:
                self.expression = self.expression[:-1]
                self.expr_var.set(self.expression)
                self.result_var.set(self.expression if self.expression else "0")

        elif action == "=":
            self._calculate()

        elif action == "negate":
            self._negate()

        elif action == "percent":
            self._percent()

        elif action == "sqrt":
            self._sqrt()

        elif action == "sq":
            self._square()

        else:
            if self.result_displayed and action not in "+-*/)":
                self.expression = ""
                self.result_displayed = False
            elif self.result_displayed and action in "+-*/":
                self.expression = self.result_var.get()
                self.result_displayed = False
            self.expression += action
            self.expr_var.set(self.expression)
            self.result_var.set(self.expression)

    def _calculate(self):
        try:
            expr = self.expression
            result = eval(self._clean_expr(expr))
            fmt_result = self._fmt(result)
            self.expr_var.set(expr + "  =")
            self.result_var.set(fmt_result)
            self.result_displayed = True
            self._add_history(expr, fmt_result)
        except Exception:
            self.result_var.set("Error")
            self.expression = ""
            self.result_displayed = False

    def _negate(self):
        try:
            val = -float(eval(self._clean_expr(self.expression))) if self.expression else 0.0
            self.expression = self._fmt(val)
            self.expr_var.set(self.expression)
            self.result_var.set(self.expression)
        except Exception:
            pass

    def _percent(self):
        try:
            val = float(eval(self._clean_expr(self.expression))) / 100
            self.expression = self._fmt(val)
            self.expr_var.set(self.expression)
            self.result_var.set(self.expression)
        except Exception:
            pass

    def _sqrt(self):
        try:
            expr = self.expression
            val = float(eval(self._clean_expr(expr))) ** 0.5
            fmt = self._fmt(val)
            self.expr_var.set(f"√({expr})  =")
            self.expression = fmt
            self.result_var.set(fmt)
            self.result_displayed = True
            self._add_history(f"√({expr})", fmt)
        except Exception:
            self.result_var.set("Error")
            self.expression = ""

    def _square(self):
        try:
            expr = self.expression
            val = float(eval(self._clean_expr(expr))) ** 2
            fmt = self._fmt(val)
            self.expr_var.set(f"({expr})²  =")
            self.expression = fmt
            self.result_var.set(fmt)
            self.result_displayed = True
            self._add_history(f"({expr})²", fmt)
        except Exception:
            self.result_var.set("Error")
            self.expression = ""

    # ── Memory ────────────────────────────────────────────────────────────────

    def _mem_save(self, idx):
        try:
            val = float(eval(self._clean_expr(self.expression))) if self.expression else float(self.result_var.get())
            self.memories[idx] = val
            self.mem_val_labels[idx].config(text=self._fmt(val))
        except Exception:
            pass

    def _mem_recall(self, idx):
        val_str = self._fmt(self.memories[idx])
        if self.result_displayed:
            self.expression = val_str
            self.result_displayed = False
        else:
            self.expression += val_str
        self.expr_var.set(self.expression)
        self.result_var.set(val_str)

    # ── Keyboard ──────────────────────────────────────────────────────────────

    def _key_press(self, event):
        key    = event.char
        keysym = event.keysym
        if key in "0123456789.+-*/()":
            self._press(key)
        elif keysym in ("Return", "KP_Enter"):
            self._press("=")
        elif keysym == "BackSpace":
            self._press("back")
        elif keysym == "Escape":
            self._press("clear")
        elif key == "%":
            self._press("percent")

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _clean_expr(expr):
        # Strip leading zeros from integer tokens (e.g. 08 → 8, 007 → 7)
        # but leave decimals like 0.5 untouched
        return re.sub(r'(?<![.\d])0+([1-9])', r'\1', expr)

    @staticmethod
    def _fmt(val):
        if isinstance(val, float) and val == int(val):
            return str(int(val))
        s = str(round(val, 10))
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return s


if __name__ == "__main__":
    root = tk.Tk()
    Calculator(root)
    root.mainloop()
