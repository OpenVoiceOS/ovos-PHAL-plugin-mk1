# Hardware

<!-- agent-hint
covers: serial commands by hand, image strings and the rear pin header
source: protocols.txt, Mark_1_User_Guide.pdf
generated: no
verify: grep -q 'eyes.blink=\[l/r/b\]' protocols.txt && grep -q '^eyes.color=int' protocols.txt && grep -q '^mouth.text=str' protocols.txt
see: bus-messages.md
-->

This page helps you to test the faceplate without OpenVoiceOS and to connect hardware to the rear pins.

## Serial commands

[protocols.txt](../protocols.txt) lists the commands of the Arduino and the lines that it sends. The [protocol page of the kernel driver](https://github.com/OpenVoiceOS/mycroft-mark1-dkms/blob/dev/docs/protocol.md) tells what the stock firmware 1.4.2 implements. That firmware does not implement `mouth.smile`, and it answers `system.version`, not `version`.

On a Mark 1 without the kernel driver, you can write a command to the port:

```bash
echo "eyes.blink=b" > /dev/ttyAMA0
echo "eyes.color=16711680" > /dev/ttyAMA0
echo "mouth.text=I am angry!" > /dev/ttyAMA0
```

These commands blink the eyes, make them red and show the text on the mouth.

## Images

The `mouth.icon=` command takes a text format for black-and-white images. The [HTML editor](http://htmlpreview.github.io/?https://raw.githubusercontent.com/MycroftAI/enclosure-mark1/master/editor.html) makes these strings.

## Rear pin header

The layout of the pins, from the back of the device:

```
             -----------------------------------------------------------------------------------------------
RCA Port    | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 | 18 | 20 | 22 | 24 | 26 | 28 | 30 | 32 | 34 | 36 | 38 | 40 |
            | 1 | 3 | 5 | 7 |  9 | 11 | 13 | 15 | 17 | 19 | 21 | 23 | 25 | 27 | 29 | 31 | 33 | 35 | 37 | 39 |
             -----------------------------------------------------------------------------------------------

 HDMI                         Ethernet                        USB     USB
```

The pin functions are also in the [Mark 1 User Guide](../Mark_1_User_Guide.pdf).

| Pin | Function |
| :--: | :--- |
| 1 | GND |
| 2 | +12V |
| 3 | GND |
| 4 | +5V |
| 5 | GND |
| 6 | +3.3V |
| 7 | Arduino Reset |
| 8 | Arduino D5 |
| 9 | Arduino D6 |
| 10 | Arduino D10 |
| 11 | Arduino A2 |
| 12 | Arduino A3 |
| 13 | +3.3V |
| 14 | +3.3V |
| 15 | +3.3V |
| 16 | GND |
| 17 | GND |
| 18 | GND |
| 19 | +5V |
| 20 | +5V |
| 21 | +5V |
| 22 | +5V |
| 23 | GND |
| 24 | GND |
| 25 | Raspberry Pi ID_SC |
| 26 | Raspberry Pi ID_SD |
| 27 | Raspberry Pi GPIO 4 |
| 28 | Raspberry Pi GPIO 5 |
| 29 | Raspberry Pi GPIO 6 |
| 30 | Raspberry Pi GPIO 7 |
| 31 | Raspberry Pi GPIO 8 |
| 32 | Raspberry Pi GPIO 9 |
| 33 | Raspberry Pi GPIO 10 |
| 34 | Raspberry Pi GPIO 11 |
| 35 | Raspberry Pi GPIO 12 |
| 36 | Raspberry Pi GPIO 16 |
| 37 | Raspberry Pi GPIO 25 |
| 38 | Raspberry Pi GPIO 26 |
| 39 | GND |
| 40 | GND |

**WARNING: This header is not the same as the standard Raspberry Pi GPIO header.**

---
[← Prev](firmware.md) · [Home](index.md)
