"""The stove page served by the board (`web_page: true`): configuration, and the page built for this configuration."""

import gzip
import json
from pathlib import Path

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_PLATFORM
from esphome.core import CORE
import esphome.final_validate as fv

from .boards import BOARD_L023, BOARD_X100_EVO, BOARDS, EEPROM, START_COMMANDS
from .const import DOMAIN, novalink_ns
from .entity import address_of

WebPage = novalink_ns.class_("WebPage", cg.Component)

CONF_WEB_PAGE = "web_page"
CONF_WEB_SERVER = "web_server"
CONF_WEB_SERVER_BASE_ID = "web_server_base_id"

PAGE = Path(__file__).parent / "web" / "page.html"

# Sensors drawn on the page: key -> (multiplier, offset). Same conversions as sensor/__init__.py
SENSORS = {
    "room_temperature": (0.5, 0),
    "fumes_temperature": (1, 0),
    "stove_power": (1, 0),
    "fumes_fan_speed": (10, 0),
    "fumes_fan_raw": (1, 0),
    "brazier_cleaning": (1, 0),
    "alarm_code": (1, 0),
}

# What each address means, for the memory table of the advanced view: (zone, address, meaning, evidence)
# Evidence: "M" measured on that board, "E" external source only, "?" a guess.
ADDRESSES = {
    BOARD_X100_EVO: [
        ("ram", 0x01, "Room temperature (÷ 2 °C)", "M"),
        ("ram", 0x02, "Goes down with the fumes; maybe a tank safety probe", "?"),
        ("ram", 0x0D, "Changes during the brazier cleaning", "?"),
        ("ram", 0x19, "Copy of the setpoint, °C", "M"),
        ("ram", 0x21, "Stove state", "M"),
        ("ram", 0x27, "As 0x02", "?"),
        ("ram", 0x2F, "Changes during the brazier cleaning", "?"),
        ("ram", 0x32, "Brazier cleaning in, minutes", "M"),
        ("ram", 0x33, "Alarm register (0x01 fumes probe, 0x10 out of pellets)", "M"),
        ("ram", 0x34, "Stove power, 1 to 5", "M"),
        ("ram", 0x36, "Fumes fan target, raw", "M"),
        ("ram", 0x37, "Fumes fan, raw", "M"),
        ("ram", 0x3C, "Countdown, one unit a minute", "?"),
        ("ram", 0x58, "NEVER WRITE: raised the fumes probe alarm", "M"),
        ("ram", 0x59, "Fumes temperature, °C", "M"),
        ("ram", 0x63, "Clock: seconds", "M"),
        ("ram", 0x64, "Clock: day of the week", "M"),
        ("ram", 0x65, "Clock: hour", "M"),
        ("ram", 0x66, "Clock: minutes", "M"),
        ("ram", 0x67, "Clock: day", "M"),
        ("ram", 0x68, "Clock: month", "M"),
        ("ram", 0x69, "Clock: year", "M"),
        *[("ram", 0x88 + i, f"Display text, character {i + 1}", "M") for i in range(16)],
        ("ram", 0xBA, "Follows the fumes temperature", "?"),
        ("eeprom", 0x02, "Brazier cleaning interval, minutes (33)", "?"),
        ("eeprom", 0x7D, "Setpoint, °C", "M"),
        ("eeprom", 0x7E, "5; maybe the maximum power", "?"),
        ("eeprom", 0x7F, "Power level, 1 to 5", "M"),
        *[("eeprom", 0xE0 + i, f"Alarm history {i + 1} (latest first)", "M") for i in range(5)],
        ("eeprom", 0xE5, "Current alarm, as RAM 0x33", "M"),
        ("eeprom", 0xEA, "Counter, low byte (hours of work?)", "?"),
        ("eeprom", 0xEB, "Counter, high byte", "?"),
        ("eeprom", 0xEE, "Counter (ignitions?)", "?"),
        ("eeprom", 0xF0, "Copy of the stove state", "M"),
        ("eeprom", 0xF8, "Clock: day of the week (BCD)", "M"),
        ("eeprom", 0xF9, "Clock: hour (BCD)", "M"),
        ("eeprom", 0xFA, "Clock: minutes (BCD)", "M"),
        ("eeprom", 0xFB, "Clock: day (BCD)", "M"),
        ("eeprom", 0xFC, "Clock: month (BCD)", "M"),
        ("eeprom", 0xFD, "Clock: year (BCD)", "M"),
    ],
    # GoempieK/micronova-pellet-stove-pi (Ravelli Flat 900, PL023-G01): "M" there means confirmed on that stove
    BOARD_L023: [
        ("ram", 0x01, "Room temperature (÷ 2 °C, to compare with the panel)", "M"),
        ("ram", 0x02, "Fumes temperature − 30 °C", "M"),
        ("ram", 0x0A, "Room fan level, 0 when stopped", "M"),
        ("ram", 0x0D, "Live auger time, × 0.1 s per 4 s", "M"),
        ("ram", 0x21, "Stove state", "M"),
        ("ram", 0x32, "Minutes left in the phase; at work, to the next brazier cleaning", "M"),
        ("ram", 0x33, "Alarm code, 0 = none (0x88 out of pellets or failed ignition)", "M"),
        ("ram", 0x34, "Stove power", "M"),
        ("ram", 0x36, "Fumes fan target: rpm = value × 10 + 250", "M"),
        ("ram", 0x37, "Fumes fan: rpm = value × 10 + 250", "M"),
        ("ram", 0x3E, "Fumes temperature, °C", "M"),
        ("ram", 0xE8, "Command: 0x55 starts the stove (only when off)", "M"),
        ("eeprom", 0x00, "Maximum ignition time, minutes", "M"),
        ("eeprom", 0x01, "Flame phase duration, minutes", "M"),
        ("eeprom", 0x02, "Brazier cleaning interval, minutes", "M"),
        ("eeprom", 0x03, "Auger time at ignition, × 0.1 s per 4 s", "M"),
        ("eeprom", 0x04, "Auger time in the flame phase, × 0.1 s per 4 s", "M"),
        *[("eeprom", 0x05 + i, f"Auger time at power {i + 1}, × 0.1 s per 4 s", "M") for i in range(5)],
        ("eeprom", 0x0F, "Fumes fan at ignition: rpm = value × 10 + 250", "M"),
        ("eeprom", 0x7D, "Setpoint, °C", "M"),
        ("eeprom", 0x7F, "Power level, 1 to 5", "M"),
        *[("eeprom", 0xE0 + i, f"Alarm history {i + 1} (latest first)", "M") for i in range(5)],
        ("eeprom", 0xF8, "Clock: day of the week (1 = Sunday)", "M"),
        ("eeprom", 0xF9, "Clock: hour (BCD)", "M"),
        ("eeprom", 0xFA, "Clock: minutes (BCD)", "M"),
        ("eeprom", 0xFB, "Clock: day (BCD)", "M"),
        ("eeprom", 0xFC, "Clock: month (BCD)", "M"),
        ("eeprom", 0xFD, "Clock: year (BCD)", "M"),
    ],
}


