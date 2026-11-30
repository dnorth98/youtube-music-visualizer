// ============================================================================
// Part 6: Side A/B Button Caps (06_button_caps_kit.stl)
// Each cap slides through the right side wall and presses an external 6x6 mm
// tactile switch held in the shell's inner cradle. The flange stays inside the
// wall so the cap can't fall out. A = 1 tactile dot, B = 2 dots.
// Kit = 2 x A + 2 x B (one spare of each).
// Print orientation: flange down, matte charcoal PLA, 0.12 mm layers.
// ============================================================================

include <config.scad>

module side_button_cap(dots = 1) {
    shaft_len = (side_wall_out_x - side_wall_in_x) + side_cap_proud; // 10.5 mm
    edge_r    = 1.0;
    union() {
        // Inner flange (presses the switch plunger)
        cylinder(d = side_cap_flange_d, h = side_cap_flange_t, $fn = 40);
        // Shaft through the wall, with a softly rounded outer edge
        hull() {
            translate([0, 0, side_cap_flange_t - 0.01])
                cylinder(d = side_cap_shaft_d, h = shaft_len - edge_r, $fn = 40);
            translate([0, 0, side_cap_flange_t + shaft_len - edge_r])
                rotate_extrude($fn = 40)
                    translate([side_cap_shaft_d / 2 - edge_r, 0]) circle(r = edge_r, $fn = 20);
        }
        // Tactile ID dots on the finger face
        top = side_cap_flange_t + shaft_len;
        if (dots == 1) {
            translate([0, 0, top - 0.05]) cylinder(d = 1.0, h = 0.35, $fn = 16);
        } else {
            for (dx = [-0.9, 0.9])
                translate([dx, 0, top - 0.05]) cylinder(d = 0.9, h = 0.35, $fn = 16);
        }
    }
}

module button_caps_kit() {
    for (i = [0 : 1]) {
        translate([i * 10.0,  5.0, 0]) side_button_cap(1); // A
        translate([i * 10.0, -5.0, 0]) side_button_cap(2); // B
    }
}

button_caps_kit();
