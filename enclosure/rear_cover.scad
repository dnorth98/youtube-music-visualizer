// ============================================================================
// Part 5: Flush Rear Cover with Clamp Stays & Snug Flush USB-C Opening (05_rear_cover.stl)
//
// Assembly coordinates span Z = 46.7 .. 49.2 mm (matching already-printed
// 01_main_shell.stl rear rabbet) with 7 solid full-depth clamp stays reaching
// Z = 21.2 mm (25.5 mm tall) onto the LED panel's outer black plastic frame.
// Printed outside-face-down via rotate([0, 180, 0]) -> Z_print = 0.
// ============================================================================

include <config.scad>
use <common.scad>

// NOTE: Already-printed 01_main_shell.stl has z_cover_in = 46.7, z_cover_out = 49.2,
//       z_panel_back = 21.2. Keep cover plate anchored at 46.7..49.2 so it sits flush
//       in the already-printed shell's rear rabbet!
cover_z_in   = 46.7;
cover_z_out  = cover_z_in + cover_t; // 49.2
standoff_z0  = z_panel_back;         // 21.2 (25.5 mm stay -> flush front & rear)
standoff_len = cover_z_in - standoff_z0; // 25.5 mm

module rear_cover_assembly() {
    trough_top_y = usbc_y - 5.0; // Starts cleanly at bottom edge of USB-C port (+24.2 mm)
    trough_bot_y = -110.0;
    trough_h     = trough_top_y - trough_bot_y;
    trough_cy    = (trough_top_y + trough_bot_y) / 2;

    difference() {
        union() {
            // 1. Main flush rear cover plate (216.0 x 216.0 x 2.5 mm)
            translate([0, 0, cover_z_in])
                linear_extrude(height = cover_t)
                    rounded_rect_2d(cover_w, cover_h, cover_r);

            // 2. Inward reinforcement rib behind the lower cable trough ONLY
            //    Stops at y = +18.0 (strictly below the USB-C oval opening at +22.1 mm)
            translate([usbc_x, -45.0, cover_z_in - 2.0])
                linear_extrude(height = 2.05)
                    rounded_rect_2d(cable_channel_w + 8.0, 126.0, 3.0);

            // 3. 7 solid flat clamp stays resting squarely on the LED panel perimeter frame
            //    (zero screw holes -> zero alignment sensitivity)
            for (pos = panel_clamp_positions) {
                translate([pos[0], pos[1], standoff_z0])
                    linear_extrude(height = standoff_len + 0.05)
                        rounded_rect_2d(panel_clamp_size, panel_clamp_size, panel_clamp_r);
            }

            // 4. Switch hold-down posts for the side A/B 6x6 switches
            mirror([1, 0, 0]) for (y = side_btn_ys)
                translate([sw_body_back_x + 0.5, y - 2.0, side_btn_z + sw_body_w / 2 + 0.3])
                    cube([sw_body_front_x - sw_body_back_x - 0.7, 4.0,
                          cover_z_in - (side_btn_z + sw_body_w / 2 + 0.3) + 0.05]);
        }

        // --- CUTOUTS ---

        // B. 4 Outer corner M3 clearance holes + crisp 0.5 mm chamfer
        for (pos = corner_boss_positions) {
            translate([pos[0], pos[1], cover_z_in - 0.2])
                cylinder(d = m3_clear_d, h = cover_t + 0.4, $fn = 24);
            translate([pos[0], pos[1], cover_z_out - 0.5])
                cylinder(d1 = m3_clear_d, d2 = m3_clear_d + 1.0, h = 0.6, $fn = 24);
        }

        // C. Snug flush USB-C oval (8.2 x 14.2 mm) around UGREEN barrel + 1.0 mm 45-deg outer bevel
        translate([usbc_x, usbc_y, cover_z_in - 0.2])
            linear_extrude(height = cover_t + 0.4)
                stadium_2d(usbc_port_w, usbc_port_h);
        hull() {
            translate([usbc_x, usbc_y, cover_z_out - 1.0])
                linear_extrude(height = 0.02)
                    stadium_2d(usbc_port_w, usbc_port_h);
            translate([usbc_x, usbc_y, cover_z_out + 0.05])
                linear_extrude(height = 0.02)
                    stadium_2d(usbc_port_w + 2.0, usbc_port_h + 2.0);
        }

        // D. Recessed vertical rear cable trough starting below USB-C port down to bottom edge
        translate([usbc_x, trough_cy, cover_z_out - cable_channel_d])
            linear_extrude(height = cable_channel_d + 0.2)
                rounded_rect_2d(cable_channel_w, trough_h, 3.0);
        translate([usbc_x, trough_cy, 0])
            rect_taper_3d(
                cable_channel_w, trough_h, 3.0, cover_z_out - 1.0,
                cable_channel_w + 2.0, trough_h + 2.0, 3.5, cover_z_out + 0.05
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

        // G. Braun-style horizontal ventilation slots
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
