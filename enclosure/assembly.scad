// ============================================================================
// Full Neo-Retro Hi-Fi Assembly & Hardware Clearance Verification View
// CLI toggles:
//   -D explode=0|38
//   -D show_hardware=true|false
//   -D show_rear_cover=true|false
//   -D desk_pose=true|false   (tilted upright on desk vs print-bed orientation)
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

explode         = 0;
explode_buttons = 0;
show_hardware   = true;
show_rear_cover = true;
desk_pose       = true;

// Simplified accurate hardware mockup for clearance & alignment verification
module hardware_mockup() {
    // 1. Adafruit 192x192x12.8 mm HUB75 LED matrix panel
    color([0.16, 0.17, 0.19, 0.92])
        translate([0, 0, z_panel_front])
            linear_extrude(height = panel_d)
                square([panel_w, panel_h], center = true);

    // 2. 7+1 M3 brass inserts on rear of panel (true non-square layout)
    color([0.85, 0.68, 0.22]) {
        for (pos = panel_standoff_positions)
            translate([pos[0], pos[1], z_panel_back - 3.0])
                cylinder(d = 5.5, h = 3.2, $fn = 20);
        translate([-insert_pitch_x, insert_pitch_y, z_panel_back - 3.0])
            cylinder(d = 5.5, h = 3.2, $fn = 20);
    }

    // 3. Pimoroni Interstate 75 W (64.3 x 36.0 mm) at rear top-left (-X, +Y)
    //    PCB spans X = -77.1 .. -41.1 (center -59.1), Y = +21.7 .. +86.0 (center +53.85)
    color([0.10, 0.12, 0.14])
        translate([-59.1, 53.85, z_panel_back + 11.5])
            cube([36.0, 64.3, 1.6], center = true);

    //    HUB75 shroud underneath Interstate 75 W
    color([0.18, 0.18, 0.20])
        translate([-59.1, 53.85, z_panel_back + 5.75])
            cube([18.0, 26.0, 11.5], center = true);

    //    A & B tactile switches on I75W
    color([0.92, 0.88, 0.72])
        for (p = [btn_a_pos, btn_b_pos])
            translate([p[0], p[1], z_panel_back + 12.3])
                cube([3.8, 3.8, 2.2], center = true);

    //    RST & BOOT switches
    color([0.85, 0.85, 0.85])
        for (p = [rst_pos, boot_pos])
            translate([p[0], p[1], z_panel_back + 12.3])
                cube([3.5, 3.5, 2.0], center = true);

    // 4. UGREEN 90-deg USB-C adapter bridging from I75W edge to (usbc_x, usbc_y)
    color([0.42, 0.45, 0.54]) {
        // Vertical body: elbow underside 11.5 mm above the panel PCB, tip at 26 mm
        translate([usbc_x, usbc_y, z_panel_back + 11.5])
            linear_extrude(height = 14.5)
                stadium_2d(6.2, 12.2);
        translate([(-41.1 + usbc_x) / 2, usbc_y, z_panel_back + 14.5])
            cube([abs(-41.1 - usbc_x) + 4.0, 10.0, 6.0], center = true);
    }

    // 5. Adafruit MAX9814 breakout in its carrier: PCB back on the tray, capsule toward the grille
    color([0.12, 0.28, 0.65])
        translate([mic_pcb_cx, mic_grille_y, mic_tray_z0 - mic_pcb_t / 2])
            cube([mic_pcb_w, mic_pcb_h, mic_pcb_t], center = true);
    color([0.75, 0.76, 0.78])
        translate([mic_grille_x, mic_grille_y, mic_tray_z0 - mic_pcb_t - 4.5])
            cylinder(d = 9.7, h = 4.5, $fn = 24);
}

module assembled_scene() {
    // Part 8: USB-C adapter support column (on panel PCB, under the adapter elbow)
    color([0.20, 0.21, 0.23])
        translate([usbc_x, usbc_y, z_panel_back + explode * 0.4])
            usb_support(11.5, 2);
    // Part 7: Mic carrier
    color([0.20, 0.21, 0.23])
        mic_carrier_assembly();

    // Part 2: Burnt-orange accent frame (pulled forward in explode)
    color([0.82, 0.34, 0.15])
        translate([0, 0, -explode * 1.4])
            accent_ring();

    // Part 1: Matte warm off-white main shell
    color([0.91, 0.89, 0.85])
        main_shell();

    // Part 4: Matte-white diffuser sheet (loaded from the back, bears on shell lip)
    color([0.98, 0.98, 0.97, 0.55])
        translate([0, 0, z_diffuser_front - explode * 0.85])
            diffuser_panel(diffuser_t);

    // Part 3: Matte-black 32x32 pixel grid
    color([0.11, 0.11, 0.12])
        translate([0, 0, z_diffuser_end - explode * 0.45])
            pixel_grid();

    // Hardware stack
    if (show_hardware) {
        translate([0, 0, explode * 0.25])
            hardware_mockup();
    }

    // Part 5: Rear cover
    if (show_rear_cover) {
        color([0.82, 0.80, 0.77])
            translate([0, 0, explode * 1.1])
                rear_cover_assembly();
    }

    // Part 6: Side A/B 1-piece compliant snap-fit buttons in the right wall
    mirror([1, 0, 0])
        for (i = [0 : 1]) {
            color([0.20, 0.21, 0.24])
                translate([side_wall_in_x + explode * 0.6 + explode_buttons, side_btn_ys[i], side_btn_z])
                    side_button_snap(i == 0 ? 1 : 2);
        }

    // External 6x6 tactile switches in their cradles
    if (show_hardware) {
        mirror([1, 0, 0]) for (y = side_btn_ys) {
            color([0.12, 0.12, 0.13])
                translate([sw_body_back_x, y - sw_body_w / 2, side_btn_z - sw_body_w / 2])
                    cube([sw_body_h, sw_body_w, sw_body_w]);
            color([0.05, 0.05, 0.05])
                translate([sw_body_front_x, y, side_btn_z])
                    rotate([0, 90, 0]) cylinder(d = sw_plunger_d, h = sw_plunger_h, $fn = 20);
            color([0.80, 0.80, 0.80])
                for (dz = [-2.7, 2.7])
                    translate([sw_body_back_x - 4.0, y - 0.3, side_btn_z + dz - 0.3])
                        cube([4.0, 0.6, 0.6]);
        }
    }
}

if (desk_pose) {
    // Rotate so bottom desk plane rests horizontally on Z = 0, front tilted UPWARD 10 deg
    translate([0, 0, -shell_h_bot_0 * cos(tilt_deg)])
        rotate([90 + tilt_deg, 0, 0])
            assembled_scene();
} else {
    assembled_scene();
}
