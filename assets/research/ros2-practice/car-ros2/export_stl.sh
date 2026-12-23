#!/usr/bin/env bash
# Export all A1 mini car parts to stl/ (printed) and ghost/ (non-printed).
# Binary STL is forced: OpenSCAD 2021.01 defaults to ASCII, which the
# web viewer cannot parse.
# Usage: OPENSCAD=/path/to/openscad ./export_stl.sh
set -euo pipefail
cd "$(dirname "$0")"
OPENSCAD="${OPENSCAD:-openscad}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
mkdir -p stl ghost
printed="chassis_rear chassis_front splice_side_left splice_side_right splice_center buck_mount battery_retainer switch_fuse_mount pi_zero_adapter motor_strap_left motor_strap_right caster_shim cable_clip"
ghosts="ghost_pi_zero ghost_motor_left ghost_motor_right ghost_wheel_left ghost_wheel_right ghost_battery ghost_caster ghost_tb6612 ghost_buck ghost_switch ghost_fuse"
for p in $printed; do
  echo "stl/$p.stl"
  "$OPENSCAD" --export-format binstl -o "stl/$p.stl" -D "part=\"$p\"" chassis_a1mini.scad
done
for p in $ghosts; do
  echo "ghost/$p.stl"
  "$OPENSCAD" --export-format binstl -o "ghost/$p.stl" -D "part=\"$p\"" chassis_a1mini.scad
done
# Merged assembly.stl is reference-only and not linked from the page;
# OpenSCAD prints a non-manifold warning for it (merged solids share
# faces) - expected, the per-part STLs above are the print files.
echo "assembly.stl (printed + ghost merged, for reference only)"
"$OPENSCAD" --export-format binstl -o assembly.stl -D 'part="assembly"' chassis_a1mini.scad
python3 verify_a1mini.py
