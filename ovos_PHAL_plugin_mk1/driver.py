"""Backend for the ``mark1-faceplate`` kernel driver.

When the driver is bound, it owns the serial port: ``/dev/ttyAMA0`` does not
exist and the faceplate is controlled through sysfs attributes. The plugin keeps
sending serial-protocol command strings to its writer; ``SysfsWriter`` turns
each one into attribute writes. ``SysfsReader`` replaces the serial reader: the
button, the knob and the mic mute key arrive as input events, other firmware
lines through the pollable ``event`` attribute.
"""
import os
import select
import struct
import time
from glob import glob
from queue import Empty, Full, Queue
from threading import Thread, current_thread

from ovos_bus_client import Message
from ovos_utils.log import LOG

from ovos_PHAL_plugin_mk1.arduino import EnclosureReader

DRIVER_DIR = "/sys/bus/serial/drivers/mark1-faceplate"
DEVICES_DIR = "/sys/bus/serial/devices"
COMPATIBLE = "mycroft,mark1-faceplate"
INPUT_NAME = "Mycroft Mark 1 faceplate"
SYS_INPUT_DIR = "/sys/class/input"
DEV_INPUT_DIR = "/dev/input"

EV_KEY, EV_REL = 0x01, 0x02
BTN_0, KEY_MICMUTE, REL_DIAL = 0x100, 248, 0x07
KEY_VOLUMEDOWN, KEY_VOLUMEUP, KEY_VOICECOMMAND = 114, 115, 582
# driver key -> firmware line; drivers before the standard codes send BTN_0 and REL_DIAL
INPUT_KEYS = {BTN_0: "mycroft.stop", KEY_VOICECOMMAND: "mycroft.stop",
              KEY_VOLUMEUP: "volume.up", KEY_VOLUMEDOWN: "volume.down"}
# struct input_event: struct timeval (two longs), u16 type, u16 code, s32 value
INPUT_EVENT = struct.Struct("llHHi")

MOUTH_MODES = ("reset", "talk", "think", "listen", "smile", "faketalk")
EYE_ANIMATIONS = ("blink", "narrow", "widen", "look", "unlook")
MOUTH_TEXT_MAX = 52
FIRMWARE_LEVEL_MAX = 30
FIRMWARE_VOLUME_MAX = 11
FIRMWARE_FILL_MAX = 23
SPIN_MAX_MS = 600000


def find_driver_dir(driver_dir=DRIVER_DIR):
    """The sysfs directory of the bound faceplate, or None without the driver."""
    for path in sorted(glob(os.path.join(driver_dir, "serial*-0"))):
        if os.path.isdir(path):
            return path
    return None


def faceplate_declared(devices_dir=DEVICES_DIR):
    """True when the device tree declares the faceplate serdev device.

    The device exists before the driver binds. Other serdev devices, such as
    the Bluetooth chip, have other compatible strings.
    """
    for path in glob(os.path.join(devices_dir, "serial*-0")):
        try:
            with open(os.path.join(path, "of_node", "compatible"), "rb") as f:
                if COMPATIBLE.encode() in f.read().split(b"\0"):
                    return True
        except OSError:
            continue
    return False


def find_input_device(sys_input_dir=SYS_INPUT_DIR, dev_input_dir=DEV_INPUT_DIR):
    """The /dev/input/eventN file of the faceplate input device, or None."""
    for name_file in sorted(glob(os.path.join(sys_input_dir, "event*", "device", "name"))):
        with open(name_file) as f:
            if f.read().strip() == INPUT_NAME:
                event = os.path.basename(os.path.dirname(os.path.dirname(name_file)))
                return os.path.join(dev_input_dir, event)
    return None


