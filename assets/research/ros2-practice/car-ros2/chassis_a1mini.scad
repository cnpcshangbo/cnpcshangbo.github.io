// car-ros2 A1 mini edition — two-half split chassis + accessories.
// DESIGN DRAFT (2026-12-22): not printed, not assembled, not measured.
// Derived from the original one-piece 190 mm design (not included in
// the published asset set; this file is self-contained).
//
// Why split instead of shortening to <=175 mm: the 190 mm layout has almost
// no spare margin (battery tray rear wall 2 mm from the tail edge, caster
// pocket 5 mm from the nose). Shortening forces the battery tray, axle,
// Pi and caster all to move and crowd each other (Pi Zero front holes end
// up breaking into the caster pocket), i.e. it validates a different car.
// The split keeps every functional coordinate of the reviewed design
// identical in axle/Pi/battery/motor coordinates; the seam is the main
// new variable, but not the only change (see README change list: cable
// slots moved, buck/switch/clip mounts and holes added, caster hole
// pattern widened). Seam at x = 8 mm (under the Pi, between its hole
// pairs), joined under the plate by three lengthened longitudinal
// splice plates (x=-16..52), each with TWO bolts per half (zigzag
// rows): six bolts in each half, clamping three plates that cross
// the seam (the plates cross the seam, the bolts do not).
// See README.md for stiffness risk.
//
// Coordinates: x forward (+ nose), y left, z up, plate bottom z=0.
// Most parts are modelled in ASSEMBLY coordinates; small repeat parts
// (motor_strap, caster_shim, cable_clip) are local.
// Print orientation per part: see README.md print table.
//
// Export: ./export_stl.sh (forces binary STL; viewer cannot parse ASCII)

part = "assembly";   // see part list at bottom
$fn = 48;

// ---- main parameters (identical to the one-piece design unless noted) -
plate_len   = 190;
plate_wid   = 150;
plate_t     = 4;
corner_r    = 10;

wheel_dia   = 65;
wheel_wid   = 26;
track       = 160;
axle_x      = -30;
shaft_z     = 18;

motor_dia   = 12;
motor_clear = 0.6;
cheek_y     = 62;
cheek_t     = 4;
cheek_len   = 34;
cheek_top_z = 32;
shaft_hole_d = 4.5;

pi_cx       = 30;
pi_hole_dx  = 58;
pi_hole_dy  = 49;          // Pi 4/5
zero_hole_dy = 23;         // Pi Zero 2 W: holes 58 x 23, board 65 x 30
pi_hole_d   = 2.9;
standoff_h  = 8;
standoff_d  = 7;

batt_cx     = -70;
batt_inner_x = 40;
batt_inner_y = 76;
batt_wall_t = 3;
batt_wall_h = 14;
batt_pack   = [37, 70, 19];   // ASSUMED 2S 18650 pack x/y/z (not bought)

caster_x    = 74;
caster_pocket_d = 28;
caster_screw_dx = 28;      // holes (60/88, +/-16); Pi Zero shifted +6 mm
caster_screw_dy = 32;      // on its adapter so its nuts (65,+/-11.5) clear
caster_screw_d  = 3.4;
shim_t      = 3;
shim_size   = [40, 40];    // rectangular shim plate, bore = pocket dia

driver_cx   = axle_x;
driver_hole_dx = 16;
driver_hole_dy = 16;
driver_hole_d  = 3.4;

m3_d = 3.4;
zip_slot_len = 14;
zip_slot_wid = 4;

// ---- A1 mini split parameters ------------------------------------------
seam_x      = 8;           // butt seam centreline
seam_gap    = 0.2;         // total printed gap allowance at the seam
splice_t    = 3;           // splice plate thickness (under plate, z=-3..0)
// Longitudinal splice plates x=-16..52, z=-3..0 (underside clearance
// 14.5-3 = 11.5 mm; lowest points are screw tips: splice tips at
// 8.5 mm clearance, rear buck screw tip at 7.0 mm; see README). Each plate has two bolts
// per half: side plates (y=32..62) bolt at (-8,36.5) and (-2,57) on
// the rear half, (30,57) and (44,36.5) on the front half (mirrored in
// y); centre plate (y=-9..9) at x=-12,-2 rear and 30,44 front. The
// zigzag keeps bolts clear of the motor zip slots (x=-10..-6,
// |y|=42..56), the buck screw holes and the TB6612 nuts (x=-38/-22,
// y=+/-8, which now sit over open deck, no plate underneath).
// Side plates have a zip-tie channel notch (x=-17..-4, |y|=44..54)
// so the motor strap tie can pass through the front deck slot and run
// under the deck inside the channel, clear of the splice nuts.
// Low-profile M3 button heads (height <=2 mm) specified for splice bolts.
splice_side_bolts = [[-8, 36.5], [-2, 57], [30, 57], [44, 36.5]];
splice_center_bolts = [[-12, 0], [-2, 0], [30, 0], [44, 0]];

