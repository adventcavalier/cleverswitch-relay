#!/usr/bin/env python3
"""End-to-end check of hidrelay.py without a Pi, a console or Bluetooth.

Creates a virtual keyboard and mouse with uinput (named like the Logitech pair, so they look like
what BlueZ creates after pairing), runs the real relay against them with its gadget nodes swapped
for pipes, and checks every HID report that comes out. Needs Linux with /dev/uinput, which the
Docker Desktop VM has: see sim/run.sh.
"""
import os
import subprocess
import sys
import tempfile
import time

from evdev import UInput, ecodes as e

sys.path.insert(0, os.path.dirname(__file__))
import hid_decode  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RELAY = os.path.join(HERE, "..", "hidrelay.py")
SETTLE = 0.15

failures = 0


class Pipe:
    def __init__(self, path, size):
        os.mkfifo(path)
        self.size = size
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.buf = b""

    def reports(self):
        time.sleep(SETTLE)
        try:
            while chunk := os.read(self.fd, 4096):
                self.buf += chunk
        except BlockingIOError:
            pass
        out = []
        while len(self.buf) >= self.size:
            out.append(self.buf[: self.size])
            self.buf = self.buf[self.size:]
        return out


def check(name, got, want):
    global failures
    ok = got == want
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}")
    if not ok:
        print("   want:", [r.hex() for r in want])
        print("   got: ", [r.hex() for r in got])
    for r in got:
        print("        ", (hid_decode.keyboard if len(r) == 8 else hid_decode.mouse)(r))


def kb(mod=0, *keys):
    keys = list(keys) + [0] * (6 - len(keys))
    return bytes([mod, 0, *keys])


def ms(buttons=0, dx=0, dy=0, wheel=0):
    return bytes([buttons, dx & 0xFF, dy & 0xFF, wheel & 0xFF])


def tap(ui, *codes):
    for c in codes:
        ui.write(e.EV_KEY, c, 1)
        ui.syn()
    for c in reversed(codes):
        ui.write(e.EV_KEY, c, 0)
        ui.syn()


def make_keyboard():
    return UInput({e.EV_KEY: list(range(1, 249))}, name="Logitech K950 (sim)", bustype=e.BUS_BLUETOOTH)


def make_mouse():
    return UInput({
        e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE, e.BTN_SIDE, e.BTN_EXTRA],
        e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL],
    }, name="Logitech M750 (sim)", bustype=e.BUS_BLUETOOTH)


def main():
    tmp = tempfile.mkdtemp()
    keyboard = Pipe(os.path.join(tmp, "hidg0"), 8)
    mouse = Pipe(os.path.join(tmp, "hidg1"), 4)
    kbd, mou = make_keyboard(), make_mouse()

    env = dict(os.environ, HIDRELAY_KEYBOARD=keyboard_path(tmp, 0), HIDRELAY_MOUSE=keyboard_path(tmp, 1),
               HIDRELAY_MATCH=r"\(sim\)$", HIDRELAY_RESCAN="0.3",
               HIDRELAY_PASTE_CMD="printf 'Hi! a@b\\n\\nzz \\303\\251\\342\\200\\246\\n'")  # "...zz é…" plus a newline
    relay = subprocess.Popen([sys.executable, "-u", RELAY], env=env)
    try:
        time.sleep(1.5)  # first scan finds and grabs both devices

        tap(kbd, e.KEY_A)
        check("tap a", keyboard.reports(), [kb(0, 0x04), kb()])

        tap(kbd, e.KEY_LEFTSHIFT, e.KEY_A)
        check("shift+a", keyboard.reports(), [kb(0x02), kb(0x02, 0x04), kb(0x02), kb()])

        tap(kbd, e.KEY_LEFTCTRL, e.KEY_LEFTALT, e.KEY_DELETE)
        check("ctrl+alt+delete", keyboard.reports(),
              [kb(0x01), kb(0x05), kb(0x05, 0x4C), kb(0x05), kb(0x01), kb()])

        tap(kbd, e.KEY_LEFTCTRL, e.KEY_V)
        time.sleep(0.6)
        S = 0x02
        typed = [kb(S, 0x0B), kb(0, 0x0C), kb(S, 0x1E), kb(0, 0x2C), kb(0, 0x04), kb(S, 0x1F), kb(0, 0x05),
                 kb(0, 0x28), kb(), kb(0, 0x28), kb(0, 0x1D), kb(), kb(0, 0x1D), kb(0, 0x2C), kb(0, 0x08),
                 kb(0, 0x37), kb(), kb(0, 0x37), kb(), kb(0, 0x37)]
        check("ctrl+v types the synced clipboard instead of sending ctrl+v", keyboard.reports(),
              [kb(0x01), kb()] + typed + [kb(), kb()])

        for c in (e.KEY_A, e.KEY_B, e.KEY_C, e.KEY_D, e.KEY_E, e.KEY_F, e.KEY_G):
            kbd.write(e.EV_KEY, c, 1)
            kbd.syn()
        got = keyboard.reports()
        check("seventh key held is not reported (6 key rollover)", got[-1:], [kb(0, 4, 5, 6, 7, 8, 9)])
        for c in (e.KEY_A, e.KEY_B, e.KEY_C, e.KEY_D, e.KEY_E, e.KEY_F, e.KEY_G):
            kbd.write(e.EV_KEY, c, 0)
            kbd.syn()
        check("all released", keyboard.reports()[-1:], [kb()])

        kbd.write(e.EV_KEY, e.KEY_W, 1); kbd.syn()
        for _ in range(5):
            kbd.write(e.EV_KEY, e.KEY_W, 2); kbd.syn()
        kbd.write(e.EV_KEY, e.KEY_W, 0); kbd.syn()
        check("autorepeat is left to the host", keyboard.reports(), [kb(0, 0x1A), kb()])

        mou.write(e.EV_REL, e.REL_X, 300); mou.write(e.EV_REL, e.REL_Y, -5); mou.syn()
        check("move 300 right is split into 8 bit reports", mouse.reports(),
              [ms(0, 127, -5), ms(0, 127), ms(0, 46)])

        mou.write(e.EV_KEY, e.BTN_LEFT, 1); mou.syn()
        mou.write(e.EV_REL, e.REL_WHEEL, -1); mou.syn()
        mou.write(e.EV_KEY, e.BTN_LEFT, 0); mou.syn()
        check("click and scroll", mouse.reports(), [ms(1), ms(1, wheel=-1), ms(0)])

        kbd.write(e.EV_KEY, e.KEY_LEFTSHIFT, 1); kbd.syn()
        kbd.write(e.EV_KEY, e.KEY_X, 1); kbd.syn()
        keyboard.reports()
        kbd.close()  # Bluetooth drops, or the keyboard switches channel, with keys down
        time.sleep(0.5)
        check("keys held when the keyboard drops are released", keyboard.reports()[-1:], [kb()])
        mouse.reports()

        kbd = make_keyboard()  # switches back
        time.sleep(1.5)
        tap(kbd, e.KEY_ENTER)
        check("keyboard is picked up again after it reconnects", keyboard.reports(), [kb(0, 0x28), kb()])
    finally:
        relay.terminate()
        relay.wait()
        kbd.close()
        mou.close()

    print("\nALL PASS" if not failures else f"\n{failures} FAILED")
    sys.exit(1 if failures else 0)


def keyboard_path(tmp, n):
    return os.path.join(tmp, f"hidg{n}")


if __name__ == "__main__":
    main()
