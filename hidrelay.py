#!/usr/bin/env python3
"""Relay Bluetooth keyboards and mice to the host through the USB HID gadget.

Reads every keyboard and mouse that Linux exposes as an input device (the
Bluetooth K950 and M750 once paired), grabs them so the Pi's console ignores
them, and writes standard HID reports to /dev/hidg0 (keyboard) and /dev/hidg1
(mouse). New devices are picked up automatically, so Bluetooth reconnects and
channel switches need no restart.
"""
import asyncio
import errno
import logging
import os
import re

import evdev
from evdev import ecodes as e

# Overridable so sim/ can point the relay at pipes instead of real gadget nodes,
# and at its own virtual devices instead of every keyboard on the machine.
KEYBOARD_GADGET = os.environ.get("HIDRELAY_KEYBOARD", "/dev/hidg0")
MOUSE_GADGET = os.environ.get("HIDRELAY_MOUSE", "/dev/hidg1")
DEVICE_MATCH = os.environ.get("HIDRELAY_MATCH", "")
RESCAN_SECONDS = float(os.environ.get("HIDRELAY_RESCAN", "2"))

MODIFIER_BITS = {
    e.KEY_LEFTCTRL: 0x01, e.KEY_LEFTSHIFT: 0x02, e.KEY_LEFTALT: 0x04, e.KEY_LEFTMETA: 0x08,
    e.KEY_RIGHTCTRL: 0x10, e.KEY_RIGHTSHIFT: 0x20, e.KEY_RIGHTALT: 0x40, e.KEY_RIGHTMETA: 0x80,
}


def build_usage_map():
    """Linux key code to HID keyboard usage ID."""
    m = {}
    for i, ch in enumerate("abcdefghijklmnopqrstuvwxyz"):
        m[getattr(e, "KEY_" + ch.upper())] = 0x04 + i
    for i, d in enumerate("1234567890"):
        m[getattr(e, "KEY_" + d)] = 0x1E + i
    named = {
        "ENTER": 0x28, "ESC": 0x29, "BACKSPACE": 0x2A, "TAB": 0x2B, "SPACE": 0x2C,
        "MINUS": 0x2D, "EQUAL": 0x2E, "LEFTBRACE": 0x2F, "RIGHTBRACE": 0x30,
        "BACKSLASH": 0x31, "SEMICOLON": 0x33, "APOSTROPHE": 0x34, "GRAVE": 0x35,
        "COMMA": 0x36, "DOT": 0x37, "SLASH": 0x38, "CAPSLOCK": 0x39,
        "SYSRQ": 0x46, "SCROLLLOCK": 0x47, "PAUSE": 0x48, "INSERT": 0x49, "HOME": 0x4A,
        "PAGEUP": 0x4B, "DELETE": 0x4C, "END": 0x4D, "PAGEDOWN": 0x4E, "RIGHT": 0x4F,
        "LEFT": 0x50, "DOWN": 0x51, "UP": 0x52, "NUMLOCK": 0x53, "KPSLASH": 0x54,
        "KPASTERISK": 0x55, "KPMINUS": 0x56, "KPPLUS": 0x57, "KPENTER": 0x58,
        "KPDOT": 0x63, "102ND": 0x64, "COMPOSE": 0x65, "KP0": 0x62,
    }
    for name, usage in named.items():
        m[getattr(e, "KEY_" + name)] = usage
    for i in range(1, 13):
        m[getattr(e, "KEY_F%d" % i)] = 0x3A + i - 1
    for i in range(1, 10):
        m[getattr(e, "KEY_KP%d" % i)] = 0x59 + i - 1
    return m


USAGE = build_usage_map()
MOUSE_BUTTON_BITS = {
    e.BTN_LEFT: 0x01, e.BTN_RIGHT: 0x02, e.BTN_MIDDLE: 0x04, e.BTN_SIDE: 0x08, e.BTN_EXTRA: 0x10,
}


