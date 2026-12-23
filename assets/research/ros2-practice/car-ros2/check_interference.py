#!/usr/bin/env python3
"""Pairwise interference + installability check for the A1 mini car.

Loads printed parts (assembly coords; repeat parts placed by transform),
ghost (non-printed, assumed-size) parts, simplified FASTENER solids,
screw INSERTION paths and ZIP-TIE paths, then computes boolean
intersection volumes with manifold3d via trimesh. Touching faces give
~0 volume; real overlaps are reported in mm3.

Fastener model (worst-case envelopes, not nominal):
- screw shaft: cylinder r = nominal/2, length = listed screw length
  measured from the head seat, so a too-short screw shows up as a tip
  that stops above the nut far face (also asserted arithmetically).
- screw head: cylinder r=2.75 (M3 button head dia 5.5), h=2;
  M2.5 head r=2.25, h=1.8.
- nut: HEX prism across corners at the theoretical sharp-corner
  worst case (M3: 6.35 mm across corners for 5.5 across flats,
  h=2.4; M2.5: 5.77 for 5.0 across flats, h=2.0).
- insertion path: cylinder r = head radius from the head seat upward
  25 mm (screw + driver approach). Checked for the switch/fuse mount
  screws and the caster screws, whose heads must drop in vertically
  with the rest of the car assembled (caster screws go in before
  the Pi adapter, whose front edge then covers their heads; switch
  mount screws are driven before the rocker switch is inserted,
  as the driver path grazes the switch body corner, though the
  seated heads clear the body underside by 2.0 mm).
  Splice/adapter/buck screws are installed before the parts above
  them (see README assembly order), so only their seated solids are
  checked. No insertion path is whitelisted against the part it
  screws into: a wall over a switch screw head would fail.
- zip-tie paths: simplified loop solids (legs + under-deck segment)
  for both motor straps, the battery retainer (one long tie looping
  under the deck between both foot slots), the buck module (two ties beside the module) and
  the fuse holder. A tie that cannot pass its slot shows as overlap.

Scenarios: full assembly; caster shim installed (caster + screws
raised 3 mm, Pi Zero adapter + fasteners included); Pi 4/5 board
outline with motors, TB6612 and all fasteners (adapter removed);
motor-strap insertion sweep (each strap dropped vertically from
24 mm above its seat in 2 mm steps, checked against the chassis,
motor, TB6612, battery, splice plates, Pi adapter, clips and wheel
already in place; zip ties not yet fitted).

Overlap reporting threshold: 0.1 mm3. (An earlier 1 mm3 threshold
missed a real 0.49 mm3 screw-tip contact in the shim scenario.)

Needs: pip install trimesh manifold3d
Run:   python3 check_interference.py   (also writes interference_log.txt)
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
LOG = []


def log(line=""):
    print(line)
    LOG.append(line)


def load(path, translate=(0, 0, 0), rotz_deg=0):
    m = trimesh.load(path, force="mesh")
    if rotz_deg:
        m.apply_transform(trimesh.transformations.rotation_matrix(
            np.radians(rotz_deg), [0, 0, 1]))
    m.apply_translation(translate)
    return m


def cyl(x, y, z0, z1, r, sections=24):
    m = trimesh.creation.cylinder(radius=r, height=z1 - z0, sections=sections)
    m.apply_translation([x, y, (z0 + z1) / 2])
    return m


def hex_nut(x, y, z0, across_corners, h):
    # 6-section cylinder = hex prism; radius = across-corners / 2.
    return cyl(x, y, z0, z0 + h, across_corners / 2, sections=6)


def box(x0, x1, y0, y1, z0, z1):
    m = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0])
    m.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    return m


# Screw spec table: name -> (x, y, head_seat_z, length, nut_top_z, size)
# Lengths are the README fastener list; the arithmetic check below
# verifies tip = seat - length <= nut far face - 0.5 (full engagement
# plus protrusion) for every screw.
M3 = dict(r_shaft=1.5, r_head=2.75, head_h=2.0, nut_ac=6.35, nut_h=2.4)
M25 = dict(r_shaft=1.25, r_head=2.25, head_h=1.8, nut_ac=5.77, nut_h=2.0)

SCREWS = {}
for _side in (-1, 1):
    for _x, _y in [(-8, 36.5), (-2, 57), (30, 57), (44, 36.5)]:
        SCREWS[f"splice_side_{_side}_{_x}"] = (_x, _side * _y, 4, 10, -3, M3)
for _x in (-12, -2, 30, 44):
    SCREWS[f"splice_center_{_x}"] = (_x, 0, 4, 10, -3, M3)
SCREWS["buck_rear"] = (3.5, -48, 6.5, 14, -3, M3)
SCREWS["buck_front"] = (64.5, -48, 6.5, 10, 0, M3)
for _i, (_x, _y) in enumerate([(72, -52), (88, -52), (74, -25), (86, -25)]):
    SCREWS[f"switch_{_i}"] = (_x, _y, 9.5, 14, 0, M3)
for _i, (_x, _y) in enumerate([(60, -16), (60, 16), (88, -16), (88, 16)]):
    SCREWS[f"caster_{_i}"] = (_x, _y, 6, 10, 0, M3)
for _i, (_x, _y) in enumerate([(-38, -8), (-38, 8), (-22, -8), (-22, 8)]):
    SCREWS[f"tb6612_{_i}"] = (_x, _y, 9.8, 14, 0, M3)
for _i, (_x, _y) in enumerate([(1, -24.5), (1, 24.5), (59, -24.5), (59, 24.5)]):
    SCREWS[f"adapter_{_i}"] = (_x, _y, 14.5, 18, 0, M25)
for _i, (_x, _y) in enumerate([(7, -11.5), (7, 11.5)]):
    SCREWS[f"pizero_{_i}"] = (_x, _y, 18.9, 10, 12, M25)
# Front Pi Zero screws take a 0.5 mm washer under the head (modelled
# in screw_solid via WASHER_SCREWS): seat z=19.4, tip z=9.4, clearing
# the shim-scenario caster flange top (z=9.0) that the bare screw
# tip (z=8.9) overlapped by 0.1 mm / 0.49 mm3.
for _i, (_x, _y) in enumerate([(65, -11.5), (65, 11.5)], start=2):
    SCREWS[f"pizero_{_i}"] = (_x, _y, 19.4, 10, 12, M25)
WASHER_SCREWS = {"pizero_2", "pizero_3"}  # 0.5 mm washer under head
for _i, (_x, _y) in enumerate([(-88, 67), (-88, -55), (45, 68)]):
    SCREWS[f"clip_{_i}"] = (_x, _y, 6.5, 10, 0, M3)


def screw_solid(x, y, seat_z, length, nut_top_z, spec, washer_t=0.0):
    parts = [cyl(x, y, seat_z - length, seat_z, spec["r_shaft"]),
             cyl(x, y, seat_z, seat_z + spec["head_h"], spec["r_head"]),
             hex_nut(x, y, nut_top_z - spec["nut_h"],
                     spec["nut_ac"], spec["nut_h"])]
    if washer_t:
        parts.append(cyl(x, y, seat_z - washer_t, seat_z, spec["r_head"]))
    return trimesh.util.concatenate(parts)


def fasteners(screws=SCREWS):
    return {f"fastener_{name}": screw_solid(
        *s, washer_t=0.5 if name in WASHER_SCREWS else 0.0)
        for name, s in screws.items()}


def insertion_paths():
    """Vertical approach cylinders for heads that must drop in last."""
    paths = {}
    for name in ("switch_0", "switch_1", "switch_2", "switch_3",
                 "caster_0", "caster_1", "caster_2", "caster_3"):
        x, y, seat, _l, _n, spec = SCREWS[name]
        paths[f"insert_{name}"] = cyl(x, y, seat, seat + 25, spec["r_head"])
    return paths


def zip_tie_paths():
    """Simplified tie loops: legs through slots + connecting segment.

    Tie cross-section 3.6 wide x 1.2 thick (buck ties 1.8 x 1.0).
    Top segments over the strap/module are omitted where they would
    rest on the part being tied (expected contact); legs and the
    under-deck/under-bar segments are what must find a clear path.
    """
    paths = {}
    for side, label in [(1, "left"), (-1, "right")]:
        y0, y1 = side * 49 - 1.8, side * 49 + 1.8
        if y0 > y1:
            y0, y1 = y1, y0
        # Legs run through the strap bar end holes (bar z=23..27.5)
        # and the deck slots; top segment over the bar omitted.
        legs = [box(-52.6, -51.4, y0, y1, -2, 28.5),
                box(-8.6, -7.4, y0, y1, -2, 28.5),
                box(-52, -8, y0, y1, -2.6, -1.4)]  # under deck, in splice channel
        paths[f"ziptie_motor_{label}"] = trimesh.util.concatenate(legs)
    # Battery retainer: one long tie looping under the deck
    # between both foot slots.
    paths["ziptie_battery"] = trimesh.util.concatenate([
        box(-71.8, -68.2, 45.1, 46.9, -2, 26),
        box(-71.8, -68.2, -46.9, -45.1, -2, 26),
        box(-71.8, -68.2, -46, 46, -2.6, -1.4)])
    # Buck module: two ties looping in the YZ plane beside the
    # module (slot centres y=-60.5/-35.5): tie width 1.8 mm along x,
    # thickness 1.0 mm along y (legs y=-61..-60 and -36..-35).
    for i, cx in enumerate((18, 38)):
        paths[f"ziptie_buck_{i}"] = trimesh.util.concatenate([
            box(cx - 0.9, cx + 0.9, -61.0, -60.0, -3.4, 10),
            box(cx - 0.9, cx + 0.9, -36.0, -35.0, -3.4, 10),
            box(cx - 0.9, cx + 0.9, -60.5, -35.5, -4.6, -3.4)])
    # Fuse holder: tie over the tunnel bridge, legs through base slots.
    paths["ziptie_fuse"] = trimesh.util.concatenate([
        box(78.2, 81.8, -51.6, -50.4, 5, 25),
        box(78.2, 81.8, -29.6, -28.4, 5, 25),
        box(78.2, 81.8, -51, -29, 5.4, 6.4)])
    return paths


def build():
    parts = {}
    for name in ["chassis_rear", "chassis_front", "splice_side_left",
                 "splice_side_right", "splice_center", "buck_mount",
                 "battery_retainer", "switch_fuse_mount", "pi_zero_adapter"]:
        parts[name] = load(HERE / "stl" / f"{name}.stl")
    parts["motor_strap_left"] = load(HERE / "stl/motor_strap_left.stl",
                                     (-30, 49, 23))
    parts["motor_strap_right"] = load(HERE / "stl/motor_strap_right.stl",
                                      (-30, -49, 23))
    for i, t in enumerate([(-79, 61, 4), (-79, -61, 4), (54, 62, 4)]):
        parts[f"cable_clip_{i}"] = load(HERE / "stl/cable_clip.stl", t)
    for name in ["ghost_pi_zero", "ghost_motor_left", "ghost_motor_right",
                 "ghost_wheel_left", "ghost_wheel_right", "ghost_battery",
                 "ghost_caster", "ghost_tb6612", "ghost_buck",
                 "ghost_switch", "ghost_fuse"]:
        parts[name] = load(HERE / "ghost" / f"{name}.stl")
    parts.update(fasteners())
    parts.update(insertion_paths())
    parts.update(zip_tie_paths())
    return parts


# Pairs where overlap is by design (clamping contact, shaft in hub,
# tie resting on the part it ties, insertion path through its own
# screw head / the flange hole it passes).
EXPECTED = {
    # Seated strap vs its motor: bar underside rests on the gearbox
    # top and the ribs/arms touch the gearbox sides (clamping
    # contact). This whitelist covers only the seated pair in the
    # main check; check_strap_insertion() sweeps the strap down
    # onto the motor with NO whitelist, including the seated
    # position (dz=0), so a real interference there still fails.
    frozenset(["motor_strap_left", "ghost_motor_left"]),
    frozenset(["motor_strap_right", "ghost_motor_right"]),
    frozenset(["ghost_motor_left", "ghost_wheel_left"]),
    frozenset(["ghost_motor_right", "ghost_wheel_right"]),
    frozenset(["ziptie_battery", "battery_retainer"]),
    frozenset(["ziptie_fuse", "ghost_fuse"]),
}


def is_expected(a, b):
    if frozenset([a, b]) in EXPECTED:
        return True
    pair = {a, b}
    # A screw shaft/head inside the ghost part it clamps.
    for ghost, prefix in [("ghost_caster", "fastener_caster"),
                          ("ghost_tb6612", "fastener_tb6612"),
                          ("ghost_pi_zero", "fastener_pizero"),
                          ("ghost_pi45_outline", "fastener_pi45")]:
        if ghost in pair and any(n.startswith(prefix) for n in pair):
            return True
    # Insertion path contains its own seated screw and passes through
    # the caster flange hole / switch base hole it drops into.
    for n in pair:
        if n.startswith("insert_"):
            other = (pair - {n}).pop()
            if other == "fastener_" + n[len("insert_"):]:
                return True
            if n.startswith("insert_caster") and other == "ghost_caster":
                return True
            # Caster screws are installed before the Pi adapter / Pi 4/5
            # board (README assembly order); their heads sit under the
            # adapter front edge once it is fitted, so retightening
            # means removing the adapter first.
            if n.startswith("insert_caster") and other in (
                    "pi_zero_adapter", "ghost_pi_zero", "ghost_pi45_outline"):
                return True
            # Switch mount screws are driven before the rocker body is
            # pushed into the panel (README assembly order step 5);
            # the seated screw heads clear the body. The insertion
            # path is NOT whitelisted against switch_fuse_mount
            # itself: a wall over a head would fail the check.
            if n.startswith("insert_switch") and other == "ghost_switch":
                return True
    return False


REPORT_THRESHOLD_MM3 = 0.1


def check_pairs(parts, label):
    names = sorted(parts)
    log(f"[{label}] pairwise intersections > {REPORT_THRESHOLD_MM3} mm3:")
    unexpected = []
    for a, b in itertools.combinations(names, 2):
        ba, bb = parts[a].bounds, parts[b].bounds
        if np.any(ba[0] > bb[1]) or np.any(bb[0] > ba[1]):
            continue
        inter = trimesh.boolean.intersection([parts[a], parts[b]],
                                             engine="manifold")
        vol = 0.0 if inter is None or len(inter.faces) == 0 else abs(inter.volume)
        if vol > REPORT_THRESHOLD_MM3:
            tag = "expected" if is_expected(a, b) else "UNEXPECTED"
            if tag == "UNEXPECTED":
                unexpected.append((a, b, vol))
            log(f"  {a} x {b}: {vol:.2f} mm3 [{tag}]")
    log(f"[{label}] unexpected overlaps: {len(unexpected)}")
    return unexpected


def check_screw_lengths():
    """Arithmetic: tip must pass the nut far face by >= 0.5 mm."""
    log("[screw-lengths] seat / length / nut span / protrusion:")
    bad = []
    for name, (x, y, seat, length, nut_top, spec) in sorted(SCREWS.items()):
        tip = seat - length
        nut_far = nut_top - spec["nut_h"]
        protrusion = nut_far - tip
        ok = protrusion >= 0.5
        if not ok:
            bad.append(name)
        log(f"  {name}: seat z={seat} L={length} nut z={nut_far}..{nut_top} "
            f"protrusion {protrusion:.1f} mm [{'ok' if ok else 'TOO SHORT'}]")
    # Caster screws with shim: seat raised 3 mm, M3x12 (README list).
    # Asserted the same way as the table above, not just printed.
    tip, nut_far = 9 - 12, -2.4
    protrusion = nut_far - tip
    ok = protrusion >= 0.5
    if not ok:
        bad.append("caster_with_shim")
    log(f"  caster_with_shim: seat z=9 L=12 nut z=-2.4..0 "
        f"protrusion {protrusion:.1f} mm [{'ok' if ok else 'TOO SHORT'}]")
    # Pi 4/5 direct-on-standoffs scenario screws (README list M2.5x16,
    # seat z=13.4 on the board top, nut under the deck z=-2..0).
    tip, nut_far = 13.4 - 16, -2.0
    protrusion = nut_far - tip
    ok = protrusion >= 0.5
    if not ok:
        bad.append("pi45_direct")
    log(f"  pi45_direct: seat z=13.4 L=16 nut z=-2.0..0 "
        f"protrusion {protrusion:.1f} mm [{'ok' if ok else 'TOO SHORT'}]")
    return bad


def check_strap_insertion(parts):
    """Sweep each motor strap down its vertical insertion path.

    The strap is an open-bottom U cap over the motor can plus a bar
    over the gearbox; it must drop straight down from above with the
    motor, chassis and neighbouring parts already in place (zip ties
    not yet fitted). Sampled every 2 mm from 24 mm above the seat to
    the seat; any overlap > threshold at any step is a failure.
    """
    obstacles = ["chassis_rear", "chassis_front", "splice_side_left",
                 "splice_side_right", "splice_center", "pi_zero_adapter",
                 "battery_retainer", "ghost_battery", "ghost_tb6612",
                 "ghost_motor_left", "ghost_motor_right",
                 "ghost_wheel_left", "ghost_wheel_right",
                 "cable_clip_0", "cable_clip_1", "cable_clip_2"]
    bad = []
    for strap in ("motor_strap_left", "motor_strap_right"):
        worst = (0.0, None, None)
        for dz in range(24, -1, -2):
            moved = parts[strap].copy()
            moved.apply_translation([0, 0, dz])
            for ob in obstacles:
                ba, bb = moved.bounds, parts[ob].bounds
                if np.any(ba[0] > bb[1]) or np.any(bb[0] > ba[1]):
                    continue
                inter = trimesh.boolean.intersection(
                    [moved, parts[ob]], engine="manifold")
                vol = 0.0 if inter is None or len(inter.faces) == 0 \
                    else abs(inter.volume)
                if vol > worst[0]:
                    worst = (vol, dz, ob)
                if vol > REPORT_THRESHOLD_MM3:
                    bad.append((f"{strap} dz={dz}", ob, vol))
        log(f"[strap-insertion] {strap}: vertical drop sweep dz=24..0 "
            f"step 2 mm, worst overlap {worst[0]:.3f} mm3"
            + (f" at dz={worst[1]} vs {worst[2]}" if worst[1] is not None
               else ""))
    log(f"[strap-insertion] insertion collisions: {len(bad)}")
    return bad


def main():
    log("A1 mini car interference / installability check")
    log("Fasteners: hex nuts across corners, sharp-corner worst case "
        "(M3 6.35, M2.5 5.77), "
        "insertion paths for switch + caster screws, zip-tie loop paths, "
        "motor-strap vertical insertion sweep.")
    log(f"Overlap reporting threshold: {REPORT_THRESHOLD_MM3} mm3.")
    bad_lengths = check_screw_lengths()
    parts = build()
    log("watertight check:")
    bad = [n for n, m in parts.items()
           if not n.startswith(("fastener", "insert", "ziptie"))
           and not m.is_watertight]
    log(f"  non-watertight: {bad or 'none'}")
    unexpected = check_pairs(parts, "assembly")
    unexpected += check_strap_insertion(parts)

    # Scenario: caster shim installed, caster + screws raised 3 mm,
    # M3x12 caster screws; Pi Zero adapter + fasteners included so the
    # shim-scenario claim covers the Pi Zero nuts.
    shim = dict(parts)
    shim["caster_shim"] = load(HERE / "stl/caster_shim.stl", (74, 0, 4))
    shim["ghost_caster"] = load(HERE / "ghost/ghost_caster.stl", (0, 0, 3))
    for i, (x, y) in enumerate([(60, -16), (60, 16), (88, -16), (88, 16)]):
        shim[f"fastener_caster_{i}"] = screw_solid(x, y, 9, 12, 0, M3)
        shim[f"insert_caster_{i}"] = cyl(x, y, 9, 34, M3["r_head"])
    unexpected += check_pairs(shim, "caster-shim")

    # Scenario: Pi 4/5 board outline on standoffs, adapter + Pi Zero
    # removed, everything else (motors, TB6612, fasteners, ties) kept.
    # Board 85x56, holes 58x49: board x=-22.5..62.5 (USB edge rear),
    # y=-28..28, z=12..13.4; rear port block on top. Board rear edge
    # is 1.0 mm from the motor encoder discs in x (encoder x to -23.5).
    pi45 = {k: v for k, v in parts.items()
            if k not in ("pi_zero_adapter", "ghost_pi_zero")
            and not k.startswith(("fastener_adapter", "fastener_pizero"))}
    board = box(-22.5, 62.5, -28, 28, 12, 13.4)
    ports = box(-22, -6, -25, 25, 13.4, 27.4)
    pi45["ghost_pi45_outline"] = trimesh.util.concatenate([board, ports])
    for i, (x, y) in enumerate([(1, -24.5), (1, 24.5), (59, -24.5), (59, 24.5)]):
        pi45[f"fastener_pi45_{i}"] = screw_solid(x, y, 13.4, 16, 0, M25)
    log("[pi45-outline] board rear edge x=-22.5, encoder discs to "
        "x=-23.5: 1.0 mm gap; ports/cables beyond the rear block "
        "not modelled.")
    unexpected += check_pairs(pi45, "pi45-outline")

    log(f"RESULT: {'FAIL' if (bad or bad_lengths or unexpected) else 'PASS'} "
        f"(non-watertight={len(bad)}, short screws={len(bad_lengths)}, "
        f"unexpected overlaps={len(unexpected)})")
    (HERE / "interference_log.txt").write_text("\n".join(LOG) + "\n")
    return 1 if (bad or bad_lengths or unexpected) else 0


if __name__ == "__main__":
    sys.exit(main())
