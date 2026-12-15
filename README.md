# ☠ Pirate Calc

A dark-themed desktop calculator for Linux, built with PyQt6, with six memory slots and a calculation history pane.

![Python](https://img.shields.io/badge/python-3.9%2B-blue) ![License](https://img.shields.io/badge/license-MIT-green) ![Platform](https://img.shields.io/badge/platform-Linux-lightgrey)

## Features

- Six independent memory save (MS1–MS6) and recall (MR1–MR6) buttons
- Calculation history pane — newest entry highlighted in yellow, older entries in white
- Standard operations: `+ − × ÷`
- Extra operations: square root, square, percent, negate
- Parentheses support
- Keyboard input supported (Enter/=, Backspace, Esc/Delete, %)
- Double-click a history entry to reuse its result
- Safe expression evaluation (no `eval`)
- Dark theme
- Yellow dot app icon, auto-installed to KDE hicolor icon theme

## Requirements

- Python 3.9+
- PyQt6 (`sudo apt install python3-pyqt6`)

## Installation

```bash
git clone https://github.com/thereallgoingtolaughatyou/pirate-calc.git
cd pirate-calc
python3 pirate_calc.py
```

## Add to App Menu (KDE)

Copy the desktop entry to your local applications folder, pointing it at where you cloned the repo:

```bash
sed "s|/home/mxbox/pirate-calc|$PWD|" pirate-calc.desktop > ~/.local/share/applications/pirate-calc.desktop
kbuildsycoca6
```

The app icon is installed to `~/.local/share/icons/hicolor` the first time you run it.

Then search for **Pirate Calc** in your app launcher.

## Usage

| Button | Action |
|--------|--------|
| MS1–MS6 | Save current value to memory slot |
| MR1–MR6 | Recall value from memory slot |
| C | Clear |
| ⌫ | Backspace |
| = / Enter | Calculate |
| Esc / Delete | Clear |
| F11 | Full screen on/off |
| Right-click | Full screen, Keep on top, Clear history |
| Double-click history | Reuse that result |

## License

MIT — free to use, modify, and distribute.
