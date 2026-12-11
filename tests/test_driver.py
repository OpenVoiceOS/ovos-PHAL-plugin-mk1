import ctypes
import struct
import threading
import time
from unittest.mock import MagicMock, patch

import pytest

from ovos_PHAL_plugin_mk1.driver import (
    INPUT_EVENT, INPUT_NAME, SysfsReader, SysfsWriter, faceplate_declared,
    find_driver_dir,
    find_input_device)

ATTRIBUTES = ("pattern", "pattern_color", "pattern_brightness", "pattern_value",
              "eyes", "pixel", "mouth", "mouth_text", "mouth_icon", "reset",
              "event", "firmware", "mouth_viseme")


@pytest.fixture
def device(tmp_path):
    d = tmp_path / "serial1-0"
    d.mkdir()
    for name in ATTRIBUTES:
        (d / name).write_text("")
    (d / "firmware").write_text("mycroft 1.4.2\n")
    return d


@pytest.fixture
def writer(device):
    w = SysfsWriter(str(device))
    w.stop()
    return w


def attr(device, name):
    return (device / name).read_text()


def run(writer, device, command, *names):
    for name in names:
        (device / name).write_text("")
    writer.execute(command)
    return {name: attr(device, name) for name in names}


@pytest.mark.parametrize("command,expected", [
    ("eyes.color=16711680", {"pattern_color": "ff0000\n", "pattern": "solid\n"}),
    ("eyes.color=255", {"pattern_color": "0000ff\n", "pattern": "solid\n"}),
    ("eyes.set=5,65280", {"pixel": "5 00ff00\n"}),
    ("eyes.fill=23", {"eyes": "fill 23\n"}),
    ("eyes.fill=0", {"eyes": "fill 0\n"}),
    ("eyes.fill=40", {"eyes": "fill 23\n"}),
    ("eyes.volume=11", {"eyes": "volume 11\n"}),
    ("eyes.volume=4", {"eyes": "volume 4\n"}),
    ("eyes.volume=99", {"eyes": "volume 11\n"}),
    ("eyes.spin=5000", {"eyes": "spin 5000\n"}),
    ("eyes.spin=9999999", {"eyes": "spin 600000\n"}),
    ("mouth.viseme=0", {"mouth_viseme": "0\n"}),
    ("mouth.viseme=6", {"mouth_viseme": "6\n"}),
    ("eyes.level=30", {"pattern_brightness": "255\n"}),
    ("eyes.level=15", {"pattern_brightness": "128\n"}),
    ("eyes.spin", {"eyes": "spin\n"}),
    ("eyes.on", {"pattern": "solid\n"}),
    ("eyes.reset", {"pattern": "solid\n"}),
    ("eyes.off", {"pattern": "off\n"}),
    ("eyes.blink=l", {"eyes": "blink l\n"}),
    ("eyes.narrow", {"eyes": "narrow\n"}),
    ("eyes.widen", {"eyes": "widen\n"}),
    ("eyes.look=u", {"eyes": "look u\n"}),
    ("eyes.unlook=d", {"eyes": "unlook d\n"}),
    ("mouth.reset", {"mouth": "reset\n"}),
    ("mouth.talk", {"mouth": "talk\n"}),
    ("mouth.think", {"mouth": "think\n"}),
    ("mouth.listen", {"mouth": "listen\n"}),
    ("mouth.smile", {"mouth": "smile\n"}),
    ("mouth.faketalk", {"mouth": "faketalk\n"}),
    ("mouth.text=hello world", {"mouth_text": "hello world\n"}),
    ("mouth.icon=music", {"mouth_icon": "music\n"}),
    ("mouth.icon=x=2,y=0,cP=0,CIAAAA", {"mouth_icon": "x=2,y=0,cP=0,CIAAAA\n"}),
    ("system.reset", {"reset": "1\n"}),
])
def test_command_writes_attributes(writer, device, command, expected):
    assert run(writer, device, command, *expected) == expected


def test_color_writes_color_before_pattern(writer, device):
    calls = []
    writer._set = lambda a, v: calls.append((a, v))
    writer.execute("eyes.color=16711680")
    assert calls == [("pattern_color", "ff0000"), ("pattern", "solid")]


def test_long_text_is_cut_to_the_driver_limit(writer, device):
    out = run(writer, device, "mouth.text=" + "a" * 60, "mouth_text")
    assert out["mouth_text"] == "a" * 52 + "\n"


