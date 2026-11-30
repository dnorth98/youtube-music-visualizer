// ============================================================================
// Part 8: USB-C Adapter Support Kit (08_usb_support_kit.stl) — GLUE-FREE
// A short column that sits on the LED panel's PCB directly under the UGREEN
// right-angle adapter's elbow. When a cable is pushed in from the back, the
// load goes through this column into the (clamped) panel instead of levering
// the Interstate 75 W's USB-C socket and HUB75 header.
// The elbow sits in a shallow cradle on top; the column is trapped between the
// adapter and the panel.
// Kit: three heights (gap measured at 11.5 mm). Pick the one that slides under
// the elbow with light friction. ID notches on the base edge:
//   1 notch = 11.0 mm, 2 notches = 11.5 mm, 3 notches = 12.0 mm
// Print orientation: base down, cradle up (no supports).
// ============================================================================

include <config.scad>
use <common.scad>

usb_gap_nominal = 11.5;               // Panel PCB -> underside of adapter elbow (measured)
usb_support_heights = [11.0, 11.5, 12.0];

usb_body_x      = 6.0;                // Adapter body (vertical part) cross-section
usb_body_y      = 12.0;
cradle_clear    = 0.3;                // Per side
cradle_depth    = 1.2;
cradle_wall     = 1.2;
base_x          = 8.0;                // Footprint on the panel PCB (stays on the clear area)
base_y          = 13.0;

module usb_support(h = usb_gap_nominal, notches = 2) {
    top_x = usb_body_x + 2 * (cradle_clear + cradle_wall); // 9.0
    top_y = usb_body_y + 2 * (cradle_clear + cradle_wall); // 15.0
    difference() {
        // Gentle taper from footprint to cradle (well under 45 deg)
        rect_taper_3d(base_x, base_y, 1.0, 0,
                      top_x, top_y, 1.2, h + cradle_depth);
        // Cradle pocket for the elbow; the floor sits at height h
        translate([0, 0, h])
            linear_extrude(height = cradle_depth + 0.1)
                rounded_rect_2d(usb_body_x + 2 * cradle_clear, usb_body_y + 2 * cradle_clear, 1.0);
        // Height ID notches on one long edge of the base
        for (i = [0 : notches - 1])
            translate([base_x / 2 - 0.5, -base_y / 2 + 2.0 + i * 2.0, -0.1])
                cube([1.0, 0.8, 1.2]);
    }
}

module usb_support_kit() {
    for (i = [0 : len(usb_support_heights) - 1])
        translate([(i - 1) * 13.0, 0, 0])
            usb_support(usb_support_heights[i], i + 1);
}

usb_support_kit();
