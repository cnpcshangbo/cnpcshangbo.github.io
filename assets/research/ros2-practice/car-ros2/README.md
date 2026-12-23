# car-ros2 A1 mini edition, two-half split chassis + printed parts

> ⚠️ Design draft: not printed, not assembled, not tested.
> Do not buy parts yet. Non-printed part sizes are mostly assumptions
> (table below); measure the real parts before printing a final set.

## Why split in two instead of shortening to ≤175 mm

The 190 mm layout has almost no spare margin (battery tray rear wall
2 mm from the tail edge, caster pocket 5 mm from the nose). Shortening
by 15 mm forces the battery tray, axle, Pi and caster to move and crowd
each other, that validates a different car. The split keeps axle,
motor saddle, Pi hole and battery tray coordinates unchanged; the seam
is at x=8 mm (under the Pi, between its hole pairs) with a 0.2 mm gap.

The seam is not the only change. Versus the one-piece design: cable
zip slots moved to (30,66) and (30,−71); buck zip slots replaced by
buck mount screw holes; caster centre x=76→74 with a widened 28×32
screw pattern (the original slots broke into the Ø28 pocket; the Pi
Zero is shifted +6 mm forward on its adapter so its front nuts at
(65,±11.5) clear the rear caster screw heads with the shim fitted); nose sensor holes kept
on the left only, (90,24) and (82,36), because the right pair would
sit under the switch/fuse mount; wheel notch inner edge y=66.2
(0.8 mm clear of the wheel inner face at |y|=67, 0.2 mm clear of
the motor cheek outer face at |y|=66); unused Pi Zero
plate holes (59,±11.5, under the caster flange edge) and corner
accessory holes removed; motor saddle channel
floor lowered to z=13 with a Ø12.6 round groove (gearbox seats on the
floor, round motor can entering the saddle does not interfere);
splice/mount/clip holes and seam alignment ticks added; accessories
(buck mount, battery retainer, switch/fuse mount, Pi Zero adapter,
cable clips) are new in this edition.

Splice structure: under the plate (z=−3..0), three lengthened
longitudinal splice plates (x=−16..52; sides 68×31, centre 68×18),
each clamped across the seam by two M3 bolts per half in zigzag rows
(side plates at (−8,±36.5), (−2,±57), (30,±57), (44,±36.5); centre
at x=−12,−2,30,44): six bolts in each half, clamping three plates
that cross the seam (the plates cross the seam, the bolts do not). The zigzag keeps bolts clear of the motor zip slots, the buck
screw holes and the TB6612 nuts, which sit over open deck with no
plate underneath. Each side plate has a zip-tie channel notch at its
rear edge so the motor strap tie passes through the front deck slot
(x=−10..−6) and runs under the deck inside the channel. Use
low-profile button heads (head height ≤2 mm); nuts sit under the
splice plates.

Ground clearance, to the lowest point: bare plate underside
14.5 mm; splice plate underside 11.5 mm; splice screw tips 8.5 mm;
rear buck screw tip 7.0 mm. Budget about 7 mm of clearance.

Stiffness risk (unmeasured): the seam is still the bending/torsion
weak point, and the 0.2 mm gap means the plate edges do not bear in
compression until the joint bends closed. The Pi adapter bridges the
seam, battery and motors are in the rear half, caster in the front, so
the seam carries pitch bending. If the first article flexes, upgrade
paths: thicker splice plates (4–5 mm) or a half-lap joint. The extra
splice assembly step can itself be a teaching point (alignment,
preload, diagonal measurement).

## Print list (every bounding box ≤175×175 mm, script-checked)

