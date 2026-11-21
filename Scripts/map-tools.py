#!/usr/bin/env python3
"""One entry point for map server, parity, verification, and save conversion tools."""

import functools
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PROJECT_DIR = ROOT / "Files"
WEB_DIR = ROOT / "Webserver"
SCRIPTS_DIR = ROOT / "Scripts"
SAVES_DIR = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common"
    r"\SCP - Containment Breach\Saves"
)
COMPARATOR_BUILD_DIR = Path(tempfile.gettempdir()) / "scpcb-map-verifier"
ROOMS_INI = ROOT / "Reference" / "scpcb" / "Data" / "rooms.ini"
SPECIAL_ROOMS = {"gatea", "pocketdimension", "dimension1499"}


def help_text():
    return """SCP: Containment Breach map tools

Usage:
  Scripts\\map-tools.bat server
  Scripts\\map-tools.bat check
  Scripts\\map-tools.bat verify
  Scripts\\map-tools.bat parity [save.cbsav ...]
  Scripts\\map-tools.bat convert [save.cbsav or folder ...] [-o output-folder]

Actions:
  server   Start the map website and API
  check    Check the API and homepage
  verify   Compile and run the canonical generator verifier
  parity   Compare selected saves, or every Steam save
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


def server():
    build_dir = Path(tempfile.gettempdir()) / "scpcb-webserver-classes"
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True)

    source_directories = [
        PROJECT_DIR / "scpcbmap-core" / "src",
        PROJECT_DIR / "scpcbmap-search" / "src",
        PROJECT_DIR / "scpcbmap-webmap" / "src",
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


def verify():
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
    source_dir = PROJECT_DIR / "scpcbmap-core" / "src"
    compile_result = subprocess.run(
        [
            "javac",
            "-encoding",
            "UTF-8",
            "-sourcepath",
            str(source_dir),
            "-d",
            str(build_dir),
            str(test_source),
        ],
        cwd=PROJECT_DIR,
        check=False,
    )
    if compile_result.returncode:
        print("ERROR: Generator/test compilation failed.", file=sys.stderr)
        return compile_result.returncode

    output_file = Path(tempfile.gettempdir()) / "scpcb-map-verifier-output.txt"
    with output_file.open("w", encoding="utf-8") as output:
        run_result = subprocess.run(
            [
                "java",
                "-cp",
                str(build_dir)
                + ";"
                + str(PROJECT_DIR / "scpcbmap-core" / "testMaps"),
                "ru.sooslick.scpcb.MapJsonVerifier",
            ],
            cwd=PROJECT_DIR,
            stdout=output,
            stderr=subprocess.STDOUT,
            check=False,
        )
    print(output_file.read_text(encoding="utf-8"), end="")
    if run_result.returncode:
        print("ERROR: Map verifier crashed.", file=sys.stderr)
        return run_result.returncode

    output_text = output_file.read_text(encoding="utf-8")
    if "Detected " in output_text:
        print(
            "ERROR: One or more legacy map fixtures still have mismatches.",
            file=sys.stderr,
        )
        return 1
    print("Focused RNG assertions passed.")
    return 0


def comparator_room_names():
    text = ROOMS_INI.read_text(encoding="latin1")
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
                    and 0 <= coordinate[0] < 18
                    and 0 <= coordinate[1] < 18
                ):
                    room = (name, angle % 360)
                    rooms[coordinate] = room
                    room_order.append((coordinate, room))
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
    source_path = PROJECT_DIR / "scpcbmap-core" / "src"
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
        ],
        cwd=PROJECT_DIR,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("could not compile the canonical Files map generator")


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


def comparator_generate_map(seed):
    jshell_script = (
        f"var generatedMap = new ru.sooslick.scpcb.map.Map({seed});\n"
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


def comparator_compare_save(path, names):
    data = path.read_bytes()
    seed, prompt = comparator_read_save_seed(data)
    room_count, saved_rooms, saved_order = comparator_parse_saved_rooms(data, names)
    generated_rooms, generated_order = comparator_generate_map(seed)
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
        if saved != generated:
            mismatches.append((coordinate, saved, generated))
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
        f"generatedRooms={len(generated_rooms)}, mismatches={len(mismatches)}"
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


def parity(arguments):
    if check_server() != 0:
        return 3
    names = comparator_room_names()
    paths = [Path(argument) for argument in arguments]
    if not paths:
        paths = sorted(SAVES_DIR.glob("*.cbsav"))
    if not paths:
        print(f"No .cbsav files found in {SAVES_DIR}")
        return 2
    comparator_compile_generator()
    failed = False
    for path in paths:
        try:
            failed = comparator_compare_save(path, names) or failed
        except (OSError, UnicodeError, ValueError, RuntimeError) as error:
            print(f"{path}: ERROR: {error}")
            failed = True
    return 1 if failed else 0


def convert(arguments):
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "convert-saves-to-text.py")] + arguments,
        cwd=ROOT,
        check=False,
    ).returncode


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
        return verify()
    if action == "parity":
        return parity(remaining)
    if action == "convert":
        return convert(remaining)

    print(f'ERROR: Unknown action "{action}".', file=sys.stderr)
    print(help_text(), end="")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
