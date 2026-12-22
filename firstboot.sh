#!/bin/bash
# Runs at every boot until install.sh succeeds. Joins Wi-Fi from wifi.txt if present.
DIR=/boot/firmware/hidrelay
bash "$DIR/early.sh" || true
bash "$DIR/wifi.sh" || true
for i in $(seq 60); do getent hosts deb.debian.org >/dev/null && break; sleep 5; done
exec bash "$DIR/install.sh"
