#!/bin/bash
# Make the Pi's USB OTG port look like a USB keyboard and mouse to the host.
# Creates /dev/hidg0 (keyboard, boot protocol, 8 byte reports) and
# /dev/hidg1 (mouse, 4 byte reports: buttons, x, y, wheel) through configfs.
set -euo pipefail

G=/sys/kernel/config/usb_gadget/hidrelay

modprobe libcomposite
mountpoint -q /sys/kernel/config || mount -t configfs none /sys/kernel/config

if [ -d "$G" ]; then
  # Already set up (service restart). Rebind if it lost its UDC.
  if [ -z "$(cat "$G/UDC" 2>/dev/null)" ]; then
    ls /sys/class/udc | head -1 > "$G/UDC"
  fi
  exit 0
fi

mkdir -p "$G"
cd "$G"
echo 0x1d6b > idVendor        # Linux Foundation
echo 0x0104 > idProduct       # Multifunction Composite Gadget
echo 0x0100 > bcdDevice
echo 0x0200 > bcdUSB
mkdir -p strings/0x409
echo "hidrelay0001" > strings/0x409/serialnumber
echo "hidrelay"     > strings/0x409/manufacturer
echo "Keyboard and Mouse" > strings/0x409/product

# Keyboard
mkdir -p functions/hid.usb0
echo 1 > functions/hid.usb0/protocol
echo 1 > functions/hid.usb0/subclass
echo 8 > functions/hid.usb0/report_length
printf '%b' '\x05\x01\x09\x06\xa1\x01\x05\x07\x19\xe0\x29\xe7\x15\x00\x25\x01\x75\x01\x95\x08\x81\x02\x95\x01\x75\x08\x81\x03\x95\x05\x75\x01\x05\x08\x19\x01\x29\x05\x91\x02\x95\x01\x75\x03\x91\x03\x95\x06\x75\x08\x15\x00\x25\x65\x05\x07\x19\x00\x29\x65\x81\x00\xc0' \
  > functions/hid.usb0/report_desc

# Mouse with wheel
mkdir -p functions/hid.usb1
echo 2 > functions/hid.usb1/protocol
echo 1 > functions/hid.usb1/subclass
echo 4 > functions/hid.usb1/report_length
printf '%b' '\x05\x01\x09\x02\xa1\x01\x09\x01\xa1\x00\x05\x09\x19\x01\x29\x05\x15\x00\x25\x01\x95\x05\x75\x01\x81\x02\x95\x01\x75\x03\x81\x01\x05\x01\x09\x30\x09\x31\x09\x38\x15\x81\x25\x7f\x75\x08\x95\x03\x81\x06\xc0\xc0' \
  > functions/hid.usb1/report_desc

# Optional serial console (/dev/ttyGS0 on the Pi). Plug the Pi into a laptop instead of the
# console and it shows up as a serial port with a login on it, which is the only way in when
# Wi-Fi never comes up. Off unless the boot partition has hidrelay/serial-console, because a
# console may not expect a serial interface next to the keyboard and mouse.
SERIAL=0
[ -e /boot/firmware/hidrelay/serial-console ] && SERIAL=1
if [ "$SERIAL" = 1 ]; then
  mkdir -p functions/acm.usb0
  # Composite with CDC ACM needs the interface association class so macOS and Windows bind it.
  echo 0xEF > bDeviceClass
  echo 0x02 > bDeviceSubClass
  echo 0x01 > bDeviceProtocol
fi

mkdir -p configs/c.1/strings/0x409
echo "Keyboard and Mouse" > configs/c.1/strings/0x409/configuration
echo 250 > configs/c.1/MaxPower
ln -s functions/hid.usb0 configs/c.1/
ln -s functions/hid.usb1 configs/c.1/
[ "$SERIAL" = 1 ] && ln -s functions/acm.usb0 configs/c.1/

ls /sys/class/udc | head -1 > UDC
