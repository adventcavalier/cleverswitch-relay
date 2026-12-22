#!/bin/bash
# The part of the install that needs no network: the USB gadget and the serial console login.
# firstboot.sh runs it before waiting for Wi-Fi, so a Pi that never gets online can still be
# reached over USB from a laptop (with hidrelay/serial-console on the boot partition).
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
install -m 0755 "$SRC/hidrelay-gadget.sh" /usr/local/bin/hidrelay-gadget
install -m 0644 "$SRC/systemd/hidrelay-gadget.service" /etc/systemd/system/

# Logged in automatically, since the relay user has no password and anyone holding the Pi can
# read its card anyway.
mkdir -p /etc/systemd/system/serial-getty@ttyGS0.service.d
cat > /etc/systemd/system/serial-getty@ttyGS0.service.d/autologin.conf <<'UNIT'
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin relay --keep-baud 115200,57600,38400,9600 %I $TERM
UNIT

systemctl daemon-reload
systemctl enable hidrelay-gadget.service serial-getty@ttyGS0.service
systemctl start hidrelay-gadget.service || true
systemctl start --no-block serial-getty@ttyGS0.service || true