// buck mount (front half, right deck). ASSUMED module: LM2596-class
// 43 x 21 mm board; verify against the bought module before printing.
buck_cx = 34; buck_cy = -48;
// Screws on tray centreline OUTSIDE the module footprint (module
// x=12.5..55.5): holes (3.5,-48) and (64.5,-48); front head
// (r=2.75) clears the front end stop (x=59.5) by 2.25 mm. Rear hole passes
// through deck + right splice plate (matching hole in splice plate);
// its edge is 2.7 mm from the seam face. Zip slots through plate +
// deck + splice plate at y=-60.5/-35.5 lie outside the assumed module
// edge (y=-58.5/-37.5) so a <=1.8 mm tie can pass beside the module.
buck_holes_x = [3.5, 64.5];

// switch/fuse mount (front half, right nose deck): vertical side panel
// facing -y (switch body inboard, no deck opening needed) + fuse tunnel.
// ASSUMED rocker cutout 13 wide x 19 tall, fuse holder barrel dia 12.
switch_panel_y = -70.5;    // panel centreline y (thickness 3: -72..-69)
switch_cutout = [13, 19];  // x width, z height; centre (80, z=23)

// ---- helpers ------------------------------------------------------------
module rounded_plate(len, wid, t, r) {
    hull() for (sx = [-1, 1], sy = [-1, 1])
        translate([sx * (len/2 - r), sy * (wid/2 - r), 0])
            cylinder(h = t, r = r);
}
module hole(x, y, d, z0 = -1, h = plate_t + 2) {
    translate([x, y, z0]) cylinder(h = h, d = d);
}
module slot(x, y, len, wid, ang = 0) {
    translate([x, y, -1]) rotate([0, 0, ang])
        hull() for (s = [-1, 1])
            translate([s * (len/2 - wid/2), 0, 0])
                cylinder(h = plate_t + 2, d = wid);
}

// ---- chassis sub-assemblies (from the one-piece design) -----------------
module pi_mounts() {
    for (sx = [-1, 1], sy = [-1, 1])
        translate([pi_cx + sx * pi_hole_dx/2, sy * pi_hole_dy/2, plate_t])
            cylinder(h = standoff_h, d = standoff_d);
}
module pi_holes() {
    for (sx = [-1, 1], sy = [-1, 1]) {
        hole(pi_cx + sx * pi_hole_dx/2, sy * pi_hole_dy/2, pi_hole_d,
             z0 = -1, h = plate_t + standoff_h + 2);
    }
    // No Pi Zero plate holes: Zero mounts on pi_zero_adapter. The old
    // (59,+/-11.5) holes sat under the caster flange edge.
}
module battery_tray() {
    translate([batt_cx, 0, plate_t]) {
        for (sx = [-1, 1])
            translate([sx * (batt_inner_x/2 + batt_wall_t/2), 0, batt_wall_h/2])
                cube([batt_wall_t, batt_inner_y + 2*batt_wall_t, batt_wall_h],
                     center = true);
        for (sy = [-1, 1])
            for (seg = [-1, 1])
                translate([seg * (batt_inner_x/4 + 5.5),
                           sy * (batt_inner_y/2 + batt_wall_t/2), batt_wall_h/2])
                    cube([batt_inner_x/2 - 5, batt_wall_t, batt_wall_h],
                         center = true);
    }
}
module motor_mount(side) {
    saddle_y0 = 36;
    translate([axle_x, side * (saddle_y0 + cheek_y)/2, 0])
        difference() {
            translate([0, 0, (plate_t + shaft_z)/2])
                cube([cheek_len, cheek_y - saddle_y0, shaft_z - plate_t],
                     center = true);
            // Channel floor z=13: 10 mm gearbox (z=13..23) rests on it,
            // shaft at z=18. Round groove (r=6.3) below floor centre so
            // a dia-12 motor can entering the saddle does not interfere.
            translate([0, 0, 16])
                cube([motor_dia + motor_clear, cheek_y - saddle_y0 + 2, 6],
                     center = true);
            translate([0, 0, shaft_z]) rotate([90, 0, 0])
                cylinder(h = cheek_y - saddle_y0 + 2,
                         d = motor_dia + motor_clear, center = true);
        }
    difference() {
        translate([axle_x - cheek_len/2,
                   side > 0 ? cheek_y : -cheek_y - cheek_t, plate_t])
            cube([cheek_len, cheek_t, cheek_top_z - plate_t]);
        translate([axle_x, side * (cheek_y - 1), shaft_z])
            rotate([side > 0 ? -90 : 90, 0, 0])
                cylinder(h = cheek_t + 2, d = shaft_hole_d);
    }
}

