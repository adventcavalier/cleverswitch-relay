#!/bin/bash
# Installer. Runs on first boot from the boot partition, or inside the image build
# (image/build.sh), where it only installs and enables.
# Safe to rerun: sudo bash /boot/firmware/hidrelay/install.sh
set -euxo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
CLEVERSWITCH_REF="v2.3.0"
# Unic CLI (clipboard sync for Ctrl+V typing). linux-arm64 only, so 64-bit Pi OS.
UNIC_VERSION="2.7.0-build.8"
UNIC_SHA256="62a9df5c5eed095bcee470224b0a47eb4795e398bb0c7d9bf9050ee3814222c4"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends bluez python3-evdev python3-venv python3-dev \
  git libhidapi-hidraw0 build-essential curl ca-certificates

bash "$SRC/early.sh"
install -m 0755 "$SRC/hidrelay.py" /usr/local/bin/hidrelay.py
install -m 0755 "$SRC/hidrelay-pair.sh" /usr/local/bin/hidrelay-pair
install -m 0755 "$SRC/hidrelay-unic.sh" /usr/local/bin/hidrelay-unic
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

# Unic from its release, checked against the pinned hash.
UNIC=""
if [ "$(dpkg --print-architecture)" = arm64 ]; then
  UNIC=unic.service
  if [ "$(/usr/local/bin/unic --version 2>/dev/null)" != "unic ${UNIC_VERSION%-build.*} (${UNIC_VERSION##*.})" ]; then
    TMP="$(mktemp -d)"
    curl -fsSL -o "$TMP/unic.tgz" \
      "https://github.com/UniClipboard/UniClipboard/releases/download/cli%2Fv${UNIC_VERSION}/uniclipboard-cli-linux-arm64-${UNIC_VERSION}.tgz"
    echo "${UNIC_SHA256}  $TMP/unic.tgz" | sha256sum -c -
    tar xzf "$TMP/unic.tgz" -C "$TMP"
    install -m 0755 "$TMP/package/bin/unic" "$TMP/package/bin/unicd" /usr/local/bin/
    rm -rf "$TMP"
  fi
else
  echo "Skipping Unic: it needs 64-bit Raspberry Pi OS. Ctrl+V will be sent as is." >&2
fi

systemctl daemon-reload
systemctl disable hidrelay-install.service 2>/dev/null || true
systemctl enable hidrelay-gadget.service hidrelay.service hidrelay-pair.service cleverswitch.service \
  hidrelay-wifi.service $UNIC

# Building an image: nothing to start.
if systemd-detect-virt --chroot; then touch /var/lib/hidrelay-installed; exit 0; fi

systemctl restart bluetooth
systemctl start hidrelay-gadget.service hidrelay.service cleverswitch.service $UNIC
systemctl start --no-block hidrelay-pair.service
touch /var/lib/hidrelay-installed
