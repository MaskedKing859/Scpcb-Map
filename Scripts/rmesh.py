#!/usr/bin/env python3
"""
rmesh_convert.py - convert SCP: Containment Breach .rmesh (RoomMesh) files
into formats you can actually open.

For every  room.rmesh  it writes:
    room.obj           3D model (open in Blender, MeshLab, Windows 3D Viewer...)
    room.mtl           materials, points at the original texture file names
    room_info.txt      human-readable dump: textures, counts, triggers, entities
    room_info.json     same info, machine-readable
    room_preview.png   top / front / side picture of the room (needs matplotlib)

Usage:
    python rmesh_convert.py room.rmesh
    python rmesh_convert.py GFX/map/rooms/            (whole folder, recursive)
    python rmesh_convert.py a.rmesh b.rmesh -o out/

Options:
    -o DIR            output directory (default: next to each input file)
    --scale N         multiply all coordinates by N (default 8/2048, the in-game
                      room scale; use 1 to keep raw units)
    --flip-winding    reverse triangle winding if faces look inside-out
    --vertex-colors   append per-vertex colours to OBJ "v" lines (Blender/MeshLab)
    --no-preview      skip the PNG

Format reference: Koanyaku/godot_rmesh_import (docs/rmesh_format_scp-cb.md).
Blitz3D is left-handed, so Z is negated on export to give a right-handed OBJ.
Only needs the Python standard library; matplotlib is optional for the PNG.
"""

import argparse
import json
import struct
import sys
from pathlib import Path

ROOM_SCALE = 8.0 / 2048.0


# --------------------------------------------------------------------------- #
# Binary reader
# --------------------------------------------------------------------------- #
class Reader:
    def __init__(self, data: bytes):
        self.d = data
        self.p = 0

    def left(self):
        return len(self.d) - self.p

    def take(self, n):
        if n < 0 or self.p + n > len(self.d):
            raise EOFError(f"unexpected end of file at byte {self.p}")
        b = self.d[self.p:self.p + n]
        self.p += n
        return b

    def byte(self):
        return self.take(1)[0]

    def int(self):
        return struct.unpack("<i", self.take(4))[0]

    def count(self, min_item_bytes=1):
        """Read an int used as an item count, with a sanity check."""
        n = self.int()
        if n < 0 or n * min_item_bytes > self.left():
            raise ValueError(f"implausible count {n} at byte {self.p - 4}")
        return n

    def floats(self, n):
        return struct.unpack(f"<{n}f", self.take(4 * n))

    def string(self):
        n = self.int()
        if n < 0 or n > self.left():
            raise ValueError(f"implausible string length {n} at byte {self.p - 4}")
        return self.take(n).decode("latin-1")


# --------------------------------------------------------------------------- #
# Parser
# --------------------------------------------------------------------------- #
def read_simple_mesh(r):
    nv = r.count(12)
    verts = [r.floats(3) for _ in range(nv)]
    nt = r.count(12)
    tris = [struct.unpack("<3i", r.take(12)) for _ in range(nt)]
    return {"verts": verts, "tris": tris}


