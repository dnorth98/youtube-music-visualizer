// ============================================================================
// Part 1: Neo-Retro Hi-Fi Main Shell (01_main_shell.stl)
// Print orientation: Front bezel face (Z = 0) down on Bambu Lab P2S bed.
// Bed footprint: 228.0 x 240.0 x 68.0 mm — 100% support-free.
// ============================================================================

include <config.scad>
use <common.scad>

module main_shell_body() {
    heel_z0 = z_cover_out - 1.2; // 48.0 mm (overlaps body cleanly)
    heel_z1 = z_heel_end;        // 68.0 mm

    difference() {
        union() {
            // 1. Main tilted Neo-Retro body (Z = 0 .. 49.2 mm)
            tilted_body_solid(0, z_cover_out);

            // 2. Integrated swept stabilizer heel (Z = 48.0 .. 68.0 mm, y <= -108.5)
            //    Stays strictly below the rear cover rabbet so rear cover lifts out freely.
            hull() {
                translate([0, (-108.5 + body_y_bottom(heel_z0)) / 2, heel_z0])
                    linear_extrude(height = 0.05)
                        rounded_rect_2d(
                            shell_w,
                            -108.5 - body_y_bottom(heel_z0),
                            shell_r
                        );
                translate([0, (-109.0 + body_y_bottom(heel_z1)) / 2, heel_z1 - 0.05])
                    linear_extrude(height = 0.05)
                        rounded_rect_2d(
                            shell_w - 6.0,
                            -109.0 - body_y_bottom(heel_z1),
                            4.5
                        );
            }
        }

        // --- FRONT STACK CAVITY (all transitions <= 45 deg for zero overhangs) ---
        // The orange accent frame loads from the BACK: its front band fills the
        // bezel opening and its 45-deg flange bears on the matching seat (B).

        // A. Bezel opening for the frame's front band (Z = 0 .. 2.0 mm)
        translate([0, 0, -0.1])
            linear_extrude(height = front_lip_t + 0.12)
                rounded_rect_2d(frame_open_w, frame_open_w, frame_open_r);

        // B. 45-deg frame seat, widening toward the back (Z = 2.0 .. 3.8 mm)
        rect_taper_3d(
            frame_open_w, frame_open_w, frame_open_r, front_lip_t - 0.01,
            frame_seat_w, frame_seat_w, frame_seat_r, z_frame_back + 0.01
        );

        // C/D. 45-deg taper back in to the 192.6 mm panel pocket (Z = 3.8 .. 9.2 mm).
        //      The diffuser + grid are located by the frame's rim, not by the shell.
        rect_taper_3d(
            frame_seat_w, frame_seat_w, frame_seat_r, z_frame_back - 0.01,
            panel_pocket_w, panel_pocket_h, 0.8, z_rabbet_chamfer + 0.01
        );

        // E. Main 32x32 LED panel pocket (Z = 9.2 .. 21.2 mm)
        translate([0, 0, z_rabbet_chamfer - 0.01])
            linear_extrude(height = (z_panel_back - z_rabbet_chamfer) + 0.02)
                rounded_rect_2d(panel_pocket_w, panel_pocket_h, 0.8);

        // --- REAR ELECTRONICS CAVITY & CORNER SCREW BOSSES ---

        // F. Open rear electronics cavity (Z = 20.7 .. 46.7 mm)
        //    Carve 210 x 210 cavity with 45-deg flare from panel pocket,
        //    leaving 4 solid corner screw-boss islands at (+-101.5, +-101.5)
        difference() {
            union() {
                // 45-deg flare from 192.6 to 210.0 mm (Z = 20.7 .. 29.4 mm)
                rect_taper_3d(
                    panel_pocket_w, panel_pocket_h, 0.8, z_panel_back - 0.01,
                    210.0, 210.0, 8.0, z_panel_back + 8.7
                );
                // Full 210 x 210 rear cavity (Z = 29.4 .. 46.7 mm)
                translate([0, 0, z_panel_back + 8.69])
                    linear_extrude(height = (z_cover_in - (z_panel_back + 8.69)) + 0.02)
                        rounded_rect_2d(210.0, 210.0, 8.0);
            }
            // Keep 4 corner bosses with 45-deg downward gussets (zero overhangs)
            for (pos = corner_boss_positions) {
                hull() {
                    translate([pos[0], pos[1], z_cover_in - 14.5])
                        cylinder(d = corner_boss_d, h = 14.5, $fn = 32);
                    // Taper boss cleanly to nearest outer corner at 45 deg
                    translate([pos[0] + sign(pos[0]) * 5.0, pos[1] + sign(pos[1]) * 5.0, z_cover_in - 23.0])
                        cylinder(d = 3.0, h = 0.5, $fn = 16);
                }
            }
        }

        // G. Top 5V ring-terminal wire bend relief above Interstate 75 W
        //    (rear top-left: x = -92..-35, y = +96..+106.5)
        hull() {
            translate([-63.5, 95.0, z_panel_back - 6.0])
                cube([57.0, 2.0, 0.1], center = true);
            translate([-63.5, 102.0, z_panel_back + 4.5])
                cube([57.0, 11.0, 0.1], center = true);
            translate([-63.5, 102.0, z_cover_in + 0.1])
                cube([57.0, 11.0, 0.1], center = true);
        }

        // H. Flush rear cover rabbet (Z = 46.7 .. 49.4 mm)
        translate([0, 0, z_cover_in - 0.01])
            linear_extrude(height = cover_t + 0.4)
                rounded_rect_2d(cover_rabbet_w, cover_rabbet_h, cover_rabbet_r);

        // I. 4 Corner fastener holes: heat-set insert bores (default) or self-tapping pilots
        for (pos = corner_boss_positions) {
            if (use_heat_inserts) {
                // Insert bore with a 0.6 mm 45-deg lead-in chamfer to center the iron
                translate([pos[0], pos[1], z_cover_in - insert_hole_depth])
                    cylinder(d = insert_hole_d, h = insert_hole_depth + 0.2, $fn = 32);
                translate([pos[0], pos[1], z_cover_in - 0.6])
                    cylinder(d1 = insert_hole_d, d2 = insert_hole_d + 1.2, h = 0.62, $fn = 32);
            } else {
                translate([pos[0], pos[1], z_cover_in - 12.2])
                    cylinder(d = m3_pilot_d, h = 12.4, $fn = 20);
            }
        }

        // --- MAX9814 MICROPHONE POCKET & DIETER-RAMS GRILLE ---

        // J. Circular dot-matrix acoustic grille through front bezel (Z = 0 .. 2.2 mm)
        translate([mic_grille_x, mic_grille_y, -0.1])
            linear_extrude(height = 2.4)
                dieter_rams_grille_2d(mic_grille_d, mic_hole_d);

        // K. Mic carrier slot in the chin (Z = 2.0 .. 12.4), open at the top into the
        //    panel pocket so the carrier slides in (-Y) before the LED panel goes in.
        //    Its roof is a 30 mm bridge across X.
        translate([mic_pcb_cx - mic_slot_w / 2, mic_slot_y0, mic_slot_z0])
            cube([mic_slot_w, -(panel_h / 2) - mic_slot_y0 + 1.0, mic_slot_z1 - mic_slot_z0]);

        // K2. Wire pass-through from the slot back into the rear cavity
        translate([mic_wire_hole[0], mic_wire_hole[1], mic_slot_z1 - 1.0])
            cylinder(d = mic_wire_hole_d, h = z_panel_back + 10.0 - mic_slot_z1, $fn = 24);

        // --- HEEL USB-C CABLE EXIT NOTCH & SILICONE FOOT PAD RECESSES ---

        // L. Smooth rear USB-C cable exit slot through stabilizer heel at x = usbc_x
        hull() {
            translate([usbc_x, -114.0, z_cover_out - 1.2])
                rotate([90, 0, 0])
                    cylinder(d = heel_notch_w, h = 24.0, center = true, $fn = 32);
            translate([usbc_x, -114.0, z_heel_end + 5.0])
                cube([heel_notch_w, 24.0, 0.2], center = true);
        }

        // M. 4 subtle 0.6 mm recessed foot pads on the 10-deg angled desk bottom
        for (fx = [-94.0, 94.0]) {
            for (fz = [12.0, 56.0]) {
                translate([fx, body_y_bottom(fz), fz])
                    rotate([90 + tilt_deg, 0, 0])
                        cylinder(d = 10.2, h = 1.2, center = true, $fn = 24);
            }
        }
    }
}

