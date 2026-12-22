"""Addresses of the stove values, per board. See https://github.com/benbox69/novalink-firmware/wiki/Stove-addresses for what proves them."""

RAM = 0x00
EEPROM = 0x20

BOARD_GENERIC = "generic"
BOARD_X100_EVO = "x100_evo"
BOARD_L023 = "l023"

# Addresses of the ESPHome micronova component
GENERIC = {
    "room_temperature": (RAM, 0x01),
    "fumes_temperature": (RAM, 0x5A),
    "stove_state": (RAM, 0x21),
    "stove_power": (RAM, 0x34),
    "fumes_fan_speed": (RAM, 0x37),
    "fumes_fan_raw": (RAM, 0x37),
    "water_temperature": (RAM, 0x3B),
    "water_pressure": (RAM, 0x3C),
    "thermostat_setpoint": (EEPROM, 0x7D),
    "power_level": (EEPROM, 0x7F),
}

# Measured on a Micronova X100 EVO
X100_EVO = {
    "room_temperature": (RAM, 0x01),
    "fumes_temperature": (RAM, 0x59),
    "stove_state": (RAM, 0x21),
    "stove_power": (RAM, 0x34),
    "fumes_fan_raw": (RAM, 0x37),
    "thermostat_setpoint": (EEPROM, 0x7D),
    "power_level": (EEPROM, 0x7F),
    "brazier_cleaning": (RAM, 0x32),
    "display_text": (RAM, 0x88),
    "alarm_code": (RAM, 0x33),
}

# Micronova L023 family (PL023-G01, Ravelli Flat 900), from GoempieK/micronova-pellet-stove-pi: only the
# addresses confirmed there. Not tested on a NovaLink board. Room temperature: value / 2 as on the other boards, still
# to compare with the stove panel. Fumes fan: rpm = value x 10 + 250 (fumes_fan_speed with rpm_offset: 250)
L023 = {
    "room_temperature": (RAM, 0x01),
    "fumes_temperature": (RAM, 0x3E),
    "stove_state": (RAM, 0x21),
    "stove_power": (RAM, 0x34),
    "fumes_fan_speed": (RAM, 0x37),
    "fumes_fan_raw": (RAM, 0x37),
    "thermostat_setpoint": (EEPROM, 0x7D),
    "power_level": (EEPROM, 0x7F),
    "brazier_cleaning": (RAM, 0x32),
    "alarm_code": (RAM, 0x33),
}

BOARDS = {BOARD_GENERIC: GENERIC, BOARD_X100_EVO: X100_EVO, BOARD_L023: L023}

# Never written, whatever the configuration says. X100 EVO: RAM 0x58 raised the fumes probe alarm on 2026-11-14
BLOCKED_WRITES = {BOARD_GENERIC: (), BOARD_X100_EVO: ((RAM, 0x58),), BOARD_L023: ()}

# Start command written instead of the "on" value of the stove switch, still only while the stove is off.
# L023: RAM 0xE8 = 0x55, as the official Wi-Fi module does; writing the state address to start is said to misbehave
START_COMMANDS = {BOARD_L023: (RAM, 0xE8, 0x55)}
