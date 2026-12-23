#!/usr/bin/env python3
"""Verify A1 mini car STLs: bbox <=175 mm per printed part, ghost STLs
binary + one body (the web viewer parses ghosts too), watertight /
edge-manifold, ONE connected body per part, binary STL format (the web
viewer cannot parse ASCII), solid volume -> rough printed-mass estimate,
and BED-CONTACT area in each part's documented print orientation
(PRINT_ORIENTATION below): the area of faces lying in the bed plane
must be at least BED_MIN_RATIO of the part's footprint in that
orientation, unless support is explicitly declared for the part.
This catches parts that would rest on a curve or a sliver when
flipped as documented (round-4 review: motor strap crown stood
2.1 mm proud of its bar, so "bar face down" floated).

No dependencies (parses binary/ASCII STL). Pairwise interference checks
live in check_interference.py (needs trimesh + manifold3d).
"""
import struct
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRINTED = ["chassis_rear", "chassis_front", "splice_side_left",
           "splice_side_right", "splice_center", "buck_mount",
           "battery_retainer", "switch_fuse_mount", "pi_zero_adapter",
           "motor_strap_left", "motor_strap_right", "caster_shim", "cable_clip"]
# print quantities for the mass estimate
QTY = { "caster_shim": 1,
       "cable_clip": 3}
LIMIT = 175.0  # mm, A1 mini usable with margin
BED_MIN_RATIO = 0.15  # bed-contact area / footprint, documented orientation
# Documented print orientation per part (README print table):
# name -> (down_axis, down_sign, support_declared)
# down_axis/down_sign: the bed plane is the extreme face in that
# direction (sign -1 = minimum coordinate face down, +1 = maximum
# coordinate face down, i.e. part flipped). support_declared mirrors
# the README Support column; it does not waive a near-zero contact
# area, it only lowers the ratio bar for parts whose documented
# orientation bridges by design.
PRINT_ORIENTATION = {
    "chassis_rear": (2, -1, False),      # bottom down
    "chassis_front": (2, -1, False),     # bottom down
    "splice_side_left": (2, -1, False),  # flat
    "splice_side_right": (2, -1, False),
    "splice_center": (2, -1, False),
    "buck_mount": (2, -1, False),        # plate face down, rails up
    "battery_retainer": (0, -1, False),  # on its side, profile flat
    "switch_fuse_mount": (2, -1, True),  # rails down; bridge support
    "pi_zero_adapter": (2, -1, False),   # flat, bosses up
    "motor_strap_left": (2, +1, False),  # flipped, flush top face down
    "motor_strap_right": (2, +1, False),
    "caster_shim": (2, -1, False),       # flat
    "cable_clip": (2, -1, False),        # flat, arch up
}


def load_triangles(path):
    """Return (triangles, is_binary). ASCII parses but is flagged: the
    web viewer only accepts binary STL."""
    data = path.read_bytes()
    if len(data) >= 84:
        (count,) = struct.unpack_from("<I", data, 80)
        if 84 + 50 * count == len(data):
            return [[struct.unpack_from("<12fH", data, 84 + 50 * i)[j:j + 3]
                     for j in (3, 6, 9)] for i in range(count)], True
    tris, verts = [], []
    for line in data.decode("ascii", "replace").splitlines():
        p = line.split()
        if len(p) == 4 and p[0] == "vertex":
            verts.append(tuple(float(v) for v in p[1:4]))
            if len(verts) == 3:
                tris.append(verts)
                verts = []
    return tris, False


def connected_bodies(tris):
    """Count bodies by edge-adjacency union-find over rounded vertices."""
    parent = list(range(len(tris)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    edge_owner = {}
    for i, (a, b, c) in enumerate(tris):
        for p, q in ((a, b), (b, c), (c, a)):
            key = tuple(sorted((tuple(round(x, 4) for x in p),
                                tuple(round(x, 4) for x in q))))
            if key in edge_owner:
                ra, rb = find(i), find(edge_owner[key])
                if ra != rb:
                    parent[ra] = rb
            else:
                edge_owner[key] = i
    return len({find(i) for i in range(len(tris))})


def check(path):
    tris, is_binary = load_triangles(path)
    mins = [min(v[i] for t in tris for v in t) for i in range(3)]
    maxs = [max(v[i] for t in tris for v in t) for i in range(3)]
    size = [maxs[i] - mins[i] for i in range(3)]
    volume = 0.0
    edges = Counter()
    for a, b, c in tris:
        volume += (a[0] * (b[1] * c[2] - c[1] * b[2])
                   - a[1] * (b[0] * c[2] - c[0] * b[2])
                   + a[2] * (b[0] * c[1] - c[0] * b[1])) / 6.0
        for p, q in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted((tuple(round(x, 4) for x in p),
                                tuple(round(x, 4) for x in q))))] += 1
    nonmanifold = sum(1 for n in edges.values() if n != 2)
    return (size, mins, abs(volume) / 1000.0, nonmanifold, len(tris),
            connected_bodies(tris), is_binary, tris)


