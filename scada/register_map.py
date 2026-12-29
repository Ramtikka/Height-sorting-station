"""Translates the PLC registers into named values.

The other side of this map is PRG_MapScada and PRG_MapInputs in the PLC.
"""

REGISTER_COUNT = 114

COMMAND_COILS = {"start": 100, "stop": 101, "reset": 102, "clear": 103}

STATES = {0: "Stopped", 1: "Ready", 2: "Running", 3: "Alarm"}
SORTER_STATES = {
    0: "Idle", 10: "Loading", 20: "Turning", 25: "Waiting for lane",
    30: "Discharging", 40: "Returning",
}
HEIGHTS = {0: None, 1: "low", 2: "high"}

ALARMS = {
    1: "Emergency stop pressed",
    2: "Package did not reach the front of the turntable",
    3: "Turntable did not reach the unload position",
    4: "Package did not leave the turntable",
    5: "Turntable did not return to the load position",
    6: "Ring buffer full, package not tracked",
    7: "Package at the turntable was never measured",
    8: "Measured package did not arrive at the turntable",
    9: "Right lane jammed",
    10: "Left lane jammed",
    11: "Package left a lane that should be empty",
    12: "Factory I/O scene is not running",
}

SENSORS = [
    "at_entry", "low_box", "high_box", "at_turntable_entry", "at_load_position",
    "at_unload_position", "at_front", "at_right_entry", "at_left_entry",
    "at_right_exit", "at_left_exit", "start_button", "reset_button",
    "stop_ok", "emergency_stop_ok", "auto",
]
ACTUATORS = [
    "feeder_conveyor", "entry_conveyor", "load", "unload", "turn",
    "left_conveyor", "right_conveyor", "green", "yellow", "red",
    "start_light", "reset_light", "stop_light",
]


def _dword(registers, index):
    return registers[index] | registers[index + 1] << 16


def _bits(word, names):
    return {name: bool(word >> bit & 1) for bit, name in enumerate(names)}


def _full_number(low_word, newest):
    """Restores a 32-bit number from its low word. `newest` is the highest one in use."""
    return newest - ((newest - low_word) & 0xFFFF)


def decode(registers):
    """Turns REGISTER_COUNT raw registers into a dictionary."""
    measured = _dword(registers, 16)
    delivered_total = _dword(registers, 112)
    transit_count = registers[24]

    transit = [
        {
            "id": _full_number(registers[40 + 2 * i], measured),
            "height": HEIGHTS.get(registers[41 + 2 * i]),
        }
        for i in range(transit_count)
    ]

    deliveries = []
    for base in range(80, 112, 4):
        low_word, package, height, tenths = registers[base:base + 4]
        if height:
            deliveries.append({
                "sequence": _full_number(low_word, delivered_total),
                "package_id": _full_number(package, measured),
                "height": HEIGHTS.get(height),
                "cycle_s": tenths / 10,
            })
    deliveries.sort(key=lambda d: d["sequence"])

    return {
        "heartbeat": registers[10],
        "state": STATES.get(registers[11], "Unknown"),
        "alarms": [
            {"number": n, "text": text}
            for n, text in ALARMS.items() if registers[12] >> (n - 1) & 1
        ],
        "first_alarm": registers[13],
        "sorter_state": SORTER_STATES.get(registers[14], "Unknown"),
        "active_height": HEIGHTS.get(registers[15]),
        "active_id": _dword(registers, 31),
        "measured": measured,
        "delivered_high": _dword(registers, 18),
        "delivered_low": _dword(registers, 20),
        "discarded": _dword(registers, 22),
        "transit_count": transit_count,
        "right_count": registers[25],
        "left_count": registers[26],
        "high_water": registers[27],
        "capacity": registers[33],
        "transit": transit,
        "sensors": {**_bits(registers[28], SENSORS), "scene_running": bool(registers[29] & 1)},
        "actuators": _bits(registers[30], ACTUATORS),
        "delivered_total": delivered_total,
        "deliveries": deliveries,
    }
