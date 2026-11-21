#!/usr/bin/env python3
"""Export SCP: Containment Breach .cbsav files as readable text reports."""

import argparse
import re
import struct
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "Reference" / "scpcb"
ROOMS_INI = REFERENCE / "Data" / "rooms.ini"
ITEMS_INI = REFERENCE / "Data" / "items.ini"
ACHIEVEMENTS_BB = REFERENCE / "Achievements.bb"
DEFAULT_SAVES_DIR = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common"
    r"\SCP - Containment Breach\Saves"
)
GRID_SIZE = 19
FOREST_GRID_SIZE = 10
MAX_RECORDS = 100_000


class SaveFormatError(ValueError):
    """Raised when a save is truncated, corrupt, or uses an unknown layout."""


class Reader:
    def __init__(self, data, path):
        self.data = data
        self.path = path
        self.offset = 0

    def _read(self, size, label):
        end = self.offset + size
        if size < 0 or end > len(self.data):
            raise SaveFormatError(
                f"{self.path}: truncated while reading {label} "
                f"at byte {self.offset}"
            )
        value = self.data[self.offset:end]
        self.offset = end
        return value

    def byte(self, label):
        return self._read(1, label)[0]

    def int(self, label):
        return struct.unpack("<i", self._read(4, label))[0]

    def float(self, label):
        return struct.unpack("<f", self._read(4, label))[0]

    def string(self, label):
        length = self.int(f"{label} length")
        if length < 0 or length > 1_000_000:
            raise SaveFormatError(
                f"{self.path}: invalid {label} length {length} at byte {self.offset - 4}"
            )
        return self._read(length, label).decode("latin-1")

    def count(self, label, maximum=MAX_RECORDS):
        value = self.int(f"{label} count")
        if value < 0 or value > maximum:
            raise SaveFormatError(
                f"{self.path}: invalid {label} count {value} at byte {self.offset - 4}"
            )
        return value

    def marker(self, expected, label):
        actual = self.int(label)
        if actual != expected:
            raise SaveFormatError(
                f"{self.path}: expected {label} marker {expected}, got {actual} "
                f"at byte {self.offset - 4}"
            )


def section_names(path):
    if not path.is_file():
        raise FileNotFoundError(f"Required source data is missing: {path}")
    text = path.read_text(encoding="latin-1")
    return re.findall(r"^\s*\[([^]]+)\]\s*$", text, re.MULTILINE)


def read_room_names():
    return section_names(ROOMS_INI)


def read_item_metadata():
    if not ITEMS_INI.is_file():
        raise FileNotFoundError(f"Required source data is missing: {ITEMS_INI}")
    text = ITEMS_INI.read_text(encoding="latin-1")
    names = []
    animated = set()
    current_name = None
    for line in text.splitlines():
        section = re.match(r"^\s*\[([^]]+)\]\s*$", line)
        if section:
            current_name = section.group(1).strip().lower()
            names.append(current_name)
        elif current_name and re.match(r"^\s*anim\s*=\s*[1-9]\d*\s*$", line, re.I):
            animated.add(current_name)
    return names, animated


def read_achievement_names():
    if not ACHIEVEMENTS_BB.is_file():
        raise FileNotFoundError(
            f"Required source data is missing: {ACHIEVEMENTS_BB}"
        )
    text = ACHIEVEMENTS_BB.read_text(encoding="latin-1")
    return re.findall(
        r'^\s*Global\s+\w+\.Achievements\s*=\s*CreateAchievement\("([^"]+)"',
        text,
        re.MULTILINE,
    )


def room_name(room_id, names):
    if 0 <= room_id < len(names):
        return names[room_id].lower()
    return f"unknown-room-id-{room_id}"