Source `chassis_a1mini.scad` (parametric, `part=` selector), STLs in
`stl/` (binary format; the export script forces binstl), simplified
non-printed solids in `ghost/`. Re-export with `./export_stl.sh`;
verify with `python3 verify_a1mini.py` (watertight / edge-manifold /
bounding box / one connected body / binary, plus bed-contact area
in each part's documented print orientation, at least 15% of the
footprint in that orientation, halved where support is declared,
so a grossly wrong flip, resting on a curve or sliver, is caught;
the ratio does not rule out every local overhang) and
`python3 check_interference.py` (needs trimesh+manifold3d; includes
fastener solids with hex nuts modelled across corners, vertical
insertion paths for the switch and caster screws, zip-tie loop paths
for the motor straps / battery retainer / buck module / fuse holder,
a motor-strap vertical insertion sweep (dropped from 24 mm above the
seat in 2 mm steps), a caster-shim scenario including the Pi Zero
fasteners and their front-screw washers, and a Pi 4/5 board-outline
scenario with motors, TB6612 and fasteners kept; overlaps are
reported above a 0.1 mm³ threshold). The
check writes `interference_log.txt`; the verify script output is
published as `verify.txt`. Both logs are linked from the web page.

| Part | Qty | Bounding box mm | Orientation | Support | Material | Notes |
|---|---|---|---|---|---|---|
| chassis_rear | 1 | 102.9×150×32 | Bottom down (assembly coords, centre in slicer) | None | PLA | Battery tray/saddles/standoffs up |
| chassis_front | 1 | 86.9×150×12 | Same | None | PLA | |
| splice_side_left/right | 1+1 | 68×31×3 | Flat (z=−3, drop to bed) | None | PLA/PETG | Load-bearing, PETG tougher; zip-tie channel notch at rear edge; right plate has buck screw hole and buck zip slots (1.0 mm edge wall) |
| splice_center | 1 | 68×18×3 | Flat | None | PLA/PETG | Two bolts per half |
| pi_zero_adapter | 1 | 75×56×5.5 | Flat, bosses up | None | PLA | Sits on Pi 4/5 standoffs, Zero holes 58×23 shifted +6 mm forward (nuts clear caster screw heads) |
| buck_mount | 1 | 68×36×7.5 | Plate face down, rails/end stops up | None (no bridges) | PLA | Assumed LM2596-class 43×21 module on the flat tray plate; end stops 45 apart, rail inner faces y=−62/−34, zip slots through plate+deck+splice plate beside the module edges, access holes over splice bolt heads |
| battery_retainer | 1 | 16×100×23 | On its side, bridge profile flat (rotate 90° about Y) | None | PLA/PETG | Assumed pack height 19, 1 mm inner clearance; foot zip slots cut only the middle, one connected body; held by one long tie looping under the deck between the foot slots (~242 mm loop) |
| switch_fuse_mount | 1 | 23.5×53×30.5 | Foot rails/base down, side panel up | Support under the 8 mm base bridge recommended (fuse zip slot passes through it); ear tabs boss-supported at their screws, 13 mm cutout bridge, 12 mm clear fuse-bridge span; brim recommended | PLA | Assumed rocker cutout 13×19, fuse barrel Ø12; switch body inboard of panel, no deck opening; four screws on open base strip (centred on the rails, holes fully inside the part) + ear tabs with bosses down to the deck, insert vertically; panel/cutout raised so the assumed switch body underside clears the seated base screw heads by 2.0 mm, but drive the mount screws before inserting the switch (driver path grazes the body corner); west edge 0.5 mm clear of the buck tray |
| motor_strap_left/right | 1+1 | 60×28.5×16.5 | Flipped: flush top face down (bar, arms and squared cap top coplanar at z=4.5), ribs and open-bottom U cap up | None (cap opening faces up, no enclosed bridge; bed contact script-checked) | PLA/PETG | Mirrored pair; bar on gearbox top, ribs straddle gearbox fore-aft, U cap (inner r=6.4, crown wall 3.1, squared top) drops over the motor can from above and only surrounds it, with a 0.4 mm radial gap to the Ø12 can; clamping is the bar on the gearbox top; cap outboard face 0.4 mm clear of the saddle so it does not rub on the way down; not a positive axial stop — zip-tie tension and friction hold it, motor axial location is set by saddle/cheek/hub |
| caster_shim | 0–1 | 40×40×3 | Flat | None | PLA | Only if caster drop is too large (below) |
| cable_clip | 3 | 28×16×10 | Flat, arch up | None (7 mm bridge) | PLA | Offset screw tab so cable does not pass over screw head; rear channels at y=±61 (6 mm inboard of the tyre inner faces; cable runs forward parallel to the tyres only as far as x≈−54, then turns inboard diagonally to about (−40,±20) with slack over the motor strap bar (top z=27.5), cable underside above about z=29, then over the battery-tray front wall / saddle rear corner — straight forward at y=±61 hits the motor saddle/cheek at x=−47, lower routes press on the strap zip tie, and the cable must not splay outboard), positions (−79,61), (−79,−61), (54,62) (bases clear of the wheel notches), dedicated holes |

