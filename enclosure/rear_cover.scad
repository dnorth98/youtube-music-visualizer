// ============================================================================
// Part 5: Flush Rear Cover with Stand-Offs & Cable Channel (05_rear_cover.stl)
//
// Assembly coordinates span Z = 46.7 .. 49.2 mm (plate) and standoffs inward
// to Z = 20.7 mm. For printing, rear_cover_print() rotates 180 deg around Y so
// the outer rear surface sits flat on Z = 0 with zero overhangs.
// ============================================================================

include <config.scad>
use <common.scad>

module rear_cover_assembly() {
    difference() {
        union() {
            // 1. Main flush rear cover plate (216.0 x 216.0 x 2.5 mm)
            translate([0, 0, z_cover_in])
                linear_extrude(height = cover_t)
                    rounded_rect_2d(cover_w, cover_h, cover_r);

            // 2. Local inward reinforcement rib behind the recessed USB-C cable trough
            //    (keeps >= 2.3 mm solid backing behind the 2.2 mm deep exterior trough)
            translate([usbc_x, -34.0, z_cover_in - 2.0])
                linear_extrude(height = 2.05)
                    rounded_rect_2d(cable_channel_w + 8.0, 148.0, 3.0);

            // 3. 7 Tubular M3 standoffs growing inward from cover to LED panel back
            for (pos = panel_standoff_positions) {
                translate([pos[0], pos[1], z_panel_back])
                    cylinder(d = standoff_od, h = rear_cavity_d + 0.05, $fn = 32);
            }

            // 4. Switch hold-down posts: when the cover closes, each post drops into a
            //    side-button cradle and stops 0.3 mm above the tactile switch, so the
            //    switch can't lift out of its pocket. No glue.
            mirror([1, 0, 0]) for (y = side_btn_ys)
                translate([sw_body_back_x + 0.5, y - 2.0, side_btn_z + sw_body_w / 2 + 0.3])
                    cube([sw_body_front_x - sw_body_back_x - 0.7, 4.0,
                          z_cover_in - (side_btn_z + sw_body_w / 2 + 0.3) + 0.05]);
        }

        // --- CUTOUTS ---

        // A. 7 Standoff deep M3 counterbores + 45-deg taper + clearance bore
        //    (Zero overhangs when printed upside-down: wide bore at outer face!)
        z_taper_top = z_cover_out - standoff_cbore_depth; // ~29.7 mm
        taper_h     = (m3_cbore_d - m3_clear_d) / 2;      // 1.9 mm (45 deg)
        z_taper_bot = z_taper_top - taper_h;              // ~27.8 mm

        for (pos = panel_standoff_positions) {
            // Outer deep counterbore for M3x12 SHCS head + Allen key
            translate([pos[0], pos[1], z_taper_top])
                cylinder(d = m3_cbore_d, h = standoff_cbore_depth + 0.2, $fn = 28);
            // 45-deg self-supporting taper
            translate([pos[0], pos[1], z_taper_bot])
                cylinder(d1 = m3_clear_d, d2 = m3_cbore_d, h = taper_h + 0.02, $fn = 28);
            // Inner M3 clearance shaft down to panel back
            translate([pos[0], pos[1], z_panel_back - 0.2])
                cylinder(d = m3_clear_d, h = (z_taper_bot - z_panel_back) + 0.25, $fn = 24);
        }

        // B. 4 Outer corner M3 clearance holes + crisp 0.5 mm chamfer
        for (pos = corner_boss_positions) {
            translate([pos[0], pos[1], z_cover_in - 0.2])
                cylinder(d = m3_clear_d, h = cover_t + 0.4, $fn = 24);
            translate([pos[0], pos[1], z_cover_out - 0.5])
                cylinder(d1 = m3_clear_d, d2 = m3_clear_d + 1.0, h = 0.6, $fn = 24);
        }

        // C. UGREEN 90-deg USB-C vertical stadium cutout through plate & rib
        translate([usbc_x, usbc_y, z_cover_in - 2.2])
            linear_extrude(height = cover_t + 2.5)
                stadium_2d(usbc_cutout_w, usbc_cutout_h);

        // D. Recessed vertical rear cable trough from USB-C port down to bottom edge
        //    Includes 45-deg side chamfers for clean cable seating and printability
        translate([usbc_x, (usbc_y - 110.0) / 2, z_cover_out - cable_channel_d])
            linear_extrude(height = cable_channel_d + 0.2)
                rounded_rect_2d(cable_channel_w, (usbc_y + 110.0), 3.0);
        translate([usbc_x, (usbc_y - 110.0) / 2, 0])
            rect_taper_3d(
                cable_channel_w, (usbc_y + 110.0), 3.0, z_cover_out - 1.0,
                cable_channel_w + 2.0, (usbc_y + 110.0) + 2.0, 3.5, z_cover_out + 0.05
            );

        // F. RST & BOOT paperclip pinholes with outer funnel chamfer
        for (pos = [rst_pos, boot_pos]) {
            translate([pos[0], pos[1], z_cover_in - 0.2])
                cylinder(d = pinhole_d, h = cover_t + 0.4, $fn = 20);
            translate([pos[0], pos[1], z_cover_out - 0.7])
                cylinder(d1 = pinhole_d, d2 = pinhole_d + 1.4, h = 0.8, $fn = 20);
        }

        // G. Braun-style horizontal ventilation slots (clear of all standoffs & I75W)
        //    Upper-left exhaust vents
        for (vy = [68.0, 74.0, 80.0, 86.0]) {
            translate([40.0, vy, z_cover_in - 0.2])
                linear_extrude(height = cover_t + 0.4)
                    stadium_2d(46.0, 2.2);
        }
        //    Lower-left intake vents
        for (vy = [-86.0, -80.0, -74.0]) {
            translate([40.0, vy, z_cover_in - 0.2])
                linear_extrude(height = cover_t + 0.4)
                    stadium_2d(46.0, 2.2);
        }
    }

    // Subtle snap-in cable retention nubs along the vertical trough walls
    // Kept >= 0.15 mm recessed from z_cover_out so outer print face stays flat at Z=0
    for (ny = [-32.0, -82.0]) {
        for (sx = [-1, 1]) {
            translate([usbc_x + sx * (cable_channel_w / 2 - 0.35), ny, z_cover_out - 0.90])
                sphere(r = 0.65, $fn = 16);
        }
    }
}

module rear_cover_print() {
    translate([0, 0, z_cover_out])
        rotate([0, 180, 0])
            rear_cover_assembly();
}

rear_cover_print();