def test_long_icon_string_passes_through_unchanged(writer, device):
    icon = "x=0,y=0,cP=1,PI" + "A" * 70
    out = run(writer, device, "mouth.icon=" + icon, "mouth_icon")
    assert out["mouth_icon"] == icon + "\n"


def test_split_icon_lines_are_joined(writer, device):
    (device / "mouth_icon").write_text("")
    writer.execute("mouth.icon=x=0,y=0,cP=1,JIAAAA$")
    assert attr(device, "mouth_icon") == ""
    writer.execute("mouth.icon=$AAAAAAAAAAAAAA")
    assert attr(device, "mouth_icon") == "x=0,y=0,cP=1,JIAAAA" + "A" * 14 + "\n"


def test_weather_shows_the_icon_only(writer, device):
    out = run(writer, device, "weather.display=21,x=2,EIMHEEMHAA", "mouth_icon")
    assert out == {"mouth_icon": "x=2,EIMHEEMHAA\n"}


def test_system_blink_repeats(writer, device):
    with patch("ovos_PHAL_plugin_mk1.driver.time.sleep"):
        calls = []
        writer._set = lambda a, v: calls.append((a, v))
        writer.execute("system.blink=3")
    assert calls == [("eyes", "blink b")] * 3


@pytest.mark.parametrize("command", ["system.mute", "system.unmute",
                                     "mouth.nothing", "eyes.nothing"])
def test_unsupported_commands_are_logged_once(writer, device, command):
    with patch("ovos_PHAL_plugin_mk1.driver.LOG") as log:
        writer.execute(command)
        writer.execute(command)
    assert log.warning.call_count == 1
    assert attr(device, "pattern") == ""


def test_queue_thread_writes(device):
    w = SysfsWriter(str(device))
    w.write("mouth.talk")
    w.commands.join()
    w.stop()
    assert attr(device, "mouth") == "talk\n"


def event(ev_type, code, value):
    return INPUT_EVENT.pack(0, 0, ev_type, code, value)


@pytest.fixture
def reader(device, tmp_path):
    bus = MagicMock()
    empty = tmp_path / "event0"
    empty.write_bytes(b"")
    r = SysfsReader(str(device), bus, input_path=str(empty), watch_event=False)
    r.stop()
    r.join(2)
    bus.reset_mock()
    return r


def emitted(reader):
    return [(c.args[0].msg_type, c.args[0].data) for c in reader.bus.emit.call_args_list]


def test_button_press_emits_stop(reader):
    reader.process_input(0x01, 0x100, 1)
    reader.process_input(0x01, 0x100, 0)
    assert emitted(reader) == [("mycroft.stop", {})]


def test_button_press_uses_callback(device):
    callback = MagicMock()
    r = SysfsReader(str(device), MagicMock(), callback, input_path="/x", watch_event=False)
    r.stop()
    r.process_input(0x01, 0x100, 1)
    callback.assert_called_once_with()


def test_knob_steps(reader):
    reader.process_input(0x02, 0x07, 1)
    reader.process_input(0x02, 0x07, -1)
    assert emitted(reader) == [
        ("mycroft.volume.increase", {"play_sound": True}),
        ("mycroft.volume.decrease", {"play_sound": True})]


def test_mic_mute_key(reader):
    reader.process_input(0x01, 248, 1)
    reader.process_input(0x01, 248, 0)
    assert emitted(reader) == [("mycroft.mic.mute.toggle", {})]


def test_other_events_are_ignored(reader):
    reader.process_input(0x00, 0, 0)
    reader.process_input(0x01, 0x101, 1)
    assert emitted(reader) == []


def test_event_attribute_lines(reader):
    reader.handle_event_line("unit.setwifi")
    reader.handle_event_line("mycroft.stop")
    reader.handle_event_line("volume.up")
    reader.handle_event_line("")
    assert emitted(reader) == [("system.wifi.setup", {})]