// --- Side A/B switch cradles molded onto the inner right wall ---
// Each cradle is a solid block resting on the 45-deg cavity flare (support-free
// face-down), with a pocket for the 6x6 switch (actuator facing the wall), a
// wider zone for the cap flange, and an open lead slot behind it. All pockets
// are open toward the back (+Z) so the switch drops in from behind.
cradle_x0   = sw_body_back_x - 1.7;   // 97.0
cradle_half = sw_pocket_w / 2 + 1.6;  // side wall thickness 1.6 mm
cradle_z0   = z_panel_back + 0.2;     // starts just inside the flare solid
cradle_z1   = side_btn_z + sw_body_w / 2 + 1.0;

module side_button_cradles() {
    for (y = side_btn_ys)
        translate([cradle_x0, y - cradle_half, cradle_z0])
            cube([side_wall_in_x + 0.5 - cradle_x0, 2 * cradle_half, cradle_z1 - cradle_z0]);
}

module side_button_cuts() {
    zb = side_btn_z - sw_pocket_w / 2;          // pocket floor
    for (y = side_btn_ys) {
        // Switch body pocket
        translate([sw_body_back_x, y - sw_pocket_w / 2, zb])
            cube([sw_body_front_x - sw_body_back_x + 0.2, sw_pocket_w, 20]);
        // Cap flange travel zone (plunger + flange + gap)
        translate([sw_body_front_x + 0.1, y - (side_cap_flange_d + 0.6) / 2, side_btn_z - (side_cap_flange_d + 0.6) / 2])
            cube([side_wall_in_x - sw_body_front_x + 0.1, side_cap_flange_d + 0.6, 20]);
        // Lead slot behind the switch (body rests on the posts either side)
        translate([cradle_x0 - 0.5, y - 1.75, zb])
            cube([sw_body_back_x - cradle_x0 + 0.6, 3.5, 20]);
        // Teardrop through-wall bore for the cap shaft (apex toward +Z = print-up)
        translate([side_wall_in_x - 0.2, y, side_btn_z])
            rotate([0, 90, 0])
                linear_extrude(height = side_wall_out_x - side_wall_in_x + 1.0)
                    rotate([0, 0, 180])
                        hull() {
                            circle(d = side_cap_hole_d, $fn = 32);
                            translate([side_cap_hole_d * 0.5 * 1.414 * 0.707 * 1.414, 0])
                                circle(d = 0.01);
                        }
    }
}

module main_shell() {
    difference() {
        union() {
            main_shell_body();
            mirror([1, 0, 0]) side_button_cradles();
        }
        mirror([1, 0, 0]) side_button_cuts();
    }
}

main_shell();
