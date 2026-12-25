#!/usr/bin/env python3
"""Compare the tables of README.md and docs/ with the source. Standard library only."""
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "ovos_PHAL_plugin_mk1"
TREES = {n: ast.parse((PKG / f"{n}.py").read_text()) for n in ("__init__", "arduino", "driver", "firmware")}
COMMAND = re.compile(r"(?:eyes|mouth|system|weather)\.[a-z]+")
errors = []
checked = 0


def check(what, documented, source):
    global checked
    checked += 1
    if documented != source:
        errors.append(f"{what}\n    docs:   {documented}\n    source: {source}")


def tables(page):
    """Each markdown table of a page as (header, rows); a row is a list of cells."""
    out, block = [], []
    for line in (ROOT / page).read_text().splitlines() + [""]:
        if line.startswith("|"):
            block.append([c.strip() for c in line.strip("|").split("|")])
        elif block:
            out.append((block[0], block[2:]))
            block = []
    return out


def table(page, *header):
    """The rows of every table of the page whose header starts with these cells."""
    found = [row for head, rows in tables(page) if head[:len(header)] == list(header) for row in rows]
    if not found:
        sys.exit(f"{page}: no table with header {header}")
    return found


def code(cell):
    return re.findall(r"`([^`]*)`", cell)


def constants(*modules):
    env = {}
    for module in modules:
        for node in TREES[module].body:
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                pairs = zip(target.elts, node.value.elts) if isinstance(target, ast.Tuple) else [(target, node.value)]
                for name, value in pairs:
                    try:
                        env[name.id] = eval(compile(ast.Expression(value), "", "eval"), {}, env)
                    except (NameError, AttributeError, TypeError):
                        pass
    return env


def methods(module, cls):
    node = next(n for n in TREES[module].body if isinstance(n, ast.ClassDef) and n.name == cls)
    return {f.name: f for f in node.body if isinstance(f, ast.FunctionDef)}