def parse_rmesh(data: bytes):
    r = Reader(data)
    out = {"header": "", "surfaces": [], "collisions": [], "triggers": [],
           "entities": [], "warnings": []}

    out["header"] = r.string()
    if not out["header"].startswith("RoomMesh"):
        raise ValueError(f"not a RoomMesh file (header was {out['header']!r})")
    has_triggers = "HasTriggerBox" in out["header"]

    # --- visible surfaces, one block per texture ---
    for _ in range(r.count(4)):
        names = []
        for _j in range(2):                      # [lightmap, texture]
            flag = r.byte()
            names.append(r.string() if flag != 0 else "")
        nv = r.count(31)
        verts = []
        for _ in range(nv):
            x, y, z, u, v, lu, lv = r.floats(7)
            cr, cg, cb = r.take(3)
            verts.append((x, y, z, u, v, lu, lv, cr, cg, cb))
        nt = r.count(12)
        tris = [struct.unpack("<3i", r.take(12)) for _ in range(nt)]
        out["surfaces"].append({"lightmap": names[0], "texture": names[1],
                                "verts": verts, "tris": tris})

    # --- invisible collision meshes ---
    for _ in range(r.count(4)):
        out["collisions"].append(read_simple_mesh(r))

    # --- trigger boxes ---
    if has_triggers:
        for _ in range(r.count(4)):
            surfs = [read_simple_mesh(r) for _ in range(r.count(4))]
            out["triggers"].append({"surfaces": surfs, "name": r.string()})

    # --- entities (best effort: stops cleanly at the first thing it can't parse) ---
    try:
        for _ in range(r.count(4)):
            kind = r.string()
            e = {"type": kind}
            if kind == "screen":
                e["pos"] = r.floats(3); e["image"] = r.string()
            elif kind == "waypoint":
                e["pos"] = r.floats(3)
            elif kind == "light":
                e["pos"] = r.floats(3); e["range"] = r.floats(1)[0]
                e["color"] = r.string(); e["intensity"] = r.floats(1)[0]
            elif kind == "spotlight":
                e["pos"] = r.floats(3); e["range"] = r.floats(1)[0]
                e["color"] = r.string(); e["intensity"] = r.floats(1)[0]
                e["angles"] = r.string()
                e["inner_cone"] = r.int(); e["outer_cone"] = r.int()
            elif kind == "soundemitter":
                e["pos"] = r.floats(3); e["sound_index"] = r.int()
                e["range"] = r.floats(1)[0]
            elif kind == "playerstart":
                e["pos"] = r.floats(3); e["angles"] = r.string()
            elif kind == "model":
                e["name"] = r.string(); e["pos"] = r.floats(3)
                e["rotation"] = r.floats(3); e["scale"] = r.floats(3)
            else:
                out["warnings"].append(
                    f"unknown entity type {kind!r}; stopped reading entities "
                    f"({len(out['entities'])} read)")
                break
            out["entities"].append(e)
    except (EOFError, ValueError) as ex:
        out["warnings"].append(f"entity section ended early: {ex}")

    return out


# --------------------------------------------------------------------------- #
# Writers
# --------------------------------------------------------------------------- #
def safe(name):
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in name) or "unnamed"


def write_obj(mesh, obj_path: Path, scale, flip_winding, vertex_colors):
    mtl_path = obj_path.with_suffix(".mtl")
    materials = {}                                # texture -> material name

    def mat_for(tex, lm):
        key = tex or "(none)"
        if key not in materials:
            materials[key] = {"name": safe(Path(tex).stem) if tex else "no_texture",
                              "tex": tex, "lm": lm}
        return materials[key]["name"]

    def fx(v):                                    # Blitz3D (left-handed) -> right-handed
        return (v[0] * scale, v[1] * scale, -v[2] * scale)

    def order(t):
        return (t[0], t[2], t[1]) if flip_winding else (t[0], t[1], t[2])

    lines = [f"# converted from RoomMesh by rmesh_convert.py",
             f"mtllib {mtl_path.name}"]
    base = 0                                      # vertex index offset (1-based in OBJ)

    for i, s in enumerate(mesh["surfaces"]):
        mname = mat_for(s["texture"], s["lightmap"])
        lines.append(f"o surface_{i:03d}_{mname}")
        lines.append(f"usemtl {mname}")
        for v in s["verts"]:
            x, y, z = fx(v)
            if vertex_colors:
                lines.append(f"v {x:.6f} {y:.6f} {z:.6f} "
                             f"{v[7]/255:.4f} {v[8]/255:.4f} {v[9]/255:.4f}")
            else:
                lines.append(f"v {x:.6f} {y:.6f} {z:.6f}")
        for v in s["verts"]:
            lines.append(f"vt {v[3]:.6f} {1.0 - v[4]:.6f}")
        for t in s["tris"]:
            a, b, c = (base + k + 1 for k in order(t))
            lines.append(f"f {a}/{a} {b}/{b} {c}/{c}")
        base += len(s["verts"])

    def dump_simple(label, m):
        nonlocal base
        lines.append(f"o {label}")
        lines.append("usemtl collision_or_trigger")
        for v in m["verts"]:
            x, y, z = fx(v)
            lines.append(f"v {x:.6f} {y:.6f} {z:.6f}")
        for t in m["tris"]:
            a, b, c = (base + k + 1 for k in order(t))
            lines.append(f"f {a} {b} {c}")
        base += len(m["verts"])

    for i, c in enumerate(mesh["collisions"]):
        dump_simple(f"collision_{i:03d}", c)
    for i, tb in enumerate(mesh["triggers"]):
        for j, sf in enumerate(tb["surfaces"]):
            dump_simple(f"trigger_{i:02d}_{safe(tb['name'])}_{j}", sf)

    obj_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    mtl = ["# materials from rmesh_convert.py",
           "# Texture files are NOT inside the .rmesh; keep the game's texture",
           "# folders next to the OBJ so map_Kd paths resolve.", ""]
    for m in materials.values():
        mtl += [f"newmtl {m['name']}", "Kd 1 1 1"]
        if m["tex"]:
            mtl.append(f"map_Kd {m['tex'].replace(chr(92), '/')}")
        if m["lm"]:
            mtl.append(f"# lightmap: {m['lm']}")
        mtl.append("")
    mtl += ["newmtl collision_or_trigger", "Kd 0.2 0.6 1.0", "d 0.3", ""]
    mtl_path.write_text("\n".join(mtl), encoding="utf-8")


