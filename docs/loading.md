# Loading

<!-- agent-hint
covers: entry points, hardware detection, configuration keys and the admin plugin
source: ovos_PHAL_plugin_mk1/__init__.py, pyproject.toml
generated: no
verify: python3 docs/check_examples.py
see: firmware.md
-->

This page tells how PHAL finds the plugin, when it loads it and how to run it as root.

## Entry points

| Group | Name | Class | Service |
| :--- | :--- | :--- | :--- |
| `opm.phal` | `ovos-phal-mk1` | `MycroftMark1` | `ovos_PHAL`, as the OVOS user |
| `opm.phal.admin` | `ovos-phal-mk1` | `MycroftMark1AdminPlugin` | `ovos_PHAL_admin`, as root |

## When the plugin loads

`ovos_PHAL` reads the block `PHAL.ovos-phal-mk1` of `mycroft.conf`. It does not load the plugin if the block has `"enabled": false`. In other cases, the plugin does these checks in order. The first check that succeeds loads the plugin.

1. The block has `"enabled": true`.
2. `backend` is not `"serial"`, and the kernel driver is bound.
3. `backend` is not `"serial"`, and the device tree declares a `mycroft,mark1-faceplate` serial device.
4. The function `is_mark_1()` of `ovos-i2c-detection` finds a Mark 1.

`is_mark_1()` looks for a WM8960 codec on the I2C bus with the `i2cdetect` tool. Then it asks for a reply on `/dev/ttyAMA0`.

## Configuration key

PHAL passes the block `PHAL.ovos-phal-mk1` to the plugin. If that block is empty, the plugin reads `PHAL.ovos-PHAL-plugin-mk1`, the package name.

Put `"enabled": false` under `ovos-phal-mk1`. PHAL does not read the package name, so `"enabled": false` under that key does not stop the load.

## Admin plugin

The admin plugin does all that the user plugin does, and it also [updates the firmware](firmware.md). The root service loads it only with `"enabled": true`:

```json
{
  "PHAL": {
    "admin": {
      "ovos-phal-mk1": {
        "enabled": true
      }
    }
  }
}
```

Do not keep a `PHAL.ovos-phal-mk1` block together with this block. With both blocks, `ovos_PHAL` and `ovos_PHAL_admin` each skip the plugin, and nothing drives the faceplate.

---
[Home](index.md) · [Next →](bus-messages.md)