module chassis_full() {
    difference() {
        union() {
            rounded_plate(plate_len, plate_wid, plate_t, corner_r);
            pi_mounts();
            battery_tray();
            motor_mount(+1);
            motor_mount(-1);
        }
        pi_holes();
        hole(caster_x, 0, caster_pocket_d);
        for (sx = [-1, 1], sy = [-1, 1])
            hole(caster_x + sx * caster_screw_dx/2,
                 sy * caster_screw_dy/2, caster_screw_d);
        for (sx = [-1, 1], sy = [-1, 1])
            hole(driver_cx + sx * driver_hole_dx/2,
                 sy * driver_hole_dy/2, driver_hole_d);
        for (side = [-1, 1], sx = [-1, 1])
            slot(axle_x + sx * (cheek_len/2 + 5), side * 49,
                 zip_slot_len, zip_slot_wid, ang = 90);
        for (sy = [-1, 1])
            slot(batt_cx, sy * (batt_inner_y/2 + 8),
                 zip_slot_len, zip_slot_wid);
        slot(30, 66, zip_slot_len, zip_slot_wid);   // cable slot, left
        slot(30, -71, zip_slot_len, zip_slot_wid);  // right: outboard of buck tray
        // nose sensor holes, left side only: the right pair would sit
        // under the switch/fuse mount base and its ear tab
        hole(90, 24, m3_d); hole(82, 36, m3_d);
        for (side = [-1, 1])   // wheel notch: inner edge |y|=66.2,
            translate([axle_x, side * (66.2 + 76)/2, plate_t/2])  // 0.8 clear
                cube([wheel_dia + 4, 76 - 66.2, plate_t + 2], center = true);
        // buck mount holes (replace original buck zip slots)
        for (hx = buck_holes_x) hole(hx, buck_cy, m3_d);
        // buck module zip-tie deck slots beside the module edges;
        // matching slots in the buck plate and right splice plate
        for (cx = [18, 38], sy = [-60.5, -35.5]) slot(cx, sy, 6, 2.5);
        // switch/fuse mount screw holes: two on the base strip between
        // panel and fuse tunnel, two on inboard ear tabs; drive the
        // mount screws before inserting the rocker switch (the
        // driver path grazes the switch body corner; seated heads
        // clear the body underside by 2.0 mm)
        for (pt = [[72, -52], [88, -52], [74, -25], [86, -25]])
            hole(pt[0], pt[1], m3_d);
        // cable clip screw holes (dedicated; clip screw tab offset so
        // the cable channel does not pass over the screw head). Rear
        // clip channels at y=+/-61, parallel to and 6 mm inboard of
        // the tyre inner faces (|y|=67)
        hole(-88, 67, m3_d); hole(-88, -55, m3_d); hole(45, 68, m3_d);
        // longitudinal splice bolt holes (two per half per plate)
        for (side = [-1, 1], pt = splice_side_bolts)
            hole(pt[0], side * pt[1], m3_d);
        for (pt = splice_center_bolts) hole(pt[0], pt[1], m3_d);
        // seam alignment tick grooves (top face, across the seam)
        for (gy = [-70, 0, 70])
            translate([seam_x, gy, plate_t]) cube([6, 4, 1.6], center = true);
        // corner accessory holes removed: front-right was covered by
        // the switch mount base, rear pair by the cable clips
    }
}

module chassis_rear() {
    intersection() {
        chassis_full();
        translate([-200, -100, -5])
            cube([200 + seam_x - seam_gap/2, 200, 60]);
    }
}
module chassis_front() {
    intersection() {
        chassis_full();
        translate([seam_x + seam_gap/2, -100, -5]) cube([200, 200, 60]);
    }
}

