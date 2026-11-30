// 2D cross-section of one part through a plane X = cut_x (for verification plots)
include <config.scad>
use <main_shell.scad>
use <accent_ring.scad>
use <pixel_grid.scad>
use <diffuser_panel.scad>
use <rear_cover.scad>
use <button_caps.scad>
use <mic_carrier.scad>

part  = "shell";
cut_x = 0;
cut_axis = "x"; // "x" = plane X = cut_x ; "z" = plane Z = cut_x (top-down)

module part_geom() {
    if (part == "shell") main_shell();
    else if (part == "carrier") mic_carrier_assembly();
    else if (part == "mic") {
        translate([mic_pcb_cx - mic_pcb_w / 2, mic_grille_y - mic_pcb_h / 2, mic_tray_z0 - mic_pcb_t])
            cube([mic_pcb_w, mic_pcb_h, mic_pcb_t]);
        translate([mic_grille_x, mic_grille_y, mic_tray_z0 - mic_pcb_t - 4.5])
            cylinder(d = 9.7, h = 4.5, $fn = 24);
    }
    else if (part == "cap")
        mirror([1, 0, 0]) for (i = [0 : 1])
            translate([side_wall_in_x - side_cap_flange_t, side_btn_ys[i], side_btn_z])
                rotate([0, 90, 0]) side_button_cap(i == 0 ? 1 : 2);
    else if (part == "switch")
        mirror([1, 0, 0]) for (y = side_btn_ys) {
            translate([sw_body_back_x, y - sw_body_w / 2, side_btn_z - sw_body_w / 2])
                cube([sw_body_h, sw_body_w, sw_body_w]);
            translate([sw_body_front_x, y, side_btn_z])
                rotate([0, 90, 0]) cylinder(d = sw_plunger_d, h = sw_plunger_h, $fn = 20);
        }
    else if (part == "ring") accent_ring();
    else if (part == "diffuser") translate([0, 0, z_diffuser_front]) diffuser_panel(diffuser_t);
    else if (part == "grid") translate([0, 0, z_diffuser_end]) pixel_grid();
    else if (part == "panel") translate([0, 0, z_panel_front]) linear_extrude(height = panel_d) square([panel_w, panel_h], center = true);
    else if (part == "cover") rear_cover_assembly();
    else if (part == "insert")
        for (p = corner_boss_positions)
            translate([p[0], p[1], z_cover_in - 6.0])
                difference() { cylinder(d = 5.0, h = 6.0, $fn = 24); translate([0, 0, -1]) cylinder(d = 3.0, h = 8, $fn = 16); }
}

// Map plane X = cut_x onto XY: output x = Z (depth), output y = Y
if (cut_axis == "z") {
    projection(cut = true) translate([0, 0, -cut_x]) part_geom();
} else {
    projection(cut = true)
        rotate([0, 90, 0]) translate([-cut_x, 0, 0]) part_geom();
}