class Gadget:
    """Non-blocking writer for one HID gadget node. Drops reports while the host is
    off or unplugged instead of stalling the relay."""

    def __init__(self, path):
        self.path = path
        self.fd = None

    def write(self, report):
        if self.fd is None:
            try:
                self.fd = os.open(self.path, os.O_RDWR | os.O_NONBLOCK)
            except OSError:
                return
        try:
            os.write(self.fd, report)
        except OSError as exc:
            if exc.errno not in (errno.EAGAIN, errno.ESHUTDOWN, errno.EPIPE, errno.ENODEV):
                logging.warning("%s: %s", self.path, exc)
            if exc.errno in (errno.ESHUTDOWN, errno.ENODEV, errno.EPIPE):
                os.close(self.fd)
                self.fd = None


class Relay:
    def __init__(self):
        self.keyboard = Gadget(KEYBOARD_GADGET)
        self.mouse = Gadget(MOUSE_GADGET)
        self.modifiers = 0
        self.keys = []          # pressed HID usages in press order, max 6 reported
        self.buttons = 0
        self.dx = self.dy = self.wheel = 0
        self.devices = {}       # path -> task

    # keyboard
    def key(self, code, value):
        if code in MODIFIER_BITS:
            if value:
                self.modifiers |= MODIFIER_BITS[code]
            else:
                self.modifiers &= ~MODIFIER_BITS[code]
        elif code in USAGE:
            usage = USAGE[code]
            if value == 1 and usage not in self.keys:
                self.keys.append(usage)
            elif value == 0 and usage in self.keys:
                self.keys.remove(usage)
            elif value == 2:
                return  # autorepeat: the host repeats on its own
        else:
            return
        pressed = self.keys[:6] + [0] * (6 - min(len(self.keys), 6))
        self.keyboard.write(bytes([self.modifiers, 0] + pressed))

    # mouse
    def button(self, code, value):
        bit = MOUSE_BUTTON_BITS.get(code)
        if bit is None:
            return
        self.buttons = self.buttons | bit if value else self.buttons & ~bit
        self.flush_mouse(force=True)

    def flush_mouse(self, force=False):
        if not (force or self.dx or self.dy or self.wheel):
            return
        while True:
            x = max(-127, min(127, self.dx))
            y = max(-127, min(127, self.dy))
            w = max(-127, min(127, self.wheel))
            self.dx -= x
            self.dy -= y
            self.wheel -= w
            self.mouse.write(bytes([self.buttons, x & 0xFF, y & 0xFF, w & 0xFF]))
            if not (self.dx or self.dy or self.wheel):
                break

    def release_all(self):
        self.modifiers = 0
        self.keys = []
        self.buttons = 0
        self.keyboard.write(bytes(8))
        self.mouse.write(bytes(4))

    async def read_device(self, dev):
        logging.info("relaying %s (%s)", dev.name, dev.path)
        try:
            dev.grab()
        except OSError:
            pass
        try:
            async for ev in dev.async_read_loop():
                if ev.type == e.EV_KEY:
                    if ev.code in MOUSE_BUTTON_BITS:
                        self.button(ev.code, ev.value)
                    else:
                        self.key(ev.code, ev.value)
                elif ev.type == e.EV_REL:
                    if ev.code == e.REL_X:
                        self.dx += ev.value
                    elif ev.code == e.REL_Y:
                        self.dy += ev.value
                    elif ev.code == e.REL_WHEEL:
                        self.wheel += ev.value
                elif ev.type == e.EV_SYN and ev.code == e.SYN_REPORT:
                    self.flush_mouse()
        except OSError:
            logging.info("lost %s (%s)", dev.name, dev.path)
        finally:
            self.devices.pop(dev.path, None)
            self.release_all()  # never leave a key stuck down on the host

    @staticmethod
    def wanted(dev):
        if DEVICE_MATCH and not re.search(DEVICE_MATCH, dev.name):
            return False
        caps = dev.capabilities()
        keys = caps.get(e.EV_KEY, [])
        rels = caps.get(e.EV_REL, [])
        return e.KEY_A in keys or (e.REL_X in rels and e.BTN_LEFT in keys)

    async def run(self):
        while True:
            for path in evdev.list_devices():
                if path in self.devices:
                    continue
                try:
                    dev = evdev.InputDevice(path)
                except OSError:
                    continue
                if self.wanted(dev):
                    self.devices[path] = asyncio.ensure_future(self.read_device(dev))
                else:
                    dev.close()
            await asyncio.sleep(RESCAN_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    asyncio.run(Relay().run())