// ---- splice plates (assembly coords, under plate z=-splice_t..0) --------
module splice_side(side) {
    // Rounded-rect plate x=-16..52, |y|=32..63, with zip-tie channel
    // notch open at the rear edge and four bolt holes (two per half).
    difference() {
        hull() for (cx = [-11, 47], cy = [37, 58])
            translate([cx, side * cy, -splice_t])
                cylinder(h = splice_t, d = 10);
        translate([-10.5, side * 49, -splice_t/2])
            cube([13, 10, splice_t + 2], center = true);  // tie channel
        for (pt = splice_side_bolts)
            translate([pt[0], side * pt[1], -splice_t - 1])
                cylinder(h = splice_t + 2, d = m3_d);
        if (side < 0) {
            translate([buck_holes_x[0], buck_cy, -splice_t - 1])
                cylinder(h = splice_t + 2, d = m3_d);  // rear buck screw
            for (cx = [18, 38], cy = [60.5, 35.5])     // buck tie slots
                translate([cx, -cy, -splice_t/2])
                    cube([3, 3, splice_t + 2], center = true);
        }
    }
}
module splice_side_left()  splice_side(+1);
module splice_side_right() splice_side(-1);
module splice_center() {
    difference() {
        hull() for (cx = [-7, 43])
            translate([cx, 0, -splice_t]) cylinder(h = splice_t, d = 18);
        for (pt = splice_center_bolts)
            translate([pt[0], pt[1], -splice_t - 1])
                cylinder(h = splice_t + 2, d = m3_d);
    }
}

