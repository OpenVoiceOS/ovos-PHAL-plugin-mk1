# Kernel driver

<!-- agent-hint
covers: the sysfs backend for the mark1-faceplate kernel driver
source: ovos_PHAL_plugin_mk1/driver.py, ovos_PHAL_plugin_mk1/__init__.py
generated: no
verify: python3 docs/check_examples.py
see: bus-messages.md
-->

This page tells how the plugin works with the `mark1-faceplate` kernel driver of [mycroft-mark1-dkms](https://github.com/OpenVoiceOS/mycroft-mark1-dkms). The driver owns the serial port, and `/dev/ttyAMA0` does not exist.

## Selection

With `"backend": "auto"`, the plugin uses the driver if a directory `serial*-0` exists in `driver_dir`. The log says which backend the plugin uses.

The device tree can declare the faceplate before the driver binds. Then the plugin waits up to `driver_wait_s` seconds for the driver. Other serial devices, such as Bluetooth, do not count. If the driver does not bind in this time, `auto` uses the serial port.

With `"backend": "sysfs"`, the plugin waits the same time and then raises `RuntimeError`, and PHAL does not load it. The [load checks](loading.md#when-the-plugin-loads) run first. If no check succeeds, PHAL skips the plugin without this error.

If the driver unbinds while the plugin runs, the plugin logs the fault and drops commands. It continues after the driver binds again.

## Permissions

The user that runs OVOS must be in the `gpio` group. The udev rule of the driver gives this group write access to the attributes. The user must also be in the `input` group, to read `/dev/input/event*`.

## Input

The button, the knob and the mic mute key come from the input device `Mycroft Mark 1 faceplate`. Each button and knob event does the same as a [line from the faceplate](bus-messages.md#lines-from-the-faceplate). The mic mute key has no such line. It sends the bus message `mycroft.mic.mute.toggle`.

| Input event | Same as |
| :--- | :--- |
| `KEY_VOICECOMMAND` | `mycroft.stop` |
| `BTN_0` | `mycroft.stop` |
| `KEY_VOLUMEUP` | `volume.up` |
| `KEY_VOLUMEDOWN` | `volume.down` |
| `REL_DIAL` | `volume.up` or `volume.down` |

Menu lines such as `unit.reboot` come from the `event` attribute. The firmware version comes from the `firmware` attribute.

## Commands

| Faceplate command | Attribute that the plugin writes |
| :--- | :--- |
| `eyes.color` | `pattern_color`, then `pattern` |
| `eyes.set` | `pixel` |
| `eyes.fill`, `eyes.volume`, `eyes.spin` | `eyes` |
| `eyes.blink`, `eyes.narrow`, `eyes.widen`, `eyes.look`, `eyes.unlook` | `eyes` |
| `eyes.level` | `pattern_brightness` |
| `eyes.on`, `eyes.reset`, `eyes.off` | `pattern` |
| `mouth.reset`, `mouth.talk`, `mouth.think`, `mouth.listen`, `mouth.smile`, `mouth.faketalk` | `mouth` |
| `mouth.text` | `mouth_text` |
| `mouth.icon` | `mouth_icon` |
| `mouth.viseme` | `mouth_viseme` |
| `system.reset` | `reset` |
| `system.blink` | `eyes` |
| `weather.display` | `mouth_icon` |

The plugin keeps these limits:

| Value | Limit |
| :--- | :--- |
| Characters of `mouth.text` | 52 |
| `eyes.fill` | 0 to 23 |
| `eyes.volume` | 0 to 11 |
| `eyes.level` | 0 to 30 |
| `eyes.spin` in milliseconds | up to 600000 |

## Not available with the driver

- `system.mute` and `system.unmute`: the plugin logs each one time and ignores it.
- The temperature of `weather.display`: the plugin writes the icon only.
- The [firmware update](firmware.md).

---
[← Prev](bus-messages.md) · [Home](index.md) · [Next →](firmware.md)
