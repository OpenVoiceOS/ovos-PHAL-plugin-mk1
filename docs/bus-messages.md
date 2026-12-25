# Bus messages

<!-- agent-hint
covers: the messages that the plugin receives and sends, and the known limits
source: ovos_PHAL_plugin_mk1/__init__.py, ovos_PHAL_plugin_mk1/arduino.py, ovos_PHAL_plugin_mk1/driver.py
generated: no
verify: python3 docs/check_examples.py
see: kernel-driver.md, hardware.md
-->

This page lists each message that the plugin receives or sends, so that you can drive the faceplate or react to it.

A faceplate command is a text line such as `eyes.color=255`. The serial backend writes the line to the Arduino. The [kernel driver backend](kernel-driver.md) turns the same line into sysfs writes.

## Start

At start, the plugin does these steps:

1. It resets the eyes and the mouth.
2. It makes the eyes blue and narrow.
3. It asks for the warning icon if there is no internet connection.
4. It sends `mycroft.skills.is_ready`, `mycroft.audio.is_ready` and `mycroft.voice.is_ready`.
5. It opens the eyes if all three services are ready, or at `mycroft.ready`.
6. It sends `system.factory.reset.register` and asks the faceplate for its version.

## Enclosure messages

The base class `PHALPlugin` of `ovos-plugin-manager` binds these topics to the handlers. A skill sends most of them through `self.enclosure`. The data column shows each key with its default.

| Topic | Handler | Data | Faceplate command |
| :--- | :--- | :--- | :--- |
| `enclosure.reset` | `on_reset` | none | `eyes.reset`, `mouth.reset` |
| `enclosure.system.reset` | `on_system_reset` | none | `system.reset` |
| `enclosure.system.mute` | `on_system_mute` | none | `system.mute` |
| `enclosure.system.unmute` | `on_system_unmute` | none | `system.unmute` |
| `enclosure.system.blink` | `on_system_blink` | `times=1` | `system.blink` |
| `enclosure.eyes.on` | `on_eyes_on` | none | `eyes.on` |
| `enclosure.eyes.off` | `on_eyes_off` | none | `eyes.off` |
| `enclosure.eyes.blink` | `on_eyes_blink` | `side="b"` | `eyes.blink` |
| `enclosure.eyes.narrow` | `on_eyes_narrow` | none | `eyes.narrow` |
| `enclosure.eyes.look` | `on_eyes_look` | `side=""` | `eyes.look` |
| `enclosure.eyes.color` | `on_eyes_color` | `r=255`, `g=255`, `b=255` | `eyes.color` |
| `enclosure.eyes.level` | `on_eyes_brightness` | `level=30` | `eyes.level` |
| `enclosure.eyes.volume` | `on_eyes_volume` | `volume=4` | `eyes.volume` |
| `enclosure.eyes.spin` | `on_eyes_spin` | none | `eyes.spin` |
| `enclosure.eyes.timedspin` | `on_eyes_timed_spin` | `length=5000` | `eyes.spin` |
| `enclosure.eyes.reset` | `on_eyes_reset` | none | `eyes.reset` |
| `enclosure.eyes.setpixel` | `on_eyes_set_pixel` | `idx=0`, `r=255`, `g=255`, `b=255` | `eyes.set` |
| `enclosure.eyes.fill` | `on_eyes_fill` | `percentage=0` | `eyes.fill` |
| `enclosure.mouth.reset` | `on_display_reset` | none | `mouth.reset` |
| `enclosure.mouth.talk` | `on_talk` | none | `mouth.talk` |
| `enclosure.mouth.think` | `on_think` | none | `mouth.think` |
| `enclosure.mouth.listen` | `on_listen` | none | `mouth.listen` |
| `enclosure.mouth.smile` | `on_smile` | none | `mouth.smile` |
| `enclosure.mouth.viseme` | `on_viseme` | `code` | `mouth.viseme` |
| `enclosure.mouth.viseme_list` | `on_viseme_list` | `start`, `visemes` | `mouth.viseme`, `mouth.reset` |
| `enclosure.mouth.text` | `on_text` | `text=""` | `mouth.text` |
| `enclosure.mouth.display` | `on_display` | `img_code=""`, `xOffset=0`, `yOffset=0`, `clearPrev=""` | `mouth.icon` |
| `enclosure.weather.display` | `on_weather_display` | `img_code`, `temp` | `weather.display` |

Notes on the data:

- `percentage` sets the last pixel that lights, from pixel 0 to pixel 23. A value of 100 lights all 24 pixels, and a value of 0 lights one pixel.
- `idx` is a pixel from 0 to 23.
- `code` is a string from `"0"` to `"6"`. An integer raises `TypeError`.
- `visemes` is a list of pairs: the code and the end time in seconds after `start`.
- The weather `img_code` is an integer: 0 sunny, 1 partly cloudy, 2 cloudy, 3 light rain, 4 rain, 5 storm, 6 snow, 7 wind. Without a valid `img_code` and a `temp`, the plugin draws nothing.

The messages `enclosure.mouth.events.deactivate` and `enclosure.mouth.events.activate` stop and start mouth movement. While it is off, the talk, think, listen, smile and viseme messages do nothing. The plugin also shows no talk animation for speech output.

`enclosure.notify.no_internet` asks for the warning icon.

## Voice, media and system messages