// ---- small repeat parts (local coords) ----------------------------------
module caster_shim() {
    // Rectangular shim plate (local coords, centre origin): bore clears
    // caster housing, holes match the 28x32 pattern.
    difference() {
        hull() for (sx = [-1, 1], sy = [-1, 1])
            translate([sx * (shim_size[0]/2 - 4), sy * (shim_size[1]/2 - 4), 0])
                cylinder(h = shim_t, d = 8);
        translate([0, 0, -1]) cylinder(h = shim_t + 2, d = caster_pocket_d);
        for (sx = [-1, 1], sy = [-1, 1])
            translate([sx * caster_screw_dx/2, sy * caster_screw_dy/2, -1])
                cylinder(h = shim_t + 2, d = caster_screw_d);
    }
}
module motor_strap() {
    // Left strap (local coords, placed at (-30,49,23)): flat bar over
    // the gearbox (bar underside z=0 rests on gearbox top and clamps
    // it), two ribs hanging below straddling the gearbox in x
    // (fore-aft restraint), plus an open-bottom inverted-U cap that
    // drops over the motor can from above: cap spans local
    // y=-20.5..-13.4 (assembled y=28.5..35.6, over the dia-12 can,
    // 0.4 mm clear of the saddle inboard face at y=36 so it does not
    // rub on the way down, and clearing the Pi 4/5 board edge at
    // y=28), inner radius 6.4 about the shaft axis (local z=-5),
    // squared-off top at local z=4.5 (crown wall 3.1 mm over the
    // inner radius), legs at |x|=6.4..9.5 descending to local z=-12
    // (assembled z=11, below shaft height). Two arms join the cap to
    // the bar. Bar, arms and cap top all end flush at local z=4.5,
    // so flipped for printing the whole top face sits on the bed
    // (verify_a1mini.py checks bed-contact area per part; an earlier
    // round crown stood 2.1 mm proud of the bar and the part rested
    // on the curve). The cap only SURROUNDS the can: inner r=6.4 vs
    // can r=6 leaves a 0.4 mm radial gap, so the cap does not bear
    // on or clamp the can; the bar clamping the gearbox does the
    // holding. It is NOT a positive axial stop (nothing blocks the
    // strap sliding inboard except zip-tie tension and friction;
    // motor axial location is set by the saddle, shaft cheek and
    // wheel hub). Zip ties through the bar end holes and the deck
    // slots clamp the strap down (assembled bar top z=27.5).
    // Installation is a straight drop from above;
    // check_interference.py sweeps that insertion path. Print
    // flipped: flush top face down, ribs and U cap up (cap opening
    // faces up, no enclosed bridge). Right strap is the mirror
    // image (motor_strap_right).
    difference() {
        union() {
            hull() for (sx = [-1, 1])   // bar z=0..4.5, flush with cap top
                translate([sx * 22, 0, 0]) cylinder(h = 4.5, d = 16);
            for (sx = [-1, 1])   // fore-aft ribs, inner faces x=+/-7
                translate([sx * 8, 0, -1]) cube([2, 14, 2], center = true);
            for (sx = [-1, 1])   // arms z=0..4.5, cap to bar
                translate([sx * 7.5, -12, 2.25]) cube([3, 10, 4.5], center = true);
            // U cap: squared block over the can (x=-9.5..9.5,
            // z=-5..4.5) with the inner clearance cut below, legs
            // extended below shaft height.
            translate([0, -16.95, -0.25]) cube([19, 7.1, 9.5], center = true);
            for (sx = [-1, 1])   // cap legs below the axis
                translate([sx * 7.95, -16.95, -8.5])
                    cube([3.1, 7.1, 7], center = true);
        }
        for (sx = [-1, 1])
            translate([sx * 22, 0, -1]) cylinder(h = 6.5, d = 5);
        // inner clearance over the can (r=6.4 vs can r=6, 0.4 mm
        // radial gap) and the open bottom: cut everything below the
        // axis inside |x|<6.4
        translate([0, -16.95, -5]) rotate([90, 0, 0])
            cylinder(h = 9.5, r = 6.4, center = true);
        translate([0, -16.95, -12]) cube([12.8, 9.5, 14], center = true);
    }
}
module motor_strap_left()  motor_strap();
module motor_strap_right() scale([1, -1, 1]) motor_strap();
module pi_zero_adapter() {
    // Pi Zero 2 W adapter plate (assembly coords): screws onto the four
    // Pi 4/5 standoffs (58 x 49, top z=12), Pi Zero mounts on bosses
    // (58 x 23) shifted +6 mm forward (bosses at x=7/65) so the Pi Zero
    // front nuts clear the rear caster screw heads with the shim fitted.
    // Direct spacers on the Zero plate holes were rejected:
    // the front spacers (x=59, y=+/-11.5) collide with the caster shim
    // plate (centre x=74, 40x40) and likely the caster flange. The adapter
    // also bridges the seam. Print flat, bosses up, no support.
    difference() {
        union() {
            translate([pi_cx + 2.5, 0, 13.25]) cube([75, 56, 2.5], center = true);
            for (sx = [-1, 1], sy = [-1, 1])
                translate([pi_cx + 6 + sx * pi_hole_dx/2, sy * zero_hole_dy/2, 14.5])
                    cylinder(h = 3, d = 8);
        }
        for (sx = [-1, 1], sy = [-1, 1]) {
            hole(pi_cx + sx * pi_hole_dx/2, sy * pi_hole_dy/2, pi_hole_d,
                 z0 = 11, h = 5);
            hole(pi_cx + 6 + sx * pi_hole_dx/2, sy * zero_hole_dy/2, pi_hole_d,
                 z0 = 11, h = 8);
        }
    }
}
module cable_clip() {
    // Screw-down arch clip, cable channel dia ~7 along x at y=0.
    // Screw tab offset to (-9,6) so the cable does not pass over the
    // screw head. Print flat, arch up, base down.
    difference() {
        union() {
            translate([0, 2, 1.25]) cube([28, 16, 2.5], center = true);
            for (sy = [-1, 1])
                translate([4, sy * 4.5, 5]) cube([8, 3, 7.5], center = true);
            translate([4, 0, 8.75]) cube([8, 12, 2.5], center = true);
        }
        translate([-9, 6, -1]) cylinder(h = 5, d = m3_d);
        translate([4, 0, 4.5]) rotate([0, 90, 0])
            cylinder(h = 10, d = 7, center = true);
    }
}

// ---- buck mount (assembly coords) ---------------------------------------
// Flat tray plate on the deck (x=0..68, y=-66..-30, z=4..6.5) with
// side rails and end stops above it. Module (assumed 43x21,
// x=12.5..55.5, y=-58.5..-37.5) rests on the plate top (z=6.5),
// between rails (inner faces y=-62/-34) and end stops (inner faces
// x=11.5/56.5, 45 mm apart). Screws at (3.5,-48)/(64.5,-48) are
// outside the module footprint; the rear screw clamps plate + deck +
// right splice plate, hole edge 2.7 mm from the seam face. Zip slots
// through plate + deck + right splice plate at (18/38, -60.5/-35.5)
// lie beside the module edges for a <=1.8 mm tie running under the
// splice plate. Access holes over the right splice bolt heads
// (-2,-57), (30,-57) and (44,-36.5). Print plate face down, rails up: no
// bridges, no support.
module buck_mount() {
    difference() {
        union() {
            translate([34, buck_cy, 5.25]) cube([68, 36, 2.5], center = true);
            for (sy = [-1, 1])   // side rails z=6.5..11.5, y centres -64/-32
                translate([34, buck_cy + sy * 16, 9])
                    cube([68, 4, 5], center = true);
            for (sx = [-1, 1])   // end stops z=6.5..9.5, ends merge into rails
                translate([buck_cx + sx * 24, buck_cy, 8])
                    cube([3, 30, 3], center = true);
        }
        for (hx = buck_holes_x) hole(hx, buck_cy, m3_d, z0 = 3, h = 5);
        for (cx = [18, 38], sy = [-60.5, -35.5])
            translate([cx, sy, 5.25]) cube([2.6, 2.5, 4], center = true);
        for (pt = [[-2, -57], [30, -57], [44, -36.5]])
            translate([pt[0], pt[1], 3]) cylinder(h = 3.5, d = 7);
            // access holes stop at plate top z=6.5 (bolt heads top
            // z=6): no undercut into the side rails
    }
}