def strings(node):
    return [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def calls(node, *names):
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if getattr(f, "attr", getattr(f, "id", None)) in names:
                yield n


def topics(node):
    """Topics of each Message(...) and .reply(...) under a node."""
    return [c.args[0].value for c in calls(node, "Message", "reply")
            if c.args and isinstance(c.args[0], ast.Constant)]


env = constants("driver", "firmware", "__init__", "arduino")
plugin = methods("__init__", "MycroftMark1")


def walk_method(name, seen=None):
    """The method and every method of the plugin that it calls."""
    seen = seen if seen is not None else []
    if name in plugin and name not in seen:
        seen.append(name)
        for n in ast.walk(plugin[name]):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                    and getattr(n.func.value, "id", None) == "self":
                walk_method(n.func.attr, seen)
    return seen


def commands(handler):
    return {m.group(0) for name in walk_method(handler) for s in strings(plugin[name])
            if (m := COMMAND.match(s))}


def data_keys(handler):
    keys = {}
    for name in walk_method(handler):
        for n in ast.walk(plugin[name]):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "get" \
                    and getattr(n.func.value, "attr", None) == "data":
                default = n.args[1] if len(n.args) > 1 else None
                if isinstance(default, ast.Name):  # side = "b"; get("side", side)
                    default = next(a.value for a in ast.walk(plugin[name]) if isinstance(a, ast.Assign)
                                   and getattr(a.targets[0], "id", None) == default.id
                                   and isinstance(a.value, ast.Constant))
                if default is None or default.value is None:
                    keys[n.args[0].value] = None
                else:
                    keys[n.args[0].value] = json.dumps(default.value)
            elif isinstance(n, ast.Subscript) and getattr(n.value, "attr", None) == "data":
                keys[n.slice.value] = None
    return keys


# configuration keys and defaults
documented = {code(r[0])[0]: r[1] for r in table("README.md", "Key", "Default")}
check("config keys", sorted(documented), sorted([*env["SERIAL_DEFAULTS"], "enabled"]))
for key, default in env["SERIAL_DEFAULTS"].items():
    check(f"default of {key}", documented.get(key), f"`{json.dumps(default)}`")
example = json.loads(re.search(r"```json\n(.*?)```", (ROOT / "README.md").read_text(), re.S).group(1))["PHAL"]["ovos-phal-mk1"]
check("README configuration example", example, {k: {**env["SERIAL_DEFAULTS"], "enabled": True}[k] for k in example})
keys = re.findall(r"`PHAL\.(ovos-[A-Za-z0-9-]+)`", (ROOT / "docs/loading.md").read_text())
check("config block names", sorted(set(keys)), sorted(env["PLUGIN_CONFIG_KEYS"]))

# entry points
project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
source = {(group, name, target.split(":")[1]) for group, eps in project["entry-points"].items()
          for name, target in eps.items()}
check("entry points", {(code(r[0])[0], code(r[1])[0], code(r[2])[0])
                       for r in table("docs/loading.md", "Group", "Name", "Class")}, source)

# enclosure messages: handler, data keys and faceplate commands
for row in table("docs/bus-messages.md", "Topic", "Handler", "Data"):
    topic, handler = code(row[0])[0], code(row[1])[0]
    if handler not in plugin:
        check(f"handler of {topic}", handler, "no such method")
        continue
    documented = dict((c.split("=", 1) + [None])[:2] for c in code(row[2]))
    check(f"data of {topic}", documented, data_keys(handler))
    check(f"commands of {topic}", set(code(row[3])), commands(handler))

# each handler of the base class topics has a row, and each documented handler exists
OWN_ONLY = {"on_music", "on_display_date", "on_display_time"}  # bound by the plugin, not by PHALPlugin
rows = [*table("docs/bus-messages.md", "Topic", "Handler", "Data"),
        *table("docs/bus-messages.md", "Topic", "Handler", "Effect")]
own_topics = {c.args[0].value for c in calls(TREES["__init__"], "on", "once")}
documented = {code(r[1])[0] for r in rows if code(r[0])[0] not in own_topics}
check("handlers that the plugin does not have", documented - set(plugin), set())
documented.add("on_no_internet")  # in prose
check("on_* handlers with a row", sorted(documented - OWN_ONLY),
      sorted({h for h in plugin if h.startswith("on_")} - OWN_ONLY))
check("enclosure.notify.no_internet is named",
      "`enclosure.notify.no_internet`" in (ROOT / "docs/bus-messages.md").read_text(), True)

# own subscriptions
own = {(c.args[0].value, c.args[1].attr) for c in calls(TREES["__init__"], "on", "once")}
documented = {(code(r[0])[0], code(r[1])[0]) for r in table("docs/bus-messages.md", "Topic", "Handler", "Effect")
              if code(r[0])[0].split(":")[0] != "recognizer_loop" and code(r[0])[0] != "mycroft.awoken"}
documented |= {("enclosure.firmware.update", "handle_firmware_update")}
check("own subscriptions", documented, own)

# every sent topic is named
pages = "".join(p.read_text() for p in (ROOT / "docs").glob("*.md"))
for module in ("__init__", "arduino", "driver"):
    for topic in topics(TREES[module]):
        check(f"sent topic {topic} is named", f"`{topic}`" in pages, True)

# faceplate lines
source = {}
for n in ast.walk(methods("arduino", "EnclosureReader")["process"]):
    if isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Constant):
        body = ast.Module(body=n.body, type_ignores=[])
        sent = set(topics(body))
        if any(calls(body, "button_callback")):
            sent |= set(topics(plugin["handle_button_press"]))
        source[n.test.left.value] = sent
del source["Command: system.version"]  # documented in prose
check("faceplate lines", {code(r[0])[0]: set(code(r[1]))
                          for r in table("docs/bus-messages.md", "Line", "Messages that the plugin sends")}, source)

# input events of the kernel driver
input_names = {env[n]: n for n in ("BTN_0", "KEY_VOICECOMMAND", "KEY_VOLUMEUP", "KEY_VOLUMEDOWN")}
source = {input_names[code_]: {line} for code_, line in env["INPUT_KEYS"].items()}
process_input = methods("driver", "SysfsReader")["process_input"]
for n in ast.walk(process_input):
    if isinstance(n, ast.If) and any(getattr(x, "id", None) == "REL_DIAL" for x in ast.walk(n.test)):
        source["REL_DIAL"] = set(strings(ast.Module(body=n.body, type_ignores=[])))
