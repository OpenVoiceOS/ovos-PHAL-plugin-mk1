# ovos-PHAL-plugin-mk1

<!-- agent-hint
covers: what the plugin does, install, the configuration keys and one bus example
source: ovos_PHAL_plugin_mk1/__init__.py, pyproject.toml
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

This [OpenVoiceOS](https://github.com/OpenVoiceOS) PHAL (Platform Hardware Abstraction Layer) plugin drives the faceplate of the Mycroft Mark 1. The faceplate has two LED eyes and an LED mouth, and an Arduino controls it. The plugin turns bus messages into faceplate commands. It turns the button, the knob and the faceplate menu into bus messages.

## Install

```bash
uv pip install --prerelease=allow ovos-PHAL-plugin-mk1
```

The install line allows prereleases, because the stable release 0.1.3 does not have the kernel driver backend, the firmware messages or the admin plugin.

Run the command in the environment that runs `ovos_PHAL`, then restart PHAL.

## Configuration

A Mark 1 needs no configuration, if the plugin [detects the hardware](docs/loading.md). To load the plugin without that check, or to change the port, add this block to `mycroft.conf`:

```json
{
  "PHAL": {
    "ovos-phal-mk1": {
      "enabled": true,
      "port": "/dev/ttyAMA0",
      "rate": 9600,
      "timeout": 5.0,
      "backend": "auto"
    }
  }
}
```

| Key | Default | Effect |
| :--- | :--- | :--- |
| `enabled` | not set | `true` loads the plugin without a hardware check. `false` stops the load. |
| `port` | `"/dev/ttyAMA0"` | The serial port, or a pyserial URL such as `socket://127.0.0.1:5555`. |
| `rate` | `9600` | The baud rate of the serial port. |
| `timeout` | `5.0` | The serial read timeout in seconds. A firmware update also waits this long for the version. |
| `backend` | `"auto"` | `"auto"` uses the kernel driver if it is bound. `"serial"` or `"sysfs"` forces one backend. |
| `driver_dir` | `"/sys/bus/serial/drivers/mark1-faceplate"` | The sysfs directory of the kernel driver. |
| `driver_wait_s` | `30` | The seconds to wait at start for the kernel driver to bind. |
| `devices_dir` | `"/sys/bus/serial/devices"` | The directory that lists the serial devices of the device tree. |

A `socket://` port can connect to a virtual faceplate such as [ovos-virtual-mark1](https://github.com/OscillateLabsLLC/ovos-virtual-mark1).

## Example

Run this script on the device while OpenVoiceOS runs. It makes the eyes red and shows a word on the mouth.

```python
from ovos_bus_client.client import MessageBusClient
from ovos_bus_client.message import Message

bus = MessageBusClient()
bus.run_in_thread()
bus.emit(Message("enclosure.eyes.color", {"r": 255, "g": 0, "b": 0}))
bus.emit(Message("enclosure.mouth.text", {"text": "hello"}))
bus.close()
```

Images have a limit: `enclosure.mouth.display` fails if `clearPrev` is a boolean. Send a string, or leave the key out. See [Known limits](docs/bus-messages.md#known-limits).

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Loading](docs/loading.md) | How PHAL detects, loads and disables the plugin, and the admin plugin. |
| [Bus messages](docs/bus-messages.md) | Each message that the plugin receives or sends, and the known limits. |
| [Kernel driver](docs/kernel-driver.md) | The `mark1-faceplate` driver backend. |
| [Firmware](docs/firmware.md) | The firmware version and the firmware update. |
| [Hardware](docs/hardware.md) | Serial commands, images and the rear pin header. |
| [OVOS technical manual: Mycroft Mark 1](https://openvoiceos.github.io/beta-technical-manual/mark1/) | The enclosure API for skills and the faceplate library. |

## Related projects

- [OpenVoiceOS/mycroft-mark1-firmware](https://github.com/OpenVoiceOS/mycroft-mark1-firmware): the Arduino firmware for the eyes and the faceplate.
- [OpenVoiceOS/ovos-mark1-utils](https://github.com/OpenVoiceOS/ovos-mark1-utils): utilities to set the faceplate pixel by pixel.

## Credits

The header of [`arduino.py`](ovos_PHAL_plugin_mk1/arduino.py), the serial reader and writer, gives the copyright to Mycroft AI Inc.

## License

Apache-2.0, see [LICENSE](./LICENSE).
