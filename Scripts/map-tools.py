import argparse
import functools
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "Webserver"
PROJECT_DIR = WEB_DIR
SAVES_DIR = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common"
    r"\SCP - Containment Breach\Saves"
)
COMPARATOR_BUILD_DIR = Path(tempfile.gettempdir()) / "scpcb-map-verifier"

ROOMS_INI = ROOT / "Reference" / "Data" / "rooms.ini"
ITEMS_INI = ROOT / "Reference" / "Data" / "items.ini"
ACHIEVEMENTS_BB = ROOT / "Reference" / "Data" / "Achievements.bb"

#ROOMS_INI = ROOT / "Reference" / "scpcb" / "Data" / "rooms.ini"
#ITEMS_INI = ROOT / "Reference" / "scpcb" / "Data" / "items.ini"
#ACHIEVEMENTS_BB = ROOT / "Reference" / "scpcb" / "Achievements.bb"
DEFAULT_SAVES_DIR = SAVES_DIR
GRID_SIZE = 19
FOREST_GRID_SIZE = 10
MAX_RECORDS = 100_000
SPECIAL_ROOMS = {
    "gatea",
    "pocketdimension",
    "dimension1499",
}


def help_text():
    return """SCP: Containment Breach map tools

Usage:
  python Scripts\\map-tools.py server
  python Scripts\\map-tools.py check
  python Scripts\\map-tools.py verify
  python Scripts\\map-tools.py parity [--output] [save-name or path ...]
  python Scripts\\map-tools.py convert [save-name or path or folder ...] [-o output-folder]

Actions:
  server   Start the map website and API
  check    Check the API and homepage
  verify   Compile and run focused generator assertions
  parity   Compare selected saves, or every Steam save
           --output prints every saved and generated room by coordinate
  convert  Convert selected saves, or every Steam save, to readable text
"""


def check_server():
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:1499/api/map?seed=1", timeout=5
        ) as response:
            health = json.loads(response.read().decode("utf-8"))
            if health.get("seedValue") != 1 or not health.get("rooms"):
                raise RuntimeError("invalid map API response")
        with urllib.request.urlopen("http://127.0.0.1:1499/", timeout=5) as response:
            content_type = response.headers.get("Content-Type", "")
            if response.status != 200 or "text/html" not in content_type:
                raise RuntimeError("invalid frontend response")
        print("Map API and website frontend are running.")
        return 0
    except Exception as error:
        print(f"Map server check failed: {error}", file=sys.stderr)
        return 3


def java_source_path():
    source_dirs = [PROJECT_DIR / "scpcbmap-core" / "src"]
    events_dir = PROJECT_DIR / "Events"
    if events_dir.is_dir():
        source_dirs.extend(
            event_dir / "src"
            for event_dir in sorted(events_dir.iterdir())
            if (event_dir / "src").is_dir()
        )
    return os.pathsep.join(str(source_dir) for source_dir in source_dirs)


def event_java_sources():
    events_dir = PROJECT_DIR / "Events"
    if not events_dir.is_dir():
        return []
    return [
        str(path)
        for event_dir in sorted(events_dir.iterdir())
        if event_dir.is_dir()
        for path in sorted(event_dir.rglob("*.java"))
    ]


def server():
    build_dir = Path(tempfile.gettempdir()) / "scpcb-webserver-classes"
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True)

    source_directories = [
        PROJECT_DIR / "scpcbmap-core" / "src",
        PROJECT_DIR / "scpcbmap-search" / "src",
        PROJECT_DIR / "scpcbmap-webmap" / "src",
        PROJECT_DIR / "Events",
    ]
    sources = [
        str(path)
        for directory in source_directories
        for path in sorted(directory.rglob("*.java"))
    ]
    if not sources:
        print("ERROR: No Java sources found.", file=sys.stderr)
        return 1

    compile_result = subprocess.run(
        [
            "javac",
            "--add-modules",
            "jdk.httpserver",
            "-encoding",
            "UTF-8",
            "-d",
            str(build_dir),
        ]
        + sources,
        cwd=WEB_DIR,
        check=False,
    )
    if compile_result.returncode:
        print("ERROR: Server compilation failed.", file=sys.stderr)
        return compile_result.returncode

    return subprocess.run(
        [
            "java",
            "--add-modules",
            "jdk.httpserver",
            "-cp",
            str(build_dir),
            "ru.sooslick.scpcb.server.ServerMain",
        ],
        cwd=WEB_DIR,
        check=False,
    ).returncode