Suggested settings (unmeasured): 0.2 mm layers, 0.4 mm line width,
3 walls, 25% gyroid/grid infill; splice plates and straps 4 walls,
40% infill. Matte PLA adhesion is weaker; add a brim or slow the first
layer for small parts. Total filament is roughly 129 g PLA (solid
volume ×1.24×0.5, rough; slice for real numbers).

## Assumed non-printed part sizes (ghost solids; verify each)

| Part | Assumed size | Affects |
|---|---|---|
| Raspberry Pi Zero 2 W | Board 65×30×1.4, holes 58×23 (official) | Adapter holes |
| Raspberry Pi 4/5 | Board outline 85×56, holes 58×49; only hole pattern and board-outline clearance checked, ports/cables not | Direct standoff mounting spans the seam (hole rows at x=1 and 59), feeding seam bending into the PCB, not recommended until seam stiffness is measured; use compliant standoffs or a separate adapter |
| N20 encoder motor | Gearbox 12×10 section, 26 long in saddle, can Ø12×14, encoder Ø13×4, shaft Ø3, shaft protrusion past gearbox assumed 22 mm, at least 12 mm required (hub inner face is 5 mm from gearbox face and ≥5 mm engagement needs 10 mm, so 12 mm includes 2 mm margin; many N20 shafts are shorter, check before buying) | Saddle fit (motor_clear=0.6 sets channel width), total length vs TB6612, hub engagement |
| 65 mm wheel | Ø65×26 wide, hub Ø16×26 (inner face 1 mm from cheek), 3 mm D bore, track 160 | Notch clearance 0.8, ground clearance 14.5 |
| Ball caster | Flange 40×40, holes 28×32, pocket Ø28, ball Ø16, flange underside to ball bottom 18.5 | Levelling, Pi Zero nut clearance with shim fitted |
| 2S 18650 pack | 37×70×19 (tray inner 40×76) | Retainer inner height, zip ties |
| TB6612 breakout | Board 22×22, holes 16×16, 4 mm standoffs | Hole pattern (clones vary) |
| Buck module | LM2596-class 43×21×12 | Tray plate/end stops (2/3.5 mm clearance) |
| Switch / fuse holder | Cutout 13×19, switch body ~15 deep, barrel Ø12×~22 | Panel cutout / fuse tunnel; switch terminals share the 6 mm gap between switch back (y=−54) and tunnel wall (y=−48) with the fuse zip tie, bend terminals inboard |

Caster drop is handled in one direction only: drop >18.5 mm takes
a caster_shim (+3 mm, longer screws); drop <18.5 mm cannot be
shimmed, the car sits nose-down and another caster must be chosen.
Measure the drop before buying.

Motor warning: the modelled N20 is a placeholder (44 mm inboard
length: 26 gearbox + 14 can + 4 encoder). At least one common
real encoder N20 does not fit this saddle and strap: Pololu's
drawing shows 32.5 mm maximum total (9 + 15 + 8), a 13.6 mm wide
encoder that would hit the 12.6 mm saddle channel and the 12.8 mm
strap cap opening, and only 9-10 mm of shaft protrusion, below
the 12 mm this design asks for. Choose the motor first, measure
it, and redesign the saddle, strap and hub spacing around the
measured motor before printing.