| Topic | Handler | Effect |
| :--- | :--- | :--- |
| `recognizer_loop:record_begin` | `on_record_begin` | The listen animation starts. |
| `recognizer_loop:record_end` | `on_record_end` | The mouth resets. |
| `recognizer_loop:audio_output_start` | `on_audio_output_start` | The talk animation starts, if mouth movement is on. |
| `recognizer_loop:audio_output_end` | `on_audio_output_end` | The mouth resets, if mouth movement is on. |
| `recognizer_loop:sleep` | `on_sleep` | The eyes dim and look down. |
| `mycroft.awoken` | `on_awake` | The eyes blink and get bright again. It needs a `recognizer_loop:sleep` first. |

The plugin binds these topics itself:

| Topic | Handler | Effect |
| :--- | :--- | :--- |
| `mycroft.internet.connected` | `on_display_reset` | The mouth resets. |
| `mycroft.stop` | `on_display_reset` | The mouth resets. |
| `ovos.common_play.play` | `on_music` | Asks for the music icon. |
| `ovos.common_play.stop` | `on_display_reset` | The mouth resets. |
| `mycroft.audio.service.play` | `on_music` | Asks for the music icon. |
| `mycroft.audio.service.stop` | `on_display_reset` | The mouth resets. |
| `ovos.mk1.display_date` | `on_display_date` | Shows the `text` value for 10 seconds. |
| `ovos.mk1.display_time` | `on_display_time` | Draws the digits and colons of `text` for 5 seconds. |
| `system.factory.reset.ping` | `handle_register_factory_reset_handler` | Replies with `system.factory.reset.register`. |
| `system.factory.reset.phal` | `handle_factory_reset` | The eyes spin and the mouth resets. |
| `enclosure.eyes.rgb.get` | `handle_get_color` | Replies with `enclosure.eyes.rgb`. |
| `enclosure.firmware.version.get` | `handle_firmware_version_get` | Replies with `enclosure.firmware.version`. |
| `mycroft.ready` | `on_eyes_reset` | The eyes open, one time. |

`enclosure.eyes.rgb` has the key `pixels`: 24 RGB values that the plugin keeps from the color and pixel messages. It does not read the hardware.

The admin plugin also binds [`enclosure.firmware.update`](firmware.md).

## Lines from the faceplate

The Arduino reports the button, the knob and its menu as text lines. The plugin sends these messages:

| Line | Messages that the plugin sends |
| :--- | :--- |
| `mycroft.stop` | `mycroft.stop` or `mycroft.mic.listen` |
| `volume.up` | `mycroft.volume.increase` |
| `volume.down` | `mycroft.volume.decrease` |
| `unit.shutdown` | `enclosure.eyes.color`, `enclosure.eyes.timedspin`, `enclosure.mouth.reset`, `system.shutdown` |
| `unit.reboot` | `enclosure.eyes.color`, `enclosure.eyes.spin`, `enclosure.mouth.reset`, `system.reboot` |
| `unit.setwifi` | `system.wifi.setup` |
| `unit.factory-reset` | `system.factory.reset` |
| `unit.enable-ssh` | `system.ssh.enable` |
| `unit.disable-ssh` | `system.ssh.disable` |

A button press sends `mycroft.stop` while the device listens or speaks. In other cases it sends `mycroft.mic.listen`.

The volume messages carry `"play_sound": true`. A version line such as `Mycroft Mark 1 v1.4.2` sends `enclosure.firmware.version`. The echo line `Command: system.version` sends `enclosure.started`.

The plugin only sends the `system.*` requests. Another component must do the action. [ovos-PHAL-plugin-system](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-system) does the reboot, shutdown, SSH and factory reset requests.

With the kernel driver, the mic mute key sends `mycroft.mic.mute.toggle`.

## Known limits

- **Images.** The plugin reads `clearPrev` as a string. A boolean raises `AttributeError` in `on_display`, and nothing shows. `EnclosureAPI.mouth_display()` and the icon classes of `ovos-mark1-utils` send a boolean. Thus the music icon and the warning icon of this plugin do not show: [issue #70](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-mk1/issues/70). Send the message with a string:

  ```python
  Message("enclosure.mouth.display",
          {"img_code": "QIAAABACAGIEMEOEPHAEAGACABABAAAAAA", "clearPrev": "True"})
  ```

- **PNG images.** The plugin does not handle `enclosure.mouth.display_image`, the message of `EnclosureAPI.mouth_display_png()`: [issue #71](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-mk1/issues/71).
- **Weather icon.** The icon string is 32 columns wide. With the serial backend, the icon does not show: [issue #55](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-mk1/issues/55).
- **Smile.** With the serial backend, `enclosure.mouth.smile` does not change the mouth, because the stock firmware does not implement `mouth.smile`: [protocol page of the kernel driver](https://github.com/OpenVoiceOS/mycroft-mark1-dkms/blob/dev/docs/protocol.md). The [kernel driver](kernel-driver.md) draws a smile icon.
- **Long images.** The serial backend splits a long command at a fixed position, and the second part can be too long: [issue #47](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-mk1/issues/47).
- **Version request.** The serial backend writes `version`, which the stock firmware does not answer. `enclosure.started` does not follow from it: [issue #54](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-mk1/issues/54).
- **Serial read errors.** The reader retries with no delay and does not open the port again: [issue #52](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-mk1/issues/52).
- **Factory reset.** The plugin registers for the reset but does not send `system.factory.reset.phal.complete`. `ovos-PHAL-plugin-system` thus waits up to 60 seconds during a hardware reset: [issue #72](https://github.com/OpenVoiceOS/ovos-PHAL-plugin-mk1/issues/72).

---
[← Prev](loading.md) · [Home](index.md) · [Next →](kernel-driver.md)