def verify(arguments=None):
    arguments = arguments or []
    if "--help" in arguments or "-h" in arguments:
        print("Usage: python Scripts\\map-tools.py verify")
        return 0
    if arguments:
        print(
            f"ERROR: verify does not accept arguments: {', '.join(arguments)}",
            file=sys.stderr,
        )
        return 2

    build_dir = Path(tempfile.gettempdir()) / "scpcb-map-verifier-files"
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True)

    test_source = (
        PROJECT_DIR
        / "scpcbmap-core"
        / "test"
        / "ru"
        / "sooslick"
        / "scpcb"
        / "MapJsonVerifier.java"
    )
    source_path = java_source_path()
    compile_result = subprocess.run(
        [
            "javac",
            "-encoding",
            "UTF-8",
            "-sourcepath",
            source_path,
            "-d",
            str(build_dir),
            str(test_source),
        ] + event_java_sources(),
        cwd=PROJECT_DIR,
        check=False,
    )
    if compile_result.returncode:
        print("ERROR: Generator/test compilation failed.", file=sys.stderr)
        return compile_result.returncode

    output_file = Path(tempfile.gettempdir()) / "scpcb-map-verifier-output.txt"
    java_command = [
        "java",
        "-cp",
        str(build_dir),
        "ru.sooslick.scpcb.MapJsonVerifier",
        "--focused",
    ]
    with output_file.open("w", encoding="utf-8") as output:
        run_result = subprocess.run(
            java_command,
            cwd=PROJECT_DIR,
            stdout=output,
            stderr=subprocess.STDOUT,
            check=False,
        )
    output_text = output_file.read_text(encoding="utf-8")
    print(output_text, end="")
    if run_result.returncode:
        print("ERROR: Map verifier crashed.", file=sys.stderr)
        return run_result.returncode

    return 0


def comparator_room_names():
    raw = ROOMS_INI.read_bytes()
    text = raw.decode("utf-16") if raw.startswith(b"\xff\xfe") else raw.decode("latin1")
    return re.findall(r"^\[([^]]+)\]\s*$", text, re.MULTILINE)


def comparator_seed_from_prompt(prompt):
    seed = 0
    shift = 0
    for char in prompt:
        seed = (seed ^ (ord(char) << shift)) & 0xFFFFFFFF
        shift = (shift + 1) % 24
    return seed - 0x100000000 if seed & 0x80000000 else seed


def comparator_read_save_seed(data):
    numeric_seed_flag = data[240]
    if numeric_seed_flag:
        return struct.unpack_from("<i", data, 241)[0], str(
            struct.unpack_from("<i", data, 241)[0]
        )
    length = struct.unpack_from("<i", data, 241)[0]
    prompt = data[245:245 + length].decode("ascii")
    return comparator_seed_from_prompt(prompt), prompt