## Fastener list (design intent, untested)

| Use | Spec | Qty |
|---|---|---|
| Splice plates | M3×10 low-profile button head (≤2 mm) + M3 nut | 12 |
| Buck mount | M3×14 (rear, through splice plate) / M3×10 (front) + nut | 2 |
| Switch/fuse mount | M3×14 button head + nut | 4 |
| Caster | M3×10 (M3×12 with shim) + nut | 4 |
| TB6612 | 4 mm M3 spacer + M3×14 + nut | 4 |
| Pi Zero adapter to standoffs | M2.5×18 + nut (nut under deck) | 4 |
| Pi Zero to adapter | M2.5×10 + nut; front two screws take a 0.5 mm washer under the head (raises the tip to z=9.4, clearing the shim-scenario caster flange top at z=9.0) | 4 + 2 washers |
| Pi 4/5 direct on standoffs (scenario only, not recommended yet) | M2.5×16 + nut | 4 |
| Motor straps / fuse | Zip ties 2.5–3.6 mm | 3 |
| Battery retainer | One long zip tie (≥300 mm) looping under the deck between both foot slots (~242 mm loop) | 1 |
| Buck module | Zip ties ≤1.8 mm wide (slots beside the module) | 2 |
| Cable clips | M3×10 + nut | 3 |

Screw lengths are computed from the clamped stack plus full nut
engagement plus ≥0.5 mm protrusion, and asserted arithmetically in
`check_interference.py` (see `interference_log.txt`).

## Assembly order (design intent, first article to verify)

1. Align the two halves on a flat surface (ticks aligned, measure
   diagonals), fit the three longitudinal splice plates underneath,
   twelve M3 + nuts loose then tightened diagonally. Splice first:
   the centre-plate front bolts and the right side-plate front bolts
   sit under the Pi adapter / buck tray once those are fitted.
2. Motors into saddles (encoders inboard), shafts through cheek holes,
   mirrored straps dropped vertically over the motor cans (open-bottom U cap, no threading over the encoder) +
   zip ties through the deck slots; the front tie runs under the deck
   inside the splice-plate channel. Do not fit wheels yet.
3. TB6612 on 4 mm spacers between the motors (nuts under the deck,
   over open space, no splice plate beneath); buck mount on its two
   screws (rear screw clamps plate + deck + right splice plate),
   module flat on the tray plate, zip-tied beside the module through
   plate, deck and splice plate. The buck tray plate crosses the
   seam: fit it after splicing and remove it before separating the
   halves; it is not a structural splice. Caster screws (next step)
   go in before the Pi adapter, whose front edge covers their heads.
4. Caster flange over the pocket, M3 screws; measure drop, shim if too
   large, change caster if too small (no shim fix).
5. Battery in tray, retainer bridge over it, one long zip tie
   looping under the deck between both retainer foot slots. Drive
   the four switch mount screws vertically from above (two on the
   base strip, two on the ear tabs) BEFORE inserting the rocker
   switch: the driver path grazes the switch body corner, though
   the seated heads clear the body underside by 2.0 mm. Then rocker
   switch into the side panel (body inboard). Fuse: by default put
   the fuse holder in the battery positive lead close to the pack
   (within about 10 cm), in series before the lead splits; the nose
   tunnel (fuse holder slid in, zip tie through base slots over the
   bridge) is the fallback only, since it leaves most of the
   positive lead unfused. Wiring: see Battery safety below; switch
   in series.
6. Bolt the Pi Zero to the adapter bosses first (M2.5 + nuts, while
   the nuts are reachable; do not forget the 0.5 mm washers under
   the front two screw heads), then bolt the adapter assembly to
   the Pi 4/5 standoffs.