def web_page_schema(value):
    """`web_page: true`, or a mapping (for the ID)."""
    if value is True:
        value = {}
    if value is False:
        return value
    return cv.Schema({cv.GenerateID(): cv.declare_id(WebPage)})(value)


def final_validate(config):
    if not config.get(CONF_WEB_PAGE):
        return
    full = fv.full_config.get()
    if CONF_WEB_SERVER not in full:
        raise cv.Invalid(
            "The stove page goes through the web server of ESPHome: add 'web_server:' (with 'auth:' to ask for a login)",
            path=[CONF_WEB_PAGE],
        )
    if not CORE.is_esp32:
        raise cv.Invalid("The stove page needs an ESP32", path=[CONF_WEB_PAGE])


def _platforms(domain):
    return [p for p in CORE.config.get(domain, []) if p.get(CONF_PLATFORM) == DOMAIN]


def _zone(location):
    return 1 if location == EEPROM else 0


def _page_config(config, room, fumes):
    board = config["board"]
    sensors = {}
    for platform in _platforms("sensor"):
        for key, (multiplier, offset) in SENSORS.items():
            if conf := platform.get(key):
                location, address = address_of(key, conf)
                sensors[key] = [_zone(location), address, multiplier, conf.get("rpm_offset", offset)]
    if room[0] is not None:
        sensors.setdefault("room_temperature", [_zone(room[0]), room[1], 0.5, 0])
    if fumes[0] is not None:
        sensors.setdefault("fumes_temperature", [_zone(fumes[0]), fumes[1], 1, 0])
    state = address_of("stove_state", {})
    actions = {"dump": True}
    for platform in _platforms("switch"):
        if "stove" in platform:
            actions["on_off"] = True
    for platform in _platforms("button"):
        if "acknowledge_alarm" in platform:
            actions["ack"] = True
    for platform in _platforms("number"):
        for key in ("thermostat_setpoint", "power_level"):
            if conf := platform.get(key):
                actions[key] = [conf["min_value"], conf["max_value"]]
    start = START_COMMANDS.get(board)
    return {
        "name": CORE.config["esphome"].get("friendly_name") or CORE.name,
        "board": board,
        "port": config["port"],
        "state": [_zone(state[0]), state[1]],
        "sensors": sensors,
        "actions": actions,
        "start": f"RAM 0x{start[1]:02X} = 0x{start[2]:02X}" if start else "",
        "read_only": config["read_only"],
        "addresses": [[0 if zone == "ram" else 1, address, text, evidence]
                      for zone, address, text, evidence in ADDRESSES.get(board, [])],
    }


async def to_code(config, hub, room, fumes):
    """`room`, `fumes`: (location, address) of the history, (None, None) when unknown."""
    conf = config.get(CONF_WEB_PAGE)
    if not conf:
        return
    cg.add_define("USE_NOVALINK_WEB")
    base = await cg.get_variable(CORE.config[CONF_WEB_SERVER][CONF_WEB_SERVER_BASE_ID])
    page = cg.new_Pvariable(conf[CONF_ID], base, hub)
    await cg.register_component(page, {})

    html = PAGE.read_text(encoding="utf-8")
    page_config = json.dumps(_page_config(config, room, fumes), ensure_ascii=False, separators=(",", ":"))
    html = html.replace("/*NOVALINK_CONFIG*/{}", page_config.replace("</", "<\\/"))
    data = gzip.compress(html.encode("utf-8"), mtime=0)
    name = f"NOVALINK_PAGE_{conf[CONF_ID].id}".upper()
    cg.add_global(cg.RawExpression(f"static const uint8_t {name}[{len(data)}] PROGMEM = {{{', '.join(map(str, data))}}}"))
    cg.add(page.set_page(cg.RawExpression(name), len(data)))
    if None not in room and None not in fumes:
        cg.add(page.set_history(*room, *fumes))