// ---- battery retainer bridge (assembly coords; print on its side) -------
module battery_retainer() {
    // Profile in YZ extruded 16 mm in x, centred on batt_cx. Zip slots
    // are cut only through the middle 6 mm of each foot, so each foot
    // stays connected to its leg on both sides (one connected body).
    // Slots align with deck battery slots at y=+/-46.
    // Inner height clears assumed pack top (z=4+19=23) by 1 mm.
    difference() {
        translate([batt_cx - 8, 0, 0]) rotate([0, 90, 0]) rotate([0, 0, 90])
            linear_extrude(16) union() {
                translate([0, 25.5]) square([90, 3], center = true);
                for (sy = [-1, 1]) {
                    translate([sy * 43.5, 15.5]) square([3, 17], center = true);
                    translate([sy * 46, 5.5]) square([8, 3], center = true);
                }
            }
        for (sy = [-1, 1])
            translate([batt_cx, sy * 46, 5.5]) cube([6, 3, 5], center = true);
    }
}

// ---- switch / fuse mount (assembly coords, front right deck) ------------
// Base x=68.5..92, y=-74..-30 at z=7..9.5 on two full-length foot
// rails (west edge trimmed to x=68.5 so the mount does not touch the
// buck tray, which ends at x=68; 0.5 mm gap for print oversize;
// rails x=68.5..76 and 84..92, y=-74..-21.5, z=4..7, extended under
// the ear tabs), plus two inboard ear tabs (x=68.5..78 / 82..92,
// y=-30..-21.5) with bosses (dia 8, z=4..7) under their screw holes
// down to the deck, so the ear screws clamp solid material instead
// of bending a cantilevered tab across an air gap.
// Four M3 button-head screws inserting vertically from above: two
// on the open base strip between panel and fuse tunnel (72/-52 and
// 88/-52, centred on the rails, hole wall to the part edge 1.8 mm
// on the trimmed west side (72 - 1.7 - 68.5), 2.3 mm elsewhere,
// heads fully seated), two on the ear tabs (74/-25 and 86/-25,
// through tab + boss). Panel and rocker cutout are raised so the
// assumed switch body underside (z=13.5) clears the seated base
// screw heads (top z=11.5 at 2.0 mm head height) by 2.0 mm; still
// drive the mount screws BEFORE inserting the rocker switch, as
// the driver/insertion path grazes the switch body corner.
// Vertical side panel facing -y with rocker cutout (centre z=23,
// switch body inboard of panel, above base; no deck opening), fuse
// tunnel (saddles + side walls + top bridge, barrel slides in
// along x, zip tie over bridge through base slots).
// Print rails/base down, panel up: rails and ear bosses contact the
// bed, base underside bridges 8 mm between rails with the fuse zip
// slot through that bridge (support under the bridge recommended),
// ear tabs are boss-supported at their screws, cutout top bridges
// 13 mm, fuse bridge clear span 12 mm; brim recommended.
module switch_fuse_mount() {
    difference() {
        union() {
            translate([80.25, -52, 8.25]) cube([23.5, 44, 2.5], center = true);
            for (ex = [73.25, 87])   // inboard ear tabs (west tab trimmed
                translate([ex, -25.75, 8.25])   // to x=68.5, see header)
                    cube([ex < 80 ? 9.5 : 10, 8.5, 2.5], center = true);
            for (rx = [72.25, 88])   // full-length foot rails (west rail
                translate([rx, -47.75, 5.5])   // x=68.5..76, east 84..92,
                    cube([rx < 80 ? 7.5 : 8, 52.5, 3], center = true);
                    // y=-74..-21.5, under the ear tabs too
            for (ex = [74, 86])   // ear-tab bosses down to the deck
                translate([ex, -25, 5.5]) cylinder(h = 3, d = 8, center = true);
            translate([80, switch_panel_y, 22])
                cube([20, 3, 25], center = true);   // panel z=9.5..34.5
            for (fx = [74, 86])   // fuse saddles (tunnel centre y=-40)
                translate([fx, -40, 12.75]) cube([4, 16, 6.5], center = true);
            for (wy = [-47, -33])  // tunnel side walls saddle->bridge
                translate([80, wy, 17]) cube([16, 2, 15], center = true);
            translate([80, -40, 23.25]) cube([16, 16, 2.5], center = true);
        }
        translate([80, switch_panel_y, 23])
            cube([switch_cutout[0], 5, switch_cutout[1]], center = true);
        translate([80, -40, 16]) rotate([0, 90, 0])
            cylinder(h = 20, d = 12.4, center = true);  // fuse barrel tunnel
        for (hy = [-51, -29])   // zip slots through base (under-base
            translate([80, hy, 8.25]) cube([4, 4, 4], center = true);
            // gap); 4 wide in x so the y=-29 slot clears ear tabs/bosses
        for (pt = [[72, -52], [88, -52], [74, -25], [86, -25]])
            hole(pt[0], pt[1], m3_d, z0 = 3, h = 8);
        translate([92, -74, 3]) linear_extrude(8)   // corner chamfer inside
            polygon([[0, 0], [-4, 0], [0, 4]]);     // rounded deck corner
    }
}