def bed_contact(tris, name):
    """(contact_mm2, footprint_mm2, ratio, support_declared) in the
    documented print orientation. Contact = total area of triangles
    lying in the bed plane (all vertices within 0.01 mm of the
    extreme) with outward normal facing the bed."""
    axis, sign, support = PRINT_ORIENTATION[name]
    bed = sign * (max(v[axis] for t in tris for v in t) if sign > 0
                  else min(v[axis] for t in tris for v in t))
    others = [i for i in range(3) if i != axis]
    footprint = 1.0
    for i in others:
        footprint *= (max(v[i] for t in tris for v in t)
                      - min(v[i] for t in tris for v in t))
    contact = 0.0
    for a, b, c in tris:
        if any(abs(sign * v[axis] - bed) > 0.01 for v in (a, b, c)):
            continue
        ux, uy, uz = (b[i] - a[i] for i in range(3))
        vx, vy, vz = (c[i] - a[i] for i in range(3))
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        norm = (nx * nx + ny * ny + nz * nz) ** 0.5
        if norm == 0:
            continue
        # outward normal must point toward the bed (sign direction)
        if (nx, ny, nz)[axis] / norm * sign < 0.99:
            continue
        contact += norm / 2.0
    return contact, footprint, contact / footprint, support


def main():
    ok = True
    total_mass = 0.0
    print(f"{'part':22s} {'bbox mm':28s} {'vol cm3':>8s} {'nonmanif':>8s}  "
          f"{'bodies':>6s} {'binary':>6s}  fits175")
    for name in PRINTED:
        size, mins, vol, nm, nf, bodies, is_binary, tris = check(
            HERE / "stl" / f"{name}.stl")
        fits = size[0] <= LIMIT and size[1] <= LIMIT
        contact, footprint, ratio, support = bed_contact(tris, name)
        # Support-declared parts bridge by design, so the ratio bar is
        # halved for them; near-zero contact fails either way.
        bed_ok = ratio >= BED_MIN_RATIO * (0.5 if support else 1.0)
        ok &= (fits and nm == 0 and vol > 0 and bodies == 1
               and is_binary and bed_ok)
        # rough printed mass: PLA 1.24 g/cm3, walls+25% infill ~50% solid
        mass = vol * 1.24 * 0.5 * QTY.get(name, 1)
        total_mass += mass
        print(f"{name:22s} {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:5.1f}   "
              f"{vol:8.2f} {nm:8d}  {bodies:6d} {str(is_binary):>6s}  "
              f"{fits}  facets={nf} "
              f"min=({mins[0]:.1f},{mins[1]:.1f},{mins[2]:.1f}) "
              f"mass~{mass:.0f}g x{QTY.get(name, 1)} "
              f"bed={contact:.0f}mm2/{footprint:.0f}mm2={ratio:.2f}"
              f"{' (support declared)' if support else ''}"
              f"{'' if bed_ok else ' BED-CONTACT FAIL'}")
    ghosts = ["ghost_pi_zero", "ghost_motor_left", "ghost_motor_right",
              "ghost_wheel_left", "ghost_wheel_right", "ghost_battery",
              "ghost_caster", "ghost_tb6612", "ghost_buck",
              "ghost_switch", "ghost_fuse"]
    for name in ghosts:
        size, mins, vol, nm, nf, bodies, is_binary, _tris = check(
            HERE / "ghost" / f"{name}.stl")
        ok &= nm == 0 and vol > 0 and bodies == 1 and is_binary
        print(f"{name:22s} {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:5.1f}   "
              f"{vol:8.2f} {nm:8d}  {bodies:6d} {str(is_binary):>6s}  "
              f"ghost facets={nf}")
    print(f"total printed mass estimate ~{total_mass:.0f} g PLA "
          f"(solid volume x 1.24 x 0.5, rough; slice for real numbers)")
    print("ALL OK" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
