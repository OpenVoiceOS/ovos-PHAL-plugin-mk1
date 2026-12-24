# ovos-PHAL-plugin-mk1

OVOS PHAL plugin for the Mycroft Mark 1 faceplate. It turns bus messages into faceplate commands, and faceplate input into bus messages.

## Map

| Path | Holds |
| :--- | :--- |
| `ovos_PHAL_plugin_mk1/__init__.py` | Validators, `MycroftMark1`, `MycroftMark1AdminPlugin`, config defaults, all handlers |
| `ovos_PHAL_plugin_mk1/arduino.py` | Serial reader (faceplate lines to bus messages) and writer |
| `ovos_PHAL_plugin_mk1/driver.py` | `SysfsReader` and `SysfsWriter` for the `mark1-faceplate` kernel driver |
| `ovos_PHAL_plugin_mk1/firmware.py` | Clone, build and flash of the Arduino firmware |
| `tests/` | Pytest suite with stubbed hardware; `conftest.py` has `plugin_factory` |
| `docs/` | User documentation; `docs/check_examples.py` compares the tables that mirror the code with the source |
| `protocols.txt` | Serial protocol of the Arduino |

The base class `PHALPlugin` of `ovos-plugin-manager` binds the `recognizer_loop:*` topics, `mycroft.awoken` and `speak`. It also binds the `enclosure.*` topics for the eyes, mouth, system, weather, reset and internet warning. `ovos_PHAL_plugin_mk1/__init__.py` binds the other topics, such as `enclosure.eyes.rgb.get`, `enclosure.firmware.version.get` and `enclosure.firmware.update`.

## Commands

The CI commands (`.github/workflows/build-tests.yml` and `lint.yml`, which call the shared workflows of `gh-automations`):

```bash
uv venv
uv build
uv pip install --python .venv/bin/python --prerelease=allow dist/*.whl pytest
.venv/bin/pytest tests -v
ruff check .
```

The documentation check needs only the standard library:

```bash
python3 docs/check_examples.py
```

## Rules

- `tests/test_config.py`: both config keys, `ovos-phal-mk1` and `ovos-PHAL-plugin-mk1`, work.
- `tests/test_driver.py`: serial command strings map to sysfs writes, a command with no mapping warns one time, and the driver threads survive an unbind.
- `tests/test_admin_plugin.py`: the firmware update refuses without root and opens the serial port again after a failed build.
- `opm-check.yml` checks the plugin entry points.
- Do not edit `ovos_PHAL_plugin_mk1/version.py`. The release workflows write it.
- Keep the tables in `README.md` and `docs/` equal to the source, then run the documentation check.
