# cleverswitch-relay

Raspberry Pi Zero 2 W as a Bluetooth to USB keyboard and mouse receiver, running CleverSwitch.
The README is the user guide. This file is for working on the repo.

## Layout

| Path | Role |
|---|---|
| `hidrelay.py` | The relay: evdev in, HID reports out to `/dev/hidg0` (keyboard, 8 bytes) and `/dev/hidg1` (mouse, 4 bytes) |
| `hidrelay.py` paste | Ctrl+V types the output of `HIDRELAY_PASTE_CMD` (default `hidrelay-unic history show`). Off when `/usr/local/bin/unic` is missing |
| `hidrelay-unic.sh`, `systemd/unic.service` | Unic CLI on its own profile in `/var/lib/unic`. Pinned with `UNIC_VERSION` and `UNIC_SHA256` in `install.sh` (linux-arm64 only) |
| `hidrelay-gadget.sh` | configfs USB gadget. Adds a serial console (`acm.usb0`) when `hidrelay/serial-console` exists on the boot partition |
| `early.sh`, `wifi.sh`, `firstboot.sh`, `install.sh` | Boot-partition installers. `early.sh` needs no network and must stay that way |
| `systemd/` | Units. `hidrelay-install.service` retries until `/var/lib/hidrelay-installed` exists |
| `image/build.sh` | Runs `install.sh` inside a stock Pi OS Lite image (boot partition at `/boot` there, `/boot/firmware` on the Pi) |
| `sim/` | Docker simulation with virtual uinput devices and FIFOs in place of the gadget nodes |

## Test

- `sim/run.sh` runs the end-to-end checks. Needs Docker with `/dev/uinput` (Docker Desktop works).
  It runs `--privileged -v /dev/input:/dev/input` so new uinput nodes show up in the container.
- `sim/run.sh live` types lines and decodes the reports a console would receive.
- `bash -n` every shell script before committing.

## Release

- `.github/workflows/image.yml` builds the flashable image with `pguyot/arm-runner-action` on
  Ubuntu 24.04 (newer runners lack `qemu-user-static`).
- Push a `v*` tag to publish a release. `v0.*` and tags with a hyphen are marked pre-release.
- Manual runs (`workflow_dispatch`) upload the image as a 7-day artifact instead.

## Conventions

- `install.sh` must stay safe to rerun and must work both on a booted Pi and in the image chroot
  (`systemd-detect-virt --chroot` skips starting services).
- CleverSwitch is installed from its git tag (`CLEVERSWITCH_REF`), never vendored. It is GPL-3.0 and this repo is MIT.
- Never commit `wifi.txt` or a filled-in `user-data`.