def parse_save(data, path, room_names, item_names, animated_items, achievement_names):
    reader = Reader(data, path)
    save = {
        "time": reader.string("save time"),
        "date": reader.string("save date"),
        "play_time": reader.int("play time"),
        "player_position": [reader.float("player position") for _ in range(3)],
        "head_position": [reader.float("head position") for _ in range(3)],
        "access_code": reader.string("access code"),
        "camera_pitch": reader.float("camera pitch"),
        "camera_yaw": reader.float("camera yaw"),
        "version": reader.string("compatible version"),
    }

    player = {}
    player["blink_timers"] = [reader.float("blink timer") for _ in range(3)]
    player["death_timer"] = reader.int("death timer")
    player["blur_timer"] = reader.int("blur timer")
    player["heal_timer"] = reader.float("heal timer")
    player["crouch"] = reader.byte("crouch")
    player["stamina"] = reader.float("stamina")
    player["stamina_effect"] = reader.float("stamina effect")
    player["stamina_effect_timer"] = reader.float("stamina effect timer")
    player["eye_stuck"] = reader.float("eye stuck")
    player["eye_irritation"] = reader.float("eye irritation")
    player["injuries"] = reader.float("injuries")
    player["bloodloss"] = reader.float("blood loss")
    player["previous_injuries"] = reader.float("previous injuries")
    player["previous_bloodloss"] = reader.float("previous blood loss")
    player["death_message"] = reader.string("death message")
    player["scp1025_states"] = [
        reader.float("SCP-1025 state") for _ in range(6)
    ]
    player["vomit_timer"] = reader.float("vomit timer")
    player["vomit"] = reader.byte("vomit")
    player["camera_shake_timer"] = reader.float("camera shake timer")
    player["infection"] = reader.float("infection")
    player["difficulty_index"] = reader.byte("difficulty")
    player["custom_difficulty"] = None
    if player["difficulty_index"] == 3:
        player["custom_difficulty"] = [
            reader.byte("custom difficulty setting") for _ in range(4)
        ]
    player["monitor_timer"] = reader.float("monitor timer")
    player["sanity"] = reader.float("sanity")
    player["wearables"] = {
        "gas mask": reader.byte("gas mask"),
        "vest": reader.byte("vest"),
        "hazmat suit": reader.byte("hazmat suit"),
        "pumpkin": reader.byte("pumpkin"),
        "night vision": reader.byte("night vision"),
        "1499": reader.byte("1499 wearable"),
    }
    player["1499_previous_position"] = [
        reader.float("1499 previous position") for _ in range(3)
    ]
    player["1499_position"] = [
        reader.float("1499 position") for _ in range(3)
    ]
    player["1499_previous_room"] = [
        reader.float("1499 previous room coordinate") for _ in range(2)
    ]
    player["superman"] = reader.byte("superman")
    player["superman_timer"] = reader.float("superman timer")
    player["lights_on"] = reader.byte("lights on")
    has_numeric_seed = reader.byte("numeric seed flag")
    if has_numeric_seed:
        seed = reader.int("numeric seed")
        prompt = str(seed)
    else:
        prompt = reader.string("seed prompt")
        seed = seed_from_prompt(prompt)
    save["seed"] = seed
    save["seed_prompt"] = prompt
    save["has_numeric_seed"] = bool(has_numeric_seed)
    player["secondary_light"] = reader.float("secondary light")
    player["previous_secondary_light"] = reader.float("previous secondary light")
    player["remote_door"] = reader.byte("remote door")
    player["sound_transmission"] = reader.byte("sound transmission")
    player["contained106"] = reader.byte("contained 106")
    unlocked = [
        (name, reader.byte(f"achievement {name}"))
        for name in achievement_names
    ]
    player["refined_items"] = reader.int("refined items")
    save["player"] = player
    save["achievements"] = unlocked

    map_width = reader.int("map width")
    map_height = reader.int("map height")
    if not (0 <= map_width <= 256 and 0 <= map_height <= 256):
        raise SaveFormatError(
            f"{path}: invalid map dimensions {map_width} by {map_height}"
        )
    map_temp = []
    map_found = []
    for x in range(map_width + 1):
        temp_column = []
        found_column = []
        for y in range(map_height + 1):
            temp_column.append(reader.int("map cell"))
            found_column.append(reader.byte("map found flag"))
        map_temp.append(temp_column)
        map_found.append(found_column)
    save["map"] = {
        "width": map_width,
        "height": map_height,
        "temp": map_temp,
        "found": map_found,
    }

    reader.marker(113, "NPC section")
    npcs = []
    for _ in range(reader.count("NPC")):
        npc = {
            "type": reader.byte("NPC type"),
            "position": [reader.float("NPC position") for _ in range(3)],
            "rotation": [reader.float("NPC rotation") for _ in range(3)],
            "states": [reader.float("NPC state") for _ in range(3)],
            "previous_state": reader.int("NPC previous state"),
            "idle": reader.byte("NPC idle"),
            "last_distance": reader.float("NPC last distance"),
            "last_seen": reader.int("NPC last seen"),
            "current_speed": reader.int("NPC current speed"),
            "angle": reader.float("NPC angle"),
            "reload": reader.float("NPC reload"),
            "id": reader.int("NPC ID"),
            "target_id": reader.int("NPC target ID"),
            "enemy_position": [reader.float("NPC enemy position") for _ in range(3)],
            "texture": reader.string("NPC texture"),
            "animation_frame": reader.float("NPC animation frame"),
            "dead": reader.int("NPC dead flag"),
            "path": [reader.float("NPC path coordinate") for _ in range(2)],
            "hp": reader.int("NPC health"),
            "model": reader.string("NPC model"),
            "model_scale": [reader.float("NPC model scale") for _ in range(3)],
            "texture_id": reader.int("NPC texture ID"),
        }
        npcs.append(npc)
    save["npcs"] = npcs

    save["mtf_timer"] = reader.float("MTF timer")
    save["mtf_rooms"] = []
    for _ in range(7):
        save["mtf_rooms"].append(
            {
                "room": reader.string("MTF room"),
                "state": reader.int("MTF room state"),
            }
        )

    reader.marker(632, "room section")
    save["room2gw"] = {
        "broken_door": reader.int("room2gw broken door"),
        "x": reader.float("room2gw x"),
        "z": reader.float("room2gw z"),
    }
    save["zone"] = {
        "transitions": [reader.byte("zone transition") for _ in range(2)],
        "custom_forest": reader.byte("custom forest flag"),
        "custom_mt": reader.byte("custom MT flag"),
    }

    rooms = []
    for index in range(reader.count("room", maximum=1000)):
        room_id = reader.int("room template ID")
        room = {
            "index": index + 1,
            "id": room_id,
            "name": room_name(room_id, room_names),
            "angle": reader.int("room angle") % 360,
            "position": [reader.float("room position") for _ in range(3)],
            "found": reader.byte("room found flag"),
            "zone": reader.int("room zone"),
            "is_player_room": reader.byte("player room flag"),
            "npc_ids": [reader.int("room NPC ID") for _ in range(12)],
            "levers": [],
        }
        for _ in range(12):
            lever_state = reader.byte("room lever state or terminator")
            if lever_state == 2:
                break
            if lever_state not in (0, 1):
                raise SaveFormatError(
                    f"{path}: invalid lever state {lever_state} in room #{index + 1}"
                )
            room["levers"].append(lever_state)
        else:
            raise SaveFormatError(
                f"{path}: missing lever terminator in room #{index + 1}"
            )
        has_grid = reader.byte("room grid flag")
        if has_grid not in (0, 1):
            raise SaveFormatError(
                f"{path}: invalid room grid flag {has_grid} in room #{index + 1}"
            )
        room["grid"] = None
        if has_grid:
            room["grid"] = [
                [
                    (reader.byte("room grid value"), reader.byte("room grid angle"))
                    for _ in range(GRID_SIZE)
                ]
                for _ in range(GRID_SIZE)
            ]
        forest_type = reader.byte("room forest type")
        if forest_type not in (0, 1, 2):
            raise SaveFormatError(
                f"{path}: invalid forest type {forest_type} in room #{index + 1}"
            )
        room["forest_type"] = forest_type
        room["forest"] = None
        if forest_type:
            room["forest"] = [
                [
                    reader.byte("forest grid value")
                    for _ in range(FOREST_GRID_SIZE)
                ]
                for _ in range(FOREST_GRID_SIZE)
            ]
            room["forest_position"] = [
                reader.float("forest position") for _ in range(3)
            ]
        rooms.append(room)
    save["rooms"] = rooms

    reader.marker(954, "door section")
    doors = []
    for index in range(reader.count("door")):
        door = {
            "index": index + 1,
            "frame_position": [reader.float("door frame position") for _ in range(3)],
            "open": reader.byte("door open flag"),
            "open_state": reader.float("door open state"),
            "locked": reader.byte("door locked flag"),
            "auto_close": reader.byte("door auto-close flag"),
            "object_position": [reader.float("door object position") for _ in range(2)],
            "second_object_position": [
                reader.float("door second object position") for _ in range(2)
            ],
            "timer": reader.float("door timer"),
            "timer_state": reader.float("door timer state"),
            "elevator": reader.byte("elevator door flag"),
            "mtf_close": reader.byte("MTF close flag"),
        }
        doors.append(door)
    save["doors"] = doors

    reader.marker(1845, "decal section")
    decals = []
    for index in range(reader.count("decal")):
        decals.append(
            {
                "index": index + 1,
                "id": reader.int("decal ID"),
                "position": [reader.float("decal position") for _ in range(3)],
                "rotation": [reader.float("decal rotation") for _ in range(3)],
                "blend": reader.byte("decal blend mode"),
                "effects": reader.int("decal effects"),
                "size": reader.float("decal size"),
                "alpha": reader.float("decal alpha"),
                "alpha_change": reader.float("decal alpha change"),
                "timer": reader.float("decal timer"),
                "lifetime": reader.float("decal lifetime"),
            }
        )
    save["decals"] = decals

    events = []
    for index in range(reader.count("event")):
        events.append(
            {
                "index": index + 1,
                "name": reader.string("event name"),
                "states": [reader.float("event state") for _ in range(3)],
                "room_position": [reader.float("event room position") for _ in range(3)],
                "extra": reader.string("event extra data"),
            }
        )
    save["events"] = events

    items = []
    for index in range(reader.count("item")):
        name = reader.string("item name")
        item = {
            "index": index + 1,
            "name": name,
            "position": [reader.float("item position") for _ in range(3)],
            "drink": None,
            "pitch": None,
            "yaw": None,
            "state": None,
            "picked": None,
            "selected": None,
            "inventory_slot": None,
            "animation_frame": None,
            "inventory_size": 0,
            "id": None,
            "alternate_image": None,
        }
        if name.lower() == "cup":
            item["drink"] = reader.string("cup drink")
            item["drink_color"] = [
                reader.byte("cup color") for _ in range(3)
            ]
            item["drink_alpha"] = reader.float("cup alpha")
        item["pitch"] = reader.float("item pitch")
        item["yaw"] = reader.float("item yaw")
        item["state"] = reader.float("item state")
        item["picked"] = reader.byte("item picked flag")
        item["selected"] = reader.byte("selected item flag")
        slot = reader.byte("item inventory slot")
        item["inventory_slot"] = slot if slot < 66 else None
        if name.lower() in animated_items:
            item["animation_frame"] = reader.float("item animation frame")
        item["inventory_size"] = reader.byte("item inventory size")
        item["id"] = reader.int("item ID")
        item["alternate_image"] = reader.byte("item alternate image flag")
        items.append(item)
    save["items"] = items

    item_by_id = {item["id"]: item for item in items}
    for item in items:
        item["contents"] = []
    for _ in range(reader.count("container inventory")):
        owner_id = reader.int("container item ID")
        owner = item_by_id.get(owner_id)
        if owner is None:
            raise SaveFormatError(
                f"{path}: inventory refers to missing item ID {owner_id}"
            )
        for _ in range(owner["inventory_size"]):
            contained_id = reader.int("contained item ID")
            if contained_id != -1:
                contained = item_by_id.get(contained_id)
                if contained is None:
                    raise SaveFormatError(
                        f"{path}: inventory refers to missing item ID {contained_id}"
                    )
                owner["contents"].append(contained["name"])

    if len(item_names) > MAX_RECORDS:
        raise SaveFormatError(f"{path}: item template source list is unexpectedly large")
    save["item_templates_found"] = [
        (name, reader.byte(f"item template {name} found flag"))
        for name in item_names
    ]
    console_marker = reader.int("console marker")
    if console_marker not in (100, 994):
        raise SaveFormatError(
            f"{path}: unexpected console marker {console_marker} at byte {reader.offset - 4}"
        )
    save["used_console"] = console_marker == 100
    save["camera_fog_far"] = reader.float("camera fog far")
    save["stored_camera_fog_far"] = reader.float("stored camera fog far")
    save["scp427_using"] = reader.byte("SCP-427 active flag")
    save["scp427_timer"] = reader.float("SCP-427 timer")
    save["wearing714"] = reader.byte("SCP-714 wearable flag")
    save["trailing_bytes"] = len(data) - reader.offset
    if save["trailing_bytes"]:
        raise SaveFormatError(
            f"{path}: {save['trailing_bytes']} unexpected trailing byte(s) "
            f"after the final save field"
        )
    return save


