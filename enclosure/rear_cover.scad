// ============================================================================
// Part 5: Flush Rear Cover with Slotted Standoffs & USB-C Pocket (05_rear_cover.stl)
//
// Assembly coordinates span Z = 46.7 .. 49.2 mm (matching already-printed
// 01_main_shell.stl rear rabbet) with standoffs reaching Z = 20.7 mm (26.0 mm).
// Printed outside-face-down via rotate([0, 180, 0]) -> Z_print = 0.
// ============================================================================

include <config.scad>
use <common.scad>

// NOTE: Already-printed 01_main_shell.stl has z_cover_in = 46.7, z_cover_out = 49.2,
//       z_panel_back = 20.7. Keep cover plate anchored at 46.7..49.2 so it sits flush
//       in the already-printed shell's rear rabbet!
cover_z_in  = 46.7;
cover_z_out = cover_z_in + cover_t; // 49.2
standoff_z0 = z_panel_back;         // 21.2 (25.5 mm standoff -> flush front & rear)
standoff_len = cover_z_in - standoff_z0; // 25.5 mm

module rear_cover_assembly() {
    difference() {
        union() {
            // 1. Main flush rear cover plate (216.0 x 216.0 x 2.5 mm)
            translate([0, 0, cover_z_in])
                linear_extrude(height = cover_t)
                    rounded_rect_2d(cover_w, cover_h, cover_r);

            // 2. Inward reinforcement rib behind the lower cable trough ONLY
            //    (stops at y = +15.0, strictly BELOW the 16.5 x 24.0 mm USB-C plug pocket)
            translate([usbc_x, -46.5, cover_z_in - 2.0])
                linear_extrude(height = 2.05)
                    rounded_rect_2d(cable_channel_w + 8.0, 123.0, 3.0);

            // 3. 7 Slotted tubular M3 standoffs matching the non-square panel inserts
            for (spec = panel_standoff_specs) {
                sx = spec[0]; sy = spec[1]; sw = spec[2]; sh = spec[3];
                translate([sx, sy, standoff_z0])
                    linear_extrude(height = standoff_len + 0.05)
                        stadium_2d(sw + 6.4, sh + 6.4);
            }

            // 4. Switch hold-down posts for the side A/B 6x6 switches
            mirror([1, 0, 0]) for (y = side_btn_ys)
                translate([sw_body_back_x + 0.5, y - 2.0, side_btn_z + sw_body_w / 2 + 0.3])
                    cube([sw_body_front_x - sw_body_back_x - 0.7, 4.0,
                          cover_z_in - (side_btn_z + sw_body_w / 2 + 0.3) + 0.05]);
        }

        // --- CUTOUTS ---

        // A. 7 Slotted M3 counterbores + 45-deg taper + slotted clearance shaft
        z_taper_top = cover_z_out - standoff_cbore_depth; // 29.7 mm
        taper_h     = 1.7;                                // (7.4 - 4.0) / 2 -> 45 deg
        z_taper_bot = z_taper_top - taper_h;              // 28.0 mm

        for (spec = panel_standoff_specs) {
            sx = spec[0]; sy = spec[1]; sw = spec[2]; sh = spec[3];
            // Deep slotted counterbore for M3x12 SHCS head + hex driver
            translate([sx, sy, z_taper_top])
                linear_extrude(height = standoff_cbore_depth + 0.2)
                    stadium_2d(sw + 3.4, sh + 3.4);
            // 45-deg self-supporting slotted taper
            hull() {
                translate([sx, sy, z_taper_bot])
                    linear_extrude(height = 0.02)
                        stadium_2d(sw, sh);
                translate([sx, sy, z_taper_top])
                    linear_extrude(height = 0.02)
                        stadium_2d(sw + 3.4, sh + 3.4);
            }
            // Inner M3 slotted clearance shaft down to panel back
            translate([sx, sy, standoff_z0 - 0.2])
                linear_extrude(height = (z_taper_bot - standoff_z0) + 0.25)
                    stadium_2d(sw, sh);
        }

        // B. 4 Outer corner M3 clearance holes + crisp 0.5 mm chamfer
        for (pos = corner_boss_positions) {
            translate([pos[0], pos[1], cover_z_in - 0.2])
                cylinder(d = m3_clear_d, h = cover_t + 0.4, $fn = 24);
            translate([pos[0], pos[1], cover_z_out - 0.5])
                cylinder(d1 = m3_clear_d, d2 = m3_clear_d + 1.0, h = 0.6, $fn = 24);
        }

        // C. Enlarged recessed USB-C plug pocket (16.5 x 24.0 mm) + 1.2 mm 45-deg outer flare
        //    Allows chunky USB-C cable overmolds to seat flush onto the UGREEN face!
        translate([usbc_x, usbc_y, cover_z_in - 0.2])
            linear_extrude(height = cover_t + 0.4)
                stadium_2d(usbc_cutout_w, usbc_cutout_h);
        hull() {
            translate([usbc_x, usbc_y, cover_z_out - 1.2])
                linear_extrude(height = 0.02)
                    stadium_2d(usbc_cutout_w, usbc_cutout_h);
            translate([usbc_x, usbc_y, cover_z_out + 0.05])
                linear_extrude(height = 0.02)
                    stadium_2d(usbc_cutout_w + 2.5, usbc_cutout_h + 2.5);
        }

        // D. Recessed vertical rear cable trough from plug pocket down to bottom edge
        translate([usbc_x, (usbc_y - 110.0) / 2, cover_z_out - cable_channel_d])
            linear_extrude(height = cable_channel_d + 0.2)
                rounded_rect_2d(cable_channel_w, (usbc_y + 110.0), 3.0);
        translate([usbc_x, (usbc_y - 110.0) / 2, 0])
            rect_taper_3d(
                cable_channel_w, (usbc_y + 110.0), 3.0, cover_z_out - 1.0,
                cable_channel_w + 2.0, (usbc_y + 110.0) + 2.0, 3.5, cover_z_out + 0.05
            );

        // F. RST & BOOT paperclip pinholes with outer funnel chamfer
        for (pos = [rst_pos, boot_pos]) {
            translate([pos[0], pos[1], cover_z_in - 0.2])
                cylinder(d = pinhole_d, h = cover_t + 0.4, $fn = 20);
            translate([pos[0], pos[1], cover_z_out - 0.7])
                cylinder(d1 = pinhole_d, d2 = pinhole_d + 1.4, h = 0.8, $fn = 20);
        }

        // F2. Debossed "R" (RST) & "B" (BOOT) labels above each pinhole (reads left-to-right from rear)
        for (lbl = [["R", rst_pos], ["B", boot_pos]]) {
            translate([lbl[1][0], lbl[1][1] + 4.8, cover_z_out - 0.45])
                linear_extrude(height = 0.55)
                    text(lbl[0], size = 3.8, font = "Arial:style=Bold",
                         halign = "center", valign = "center", $fn = 24);
        }

        // G. Braun-style horizontal ventilation slots (clear of all standoffs & I75W)
        for (vy = [68.0, 74.0, 80.0, 86.0]) {
            translate([40.0, vy, cover_z_in - 0.2])
                linear_extrude(height = cover_t + 0.4)
                    stadium_2d(46.0, 2.2);
        }
        for (vy = [-86.0, -80.0, -74.0]) {
            translate([40.0, vy, cover_z_in - 0.2])
                linear_extrude(height = cover_t + 0.4)
                    stadium_2d(46.0, 2.2);
        }
    }

    // Subtle snap-in cable retention nubs along the vertical trough walls
    for (ny = [-32.0, -82.0]) {
        for (sx = [-1, 1]) {
            translate([usbc_x + sx * (cable_channel_w / 2 - 0.35), ny, cover_z_out - 0.90])
                sphere(r = 0.65, $fn = 16);
        }
    }
}

module rear_cover_print() {
    translate([0, 0, cover_z_out])
        rotate([0, 180, 0])
            rear_cover_assembly();
}

rear_cover_print();
