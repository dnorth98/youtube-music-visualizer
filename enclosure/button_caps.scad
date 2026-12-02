// ============================================================================
// Part 6: Side A/B Button Caps — 1-Piece Compliant Snap-Fit (06_button_caps_kit.stl)
//
// Zero-reprint, zero-glue replacement for already-printed 01_main_shell.stl:
//   - Pushes straight in from the OUTSIDE of the case (teardrop ridge UP /
//     toward the rear cover) until the split spring barbs click open behind
//     the 9.0 mm inner wall.
//   - Disassembly: remove rear cover + switch, pinch barb tips together
//     with tweezers, and slide the button straight back out the outside.
//   - Prints flat on its side (Z_print = 0) so perimeter loops run continuously
//     along both spring arms — zero supports, zero weak layer lines.
//
// Kit includes 6 buttons:
//   - Tight      (shaft_d = 5.20 mm, barb_w = 6.60 mm): Front row (2 x A, 2 x B)
//                0.15 mm/side precision glide in Ø5.50 mm bore + outer bearing collar
//   - Ultra-Snug (shaft_d = 5.32 mm, barb_w = 6.75 mm): Back row  (1 x A, 1 x B)
//                0.09 mm/side zero-wiggle fit if holes printed slightly loose
// ============================================================================

include <config.scad>

snap_shaft_d_default = 5.20; // Default 0.15 mm/side glide clearance in Ø5.50 mm bore
snap_spine_z    = 3.65;      // Anti-rotation teardrop apex (< 3.89 mm shell bore)
snap_flat_z     = -2.42;     // Clean flat chord (~1.9 mm wide) for bed adhesion without gaps
snap_slot_w     = 1.80;      // Central compliant split slot (Y = +-0.90 mm)
snap_arm_out_y  = 2.38;      // Outer Y of spring arms in flex zone -> 1.48 mm arm width
snap_arm_len    = 7.5;       // X = -1.0 .. +6.5 (leaves X = +6.5..+9.0 as full bearing collar)
snap_barb_z_top = 0.85;      // Upper Z of hook barb ear (fits Ø5.50 bore when pinched)

// Assembly-oriented module:
//   X = 0      : inner wall face (X = 105.0 pre-mirror)
//   X = -1.0   : flat inner nose (0.20 mm clearance to X = 103.8 switch plunger)
//   X = +10.5  : outer rounded finger dome (1.50 mm proud of X = 114.0 wall)
//   Y          : flex/barb axis (pocket width)
//   +Z         : UP toward rear cover (teardrop anti-rotation ridge)
module side_button_snap(dots = 1, barb_w = 6.60, shaft_d = snap_shaft_d_default) {
    out_x  = (side_wall_out_x - side_wall_in_x) + side_cap_proud; // 10.5 mm
    in_x   = 1.0;                                                  // 1.0 mm inward reach
    edge_r = 1.0;
    barb_y = barb_w / 2;

    difference() {
        union() {
            // 1. Main shaft + rounded outer dome (X = -in_x .. +out_x)
            hull() {
                translate([-in_x, 0, 0])
                    rotate([0, 90, 0])
                        cylinder(d = shaft_d, h = in_x + out_x - edge_r, $fn = 40);
                translate([out_x - edge_r, 0, 0])
                    rotate([0, 90, 0])
                        rotate_extrude($fn = 40)
                            translate([shaft_d / 2 - edge_r, 0])
                                circle(r = edge_r, $fn = 20);
            }

            // 2. Anti-rotation teardrop spine along +Z (stops inside outer wall at X=+8.5)
            translate([0, 0, 0])
                rotate([0, 90, 0])
                    linear_extrude(height = 8.5)
                        hull() {
                            circle(d = shaft_d, $fn = 36);
                            translate([-snap_spine_z + 0.25, 0])
                                circle(r = 0.25, $fn = 12);
                        }

            // 3. Snap-fit hook barbs at X = -1.0 .. 0.0 (45-deg underside for zero overhang)
            for (sy = [-1, 1]) {
                hull() {
                    // Base strip embedded on arm at Z = snap_flat_z .. snap_barb_z_top
                    translate([-in_x, sy * (snap_arm_out_y - 0.35), snap_flat_z])
                        cube([in_x, 0.1, snap_barb_z_top - snap_flat_z]);
                    // Catch shoulder at X = 0.0, Y = sy * barb_y, Z = -0.85 .. +0.85
                    translate([-0.08, sy * (barb_y - 0.08), -snap_barb_z_top])
                        cylinder(r = 0.08, h = 2 * snap_barb_z_top, $fn = 12);
                    // Lead-in ramp tip at X = -in_x, Y = sy * (snap_arm_out_y - 0.15)
                    translate([-in_x, sy * (snap_arm_out_y - 0.15), -snap_barb_z_top])
                        cube([0.1, 0.1, 2 * snap_barb_z_top]);
                }
            }

            // 4. Tactile ID pips on outer finger face (X = +out_x)
            if (dots == 1) {
                translate([out_x - 0.05, 0, 0])
                    rotate([0, 90, 0])
                        cylinder(d = 1.0, h = 0.35, $fn = 16);
            } else {
                for (dz = [-0.9, 0.9])
                    translate([out_x - 0.05, 0, dz])
                        rotate([0, 90, 0])
                            cylinder(d = 0.9, h = 0.35, $fn = 16);
            }
        }

        // Trim arm outer Y to +-2.38 mm along flex zone (X = +0.01 .. +6.5) so barbs
        // have crisp 90-deg catch shoulders at X = 0 while leaving X = +6.5..+9.0 as a
        // full-diameter bearing collar inside the outer shell wall.
        for (sy = [-1, 1]) {
            translate([0.01, sy > 0 ? snap_arm_out_y : -6.0, -5.0])
                cube([snap_arm_len - 1.01, 6.0 - snap_arm_out_y, 10.0]);
        }

        // Central compliant split slot (X = -1.2 .. +6.5) with rounded stress-relief root
        hull() {
            translate([-in_x - 0.2, 0, 0])
                cube([0.1, snap_slot_w, 12.0], center = true);
            translate([snap_arm_len - in_x, 0, 0])
                cylinder(d = snap_slot_w, h = 12.0, center = true, $fn = 24);
        }

        // Flat print-bed chord on bottom (Z < snap_flat_z)
        translate([-5.0, -6.0, -8.0])
            cube([20.0, 12.0, 8.0 + snap_flat_z]);
    }
}

module side_button_print(dots = 1, barb_w = 6.60, shaft_d = snap_shaft_d_default) {
    translate([0, 0, -snap_flat_z])
        side_button_snap(dots, barb_w, shaft_d);
}

module button_caps_kit() {
    // Front row (Y = +10): Tight 5.20 mm shaft / 6.60 mm snap width (2 x A, 2 x B)
    translate([-18.0,  10.0, 0]) side_button_print(1, 6.60, 5.20);
    translate([ -2.0,  10.0, 0]) side_button_print(1, 6.60, 5.20);
    translate([ 14.0,  10.0, 0]) side_button_print(2, 6.60, 5.20);
    translate([ 30.0,  10.0, 0]) side_button_print(2, 6.60, 5.20);

    // Back row (Y = -6): Ultra-Snug 5.32 mm shaft / 6.75 mm snap width (1 x A, 1 x B)
    translate([ -2.0,  -6.0, 0]) side_button_print(1, 6.75, 5.32);
    translate([ 14.0,  -6.0, 0]) side_button_print(2, 6.75, 5.32);
}

button_caps_kit();