def test_reader_thread_reads_event_file(device, tmp_path):
    ev = tmp_path / "event3"
    ev.write_bytes(event(2, 7, 1) + event(0, 0, 0) + event(1, 0x100, 1))
    bus = MagicMock()
    r = SysfsReader(str(device), bus, input_path=str(ev), watch_event=False)
    for _ in range(100):
        if bus.emit.call_count >= 3:
            break
        r.join(0.05)
    r.stop()
    types = [c.args[0].msg_type for c in bus.emit.call_args_list]
    assert types == ["enclosure.firmware.version", "mycroft.volume.increase",
                     "mycroft.stop"]
    assert r.firmware_version == "1.4.2"


def test_find_driver_dir(tmp_path, device):
    assert find_driver_dir(str(device.parent)) == str(device)
    assert find_driver_dir(str(tmp_path / "missing")) is None


def test_find_input_device(tmp_path):
    for n, name in ((0, "other"), (4, INPUT_NAME)):
        d = tmp_path / "sys" / f"event{n}" / "device"
        d.mkdir(parents=True)
        (d / "name").write_text(name + "\n")
    assert find_input_device(str(tmp_path / "sys"), "/dev/input") == "/dev/input/event4"
    assert find_input_device(str(tmp_path / "none"), "/dev/input") is None


def test_input_event_layout():
    # struct input_event: struct timeval (two longs) + u16 + u16 + s32
    assert INPUT_EVENT.size == ctypes.sizeof(ctypes.c_long) * 2 + 8
    assert INPUT_EVENT.size in (16, 24)


def wait_for(condition, seconds=3):
    end = time.time() + seconds
    while time.time() < end and not condition():
        time.sleep(0.02)
    return condition()


def test_writer_survives_unbind_and_logs_once(device):
    w = SysfsWriter(str(device))
    w.stop()
    gone = device.parent / "gone"
    device.rename(gone)
    with patch("ovos_PHAL_plugin_mk1.driver.LOG") as log:
        w.execute("mouth.talk")
        w.execute("mouth.think")
    assert log.error.call_count == 1
    gone.rename(device)
    w.execute("mouth.listen")
    assert attr(device, "mouth") == "listen\n"


def test_writer_refinds_a_renamed_directory(tmp_path, device):
    w = SysfsWriter(str(device), driver_dir=str(device.parent))
    w.stop()
    device.rename(device.parent / "serial2-0")
    w.execute("mouth.talk")  # dropped, the old path is gone
    w.execute("mouth.think")
    assert (device.parent / "serial2-0" / "mouth").read_text() == "think\n"


def test_writer_stop_ends_the_thread(device):
    w = SysfsWriter(str(device))
    w.stop()
    assert not w.is_alive()


def test_reader_stop_ends_both_threads(device, tmp_path):
    ev = tmp_path / "event9"
    ev.write_bytes(b"")
    r = SysfsReader(str(device), MagicMock(), input_path=str(ev))
    start = time.time()
    r.stop()
    assert not r.is_alive() and not r.event_thread.is_alive()
    assert time.time() - start < 2


def test_reader_recovers_after_input_device_loss(device, tmp_path):
    ev = tmp_path / "event9"
    bus = MagicMock()
    r = SysfsReader(str(device), bus, input_path=str(ev), watch_event=False)
    time.sleep(0.2)  # the device file does not exist: ENOENT, thread must live
    assert r.is_alive()
    ev.write_bytes(event(1, 0x100, 1))
    assert wait_for(lambda: "mycroft.stop" in [
        c.args[0].msg_type for c in bus.emit.call_args_list])
    r.stop()


def test_event_watcher_recovers_after_attribute_loss(device):
    bus = MagicMock()
    event_file = device / "event"
    event_file.unlink()
    r = SysfsReader(str(device), bus, input_path="/nonexistent-input", watch_event=False)
    r.stop()
    r.alive = True
    t = threading.Thread(target=r.poll_event, daemon=True)
    t.start()
    time.sleep(0.2)
    assert t.is_alive()
    event_file.write_text("")
    r.alive = False
    t.join(3)
    assert not t.is_alive()


@pytest.fixture
def driver_plugin(plugin_factory, device):
    return plugin_factory(config={"driver_dir": str(device.parent)})


