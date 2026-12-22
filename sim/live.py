#!/usr/bin/env python3
"""Type at the relay and watch what the console would receive.

Each line you enter is typed on a virtual Bluetooth keyboard, key by key, and every HID report the
relay sends is printed decoded. Commands: /click, /right, /move X Y, /scroll N, /drop (keyboard
disconnects), /back (it reconnects), /quit.
"""
import os
import subprocess
import sys
import tempfile
import threading
import time

from evdev import ecodes as e

sys.path.insert(0, os.path.dirname(__file__))
import hid_decode  # noqa: E402
from test_relay import make_keyboard, make_mouse, RELAY  # noqa: E402

SHIFTED = {'!': '1', '@': '2', '#': '3', '$': '4', '%': '5', '^': '6', '&': '7', '*': '8', '(': '9', ')': '0',
           '_': 'MINUS', '+': 'EQUAL', '{': 'LEFTBRACE', '}': 'RIGHTBRACE', '|': 'BACKSLASH', ':': 'SEMICOLON',
           '"': 'APOSTROPHE', '<': 'COMMA', '>': 'DOT', '?': 'SLASH', '~': 'GRAVE'}
PLAIN = {' ': 'SPACE', '-': 'MINUS', '=': 'EQUAL', '[': 'LEFTBRACE', ']': 'RIGHTBRACE', '\\': 'BACKSLASH',
         ';': 'SEMICOLON', "'": 'APOSTROPHE', ',': 'COMMA', '.': 'DOT', '/': 'SLASH', '`': 'GRAVE'}


def key_for(ch):
    if ch.isalpha():
        return getattr(e, 'KEY_' + ch.upper()), ch.isupper()
    if ch.isdigit():
        return getattr(e, 'KEY_' + ch), False
    if ch in PLAIN:
        return getattr(e, 'KEY_' + PLAIN[ch]), False
    if ch in SHIFTED:
        return getattr(e, 'KEY_' + SHIFTED[ch]), True
    return None, False


def press(ui, code, value):
    ui.write(e.EV_KEY, code, value)
    ui.syn()
    time.sleep(0.01)


def watch(path, size, decode):
    fd = os.open(path, os.O_RDONLY)
    buf = b''
    while chunk := os.read(fd, 4096):
        buf += chunk
        while len(buf) >= size:
            print('   ->', decode(buf[:size]), flush=True)
            buf = buf[size:]


def main():
    tmp = tempfile.mkdtemp()
    paths = [os.path.join(tmp, n) for n in ('hidg0', 'hidg1')]
    for p in paths:
        os.mkfifo(p)
    for p, size, decode in ((paths[0], 8, hid_decode.keyboard), (paths[1], 4, hid_decode.mouse)):
        threading.Thread(target=watch, args=(p, size, decode), daemon=True).start()
    kbd, mou = make_keyboard(), make_mouse()
    env = dict(os.environ, HIDRELAY_KEYBOARD=paths[0], HIDRELAY_MOUSE=paths[1],
               HIDRELAY_MATCH=r"\(sim\)$", HIDRELAY_RESCAN="0.5")
    relay = subprocess.Popen([sys.executable, '-u', RELAY], env=env)
    time.sleep(1.5)
    print(__doc__)
    try:
        for line in sys.stdin:
            line = line.rstrip('\n')
            words = line.split()
            if line == '/quit':
                break
            elif line == '/click' or line == '/right':
                button = e.BTN_LEFT if line == '/click' else e.BTN_RIGHT
                mou.write(e.EV_KEY, button, 1); mou.syn(); time.sleep(0.05)
                mou.write(e.EV_KEY, button, 0); mou.syn()
            elif words and words[0] == '/move' and len(words) == 3:
                mou.write(e.EV_REL, e.REL_X, int(words[1])); mou.write(e.EV_REL, e.REL_Y, int(words[2])); mou.syn()
            elif words and words[0] == '/scroll' and len(words) == 2:
                mou.write(e.EV_REL, e.REL_WHEEL, int(words[1])); mou.syn()
            elif line == '/drop':
                kbd.close()
            elif line == '/back':
                kbd = make_keyboard()
            else:
                for ch in line:
                    code, shift = key_for(ch)
                    if code is None:
                        print(f'   (no key for {ch!r})')
                        continue
                    if shift:
                        press(kbd, e.KEY_LEFTSHIFT, 1)
                    press(kbd, code, 1)
                    press(kbd, code, 0)
                    if shift:
                        press(kbd, e.KEY_LEFTSHIFT, 0)
                press(kbd, e.KEY_ENTER, 1)
                press(kbd, e.KEY_ENTER, 0)
            time.sleep(0.3)
    finally:
        relay.terminate()


if __name__ == '__main__':
    main()
