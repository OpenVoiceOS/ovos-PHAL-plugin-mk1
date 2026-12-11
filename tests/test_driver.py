import struct
from unittest.mock import MagicMock, patch

import pytest

from ovos_PHAL_plugin_mk1.driver import (
    INPUT_EVENT, INPUT_NAME, SysfsReader, SysfsWriter, find_driver_dir,
    find_input_device)

ATTRIBUTES = ("pattern", "pattern_color", "pattern_brightness", "pattern_value",
              "eyes", "pixel", "mouth", "mouth_text", "mouth_icon", "reset",
              "event", "firmware")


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
    ("eyes.fill=23", {"pattern": "progress\n", "pattern_value": "100\n"}),
    ("eyes.fill=0", {"pattern": "progress\n", "pattern_value": "0\n"}),
    ("eyes.volume=11", {"pattern": "level\n", "pattern_value": "100\n"}),
    ("eyes.volume=0", {"pattern": "level\n", "pattern_value": "0\n"}),
    ("eyes.level=30", {"pattern_brightness": "255\n"}),
    ("eyes.level=15", {"pattern_brightness": "128\n"}),
    ("eyes.spin", {"pattern": "spin\n"}),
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
    assert out["mouth_text"] == "a" * 48 + "\n"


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


def test_spin_with_length_returns_to_solid(writer, device):
    writer.execute("eyes.spin=50")
    assert attr(device, "pattern") == "spin\n"
    writer._spin_timer.join(2)
    assert attr(device, "pattern") == "solid\n"


def test_spin_timer_is_cancelled_by_a_later_pattern(writer, device):
    writer.execute("eyes.spin=300")
    writer.execute("eyes.off")
    assert writer._spin_timer is None
    assert attr(device, "pattern") == "off\n"


@pytest.mark.parametrize("command", ["system.mute", "system.unmute",
                                     "mouth.viseme=3", "eyes.nothing"])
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
    assert INPUT_EVENT.size == struct.calcsize("llHHi")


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
    plugin = plugin_factory(config={"driver_dir": str(tmp_path)})
    assert plugin.device_dir is None
    plugin.serial_opener.assert_called_once()


def test_plugin_serial_backend_can_be_forced(plugin_factory, device):
    plugin = plugin_factory(config={"driver_dir": str(device.parent), "backend": "serial"})
    assert plugin.device_dir is None


def test_plugin_sysfs_backend_without_driver_fails(plugin_factory, tmp_path):
    with pytest.raises(RuntimeError):
        plugin_factory(config={"driver_dir": str(tmp_path), "backend": "sysfs"})