def bbox(points):
    xs, ys, zs = zip(*points)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def write_info(mesh, path: Path, src: Path):
    allv = [v[:3] for s in mesh["surfaces"] for v in s["verts"]]
    L = [f"File:     {src.name}", f"Header:   {mesh['header']}", ""]
    L.append(f"Visible surfaces: {len(mesh['surfaces'])}")
    L.append(f"  vertices: {len(allv)}    "
             f"triangles: {sum(len(s['tris']) for s in mesh['surfaces'])}")
    if allv:
        lo, hi = bbox(allv)
        L.append(f"  bounds (raw units): x {lo[0]:.1f}..{hi[0]:.1f}   "
                 f"y {lo[1]:.1f}..{hi[1]:.1f}   z {lo[2]:.1f}..{hi[2]:.1f}")
    L += ["", "Textures:"]
    for i, s in enumerate(mesh["surfaces"]):
        lm = f"   lightmap: {s['lightmap']}" if s["lightmap"] else ""
        L.append(f"  [{i:02d}] {s['texture'] or '(none)'}  "
                 f"({len(s['verts'])} verts, {len(s['tris'])} tris){lm}")
    L += ["", f"Invisible collision meshes: {len(mesh['collisions'])}"]
    for i, c in enumerate(mesh["collisions"]):
        L.append(f"  [{i:02d}] {len(c['verts'])} verts, {len(c['tris'])} tris")
    L += ["", f"Trigger boxes: {len(mesh['triggers'])}"]
    for tb in mesh["triggers"]:
        L.append(f"  {tb['name']}  ({len(tb['surfaces'])} surface(s))")

    L += ["", f"Entities: {len(mesh['entities'])}"]
    by_type = {}
    for e in mesh["entities"]:
        by_type.setdefault(e["type"], []).append(e)
    for kind, items in by_type.items():
        L.append(f"  {kind}: {len(items)}")
    for kind, items in by_type.items():
        L += ["", f"--- {kind} ---"]
        for e in items:
            extra = {k: v for k, v in e.items() if k not in ("type", "pos")}
            pos = ("  pos=(%.1f, %.1f, %.1f)" % tuple(e["pos"])) if "pos" in e else ""
            L.append(f"  {pos} {extra}".rstrip())
    if mesh["warnings"]:
        L += ["", "Warnings:"] + [f"  - {w}" for w in mesh["warnings"]]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def write_json(mesh, path: Path):
    slim = dict(mesh)
    slim["surfaces"] = [{"lightmap": s["lightmap"], "texture": s["texture"],
                         "vertex_count": len(s["verts"]),
                         "triangle_count": len(s["tris"])} for s in mesh["surfaces"]]
    slim["collisions"] = [{"vertex_count": len(c["verts"]),
                           "triangle_count": len(c["tris"])} for c in mesh["collisions"]]
    slim["triggers"] = [{"name": t["name"], "surfaces": len(t["surfaces"])}
                        for t in mesh["triggers"]]
    path.write_text(json.dumps(slim, indent=2), encoding="utf-8")


