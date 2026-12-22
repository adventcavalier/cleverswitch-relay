#!/bin/bash
# Pair Bluetooth keyboards and mice with the Pi, without a screen.
#
# Runs at boot (hidrelay-pair.service) and can be run by hand over SSH:
#   sudo hidrelay-pair [minutes]
# While it runs, put the keyboard or mouse in pairing mode on the channel you
# want for the host (Logitech: hold the Easy-Switch button for 3 seconds until
# the light blinks fast). Every keyboard or mouse it sees is paired, trusted
# (so it reconnects on its own) and connected. Pairing uses "Just Works", so no
# passkey has to be typed.
set -uo pipefail

MINUTES="${1:-10}"
END=$(( $(date +%s) + MINUTES * 60 ))

bt() { bluetoothctl --timeout 15 "$@" 2>/dev/null; }

bt power on > /dev/null
bt pairable on > /dev/null
bt discoverable on > /dev/null

paired_inputs() {
  local n=0 mac
  for mac in $(bluetoothctl devices Paired 2>/dev/null | awk '{print $2}'); do
    bluetoothctl info "$mac" 2>/dev/null | grep -qE 'Icon: input-(keyboard|mouse)' && n=$((n + 1))
  done
  echo "$n"
}

# At boot, skip if a keyboard and a mouse are already paired.
if [ "${HIDRELAY_BOOT:-0}" = 1 ] && [ "$(paired_inputs)" -ge 2 ]; then
  echo "keyboard and mouse already paired"
  exit 0
fi

echo "pairing for ${MINUTES} minutes: put devices in pairing mode now"
while [ "$(date +%s)" -lt "$END" ]; do
  bluetoothctl --timeout 10 scan on > /dev/null 2>&1
  for mac in $(bluetoothctl devices 2>/dev/null | awk '{print $2}'); do
    info="$(bluetoothctl info "$mac" 2>/dev/null)"
    echo "$info" | grep -qE 'Icon: input-(keyboard|mouse)' || continue
    echo "$info" | grep -q 'Paired: yes' && continue
    name="$(echo "$info" | sed -n 's/^\s*Name: //p')"
    echo "pairing $name ($mac)"
    if bluetoothctl --timeout 30 --agent NoInputNoOutput pair "$mac" > /dev/null 2>&1; then
      bt trust "$mac" > /dev/null
      bt connect "$mac" > /dev/null
      echo "paired $name"
    else
      echo "could not pair $name, will retry"
    fi
  done
  [ "${HIDRELAY_BOOT:-0}" = 1 ] && [ "$(paired_inputs)" -ge 2 ] && break
done

bt discoverable off > /dev/null
echo "paired input devices: $(paired_inputs)"