class SysfsWriter(Thread):
    """Same ``write(command)`` interface as ``EnclosureWriter``, for the driver."""

    def __init__(self, device_dir, bus=None, size=16, driver_dir=DRIVER_DIR):
        super().__init__(target=self.flush)
        self.device_dir = device_dir
        self.driver_dir = driver_dir
        self._outage = False
        self.bus = bus
        self.alive = True
        self.daemon = True
        self.commands = Queue(size)
        self._unsupported = set()
        self._icon_head = None
        self.start()

    def flush(self):
        while self.alive:
            try:
                command = self.commands.get(timeout=0.5)
            except Empty:
                continue
            if command is None:  # wake-up from stop()
                continue
            try:
                self.execute(command)
                self.commands.task_done()
            except Exception as e:
                LOG.error(f"Writing error: {e}")

    def write(self, command):
        self.commands.put(str(command))

    def stop(self):
        self.alive = False
        if current_thread() is not self and self.is_alive():
            try:
                self.commands.put_nowait(None)
            except Full:
                pass
            self.join(2)

    def _set(self, attribute, value):
        """Write one attribute. While the driver is unbound the write is dropped."""
        try:
            with open(os.path.join(self.device_dir, attribute), "w") as f:
                f.write(f"{value}\n")
        except OSError as e:
            if not self._outage:
                LOG.error(f"mark1-faceplate driver not writable ({e}); dropping commands until it returns")
                self._outage = True
            self.device_dir = find_driver_dir(self.driver_dir) or self.device_dir
        else:
            if self._outage:
                LOG.info("mark1-faceplate driver is back")
                self._outage = False

    def _unsupported_once(self, what):
        if what not in self._unsupported:
            self._unsupported.add(what)
            LOG.warning(f"mark1-faceplate driver has no {what}, ignoring it")

    def execute(self, command):
        """Run one serial-protocol command through sysfs."""
        name, _, param = command.partition("=")
        if name.startswith("eyes."):
            self._eyes(name[5:], param)
        elif name.startswith("mouth."):
            self._mouth(name[6:], param)
        elif name == "system.reset":
            self._set("reset", 1)
        elif name == "system.blink":
            for _ in range(int(param or 1)):
                self._set("eyes", "blink b")
                time.sleep(0.4)
        elif name in ("system.mute", "system.unmute"):
            self._unsupported_once(name)
        elif name == "weather.display":
            self._weather(param)
        elif name == "version":
            pass  # the reader reads the firmware attribute
        else:
            self._unsupported_once(f"mapping for '{name}'")

    def _eyes(self, name, param):
        if name == "color":
            self._set("pattern_color", f"{int(param) & 0xFFFFFF:06x}")
            self._set("pattern", "solid")
        elif name == "set":
            idx, color = param.split(",")
            self._set("pixel", f"{int(idx)} {int(color) & 0xFFFFFF:06x}")
        elif name == "fill":
            self._set("eyes", f"fill {min(max(int(param), 0), FIRMWARE_FILL_MAX)}")
        elif name == "volume":
            self._set("eyes", f"volume {min(max(int(param), 0), FIRMWARE_VOLUME_MAX)}")
        elif name == "level":
            level = min(max(int(param), 0), FIRMWARE_LEVEL_MAX)
            self._set("pattern_brightness", round(level * 255 / FIRMWARE_LEVEL_MAX))
        elif name == "spin":
            ms = min(int(param or 0), SPIN_MAX_MS)
            self._set("eyes", f"spin {ms}" if ms > 0 else "spin")
        elif name in ("on", "reset"):
            self._set("pattern", "solid")
        elif name == "off":
            self._set("pattern", "off")
        elif name in EYE_ANIMATIONS:
            self._set("eyes", f"{name} {param}".strip())
        else:
            self._unsupported_once(f"mapping for 'eyes.{name}'")

    def _mouth(self, name, param):
        if name in MOUTH_MODES:
            self._icon_head = None
            self._set("mouth", name)
        elif name == "text":
            self._icon_head = None
            if len(param) > MOUTH_TEXT_MAX:
                self._unsupported_once(f"text over {MOUTH_TEXT_MAX} characters")
            self._set("mouth_text", param[:MOUTH_TEXT_MAX])
        elif name == "icon":
            self._icon(param)
        elif name == "viseme":
            self._icon_head = None
            self._set("mouth_viseme", int(param))
        else:
            self._unsupported_once(f"mouth.{name}")

    def _icon(self, param):
        # a serial-only split of a long icon line: join the parts
        if param.endswith("$"):
            self._icon_head = param[:-1]
            return
        if param.startswith("$") and self._icon_head is not None:
            param = self._icon_head + param[1:]
        self._icon_head = None
        self._set("mouth_icon", param)

    def _weather(self, param):
        # "<temp>,x=2,<icon code>"; the driver cannot draw the temperature
        _, _, icon = param.partition(",")
        self._unsupported_once("weather temperature display")
        self._icon(icon)


