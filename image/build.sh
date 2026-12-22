#!/bin/bash
# Turns a stock Raspberry Pi OS Lite image into a ready-to-flash relay image.
# Runs inside the image under emulation (.github/workflows/image.yml), where the boot
# partition is mounted at /boot rather than /boot/firmware.
set -euxo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
BOOT=/boot
DEST="$BOOT/hidrelay"

install -d "$DEST/systemd"
install -m 0644 "$SRC"/*.sh "$SRC"/*.py "$SRC/wifi.txt.example" "$SRC/user-data.template.yaml" \
  "$SRC/README.md" "$SRC/LICENSE" "$DEST/"
install -m 0644 "$SRC"/systemd/*.service "$DEST/systemd/"

# Everything the first-boot installer would fetch, installed now, so the Pi works offline.
bash "$DEST/install.sh"
test -x /opt/cleverswitch/bin/cleverswitch
test -f /var/lib/hidrelay-installed

# USB gadget mode.
grep -q '^dtoverlay=dwc2,dr_mode=peripheral' "$BOOT/config.txt" \
  || printf '\n[all]\ndtoverlay=dwc2,dr_mode=peripheral\n' >> "$BOOT/config.txt"
grep -q 'modules-load=dwc2' "$BOOT/cmdline.txt" \
  || sed -i 's/rootwait/rootwait modules-load=dwc2/' "$BOOT/cmdline.txt"
grep -q 'modules-load=dwc2' "$BOOT/cmdline.txt"

# Default first-boot config: user relay, hostname hidrelay, SSH key left for the owner to add.
sed -e 's/^  ssh_authorized_keys:$/  # To log in over SSH, uncomment the next two lines and paste your public key.\n  # ssh_authorized_keys:/' \
    -e 's/^  - ssh-ed25519 AAAA\.\.\.REPLACE_WITH_YOUR_PUBLIC_KEY you@example$/  # - ssh-ed25519 AAAA... you@example/' \
    "$SRC/user-data.template.yaml" > "$BOOT/user-data"
! grep -q '^  ssh_authorized_keys:' "$BOOT/user-data"
echo hidrelay > /etc/hostname

apt-get clean
rm -rf /var/lib/apt/lists/* "$SRC"