def comparator_parse_saved_rooms(data, names):
    candidates = []
    for offset in range(len(data) - 24):
        if struct.unpack_from("<i", data, offset)[0] == 632:
            count = struct.unpack_from("<i", data, offset + 20)[0]
            if 0 < count < 300:
                candidates.append((offset, count))

    def try_candidate(marker, count):
        start = marker + 24
        terminators = [
            offset
            for offset in range(start, len(data) - 3)
            if struct.unpack_from("<i", data, offset)[0] == 954
        ]

        def valid_room(offset, end):
            if offset + 74 > end:
                return False
            room_id, angle = struct.unpack_from("<ii", data, offset)
            x, y, z = struct.unpack_from("<fff", data, offset + 8)
            zone = struct.unpack_from("<i", data, offset + 21)[0]
            npc_ids = [
                struct.unpack_from("<i", data, offset + 26 + 4 * index)[0]
                for index in range(12)
            ]
            return (
                0 <= room_id < len(names)
                and -360 <= angle <= 360
                and data[offset + 20] <= 1
                and 0 <= zone <= 3
                and data[offset + 25] <= 1
                and all(abs(value) < 10000 for value in (x, y, z))
                and abs(x / 8 - round(x / 8)) < 0.001
                and abs(z / 8 - round(z / 8)) < 0.001
                and all(0 <= npc_id < 100000 for npc_id in npc_ids)
            )

        for end in terminators:
            @functools.lru_cache(maxsize=None)
            def walk(offset, remaining):
                if remaining == 0:
                    return () if offset == end else None
                if offset + 74 > end or not valid_room(offset, end):
                    return None
                for lever_bytes in range(12):
                    marker_offset = offset + 74 + lever_bytes
                    if marker_offset >= end or data[marker_offset] != 2:
                        continue
                    grid_offset = marker_offset + 1
                    if grid_offset >= end or data[grid_offset] > 1:
                        continue
                    grid_offset += 1 + (722 if data[grid_offset] else 0)
                    if grid_offset >= end or data[grid_offset] > 2:
                        continue
                    forest_type = data[grid_offset]
                    next_offset = grid_offset + 1
                    if forest_type in (1, 2):
                        next_offset += 112
                    if next_offset > end:
                        continue
                    rest = walk(next_offset, remaining - 1)
                    if rest is not None:
                        return (offset,) + rest
                return None

            offsets = walk(start, count)
            if offsets is not None:
                return offsets
        return None

    for fallback_marker, fallback_count in candidates:
        start = fallback_marker + 24
        end_offsets = [
            offset
            for offset in range(start, len(data) - 3)
            if struct.unpack_from("<i", data, offset)[0] == 954
        ]
        if not end_offsets:
            continue
        end = min(end_offsets)
        fallback = []
        for offset in range(start, end - 74):
            room_id, angle = struct.unpack_from("<ii", data, offset)
            if not 0 <= room_id < len(names):
                continue
            x, _, z = struct.unpack_from("<fff", data, offset + 8)
            zone = struct.unpack_from("<i", data, offset + 21)[0]
            npc_ids = [
                struct.unpack_from("<i", data, offset + 26 + 4 * index)[0]
                for index in range(12)
            ]
            coordinate = (round(x / 8), round(z / 8))
            name = names[room_id].lower()
            valid = (
                -360 <= angle <= 360
                and data[offset + 20] <= 1
                and 0 <= zone <= 3
                and data[offset + 25] <= 1
                and all(abs(value) < 10000 for value in (x, z))
                and abs(x / 8 - coordinate[0]) < 0.001
                and abs(z / 8 - coordinate[1]) < 0.001
                and all(0 <= npc_id < 100000 for npc_id in npc_ids)
            )
            if not valid or name == "room ambience":
                continue
            if name in SPECIAL_ROOMS or name == "gateaentrance":
                fallback.append((offset, coordinate, (name, angle % 360)))
            elif 0 < coordinate[0] < 18 and 0 < coordinate[1] < 18:
                fallback.append((offset, coordinate, (name, angle % 360)))

        unique = {}
        for _, coordinate, room in fallback:
            unique.setdefault(coordinate, room)
        if len(unique) in (fallback_count, fallback_count - 1):
            rooms = {}
            for _, coordinate, room in fallback:
                if (
                    room[0] not in SPECIAL_ROOMS
                ):
                    rooms[coordinate] = room
            room_order = [
                (coordinate, rooms[coordinate])
                for coordinate in sorted(
                    rooms,
                    key=lambda candidate: (-candidate[1], candidate[0]),
                )
            ]
            return fallback_count, rooms, room_order

    for marker, count in candidates:
        offsets = try_candidate(marker, count)
        if offsets is not None:
            rooms = {}
            room_order = []
            for offset in offsets:
                room_id, angle = struct.unpack_from("<ii", data, offset)
                x, _, z = struct.unpack_from("<fff", data, offset + 8)
                name = names[room_id].lower()
                coordinate = (round(x / 8), round(z / 8))
                if (
                    name not in SPECIAL_ROOMS
                    and not (
                        name in ("room4tunnels", "4tunnels")
                        and coordinate == (0, 0)
                    )
                    and 0 <= coordinate[0] < 18
                    and 0 <= coordinate[1] < 18
                ):
                    room = (name, angle % 360)
                    rooms[coordinate] = room
            room_order = [
                (coordinate, rooms[coordinate])
                for coordinate in sorted(
                    rooms,
                    key=lambda candidate: (-candidate[1], candidate[0]),
                )
            ]
            return count, rooms, room_order

    # Save formats with different optional forest or lever packing can make
    # the rigid walker miss the terminator. Recover only when the structural
    # scan yields exactly the save's room count and each coordinate once.
    if candidates:
        marker, count = candidates[0]
        start = marker + 24
        end_offsets = [
            offset
            for offset in range(start, len(data) - 3)
            if struct.unpack_from("<i", data, offset)[0] == 954
        ]
        if end_offsets:
            end = min(end_offsets)
            fallback = []
            for offset in range(start, end - 74):
                room_id, angle = struct.unpack_from("<ii", data, offset)
                if not 0 <= room_id < len(names):
                    continue
                x, _, z = struct.unpack_from("<fff", data, offset + 8)
                zone = struct.unpack_from("<i", data, offset + 21)[0]
                npc_ids = [
                    struct.unpack_from("<i", data, offset + 26 + 4 * index)[0]
                    for index in range(12)
                ]
                coordinate = (round(x / 8), round(z / 8))
                name = names[room_id].lower()
                valid = (
                    -360 <= angle <= 360
                    and data[offset + 20] <= 1
                    and 0 <= zone <= 3
                    and data[offset + 25] <= 1
                    and all(abs(value) < 10000 for value in (x, z))
                    and abs(x / 8 - coordinate[0]) < 0.001
                    and abs(z / 8 - coordinate[1]) < 0.001
                    and all(0 <= npc_id < 100000 for npc_id in npc_ids)
                )
                if not valid or name == "room ambience":
                    continue
                if name in SPECIAL_ROOMS or name == "gateaentrance":
                    fallback.append((offset, coordinate, (name, angle % 360)))
                elif 0 < coordinate[0] < 18 and 0 < coordinate[1] < 18:
                    fallback.append((offset, coordinate, (name, angle % 360)))

            unique = {}
            for _, coordinate, room in fallback:
                unique.setdefault(coordinate, room)
            if len(unique) in (count, count - 1):
                rooms = {}
                for _, coordinate, room in fallback:
                    if (
                        room[0] not in SPECIAL_ROOMS
                    ):
                        rooms[coordinate] = room
                room_order = [
                    (coordinate, rooms[coordinate])
                    for coordinate in sorted(
                        rooms,
                        key=lambda candidate: (-candidate[1], candidate[0]),
                    )
                ]
                return count, rooms, room_order

    raise ValueError("could not parse saved room records to the 954 terminator")