class SysfsReader(EnclosureReader):
    """Same interface as ``EnclosureReader``; reads input events and ``event``.

    Both loops survive an unbind of the driver: they log once and wait for
    the driver to come back.
    """

    def __init__(self, device_dir, bus, button_callback=None,
                 input_path=None, sys_input_dir=SYS_INPUT_DIR,
                 dev_input_dir=DEV_INPUT_DIR, watch_event=True,
                 driver_dir=DRIVER_DIR):
        self.device_dir = device_dir
        self.driver_dir = driver_dir
        self.input_path = input_path
        self._fixed_input_path = input_path is not None
        self.sys_input_dir = sys_input_dir
        self.dev_input_dir = dev_input_dir
        self.event_thread = None
        super().__init__(None, bus, button_callback)
        if watch_event:
            self.event_thread = Thread(target=self.poll_event, daemon=True)
            self.event_thread.start()

    def stop(self):
        self.alive = False
        for thread in (self, self.event_thread):
            if thread and thread is not current_thread() and thread.is_alive():
                thread.join(2)

    def _read_attribute(self, name):
        with open(os.path.join(self.device_dir, name)) as f:
            return f.read().strip()

    def _wait(self, seconds):
        """Sleep in short steps so that stop() ends the wait."""
        end = time.time() + seconds
        while self.alive and time.time() < end:
            time.sleep(0.05)

    def _announce_firmware(self):
        # "mycroft 1.4.2" or "thalovant 1.6.0"
        try:
            family_version = self._read_attribute("firmware")
            self.process(f"Mycroft Mark 1 v{family_version.split()[-1]}")
        except (OSError, IndexError) as e:
            LOG.warning(f"could not read the faceplate firmware: {e}")

    def read(self):
        outage = False
        while self.alive:
            try:
                if not self._fixed_input_path:
                    self.input_path = find_input_device(self.sys_input_dir, self.dev_input_dir)
                if not self.input_path:
                    raise FileNotFoundError("no faceplate input device")
                self._announce_firmware()
                self._read_events(self.input_path)
            except OSError as e:
                if not outage:
                    LOG.error(f"faceplate input lost ({e}); waiting for the driver")
                    outage = True
                self.device_dir = find_driver_dir(self.driver_dir) or self.device_dir
                self._wait(1)
            else:
                outage = False

    def _read_events(self, path):
        LOG.info(f"reading faceplate input events from {path}")
        with open(path, "rb", buffering=0) as f:
            poller = select.poll()
            poller.register(f, select.POLLIN)
            while self.alive:
                if not poller.poll(500):
                    continue
                data = f.read(INPUT_EVENT.size)
                if len(data) < INPUT_EVENT.size:
                    time.sleep(0.05)  # end of a regular file
                    continue
                try:
                    self.process_input(*INPUT_EVENT.unpack(data)[2:])
                except Exception as e:
                    LOG.error(f"Reading error: {e}")

    def process_input(self, ev_type, code, value):
        if ev_type == EV_KEY and code in INPUT_KEYS and value == 1:
            self.process(INPUT_KEYS[code])
        elif ev_type == EV_REL and code == REL_DIAL:
            self.process("volume.up" if value > 0 else "volume.down")
        elif ev_type == EV_KEY and code == KEY_MICMUTE and value == 1:
            self.bus.emit(Message("mycroft.mic.mute.toggle"))

    def handle_event_line(self, line):
        # the input device already reports these
        if line and line not in ("mycroft.stop", "volume.up", "volume.down",
                                 "mic.mute.toggle"):
            self.process(line)

    def poll_event(self):
        """Pass firmware lines that are not input events (menu items)."""
        outage = False
        while self.alive:
            try:
                self._watch_event()
            except OSError as e:
                if not outage:
                    LOG.error(f"faceplate event attribute lost ({e}); waiting for the driver")
                    outage = True
                self._wait(1)
            else:
                outage = False

    def _watch_event(self):
        with open(os.path.join(self.device_dir, "event")) as f:
            poller = select.poll()
            poller.register(f, select.POLLPRI | select.POLLERR)
            f.read()
            while self.alive:
                if poller.poll(500):
                    f.seek(0)
                    self.handle_event_line(f.read().strip())