// ---- ghost (non-printed) parts: simplified solids, assumed sizes --------
// Sizes are assumptions for clearance checking only; see README table.
module ghost_pi_zero() {
    // Board 65 x 30 x 1.4 on spacers (top of spacer z=12), holes 58 x 23.
    // On pi_zero_adapter bosses: board underside z=17.5.
    translate([pi_cx + 6, 0, 18.2]) cube([65, 30, 1.4], center = true);
    translate([pi_cx + 1, 0, 21]) cube([30, 18, 4.2], center = true); // SoC/shield block
    translate([pi_cx + 1, -13, 20.5]) cube([30, 6, 3.2], center = true);  // USB/HDMI long-edge block, clear of screw heads
}
module ghost_motor(side) {
    // N20 PLACEHOLDER, not a real motor: gearbox box in saddle
    // channel + round can + encoder disc, 44 mm inboard total
    // (26 gearbox + 14 can + 4 encoder). At least one common real
    // encoder N20 (Pololu drawing: 32.5 mm max total, encoder
    // 13.6 mm wide, shaft protrusion 9-10 mm) does NOT fit this
    // saddle channel (12.6) or strap cap opening (12.8); redesign
    // saddle/strap/hub spacing around the chosen, measured motor
    // before printing. Shaft dia 3 to wheel hub.
    translate([axle_x, side * 49, shaft_z]) {
        cube([12, 26, 10], center = true);                    // gearbox (y=36..62)
        translate([0, -side * 20, 0]) rotate([90, 0, 0])
            cylinder(h = 14, d = motor_dia, center = true);   // can
        translate([0, -side * 29, 0]) rotate([90, 0, 0])
            cylinder(h = 4, d = 13, center = true);           // encoder
        translate([0, side * 24, 0]) rotate([90, 0, 0])
            cylinder(h = 22, d = 3, center = true);           // shaft: ASSUMED
        // 22 mm protrusion beyond gearbox face (|y|=62); hub inner face
        // |y|=67: 5 mm gap + 5 mm engagement = 10 mm minimum, so the
        // >=12 mm requirement includes 2 mm margin
    }
}
module ghost_wheel(side) {
    translate([axle_x, side * track/2, shaft_z]) rotate([90, 0, 0]) {
        cylinder(h = wheel_wid, d = wheel_dia, center = true);
        cylinder(h = wheel_wid, d = 16, center = true);       // hub, inner face |y|=67 (1 mm clear of cheek)
    }
}
module ghost_battery() {
    translate([batt_cx, 0, plate_t + batt_pack[2]/2])
        cube(batt_pack, center = true);
}
module ghost_caster() {
    // ASSUMED ball caster: flange 40 x 40 (holes 28 x 32) on plate top,
    // housing through pocket, ball dia 16 bottom at ground z=-14.5
    // (flange underside to ball bottom = 18.5 as designed). A shorter
    // drop cannot be shimmed: car sits nose-down; choose another caster.
    translate([caster_x, 0, 5]) cube([40, 40, 2], center = true);
    translate([caster_x, 0, 0]) cylinder(h = 8, d = 26, center = true);
    translate([caster_x, 0, -6.5]) sphere(d = 16);
}
module ghost_tb6612() {
    // ASSUMED breakout 22 x 22 on 4 mm standoffs over 16 x 16 holes.
    translate([driver_cx, 0, 9]) cube([22, 22, 1.6], center = true);
    translate([driver_cx, 0, 11]) cube([12, 12, 2.4], center = true);
}
module ghost_buck() {
    // ASSUMED LM2596-class module 43 x 21 on buck plate top (z=6.5).
    translate([buck_cx, buck_cy, 8]) cube([43, 21, 3], center = true);
    translate([buck_cx - 12, buck_cy, 13]) cylinder(h = 7, d = 10, center = true);
    translate([buck_cx + 14, buck_cy, 14]) cube([10, 10, 9], center = true);
    // ghost total height z=6.5..18.5 = 12 mm, matching assumed module
}
module ghost_switch() {
    // ASSUMED rocker body behind panel (y=-69..-54, z=13.5..32.5:
    // underside clears seated base screw heads, top z=11.5, by
    // 2.0 mm), bezel on outer face.
    translate([80, -61.5, 23]) cube([13, 15, 19], center = true);
    translate([80, -72.75, 23]) cube([15, 1.5, 21], center = true);
    translate([80, -70.5, 23]) cube([13, 3, 19], center = true);  // stem in cutout
}
module ghost_fuse() {
    // ASSUMED inline fuse holder barrel dia 12 along x in the tunnel.
    translate([80, -40, 16]) rotate([0, 90, 0])
        cylinder(h = 22, d = 12, center = true);
}