def write_preview(mesh, path: Path, title: str):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.collections import PolyCollection
    except ImportError:
        return False

    tris = []
    for s in mesh["surfaces"]:
        for t in s["tris"]:
            try:
                tris.append([s["verts"][k][:3] for k in t])
            except IndexError:
                pass
    if not tris:
        return False

    views = [("Top (X / Z)", 0, 2), ("Front (X / Y)", 0, 1), ("Side (Z / Y)", 2, 1)]
    colors = {"light": "#e6b800", "spotlight": "#ff8800", "waypoint": "#22aa44",
              "soundemitter": "#aa33cc", "screen": "#2288ff",
              "model": "#cc3333", "playerstart": "#000000"}

    fig, axes = plt.subplots(1, 3, figsize=(18, 6.5), dpi=110)
    for ax, (label, a, b) in zip(axes, views):
        polys = [[(p[a], p[b]) for p in t] for t in tris]
        ax.add_collection(PolyCollection(polys, facecolors=(0.75, 0.8, 0.9, 0.25),
                                         edgecolors=(0.1, 0.15, 0.3, 0.6),
                                         linewidths=0.25))
        for kind, col in colors.items():
            pts = [e["pos"] for e in mesh["entities"]
                   if e["type"] == kind and "pos" in e]
            if pts:
                ax.scatter([p[a] for p in pts], [p[b] for p in pts],
                           s=14, c=col, label=kind, zorder=5)
        ax.autoscale_view()
        ax.set_aspect("equal")
        ax.set_title(label)
        ax.grid(alpha=0.2)
    axes[0].legend(loc="upper left", fontsize=8)
    fig.suptitle(f"{title}   -   {len(tris)} triangles, "
                 f"{len(mesh['entities'])} entities", fontsize=13)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return True


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def convert_one(src: Path, outdir: Path, args):
    outdir.mkdir(parents=True, exist_ok=True)
    stem = src.stem
    mesh = parse_rmesh(src.read_bytes())
    write_obj(mesh, outdir / f"{stem}.obj", args.scale, args.flip_winding,
              args.vertex_colors)
    write_info(mesh, outdir / f"{stem}_info.txt", src)
    write_json(mesh, outdir / f"{stem}_info.json")
    png = False
    if not args.no_preview:
        png = write_preview(mesh, outdir / f"{stem}_preview.png", stem)
    tri_total = sum(len(s["tris"]) for s in mesh["surfaces"])
    print(f"OK   {src.name}: {len(mesh['surfaces'])} surfaces, {tri_total} tris, "
          f"{len(mesh['entities'])} entities -> {outdir}"
          + ("" if png or args.no_preview else "  (no PNG: pip install matplotlib)"))
    for w in mesh["warnings"]:
        print(f"     warning: {w}")


def main():
    ap = argparse.ArgumentParser(description="Convert SCP:CB .rmesh files to OBJ + text + PNG")
    ap.add_argument("inputs", nargs="+", help=".rmesh files or folders")
    ap.add_argument("-o", "--outdir", help="output directory")
    ap.add_argument("--scale", type=float, default=ROOM_SCALE)
    ap.add_argument("--flip-winding", action="store_true")
    ap.add_argument("--vertex-colors", action="store_true")
    ap.add_argument("--no-preview", action="store_true")
    args = ap.parse_args()

    files = []
    for item in args.inputs:
        p = Path(item)
        if p.is_dir():
            files += sorted(p.rglob("*.rmesh"))
        elif p.is_file():
            files.append(p)
        else:
            print(f"SKIP {item}: not found")
    if not files:
        print("No .rmesh files found.")
        return 1

    failed = 0
    for f in files:
        try:
            out = Path(args.outdir) if args.outdir else f.parent
            convert_one(f, out, args)
        except Exception as ex:                      # keep going on batch runs
            failed += 1
            print(f"FAIL {f.name}: {ex}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())