def seed_from_prompt(prompt):
    seed = 0
    shift = 0
    for character in prompt:
        seed = (seed ^ (ord(character) << shift)) & 0xFFFFFFFF
        shift = (shift + 1) % 24
    return seed - 0x100000000 if seed & 0x80000000 else seed


def number(value):
    if isinstance(value, float):
        return f"{value:.5g}"
    return str(value)


def vector(values):
    return "(" + ", ".join(number(value) for value in values) + ")"


def render_map(save):
    data = save["map"]
    occupied = sum(
        data["temp"][x][y] > 0
        for x in range(data["width"] + 1)
        for y in range(data["height"] + 1)
    )
    found = sum(
        bool(data["found"][x][y])
        for x in range(data["width"] + 1)
        for y in range(data["height"] + 1)
    )
    lines = [
        f"Map dimensions: {data['width'] + 1} x {data['height'] + 1}",
        f"Occupied / found cells: {occupied} / {found}",
        "Cell legend: . = empty, # = occupied but not found, F = found",
        "Map cells (north/top row first):",
    ]
    for y in range(data["height"], -1, -1):
        row = []
        for x in range(data["width"] + 1):
            if data["temp"][x][y] <= 0:
                row.append(".")
            elif data["found"][x][y]:
                row.append("F")
            else:
                row.append("#")
        lines.append(f"  y={y:02d}  " + " ".join(row))
    lines.append("MapTemp values (0 is empty; north/top row first):")
    for y in range(data["height"], -1, -1):
        row = [
            "." if data["temp"][x][y] == 0 else str(data["temp"][x][y])
            for x in range(data["width"] + 1)
        ]
        lines.append(f"  y={y:02d}  " + " ".join(row))
    return lines