// ---- assembly (printed in place + ghosts) --------------------------------
module assembly() {
    color("SteelBlue") chassis_rear();
    color("CornflowerBlue") chassis_front();
    color("Orange") { splice_side_left(); splice_side_right(); splice_center(); }
    color("SteelBlue") buck_mount();
    color("SteelBlue") battery_retainer();
    color("SteelBlue") switch_fuse_mount();
    color("Gold") pi_zero_adapter();
    color("Gold") {
        translate([axle_x, 49, shaft_z + 5]) motor_strap_left();
        translate([axle_x, -49, shaft_z + 5]) motor_strap_right();
    }
    color("Gold") {
        translate([-79, 61, plate_t]) cable_clip();
        translate([-79, -61, plate_t]) cable_clip();
        translate([54, 62, plate_t]) cable_clip();
    }
    /* caster_shim not shown installed: print 0-1 and fit only if the
       bought caster drop exceeds 18.5 mm. */
    color("Gray", 0.55) {
        ghost_pi_zero(); ghost_battery(); ghost_caster();
        ghost_tb6612(); ghost_buck(); ghost_switch(); ghost_fuse();
        for (side = [-1, 1]) { ghost_motor(side); ghost_wheel(side); }
    }
}

// ---- part dispatch --------------------------------------------------------
if      (part == "chassis_rear")       chassis_rear();
else if (part == "chassis_front")      chassis_front();
else if (part == "splice_side_left")   splice_side_left();
else if (part == "splice_side_right")  splice_side_right();
else if (part == "splice_center")      splice_center();
else if (part == "buck_mount")         buck_mount();
else if (part == "battery_retainer")   battery_retainer();
else if (part == "switch_fuse_mount")  switch_fuse_mount();
else if (part == "pi_zero_adapter")    pi_zero_adapter();
else if (part == "motor_strap_left")   motor_strap_left();
else if (part == "motor_strap_right")  motor_strap_right();
else if (part == "caster_shim")        caster_shim();
else if (part == "cable_clip")         cable_clip();
else if (part == "ghost_pi_zero")      ghost_pi_zero();
else if (part == "ghost_motor_left")   ghost_motor(+1);
else if (part == "ghost_motor_right")  ghost_motor(-1);
else if (part == "ghost_wheel_left")   ghost_wheel(+1);
else if (part == "ghost_wheel_right")  ghost_wheel(-1);
else if (part == "ghost_battery")      ghost_battery();
else if (part == "ghost_caster")       ghost_caster();
else if (part == "ghost_tb6612")       ghost_tb6612();
else if (part == "ghost_buck")         ghost_buck();
else if (part == "ghost_switch")       ghost_switch();
else if (part == "ghost_fuse")         ghost_fuse();
else if (part == "assembly")           assembly();
else echo(str("unknown part: ", part));
