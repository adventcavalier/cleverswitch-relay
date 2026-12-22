# cleverswitch-relay

A [CleverSwitch](https://github.com/MikalaiBarysevich/CleverSwitch) companion: turn a Raspberry Pi Zero 2 W into a USB receiver for Bluetooth keyboards and mice. The Pi pairs with your keyboard and mouse over Bluetooth and shows up on its USB port as a plain USB keyboard and mouse. Any USB host that accepts a wired keyboard and mouse can use it, for example a PS4, a PS5, a TV, a KVM or a locked-down PC.

The main use case is multi-device keyboards such as the Logitech MX series. Pair one Easy-Switch channel with the Pi, and the console (or any USB-only device) becomes one more device you can switch to. [CleverSwitch](https://github.com/MikalaiBarysevich/CleverSwitch) runs on the Pi so the keyboard and mouse switch together.

> Status: untested on real hardware. Reports welcome.

## How it works

| Part | Does |
|---|---|
| `hidrelay-gadget.sh` | Creates a USB composite gadget (boot keyboard + 3 button wheel mouse) with configfs and `dwc2` |
| `hidrelay.py` | Reads every Bluetooth keyboard and mouse through evdev, grabs them, and writes HID reports to `/dev/hidg0` and `/dev/hidg1` |
| `hidrelay-pair.sh` | Headless Just Works pairing. Pairs, trusts and connects any keyboard or mouse in pairing mode |
| `firstboot.sh` + `install.sh` | Joins Wi-Fi from `wifi.txt`, installs packages and CleverSwitch, enables the services. Retries every minute until it succeeds |

## Make the SD card

1. Flash Raspberry Pi OS Lite 32-bit (Trixie or later) with Raspberry Pi Imager. Do not customize it in Imager.
2. On the boot partition (`bootfs`):
   - copy this repo into a folder named `hidrelay`
   - copy `user-data.template.yaml` to `user-data` (overwrite) and put your SSH public key in it
   - in `hidrelay/`, copy `wifi.txt.example` to `wifi.txt` and fill in SSID, password and country code
   - add `dtoverlay=dwc2,dr_mode=peripheral` at the end of `config.txt` (under `[all]`)
   - in `cmdline.txt`, add ` modules-load=dwc2` after `rootwait` (same line)

## First boot

1. Plug the host into the Pi port marked **USB** (not PWR). The host powers the Pi.
2. Wait about 15 minutes for the first boot install.
3. Put the keyboard and mouse in pairing mode on whichever channel you want for this host. On Logitech, hold an Easy-Switch button for 3 seconds. The Pi pairs automatically for 10 minutes after each boot while fewer than 2 devices are paired.

## Operate

| Task | Command |
|---|---|
| SSH | `ssh relay@hidrelay.local` |
| Install log | `cat /var/log/hidrelay-install.log` |
| Pair more devices (10 min window) | `sudo hidrelay-pair 10` |
| Relay log | `journalctl -u hidrelay -f` |
| Rerun install | `sudo bash /boot/firmware/hidrelay/install.sh` |

## Limits

- 6 key rollover (boot keyboard report).
- Mouse movement is 8 bit per report. Large moves are split into several reports.
- Consoles only accept keyboard and mouse in games that support them.
- Pi Zero 2 W has one USB data port, so devices must connect over Bluetooth.

## License

MIT