def comparator_compile_generator():
    COMPARATOR_BUILD_DIR.mkdir(parents=True, exist_ok=True)
    test_source = (
        PROJECT_DIR
        / "scpcbmap-core"
        / "test"
        / "ru"
        / "sooslick"
        / "scpcb"
        / "MapJsonVerifier.java"
    )
    source_path = java_source_path()
    result = subprocess.run(
        [
            "javac",
            "-encoding",
            "UTF-8",
            "-sourcepath",
            str(source_path),
            "-d",
            str(COMPARATOR_BUILD_DIR),
            str(test_source),
        ] + event_java_sources(),
        cwd=PROJECT_DIR,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("could not compile the canonical Webserver map generator")


def comparator_room_shape(rooms, coordinate):
    x, y = coordinate
    neighbors = {
        candidate
        for candidate in (
            (x - 1, y),
            (x + 1, y),
            (x, y - 1),
            (x, y + 1),
        )
        if candidate in rooms
    }
    if len(neighbors) == 1:
        return "ROOM1"
    if len(neighbors) == 2:
        first, second = neighbors
        return "ROOM2" if first[0] == second[0] or first[1] == second[1] else "ROOM2C"
    if len(neighbors) == 3:
        return "ROOM3"
    if len(neighbors) == 4:
        return "ROOM4"
    return "UNKNOWN"


def comparator_generate_map(seed, christmas_enabled=False):
    map_constructor = (
        f"new ru.sooslick.scpcb.map.Map({seed}, "
        'new ru.sooslick.scpcb.events.MapOptions(java.util.Set.of("Christmas_2026")))'
        if christmas_enabled
        else f"new ru.sooslick.scpcb.map.Map({seed})"
    )
    jshell_script = (
        f"var generatedMap = {map_constructor};\n"
        "for (var room : generatedMap.savedRooms) "
        'System.out.printf("ROOM\\t%s\\t%d\\t%d\\t%d%n", '
        "room.roomTemplate.name, (int)(room.x/8), (int)(room.z/8), "
        "room.angle%360);\n"
        "/exit\n"
    )
    result = subprocess.run(
        ["jshell", "--class-path", str(COMPARATOR_BUILD_DIR)],
        input=jshell_script,
        text=True,
        capture_output=True,
        cwd=PROJECT_DIR,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    rooms = {}
    room_order = []
    pattern = re.compile(r"ROOM\t([^\t\r\n]+)\t(-?\d+)\t(-?\d+)\t(-?\d+)")
    for match in pattern.finditer(result.stdout):
        coordinate = (int(match.group(2)), int(match.group(3)))
        room = (match.group(1), int(match.group(4)) % 360)
        rooms[coordinate] = room
        if room[0] not in SPECIAL_ROOMS:
            room_order.append((coordinate, room))
    if not rooms:
        raise RuntimeError("generator produced no rooms:\n" + result.stdout[-1000:])
    return rooms, room_order


def comparator_compare_save(path, names, verbose=False):
    data = path.read_bytes()
    item_names, animated_items = read_item_metadata()
    achievements = read_achievement_names()
    save = parse_save(
        data,
        path,
        names,
        item_names,
        animated_items,
        achievements,
    )
    seed = save["seed"]
    prompt = save["seed_prompt"]
    christmas_enabled = any(
        item["name"].lower() == "doc2536" for item in save["items"]
    )
    room_count = len(save["rooms"])
    unknown_room_ids = sorted(
        {
            room["id"]
            for room in save["rooms"]
            if room["name"].startswith("unknown-room-id-")
        }
    )
    if unknown_room_ids:
        print(
            f"{path.name}: WARNING: save references room template ID(s) "
            f"{unknown_room_ids} not present in the vanilla room list "
            f"({Path(ROOMS_INI).name}); exact room identity cannot be verified."
        )
    saved_rooms = {}
    saved_order = []
    for room in save["rooms"]:
        x, _, z = room["position"]
        coordinate = (round(x / 8), round(z / 8))
        name = room["name"]
        if (
            name not in SPECIAL_ROOMS
            and 0 <= coordinate[0] < 18
            and 0 <= coordinate[1] < 18
        ):
            saved = (name, room["angle"] % 360)
            saved_rooms[coordinate] = saved
            saved_order.append((coordinate, saved))
    generated_rooms, generated_order = comparator_generate_map(seed, christmas_enabled)
    order_differences = [
        (
            index,
            saved_order[index][0],
            saved_order[index][1][0],
            generated_order[index][0],
            generated_order[index][1][0],
        )
        for index in range(min(len(saved_order), len(generated_order)))
        if saved_order[index][0] != generated_order[index][0]
    ]
    template_order_differences = [
        (
            index,
            saved_order[index][1][0],
            generated_order[index][1][0],
        )
        for index in range(min(len(saved_order), len(generated_order)))
        if saved_order[index][1][0] != generated_order[index][1][0]
    ]
    mismatches = []
    coordinates = sorted(
        set(saved_rooms) | set(generated_rooms),
        key=lambda coordinate: (-coordinate[1], coordinate[0]),
    )
    for coordinate in coordinates:
        saved = saved_rooms.get(coordinate)
        generated = generated_rooms.get(coordinate)
        saved_name = saved[0] if saved is not None else None
        generated_name = generated[0] if generated is not None else None
        if saved_name != generated_name:
            mismatches.append((coordinate, saved_name, generated_name))
    shape_mismatches = [
        coordinate
        for coordinate in coordinates
        if coordinate in saved_rooms
        and coordinate in generated_rooms
        and comparator_room_shape(saved_rooms, coordinate)
        != comparator_room_shape(generated_rooms, coordinate)
    ]
    print(
        f"{path.name}: prompt={prompt}, numericSeed={seed}, "
        f"savedRecords={room_count}, gridRooms={len(saved_rooms)}, "
        f"generatedRooms={len(generated_rooms)}, "
        f"mapEvents={'Christmas_2026' if christmas_enabled else 'none'}, "
        f"identityMismatches={len(mismatches)}"
    )
    print(
        f"  room-list order: save {saved_order[0][0]} -> {saved_order[-1][0]}, "
        f"Java {generated_order[0][0]} -> {generated_order[-1][0]}"
    )
    print(
        f"  room-list coordinate order differences: {len(order_differences)}"
        + (f"; first {order_differences[0]}" if order_differences else "")
    )
    print(
        f"  room-list template order differences: {len(template_order_differences)}"
        + (
            f"; first {template_order_differences[0]}"
            if template_order_differences
            else ""
        )
    )
    print(f"  inferred room-shape mismatches: {len(shape_mismatches)}")
    if verbose:
        print("  rooms (coordinate: save -> generated; room name only):")
        for coordinate in coordinates:
            saved = saved_rooms.get(coordinate)
            generated = generated_rooms.get(coordinate)
            saved_name = saved[0] if saved is not None else "(none)"
            generated_name = generated[0] if generated is not None else "(none)"
            print(f"    {coordinate}: {saved_name} -> {generated_name}")
    if shape_mismatches:
        coordinate = shape_mismatches[0]
        print(
            f"  first shape mismatch: {coordinate}: "
            f"save={comparator_room_shape(saved_rooms, coordinate)}, "
            f"generated={comparator_room_shape(generated_rooms, coordinate)}"
        )
    if mismatches:
        print(f"  first in room-generation order: {mismatches[0]}")
    for coordinate, saved, generated in mismatches:
        print(f"  {coordinate}: save={saved}, generated={generated}")
    return bool(mismatches)


def resolve_save_path(value):
    path = Path(value).expanduser()
    if path.exists():
        return path
    if path.is_absolute() or path.parent != Path("."):
        if path.suffix.lower() == ".cbsav":
            return path
        return path.with_name(path.name + ".cbsav")

    name = path.name
    if not name.lower().endswith(".cbsav"):
        name += ".cbsav"
    return SAVES_DIR / name


def expand_save_inputs(inputs):
    paths = []
    for entry in inputs:
        path = resolve_save_path(entry)
        if path.is_dir():
            paths.extend(sorted(path.glob("*.cbsav")))
        else:
            paths.append(path)
    if not inputs:
        paths = sorted(SAVES_DIR.glob("*.cbsav"))
    return paths


def parity(arguments):
    if "--help" in arguments or "-h" in arguments:
        print(
            "Usage: python Scripts\\map-tools.py parity [--output] "
            "[save-name or path ...]\n"
            "With --output, print each coordinate and the saved and "
            "generated room names and rotations."
        )
        return 0
    verbose = "--output" in arguments or "--verbose" in arguments or "-v" in arguments
    arguments = [
        argument
        for argument in arguments
        if argument not in ("--output", "--verbose", "-v")
    ]
    if check_server() != 0:
        return 3
    names = comparator_room_names()
    paths = expand_save_inputs(arguments)
    if not paths:
        print(f"No .cbsav files found in {SAVES_DIR}")
        return 2
    comparator_compile_generator()
    failed = False
    for path in paths:
        try:
            failed = comparator_compare_save(path, names, verbose) or failed
        except (OSError, UnicodeError, ValueError, RuntimeError) as error:
            print(f"{path}: ERROR: {error}")
            failed = True
    return 1 if failed else 0


def convert(arguments):
    return convert_saves(arguments)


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
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw.startswith(b"\xff\xfe") else raw.decode("latin1")
    return re.findall(r"^\s*\[([^]]+)\]\s*$", text, re.MULTILINE)


def read_room_names():
    return section_names(ROOMS_INI)


def read_item_metadata():
    if not ITEMS_INI.is_file():
        raise FileNotFoundError(f"Required source data is missing: {ITEMS_INI}")
    raw = ITEMS_INI.read_bytes()
    text = raw.decode("utf-16") if raw.startswith(b"\xff\xfe") else raw.decode("latin1")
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
    extra_item_flags = find_extra_item_template_flags(data, reader.offset)
    if extra_item_flags is None:
        raise SaveFormatError(
            f"{path}: could not locate a valid final save section after item template flags"
        )
    save["extra_item_templates_found"] = [
        reader.byte(f"additional item template {index + 1} found flag")
        for index in range(extra_item_flags)
    ]
    console_marker = reader.int("console marker")
    if console_marker not in (0, 100, 994):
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
    trailing_data = data[reader.offset:]
    if save["trailing_bytes"] not in (0, 132) and trailing_data != b"\x00\x00\x00\x00":
        raise SaveFormatError(
            f"{path}: {save['trailing_bytes']} unexpected trailing byte(s) "
            f"after the final save field"
        )
    return save


def find_extra_item_template_flags(data, offset):
    final_fields_size = 4 + 4 + 4 + 1 + 4 + 1
    max_extra = min(1024, len(data) - offset - final_fields_size)
    extended_candidate = None
    zero_padding_candidate = None
    for extra_count in range(max_extra + 1):
        extra_flags = data[offset:offset + extra_count]
        if any(flag not in (0, 1) for flag in extra_flags):
            break
        marker_offset = offset + extra_count
        marker = struct.unpack_from("<i", data, marker_offset)[0]
        if marker not in (0, 100, 994):
            continue
        camera_fog_far, stored_camera_fog_far = struct.unpack_from(
            "<ff", data, marker_offset + 4
        )
        using_offset = marker_offset + 12
        using_427 = data[using_offset]
        timer_427 = struct.unpack_from("<f", data, using_offset + 1)[0]
        wearing_714 = data[using_offset + 5]
        trailer = data[using_offset + 6:]
        valid_trailer = (
            len(trailer) in (0, 132)
            or trailer == b"\x00\x00\x00\x00"
        )
        if (
            valid_trailer
            and math.isfinite(camera_fog_far)
            and math.isfinite(stored_camera_fog_far)
            and abs(camera_fog_far) <= 100_000
            and abs(stored_camera_fog_far) <= 100_000
            and using_427 in (0, 1)
            and math.isfinite(timer_427)
            and abs(timer_427) <= 1_000_000
            and wearing_714 in (0, 1)
        ):
            if not trailer:
                return extra_count
            if len(trailer) == 132:
                extended_candidate = extra_count
            elif trailer == b"\x00\x00\x00\x00":
                zero_padding_candidate = extra_count
    return extended_candidate if extended_candidate is not None else zero_padding_candidate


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
        f"Additional item template flags: {len(save['extra_item_templates_found'])}",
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


def convert_saves(arguments):
    parser = argparse.ArgumentParser(
        description=(
            "Decode SCP: Containment Breach .cbsav files into readable text "
            "reports. With no names, converts every save in the default Steam "
            "Saves folder."
        )
    )
    parser.add_argument(
        "saves",
        nargs="*",
        help="save name, save path, or folder containing .cbsav files",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        help="write reports to this folder (default: ./Save_Converted)",
    )
    args = parser.parse_args(arguments)

    saves = expand_save_inputs(args.saves)
    if not saves:
        print(
            f"No .cbsav files found. Pass save names or place saves in "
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

    output_dir = args.output_dir or (Path.cwd() / "Save_Converted")
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        print(f"ERROR: Could not create {output_dir}: {error}", file=sys.stderr)
        return 2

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
            target = output_dir / f"{save_path.stem}.txt"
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


def main(arguments):
    if not arguments or arguments[0].lower() in ("help", "-h", "/?", "--help"):
        print(help_text(), end="")
        return 0

    action = arguments[0].lower()
    remaining = arguments[1:]
    if action == "server":
        return server()
    if action == "check":
        return check_server()
    if action == "verify":
        return verify(remaining)
    if action == "parity":
        return parity(remaining)
    if action == "convert":
        return convert(remaining)

    print(f'ERROR: Unknown action "{action}".', file=sys.stderr)
    print(help_text(), end="")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