7. Fit the three cable clips (M3 + nuts) and route cables as in the
   print table (rear cables turn inboard at x≈−54, over the strap
   bar, cable underside above about z=29). Fit the wheels last:
   hubs onto the motor shafts (check ≥12 mm shaft protrusion,
   which is 5 mm gap + 5 mm engagement + 2 mm margin;
   tighten hub set screws if fitted), spin each wheel to confirm
   it clears the cheek and notch. Wire up, power on with wheels
   lifted, check direction/encoder/watchdog before putting the
   car down.

## Battery safety (read this, students)

A 2S 18650 pack stores enough energy to melt wires and start a
fire on a short circuit. Minimum requirements:

- Use a finished 2S pack with a protection board / BMS
  (overcharge, over-discharge and short-circuit protection). Do
  not hand-weld bare cells in series. Balance-charge, never charge
  unattended, never use swollen or torn-wrap cells.
- Fuse rating: 3 A time-delay (slow-blow) as a starting point,
  in series with the battery positive main lead, before it splits
  to switch / buck / TB6612. Before finalising, check against
  motor stall current and wire gauge: the fuse rating must not
  exceed the wire or pack rating. If it blows repeatedly on stall,
  find the mechanical jam first; do not just fit a bigger fuse.
- Fuse position compromise (known weakness of this design):
  the fuse holder sits in the nose switch mount and the pack at
  the tail, so most of the positive lead is ahead of the fuse and
  unprotected. The safer wiring puts the fuse holder close to
  the pack positive terminal (within about 10 cm) and uses the
  nose mount for the switch only. If you use the nose fuse holder
  anyway, keep the positive lead fully insulated, away from sharp
  metal edges and moving parts, as short and direct as possible,
  and accept that a short on that run has no fuse protection.
- Do not over-discharge: stop and recharge below about 6.0 V pack
  voltage (3.0 V per cell); store at half charge. Wire with power
  disconnected and check polarity before switching on.

## Geometry-verified / not yet measured

Verified by script (2026-12-22; bounding-box / single-body /
binary / bed-contact results in `verify.txt`, interference
results in `interference_log.txt`): all
13 printed STLs plus 11 ghost STLs watertight / edge-manifold, one connected body each,
binary format, bounding boxes ≤175 mm; pairwise boolean interference
over the assembly (printed parts + ghosts + fastener solids with hex
nuts across corners + switch/caster screw insertion paths + zip-tie
loop paths + motor-strap vertical insertion sweep, overlaps reported
above 0.1 mm³) with no unexpected overlaps (motor shaft in hub,
screws through flange/boards, tie resting on the part it ties are
expected contact); caster-shim scenario
(including Pi Zero adapter and fasteners) and Pi 4/5 board-outline
scenario (adapter removed, motors/TB6612/fasteners kept; board rear
edge 1.0 mm from the encoder discs, ports beyond the rear block not
modelled) run separately; every screw length asserted against its
clamped stack plus full nut engagement. Earlier rounds of this check
caught, among others, switch-mount screws that could not be inserted,
splice plates covering the motor zip slots, and caster screw heads
colliding with the Pi Zero nuts in the shim scenario; all were
redesigned and re-run.

Not checked / not measured: seam alignment and stiffness, splice bolt
hole spacing under print shrinkage, N20 saddle fit and shaft length,
caster drop and flange pattern, real TB6612/buck/switch/fuse sizes,
battery pack outline, Pi adapter hole fit, Pi 4/5 port and cable
clearance, strap/retainer zip tension, PLA chassis torsion, centre
of gravity and tipping under acceleration (only caster is at the
nose, battery centre is 40 mm behind the axle, so tail-tipping /
wheelie risk is unmeasured), GPIO
behaviour on real hardware. Passing geometry checks does not prove
the car assembles, measure the first article and feed the numbers
back into the parameters before printing more.