def render_room(room):
    x, y, z = room["position"]
    cell_x = round(x / 8)
    cell_y = round(z / 8)
    player = "  [PLAYER ROOM]" if room["is_player_room"] else ""
    npc_ids = [str(npc_id) for npc_id in room["npc_ids"] if npc_id]
    detail = (
        f"zone={room['zone']}, found={bool(room['found'])}, "
        f"grid={'yes' if room['grid'] is not None else 'no'}, "
        f"forest={room['forest_type']}"
    )
    if npc_ids:
        detail += ", NPC IDs=" + ",".join(npc_ids)
    line = (
        f"  {room['index']:03d}. {room['name']} "
        f"(template ID {room['id']}) at map ({cell_x},{cell_y}), "
        f"angle={room['angle']} deg, world={vector(room['position'])}; "
        f"{detail}{player}"
    )
    if room["grid"] is not None:
        occupied = []
        for row_index, row in enumerate(room["grid"]):
            for column, (value, angle) in enumerate(row):
                if value:
                    occupied.append(f"({column},{row_index})={value}@{angle}")
        line += "\n       room-grid occupied cells: " + (
            ", ".join(occupied) if occupied else "none"
        )
    if room["forest"] is not None:
        line += "\n       forest grid (top row first):"
        for row in room["forest"]:
            line += "\n         " + " ".join(str(value) for value in row)
        line += "\n       forest world position: " + vector(room["forest_position"])
    return line


