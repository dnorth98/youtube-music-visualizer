// ============================================================================
// Assembly Guide Illustration Views (not a printable part)
// CLI: -D mode=1 (buttons) | 2 (switches) | 3 (mic) | 4 (front_stack) | 5 (rear_assembly)
// ============================================================================

include <config.scad>
use <common.scad>
use <main_shell.scad>
use <accent_ring.scad>
use <pixel_grid.scad>
use <diffuser_panel.scad>
use <rear_cover.scad>
use <button_caps.scad>
use <mic_carrier.scad>
use <usb_support.scad>

mode = 1;

module arrow_3d(len = 8.0, d = 1.0) {
    cylinder(d = d, h = len - 2.2, $fn = 16);
    translate([0, 0, len - 2.2])
        cylinder(d1 = d * 2.1, d2 = 0.01, h = 2.2, $fn = 16);
}

module switch_6x6() {
    // Switch centered at origin; plunger faces -X (side wall)
    color([0.14, 0.14, 0.16])
        cube([sw_body_h, sw_body_w, sw_body_w], center = true);
    color([0.05, 0.05, 0.05])
        translate([-sw_body_h / 2, 0, 0])
            rotate([0, -90, 0])
                cylinder(d = sw_plunger_d, h = sw_plunger_h, $fn = 20);
    // Two silver through-hole legs stacked vertically along Z (front-to-back)
    color([0.82, 0.84, 0.88])
        for (dz = [-2.5, 2.5])
            translate([sw_body_h / 2 + 2.0, 0, dz])
                cube([4.0, 0.6, 0.6], center = true);
}

module shell_cradle_cutaway() {
    color([0.92, 0.90, 0.85])
        intersection() {
            main_shell();
            translate([-118, 43, 21])
                cube([28, 38, 28]);
        }
}

