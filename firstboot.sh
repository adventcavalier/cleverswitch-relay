#!/bin/bash
# Runs at every boot until install.sh succeeds. Joins Wi-Fi from wifi.txt if present.
DIR=/boot/firmware/hidrelay
W="$DIR/wifi.txt"
COUNTRY="$(sed -n 3p "$W" 2>/dev/null | tr -d "\r")"
bash "$DIR/early.sh" || true
raspi-config nonint do_wifi_country "${COUNTRY:-US}" 2>/dev/null || true
rfkill unblock wifi 2>/dev/null || true
if [ -f "$W" ]; then
  SSID="$(sed -n 1p "$W" | tr -d '\r')"
  PSK="$(sed -n 2p "$W" | tr -d '\r')"
  if [ -n "$SSID" ] && ! nmcli -t -f NAME con show | grep -qxF "$SSID"; then
    for i in 1 2 3 4 5 6; do
      nmcli dev wifi rescan 2>/dev/null; sleep 5
      nmcli dev wifi connect "$SSID" password "$PSK" && break
    done
  fi
fi
for i in $(seq 60); do getent hosts deb.debian.org >/dev/null && break; sleep 5; done
exec bash "$DIR/install.sh"