def format_report(save, path, data_length):
    player = save["player"]
    wearables = [
        name for name, enabled in player["wearables"].items() if enabled
    ]
    lines = [
        "SCP: Containment Breach save report",
        "=" * 39,
        f"File: {path.name}",
        f"Original size: {data_length:,} bytes",
        f"Saved: {save['date']} {save['time']}",
        f"Compatible version: {save['version']}",
        f"Seed prompt: {save['seed_prompt']}",
        f"Numeric seed: {save['seed']}",
        f"Play time: {save['play_time']} ticks",
        f"Access code: {save['access_code']}",
        "",
        "PLAYER",
        "------",
        f"Position: {vector(save['player_position'])}",
        f"Head position: {vector(save['head_position'])}",
        f"Camera pitch/yaw: {number(save['camera_pitch'])} / "
        f"{number(save['camera_yaw'])} deg",
        f"Sanity: {number(player['sanity'])}",
        f"Stamina: {number(player['stamina'])}",
        f"Injuries / blood loss: {number(player['injuries'])} / "
        f"{number(player['bloodloss'])}",
        f"Death message: {player['death_message'] or '(none)'}",
        f"Difficulty index: {player['difficulty_index']}",
        f"Custom difficulty flags: {player['custom_difficulty']}",
        f"Wearing: {', '.join(wearables) if wearables else '(nothing recorded)'}",
        f"Crouching: {bool(player['crouch'])}",
        f"Lights on: {bool(player['lights_on'])}",
        f"Refined items: {player['refined_items']}",
        f"Used console: {save['used_console']}",
        f"Zone transitions: {save['zone']['transitions']}",
        f"Custom forest / custom MT: {bool(save['zone']['custom_forest'])} / "
        f"{bool(save['zone']['custom_mt'])}",
        "",
        "MAP",
        "---",
    ]
    lines.extend(render_map(save))
    lines.extend(
        [
            "",
            f"ROOMS ({len(save['rooms'])})",
            "----------------",
        ]
    )
    lines.extend(render_room(room) for room in save["rooms"])

    lines.extend(["", f"NPCs ({len(save['npcs'])})", "-----------"])
    if not save["npcs"]:
        lines.append("  (none)")
    for npc in save["npcs"]:
        lines.append(
            f"  ID {npc['id']}, type {npc['type']}, HP {npc['hp']}, "
            f"position={vector(npc['position'])}, rotation={vector(npc['rotation'])}, "
            f"target ID={npc['target_id']}, dead={bool(npc['dead'])}, "
            f"model={npc['model'] or '(default)'}"
        )

    lines.extend(["", f"DOORS ({len(save['doors'])})", "-------------"])
    for door in save["doors"]:
        flags = []
        if door["open"]:
            flags.append("open")
        if door["locked"]:
            flags.append("locked")
        if door["auto_close"]:
            flags.append("auto-close")
        if door["elevator"]:
            flags.append("elevator")
        if door["mtf_close"]:
            flags.append("MTF-close")
        lines.append(
            f"  {door['index']:03d}. frame={vector(door['frame_position'])}, "
            f"state={number(door['open_state'])}, "
            f"flags={','.join(flags) if flags else 'none'}, "
            f"timer={number(door['timer'])}"
        )

    lines.extend(["", f"DECALS ({len(save['decals'])})", "-------------"])
    for decal in save["decals"]:
        lines.append(
            f"  {decal['index']:03d}. ID {decal['id']}, "
            f"position={vector(decal['position'])}, "
            f"rotation={vector(decal['rotation'])}, "
            f"size={number(decal['size'])}, alpha={number(decal['alpha'])}"
        )

    lines.extend(["", f"EVENTS ({len(save['events'])})", "-------------"])
    for event in save["events"]:
        lines.append(
            f"  {event['index']:03d}. {event['name']} at "
            f"{vector(event['room_position'])}, states={vector(event['states'])}, "
            f"extra={event['extra']!r}"
        )

    lines.extend(["", f"ITEMS ({len(save['items'])})", "------------"])
    for item in save["items"]:
        labels = []
        if item["picked"]:
            labels.append("picked up")
        if item["selected"]:
            labels.append("selected")
        if item["inventory_slot"] is not None:
            labels.append(f"inventory slot {item['inventory_slot']}")
        if item["contents"]:
            labels.append("contains " + ", ".join(item["contents"]))
        if item["drink"] is not None:
            labels.append(f"drink={item['drink']!r}")
        if item["animation_frame"] is not None:
            labels.append(f"animation={number(item['animation_frame'])}")
        lines.append(
            f"  {item['index']:03d}. {item['name']} (ID {item['id']}) "
            f"at {vector(item['position'])}, state={number(item['state'])}, "
            f"{', '.join(labels) if labels else 'world item'}"
        )

    unlocked = [name for name, value in save["achievements"] if value]
    lines.extend(
        [
            "",
            f"ACHIEVEMENTS ({len(unlocked)} unlocked / "
            f"{len(save['achievements'])})",
            "----------------",
            ", ".join(unlocked) if unlocked else "(none recorded)",
            "",
            "OTHER STATE",
            "-----------",
            f"MTF timer: {number(save['mtf_timer'])}",
            f"SCP-427 active/timer: {bool(save['scp427_using'])} / "
            f"{number(save['scp427_timer'])}",
            f"Wearing SCP-714: {bool(save['wearing714'])}",
            f"Camera fog far: {number(save['camera_fog_far'])}",
        ]
    )
    return "\n".join(lines) + "\n"