if (mode == 1) {
    // mode 1: 1-piece compliant snap-fit button pushed straight in from OUTSIDE
    shell_cradle_cutaway();

    // Upper (A): pushing inward from outside (teardrop spine UP / toward rear cover)
    yA = side_btn_ys[0];
    mirror([1, 0, 0])
        color([0.22, 0.23, 0.26])
            translate([side_wall_in_x + 12.0, yA, side_btn_z])
                side_button_snap(1);
    color([0.88, 0.42, 0.18])
        translate([-128.0, yA, side_btn_z])
            rotate([0, 90, 0]) arrow_3d(5.0, 0.85);

    // Lower (B): clicked open and locked behind inner wall
    yB = side_btn_ys[1];
    mirror([1, 0, 0])
        color([0.22, 0.23, 0.26])
            translate([side_wall_in_x, yB, side_btn_z])
                side_button_snap(2);

} else if (mode == 2) {
    // mode 2: 6x6 tactile switch installation & vertical leg orientation
    shell_cradle_cutaway();

    mirror([1, 0, 0])
        for (i = [0 : 1]) {
            color([0.22, 0.23, 0.26])
                translate([side_wall_in_x, side_btn_ys[i], side_btn_z])
                    side_button_snap(i == 0 ? 1 : 2);
        }

    sw_cx = -(sw_body_back_x + sw_body_h / 2); // -100.7
    // Upper cradle (A): switch dropping straight down (-Z) with legs stacked vertically
    translate([sw_cx, side_btn_ys[0], side_btn_z + 13.5])
        switch_6x6();
    color([0.20, 0.55, 0.85])
        translate([sw_cx, side_btn_ys[0], side_btn_z + 9.2])
            rotate([0, 180, 0])
                arrow_3d(5.5, 0.9);

    // Lower cradle (B): switch seated cleanly in pocket, legs out the back slot
    translate([sw_cx, side_btn_ys[1], side_btn_z])
        switch_6x6();

} else if (mode == 3) {
    // mode 3: MAX9814 mic carrier sliding down into chin slot before LED panel
    color([0.92, 0.90, 0.85])
        intersection() {
            main_shell();
            translate([-100, -126, -1])
                cube([48, 46, 26]);
        }

    translate([0, 22.0, 0]) {
        color([0.24, 0.25, 0.28])
            mic_carrier_assembly();
        color([0.12, 0.30, 0.68])
            translate([mic_pcb_cx, mic_grille_y, mic_tray_z0 - mic_pcb_t / 2])
                cube([mic_pcb_w, mic_pcb_h, mic_pcb_t], center = true);
        color([0.75, 0.77, 0.80])
            translate([mic_grille_x, mic_grille_y, mic_tray_z0 - mic_pcb_t - 4.5])
                cylinder(d = 9.7, h = 4.5, $fn = 24);
    }
    color([0.88, 0.42, 0.18])
        translate([mic_grille_x, mic_grille_y + 12.0, mic_tray_z0 + 4.5])
            rotate([90, 0, 0])
                arrow_3d(10.0, 1.1);

} else if (mode == 4) {
    // mode 4: True front-loading snap-in order (no shell reprint!):
    //   1. LED panel goes in from the BACK (+Z)
    //   2. Pixel grid, diffuser, and snap-in orange frame go in from the FRONT (-Z)
    color([0.92, 0.90, 0.85])
        main_shell();

    // Panel descending from the BACK (+Z)
    color([0.18, 0.20, 0.24])
        translate([0, 0, 56])
            linear_extrude(height = panel_d)
                square([panel_w, panel_h], center = true);
    color([0.85, 0.68, 0.22]) {
        for (pos = panel_standoff_positions)
            translate([pos[0], pos[1], 56 + panel_d - 2.0])
                cylinder(d = 5.5, h = 2.2, $fn = 20);
        translate([-insert_pitch_x, insert_pitch_y, 56 + panel_d - 2.0])
            cylinder(d = 5.5, h = 2.2, $fn = 20);
    }

    // Pixel grid, diffuser, and front-loading snap-in accent frame from the FRONT (-Z)
    color([0.12, 0.12, 0.14])
        translate([0, 0, -28])
            pixel_grid();

    color([0.98, 0.98, 0.97, 0.82])
        translate([0, 0, -56])
            diffuser_panel(diffuser_t);

    color([0.85, 0.35, 0.15])
        translate([0, 0, -86])
            accent_ring();

} else if (mode == 5) {
    // mode 5: Seated panel + I75W + USB support + switches; rear cover lifted +48 mm
    color([0.92, 0.90, 0.85]) main_shell();
    color([0.85, 0.35, 0.15]) accent_ring();
    color([0.24, 0.25, 0.28]) mic_carrier_assembly();

    color([0.16, 0.17, 0.20])
        translate([0, 0, z_panel_front])
            linear_extrude(height = panel_d)
                square([panel_w, panel_h], center = true);
    color([0.85, 0.68, 0.22]) {
        for (pos = panel_standoff_positions)
            translate([pos[0], pos[1], z_panel_back - 2.5])
                cylinder(d = 5.5, h = 2.7, $fn = 20);
        translate([-insert_pitch_x, insert_pitch_y, z_panel_back - 2.5])
            cylinder(d = 5.5, h = 2.7, $fn = 20);
    }

    // Interstate 75 W at rear top-left (-X, +Y) + UGREEN USB-C + USB support column
    color([0.10, 0.12, 0.14])
        translate([-59.1, 53.85, z_panel_back + 11.5])
            cube([36.0, 64.3, 1.6], center = true);
    color([0.42, 0.45, 0.54]) {
        translate([usbc_x, usbc_y, z_panel_back + 11.5])
            linear_extrude(height = 14.5) stadium_2d(6.2, 12.2);
        translate([(-41.1 + usbc_x) / 2, usbc_y, z_panel_back + 14.5])
            cube([abs(-41.1 - usbc_x) + 4.0, 10.0, 6.0], center = true);
    }
    color([0.88, 0.42, 0.18])
        translate([usbc_x, usbc_y, z_panel_back])
            usb_support(11.5, 2);

    // Side switches + snap-fit buttons seated
    mirror([1, 0, 0])
        for (i = [0 : 1]) {
            color([0.22, 0.23, 0.26])
                translate([side_wall_in_x, side_btn_ys[i], side_btn_z])
                    side_button_snap(i == 0 ? 1 : 2);
        }
    for (y = side_btn_ys)
        translate([-(sw_body_back_x + sw_body_h / 2), y, side_btn_z])
            switch_6x6();

    // Rear cover lifted +58 mm showing hold-down posts + 7 standoffs
    color([0.80, 0.78, 0.75, 0.72])
        translate([0, 0, 58.0])
            rear_cover_assembly();
}