def test_plugin_uses_sysfs_when_driver_is_bound(device):
    from ovos_PHAL_plugin_mk1 import MycroftMark1
    bus = MagicMock()
    bus.wait_for_response.return_value = MagicMock(data={"status": True})
    with patch("ovos_PHAL_plugin_mk1.serial") as fake_serial, \
         patch("ovos_PHAL_plugin_mk1.Configuration", return_value={"PHAL": {}}), \
         patch("ovos_PHAL_plugin_mk1.is_connected", return_value=True), \
         patch("ovos_PHAL_plugin_mk1.SysfsReader"), \
         patch("ovos_PHAL_plugin_mk1.SysfsWriter") as writer:
        plugin = MycroftMark1(bus=bus, config={"driver_dir": str(device.parent)})
    fake_serial.serial_for_url.assert_not_called()
    assert plugin.device_dir == str(device)
    writer.return_value.write.assert_any_call("eyes.color=255")


def test_plugin_falls_back_to_serial_without_driver(plugin_factory, tmp_path):
    plugin = plugin_factory(config={"driver_dir": str(tmp_path), "driver_wait_s": 0})
    assert plugin.device_dir is None
    plugin.serial_opener.assert_called_once()


def test_plugin_serial_backend_can_be_forced(plugin_factory, device):
    plugin = plugin_factory(config={"driver_dir": str(device.parent), "backend": "serial"})
    assert plugin.device_dir is None


def test_plugin_sysfs_backend_without_driver_fails(plugin_factory, tmp_path):
    with pytest.raises(RuntimeError):
        plugin_factory(config={"driver_dir": str(tmp_path), "backend": "sysfs",
                                    "driver_wait_s": 0})


def declare(devices, name, compatible):
    node = devices / name / "of_node"
    node.mkdir(parents=True)
    (node / "compatible").write_bytes(compatible.encode() + b"\0")


def test_faceplate_declared_matches_only_the_faceplate(tmp_path):
    declare(tmp_path, "serial1-0", "brcm,bcm43438-bt")
    assert faceplate_declared(str(tmp_path)) is False
    declare(tmp_path, "serial0-0", "mycroft,mark1-faceplate")
    assert faceplate_declared(str(tmp_path)) is True
    assert faceplate_declared(str(tmp_path / "missing")) is False


def test_plugin_waits_for_a_declared_driver_that_is_not_bound(tmp_path):
    from ovos_PHAL_plugin_mk1 import MycroftMark1
    root = tmp_path / "drivers"
    root.mkdir()
    devices = tmp_path / "devices"
    declare(devices, "serial0-0", "mycroft,mark1-faceplate")

    def appear(_seconds):
        (root / "serial0-0").mkdir(exist_ok=True)

    with patch("ovos_PHAL_plugin_mk1.sleep", side_effect=appear) as slept, \
         patch("ovos_PHAL_plugin_mk1.Configuration", return_value={"PHAL": {}}), \
         patch("ovos_PHAL_plugin_mk1.is_connected", return_value=True), \
         patch("ovos_PHAL_plugin_mk1.SysfsReader"), patch("ovos_PHAL_plugin_mk1.SysfsWriter"):
        bus = MagicMock()
        bus.wait_for_response.return_value = MagicMock(data={"status": True})
        plugin = MycroftMark1(bus=bus, config={
            "driver_dir": str(root), "devices_dir": str(devices)})
    assert slept.call_count == 1
    assert plugin.device_dir == str(root / "serial0-0")


def test_plugin_does_not_wait_without_a_declared_faceplate(plugin_factory, tmp_path):
    devices = tmp_path / "devices"
    declare(devices, "serial1-0", "brcm,bcm43438-bt")
    with patch("ovos_PHAL_plugin_mk1.sleep") as slept:
        plugin = plugin_factory(config={"driver_dir": str(tmp_path / "none"),
                                        "devices_dir": str(devices)})
    slept.assert_not_called()
    assert plugin.device_dir is None


def test_end_boot_face_writes_ready(tmp_path):
    from types import SimpleNamespace
    from ovos_PHAL_plugin_mk1 import MycroftMark1
    (tmp_path / "stage").write_text("")
    MycroftMark1._end_boot_face(SimpleNamespace(device_dir=str(tmp_path)))
    assert (tmp_path / "stage").read_text() == "ready"


def test_end_boot_face_ignores_a_driver_without_stage(tmp_path):
    from types import SimpleNamespace
    from ovos_PHAL_plugin_mk1 import MycroftMark1
    MycroftMark1._end_boot_face(SimpleNamespace(device_dir=str(tmp_path / "missing")))
    MycroftMark1._end_boot_face(SimpleNamespace(device_dir=None))
