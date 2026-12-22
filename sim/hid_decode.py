"""Turn the relay's HID reports back into readable text: what the host would see."""
from evdev import ecodes as e

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hidrelay import USAGE  # noqa: E402

USAGE_NAME = {usage: e.KEY[code].removeprefix("KEY_") if isinstance(e.KEY[code], str) else e.KEY[code][0].removeprefix("KEY_")
              for code, usage in USAGE.items()}
MODIFIERS = ["LCtrl", "LShift", "LAlt", "LMeta", "RCtrl", "RShift", "RAlt", "RMeta"]
BUTTONS = ["Left", "Right", "Middle", "Side", "Extra"]


def keyboard(report):
    mods = [name for bit, name in enumerate(MODIFIERS) if report[0] & (1 << bit)]
    keys = [USAGE_NAME.get(u, f"0x{u:02x}") for u in report[2:] if u]
    held = mods + keys
    return "keyboard: " + ("+".join(held) if held else "(all released)")


def signed(b):
    return b - 256 if b > 127 else b


def mouse(report):
    buttons = [name for bit, name in enumerate(BUTTONS) if report[0] & (1 << bit)]
    parts = []
    if buttons:
        parts.append("buttons " + "+".join(buttons))
    dx, dy, wheel = (signed(b) for b in report[1:4])
    if dx or dy:
        parts.append(f"move {dx:+d},{dy:+d}")
    if wheel:
        parts.append(f"wheel {wheel:+d}")
    return "mouse: " + (", ".join(parts) if parts else "(idle)")