documented = {code(r[0])[0]: set(code(r[1])) for r in table("docs/kernel-driver.md", "Input event", "Same as")}
check("input events", documented, source)
for topic in topics(process_input):  # keys that send a bus message and no faceplate line
    check(f"kernel-driver.md names {topic}", f"`{topic}`" in (ROOT / "docs/kernel-driver.md").read_text(), True)

# attributes and limits of the kernel driver
writer = methods("driver", "SysfsWriter")


def attributes(node):
    """The sysfs attributes that the code under a node writes."""
    found = {c.args[0].value for c in calls(node, "_set")}
    for helper in ("_icon", "_weather"):
        if any(calls(node, helper)):
            found |= attributes(writer[helper])
    return found


def branches(method):
    """(command names, body) of each branch of a method that tests `name`."""
    for n in ast.walk(writer[method]):
        if isinstance(n, ast.If) and isinstance(n.test, ast.Compare) \
                and getattr(n.test.left, "id", None) == "name":
            right = n.test.comparators[0]
            if isinstance(right, ast.Name):
                names = env[right.id]
            else:
                names = strings(right)
            yield names, ast.Module(body=n.body, type_ignores=[])


source = {prefix + name: attributes(body)
          for method, prefix in (("execute", ""), ("_eyes", "eyes."), ("_mouth", "mouth."))
          for names, body in branches(method) if attributes(body)
          for name in names}
documented = {c: set(code(r[1])) for r in table("docs/kernel-driver.md", "Faceplate command") for c in code(r[0])}
for command in sorted({*documented, *source}):
    check(f"attributes of {command}", documented.get(command), source.get(command))
documented = {COMMAND.search(r[0]).group(0): [int(n) for n in re.findall(r"\d+", r[1])]
              for r in table("docs/kernel-driver.md", "Value", "Limit")}
check("limits", documented, {"mouth.text": [env["MOUTH_TEXT_MAX"]],
                             "eyes.fill": [0, env["FIRMWARE_FILL_MAX"]],
                             "eyes.volume": [0, env["FIRMWARE_VOLUME_MAX"]],
                             "eyes.level": [0, env["FIRMWARE_LEVEL_MAX"]],
                             "eyes.spin": [env["SPIN_MAX_MS"]]})

# firmware
page = (ROOT / "docs/firmware.md").read_text()
for name in ("SUPPORTED_FIRMWARE_VERSION", "FIRMWARE_TAG", "PIO_ENV", "AVRDUDE_PARTNO", "AVRDUDE_PROGRAMMER"):
    check(f"firmware.md names {name}", env[name] in page, True)
supported = next(r[1] for r in table("docs/firmware.md", "Key", "Value") if code(r[0]) == ["supported"])
check("supported firmware version", supported, f"`{json.dumps(env['SUPPORTED_FIRMWARE_VERSION'])}`")
sent = {}
for c in calls(TREES["__init__"], "Message", "reply"):
    if len(c.args) > 1 and isinstance(c.args[1], ast.Dict) and c.args[0].value.startswith("enclosure.firmware."):
        sent.setdefault(c.args[0].value, set()).update(k.value for k in c.args[1].keys)
check("version reply keys", {code(r[0])[0] for r in table("docs/firmware.md", "Key", "Value")},
      sent.pop("enclosure.firmware.version"))
check("update messages", {code(r[0])[0]: set(code(r[1]))
                          for r in table("docs/firmware.md", "Topic", "Data", "When")}, sent)

for error in errors:
    print("DIFF", error)
print("not compared: the topic names that PHALPlugin binds (they are in ovos-plugin-manager),")
print("the pin table of hardware.md (from Mark_1_User_Guide.pdf) and the prose columns")
print(f"compared: {checked}, differences: {len(errors)}")
sys.exit(1 if errors else 0)
