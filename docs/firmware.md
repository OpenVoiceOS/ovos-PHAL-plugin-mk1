# Firmware

<!-- agent-hint
covers: the firmware version messages and the on-device firmware update
source: ovos_PHAL_plugin_mk1/__init__.py, ovos_PHAL_plugin_mk1/firmware.py, ovos_PHAL_plugin_mk1/arduino.py
generated: no
verify: python3 docs/check_examples.py
see: loading.md
-->

This page tells how to read the firmware version of the faceplate and how to build and flash the firmware on the device.

## Version

Send `enclosure.firmware.version.get`. The plugin replies with `enclosure.firmware.version`:

| Key | Value |
| :--- | :--- |
| `version` | The version that the faceplate reported, or `null` |
| `supported` | `"1.4.2"` |

With the serial backend, the version comes from a `Mycroft Mark 1 v<version>` line, such as the boot line of the Arduino. See [issue #54](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-mk1/issues/54).

## Update

The update needs the [admin plugin](loading.md#admin-plugin) and the serial backend. It also needs these items:

- Root.
- `git`, `sudo` and `avrdude`.
- PlatformIO, with the `pio` command on the `PATH`.
- An internet connection to get the source.

Send `enclosure.firmware.update`. The optional key `tag` names a git ref of the firmware repository. Its default is `v1.4.2`.

The plugin does these steps:

1. It stops the serial reader and writer and closes the port.
2. It clones [mycroft-mark1-firmware](https://github.com/OpenVoiceOS/mycroft-mark1-firmware), or fetches it, and checks out the tag. The clone is in `ovos-PHAL-plugin-mk1/mycroft-mark1-firmware` under the XDG cache directory.
3. It builds the PlatformIO environment `pro16MHzatmega328`.
4. It flashes the `atmega328p` with `avrdude` and the `linuxgpio` programmer. The configuration file is `avrdude-gpio.conf` of the firmware repository.
5. It opens the serial port again, after success and after failure.

## Update messages

| Topic | Data | When |
| :--- | :--- | :--- |
| `enclosure.firmware.update.progress` | `step`, `log` | After each command: `clone` or `fetch`, `checkout`, `build`, `flash` |
| `enclosure.firmware.update.complete` | `version` | After a successful flash |
| `enclosure.firmware.update.failed` | `error` | The update did not start or did not finish |

With the kernel driver, the plugin replies with `failed`, because the driver owns the serial port.

---
[← Prev](kernel-driver.md) · [Home](index.md) · [Next →](hardware.md)
