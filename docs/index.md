# ovos-PHAL-plugin-mk1 documentation

<!-- agent-hint
covers: the reading order of the documentation pages
source: ovos_PHAL_plugin_mk1/
generated: no
verify: python3 docs/check_examples.py
see: ../README.md
-->

The plugin connects the faceplate of a Mycroft Mark 1 to the OpenVoiceOS message bus. The [README](../README.md) has the install line and the configuration keys.

| Page | What you get there |
| :--- | :--- |
| [Loading](loading.md) | How PHAL detects, loads and disables the plugin, and the admin plugin. |
| [Bus messages](bus-messages.md) | Each message that the plugin receives or sends, and the known limits. |
| [Kernel driver](kernel-driver.md) | The `mark1-faceplate` driver backend. |
| [Firmware](firmware.md) | The firmware version and the firmware update. |
| [Hardware](hardware.md) | Serial commands, images and the rear pin header. |
