#!/usr/bin/env python3
"""☠ Pirate Calc: dark calculator with six memory slots and a history pane (PyQt6)."""
import ast
import operator
import os
import re
import sys

from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PyQt6.QtWidgets import (
    QApplication, QFrame, QMenu, QGridLayout, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

C = {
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

LAYOUT = [
    [("C", "clear", "clear"), ("⌫", "back", "back"), ("%", "btn", "percent"), ("√", "op", "sqrt")],
    [("(", "btn", "("), (")", "btn", ")"), ("x²", "btn", "sq"), ("÷", "op", "/")],
    [("7", "btn", "7"), ("8", "btn", "8"), ("9", "btn", "9"), ("×", "op", "*")],
    [("4", "btn", "4"), ("5", "btn", "5"), ("6", "btn", "6"), ("−", "op", "-")],
    [("1", "btn", "1"), ("2", "btn", "2"), ("3", "btn", "3"), ("+", "op", "+")],
    [("±", "btn", "negate"), ("0", "btn", "0"), (".", "btn", "."), ("=", "eq", "=")],
]


# ── Icon: yellow plus/minus on a dark rounded square ──────────────────────────

def make_icon_pixmap(size=64):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 64
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(45, 45, 45))
    p.drawRoundedRect(QRectF(3 * s, 3 * s, 58 * s, 58 * s), 8 * s, 8 * s)
    p.setBrush(QColor(255, 215, 0))
    bar_len, bar_thk = 13 * s, 5 * s
    p.drawRect(QRectF(18 * s - bar_len / 2, 32 * s - bar_thk / 2, bar_len, bar_thk))  # plus, horizontal
    p.drawRect(QRectF(18 * s - bar_thk / 2, 32 * s - bar_len / 2, bar_thk, bar_len))  # plus, vertical
    p.drawRect(QRectF(46 * s - bar_len / 2, 32 * s - bar_thk / 2, bar_len, bar_thk))  # minus
    p.end()
    return pm


def install_icons():
    """Write the icon into the hicolor theme so the menu entry can use Icon=pirate_calc."""
    icon = QIcon()
    for px in (48, 64, 128):
        pm = make_icon_pixmap(px)
        icon.addPixmap(pm)
        d = os.path.expanduser(f"~/.local/share/icons/hicolor/{px}x{px}/apps")
        try:
            os.makedirs(d, exist_ok=True)
            pm.save(os.path.join(d, "pirate_calc.png"), "PNG")
        except OSError:
            pass
    return icon


# ── Safe arithmetic evaluator (replaces eval) ─────────────────────────────────

_BIN = {ast.Add: operator.add, ast.Sub: operator.sub,
        ast.Mult: operator.mul, ast.Div: operator.truediv}
_UN = {ast.USub: operator.neg, ast.UAdd: operator.pos}


def _eval_node(n):
    if isinstance(n, ast.Expression):
        return _eval_node(n.body)
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
        return _BIN[type(n.op)](_eval_node(n.left), _eval_node(n.right))
    if isinstance(n, ast.UnaryOp) and type(n.op) in _UN:
        return _UN[type(n.op)](_eval_node(n.operand))
    raise ValueError("unsupported expression")


def evaluate(expr):
    # Strip leading zeros from integer tokens (08 → 8) but leave 0.5 alone
    expr = re.sub(r"(?<![.\d])0+([1-9])", r"\1", expr)
    return _eval_node(ast.parse(expr, mode="eval"))


def fmt(val):
    val = float(val)
    if val != val or val in (float("inf"), float("-inf")):
        raise ValueError("not finite")
    if val == int(val) and abs(val) < 1e16:
        return str(int(val))
    s = str(round(val, 10))
    if "." in s and "e" not in s:
        s = s.rstrip("0").rstrip(".")
    return s


# ── Window ────────────────────────────────────────────────────────────────────

class Calculator(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("☠ Pirate Calc")
        self.setWindowIcon(install_icons())
        self.setStyleSheet(f"background:{C['bg']};")

        self.expression = ""
        self.result_displayed = False
        self.memories = [0.0] * 6

        # All controls live in a fixed-size body, centred in the window, so full screen
        # just shows the calculator in the middle of the screen.
        self.body = QWidget(self)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.body, 0, Qt.AlignmentFlag.AlignCenter)
        root = QHBoxLayout(self.body)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        left = QVBoxLayout()
        left.setSpacing(6)
        root.addLayout(left)
        self._build_display(left)
        self._build_memory(left)
        self._build_buttons(left)
        self._build_history(root)

        self.body.setFixedSize(self.body.sizeHint())
        self._normal_size = self.sizeHint()
        self.setFixedSize(self._normal_size)

        # Way out of full screen: a visible button, F11, and the right-click menu.
        self.exit_fs_btn = self._button("✕  Exit full screen  (F11)", C["back"], C["btn_fg"], 10,
                                        self.toggle_fullscreen, 32)
        self.exit_fs_btn.setParent(self)
        self.exit_fs_btn.adjustSize()
        self.exit_fs_btn.hide()
        QShortcut(QKeySequence(Qt.Key.Key_F11), self, activated=self.toggle_fullscreen)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)

    # ── Window: full screen / keep on top ─────────────────────────────────────

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            self.showFullScreen()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == e.Type.WindowStateChange:
            # Also covers full screen / maximise switched on from the KDE window menu.
            QTimer.singleShot(0, self._sync_window_state)

    def _sync_window_state(self):
        big = bool(self.windowState() & (Qt.WindowState.WindowFullScreen | Qt.WindowState.WindowMaximized))
        if big:
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
        else:
            self.setFixedSize(self._normal_size)
        self.exit_fs_btn.setVisible(self.isFullScreen())
        self._place_exit_btn()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_exit_btn()

    def _place_exit_btn(self):
        b = self.exit_fs_btn
        b.move(self.width() - b.width() - 16, 16)
        b.raise_()

    def _context_menu(self, pos):
        m = QMenu(self)
        m.setStyleSheet(f"QMenu {{ background:{C['btn']}; color:{C['btn_fg']}; }}"
                        f"QMenu::item:selected {{ background:{C['op']}; }}")
        fs = QAction("Exit full screen" if self.isFullScreen() else "Full screen", m)
        fs.setShortcut(QKeySequence(Qt.Key.Key_F11))
        fs.triggered.connect(self.toggle_fullscreen)
        m.addAction(fs)
        top = QAction("Keep on top", m, checkable=True)
        top.setChecked(bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
        top.toggled.connect(self._set_on_top)
        m.addAction(top)
        m.addSeparator()
        m.addAction("Clear history", self.history.clear)
        m.exec(self.mapToGlobal(pos))

    def _set_on_top(self, on):
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        self.show()

    # ── Builders ──────────────────────────────────────────────────────────────

    def _build_display(self, parent):
        box = QFrame()
        box.setStyleSheet(f"background:{C['display_bg']}; border-radius:4px;")
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 8, 12, 8)
        v.setSpacing(2)
        self.expr_lbl = QLabel("")
        self.expr_lbl.setFont(QFont("Monospace", 10))
        self.expr_lbl.setStyleSheet("color:#666666;")
        self.result_lbl = QLabel("0")
        f = QFont("Monospace", 22)
        f.setBold(True)
        self.result_lbl.setFont(f)
        self.result_lbl.setStyleSheet("color:#ffffff;")
        for lbl in (self.expr_lbl, self.result_lbl):
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lbl.setMinimumWidth(320)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            v.addWidget(lbl)
        parent.addWidget(box)

    def _button(self, text, bg, fg, font_size, action, height):
        b = QPushButton(text)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # keyboard goes to the window, not a button
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setMinimumHeight(height)
        b.setStyleSheet(
            f"QPushButton {{ background:{bg}; color:{fg}; border:none; border-radius:4px;"
            f" font: bold {font_size}pt 'Sans'; }}"
            f"QPushButton:hover {{ background:{QColor(bg).lighter(125).name()}; }}"
            f"QPushButton:pressed {{ background:{QColor(bg).darker(130).name()}; }}"
        )
        b.clicked.connect(action)
        return b

    def _build_memory(self, parent):
        g = QGridLayout()
        g.setHorizontalSpacing(4)
        g.setVerticalSpacing(2)
        self.mem_labels = []
        for i in range(6):
            g.addWidget(self._button(f"MS{i+1}", C["ms"], C["mem_fg"], 8,
                                     lambda _=False, i=i: self._mem_save(i), 24), 0, i)
            g.addWidget(self._button(f"MR{i+1}", C["mr"], C["mem_fg"], 8,
                                     lambda _=False, i=i: self._mem_recall(i), 24), 1, i)
            lbl = QLabel("0")
            lbl.setFont(QFont("Monospace", 7))
            lbl.setStyleSheet(f"color:{C['mem_val']};")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            g.addWidget(lbl, 2, i)
            self.mem_labels.append(lbl)
        parent.addLayout(g)

    def _build_buttons(self, parent):
        g = QGridLayout()
        g.setSpacing(4)
        for r, row in enumerate(LAYOUT):
            for c, (label, color, action) in enumerate(row):
                g.addWidget(self._button(label, C[color], C["btn_fg"], 13,
                                         lambda _=False, a=action: self.press(a), 52), r, c)
        parent.addLayout(g)

    def _build_history(self, parent):
        box = QFrame()
        box.setStyleSheet(f"background:{C['history_bg']}; border-radius:4px;")
        v = QVBoxLayout(box)
        v.setContentsMargins(8, 6, 8, 8)
        title = QLabel("History")
        f = QFont("Sans", 9)
        f.setBold(True)
        title.setFont(f)
        title.setStyleSheet("color:#444444;")
        v.addWidget(title)
        self.history = QListWidget()
        self.history.setFont(QFont("Monospace", 10))
        self.history.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.history.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.history.setStyleSheet(
            f"QListWidget {{ background:{C['history_bg']}; border:none; color:{C['hist_white']}; }}"
        )
        self.history.setMinimumWidth(220)
        self.history.setToolTip("Double-click an entry to reuse its result")
        self.history.itemDoubleClicked.connect(self._history_reuse)
        v.addWidget(self.history)
        parent.addWidget(box)

    # ── Display helpers ───────────────────────────────────────────────────────

    def _show(self, expr_text, result_text):
        self.expr_lbl.setText(expr_text)
        self.result_lbl.setText(result_text)

    def _error(self):
        self.result_lbl.setText("Error")
        self.expression = ""
        self.result_displayed = False

    def _add_history(self, expr, result):
        top = self.history.item(0)
        if top:
            top.setForeground(QColor(C["hist_white"]))
        item = QListWidgetItem(f"{expr} = {result}")
        item.setData(Qt.ItemDataRole.UserRole, result)
        item.setForeground(QColor(C["hist_new"]))
        self.history.insertItem(0, item)
        self.history.scrollToTop()

    def _history_reuse(self, item):
        self._insert_value(item.data(Qt.ItemDataRole.UserRole))

    # ── Button logic ──────────────────────────────────────────────────────────

    def press(self, action):
        if action == "clear":
            self.expression = ""
            self.result_displayed = False
            self._show("", "0")
        elif action == "back":
            if self.result_displayed:
                self.expression = ""
                self.result_displayed = False
                self.result_lbl.setText("0")
            else:
                self.expression = self.expression[:-1]
                self._show(self.expression, self.expression or "0")
        elif action == "=":
            self._calculate()
        elif action == "negate":
            self._replace_with(lambda v: -v)
        elif action == "percent":
            self._replace_with(lambda v: v / 100)
        elif action == "sqrt":
            self._unary(lambda v: v ** 0.5, "√({})", allow_negative=False)
        elif action == "sq":
            self._unary(lambda v: v ** 2, "({})²")
        else:
            if self.result_displayed:
                if action in "+-*/":
                    self.expression = self.result_lbl.text()
                elif action != ")":
                    self.expression = ""
                self.result_displayed = False
            self.expression += action
            self._show(self.expression, self.expression)

    def _calculate(self):
        expr = self.expression
        if not expr:
            return
        try:
            res = fmt(evaluate(expr))
        except Exception:
            return self._error()
        self.expression = res
        self.result_displayed = True
        self._show(expr + "  =", res)
        self._add_history(expr, res)

    def _current_value(self):
        if self.expression:
            return float(evaluate(self.expression))
        try:
            return float(self.result_lbl.text())
        except ValueError:
            return 0.0

    def _replace_with(self, fn):
        try:
            self.expression = fmt(fn(self._current_value()))
        except Exception:
            return
        self._show(self.expression, self.expression)

    def _unary(self, fn, template, allow_negative=True):
        expr = self.expression or self.result_lbl.text()
        try:
            v = self._current_value()
            if not allow_negative and v < 0:
                raise ValueError
            res = fmt(fn(v))
        except Exception:
            return self._error()
        label = template.format(expr)
        self.expression = res
        self.result_displayed = True
        self._show(label + "  =", res)
        self._add_history(label, res)

    # ── Memory ────────────────────────────────────────────────────────────────

    def _mem_save(self, i):
        try:
            v = self._current_value()
            text = fmt(v)
        except Exception:
            return
        self.memories[i] = v
        self.mem_labels[i].setText(text)
        self.mem_labels[i].setToolTip(text)

    def _mem_recall(self, i):
        self._insert_value(fmt(self.memories[i]))

    def _insert_value(self, val_str):
        if self.result_displayed:
            self.expression = val_str
            self.result_displayed = False
        else:
            self.expression += val_str
        self._show(self.expression, val_str)

    # ── Keyboard ──────────────────────────────────────────────────────────────

    def keyPressEvent(self, e):
        key, text = e.key(), e.text()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) or text == "=":
            self.press("=")
        elif key == Qt.Key.Key_Backspace:
            self.press("back")
        elif key in (Qt.Key.Key_Escape, Qt.Key.Key_Delete):
            self.press("clear")
        elif text == "%":
            self.press("percent")
        elif text and text in "0123456789.+-*/()":
            self.press(text)
        elif text == ",":
            self.press(".")
        else:
            super().keyPressEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Pirate Calc")
    app.setDesktopFileName("pirate-calc")
    w = Calculator()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
