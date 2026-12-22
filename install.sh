#!/bin/bash
# Installer. Runs on first boot from the boot partition, or inside the image build
# (image/build.sh), where it only installs and enables.
# Safe to rerun: sudo bash /boot/firmware/hidrelay/install.sh
set -euxo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
CLEVERSWITCH_REF="v2.3.0"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends bluez python3-evdev python3-venv python3-dev \
  git libhidapi-hidraw0 build-essential

bash "$SRC/early.sh"
install -m 0755 "$SRC/hidrelay.py" /usr/local/bin/hidrelay.py
install -m 0755 "$SRC/hidrelay-pair.sh" /usr/local/bin/hidrelay-pair
install -m 0644 "$SRC"/systemd/*.service /etc/systemd/system/

# Re-pairing with Just Works should never prompt.
mkdir -p /etc/bluetooth
if ! grep -q '^JustWorksRepairing' /etc/bluetooth/main.conf 2>/dev/null; then
  sed -i 's/^\[General\]/[General]\nJustWorksRepairing = always/' /etc/bluetooth/main.conf
fi

# CleverSwitch from source (the release binary is x86_64 only).
if [ ! -x /opt/cleverswitch/bin/cleverswitch ]; then
  python3 -m venv /opt/cleverswitch
  /opt/cleverswitch/bin/pip install "git+https://github.com/MikalaiBarysevich/CleverSwitch@${CLEVERSWITCH_REF}"
fi

systemctl daemon-reload
systemctl disable hidrelay-install.service 2>/dev/null || true
systemctl enable hidrelay-gadget.service hidrelay.service hidrelay-pair.service cleverswitch.service \
  hidrelay-wifi.service

# Building an image: nothing to start.
if systemd-detect-virt --chroot; then touch /var/lib/hidrelay-installed; exit 0; fi

systemctl restart bluetooth
systemctl start hidrelay-gadget.service hidrelay.service cleverswitch.service
systemctl start --no-block hidrelay-pair.service
touch /var/lib/hidrelay-installed