def expand_inputs(inputs):
    paths = []
    for entry in inputs:
        if entry.is_dir():
            paths.extend(sorted(entry.glob("*.cbsav")))
        else:
            paths.append(entry)
    if not inputs:
        paths = sorted(DEFAULT_SAVES_DIR.glob("*.cbsav"))
    return paths


def output_path(save_path, output_dir):
    if output_dir is None:
        return save_path.with_suffix(".txt")
    return output_dir / f"{save_path.stem}.txt"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Decode SCP: Containment Breach .cbsav files into readable text "
            "reports. With no paths, converts every save in the default Steam "
            "Saves folder."
        )
    )
    parser.add_argument(
        "saves",
        nargs="*",
        type=Path,
        help="save file(s) or folder(s) containing .cbsav files",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        help="write all reports to this folder instead of beside each save",
    )
    args = parser.parse_args(argv)

    saves = expand_inputs(args.saves)
    if not saves:
        print(
            f"No .cbsav files found. Pass save paths or place saves in "
            f"{DEFAULT_SAVES_DIR}",
            file=sys.stderr,
        )
        return 2

    try:
        rooms = read_room_names()
        item_names, animated_items = read_item_metadata()
        achievements = read_achievement_names()
    except OSError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)

    failed = False
    for save_path in saves:
        try:
            data = save_path.read_bytes()
            save = parse_save(
                data,
                save_path,
                rooms,
                item_names,
                animated_items,
                achievements,
            )
            target = output_path(save_path, args.output_dir)
            if target.resolve() == save_path.resolve():
                raise SaveFormatError("output path would overwrite the binary save")
            target.write_text(
                format_report(save, save_path, len(data)),
                encoding="utf-8",
                newline="\n",
            )
            print(
                f"{save_path.name}: wrote {target} "
                f"({len(save['rooms'])} rooms, {len(save['items'])} items)"
            )
        except (OSError, SaveFormatError) as error:
            failed = True
            print(f"ERROR: {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())