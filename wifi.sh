#!/bin/bash
# Joins the Wi-Fi network in wifi.txt (line 1 SSID, line 2 password, line 3 country code).
# Wi-Fi is only for SSH and updates. The relay itself works offline.
W=/boot/firmware/hidrelay/wifi.txt
COUNTRY="$(sed -n 3p "$W" 2>/dev/null | tr -d '\r')"
raspi-config nonint do_wifi_country "${COUNTRY:-US}" 2>/dev/null || true
rfkill unblock wifi 2>/dev/null || true
[ -f "$W" ] || exit 0
SSID="$(sed -n 1p "$W" | tr -d '\r')"
PSK="$(sed -n 2p "$W" | tr -d '\r')"
[ -n "$SSID" ] || exit 0
nmcli -t -f NAME con show | grep -qxF "$SSID" && exit 0
for i in 1 2 3 4 5 6; do
  nmcli dev wifi rescan 2>/dev/null; sleep 5
  nmcli dev wifi connect "$SSID" password "$PSK" && exit 0
done
exit 1
