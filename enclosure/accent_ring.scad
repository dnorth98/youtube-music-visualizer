// ============================================================================
// Part 2: Burnt-Orange Accent Frame (02_accent_ring.stl) — FRONT-LOADING SNAP-IN
//
// Designed to fit the already-printed 01_main_shell.stl with ZERO glue and ZERO
// shell reprint:
//   - Front band (199.4 mm) + rear wall (199.0 mm) push straight in from the
//     FRONT through the shell's 199.8 mm opening.
//   - 4 midpoint 45-deg snap ridges (201.4 mm peak at Z = 3.4) flex the frame
//     sides inward ~0.8 mm during insertion and click into the shell's 203.4 mm
//     45-deg undercut groove.
//   - Rear locating rim (Z = 3.8 .. 5.2 mm) centers the diffuser & pixel grid.
// Print orientation: front face down (textured plate), zero supports.
// ============================================================================

include <config.scad>
use <common.scad>

module snap_ridge_45(len = frame_snap_len) {
    // Oriented along X (length = len), protruding in +Y from Y = 0 to Y = +1.20
    // Z = 2.20 -> +0.00, Z = 3.40 -> +1.20 (peak), Z = 4.60 -> +0.00 (all 45-deg!)
    peak = (frame_snap_peak_w - frame_body_back_w) / 2; // 1.20 mm
    hull() {
        translate([0, -0.5, 2.20])
            cube([len, 1.0, 0.05], center = true);
        translate([0, peak - 0.1, 3.40])
            cube([len, 0.2, 0.05], center = true);
        translate([0, -0.5, 4.60])
            cube([len, 1.0, 0.05], center = true);
    }
}

module accent_ring() {
    back_y = frame_body_back_w / 2; // 99.50 mm

    difference() {
        union() {
            // 1. Flush front band (Z = 0 .. 2.0 mm, 199.4 x 199.4 mm)
            linear_extrude(height = front_lip_t)
                rounded_rect_2d(frame_band_w, frame_band_w, frame_band_r);

            // 2. Straight retainer wall (Z = 2.0 .. 3.8 mm, 199.0 x 199.0 mm)
            translate([0, 0, front_lip_t - 0.01])
                linear_extrude(height = z_frame_back - front_lip_t + 0.01)
                    rounded_rect_2d(frame_body_back_w, frame_body_back_w, frame_body_back_r);

            // 3. Locating rim for diffuser + pixel grid (Z = 3.8 .. 5.2 mm)
            translate([0, 0, z_frame_back - 0.01])
                linear_extrude(height = frame_rim_end - z_frame_back + 0.01)
                    rounded_rect_2d(frame_rim_out_w, frame_rim_out_w, 3.1);

            // 4. Local solid backing behind the 4 snap ridges (Z = 3.8 .. 4.6 mm)
            //    so the 45-deg top slope of each ridge lands on solid plastic.
            for (ang = [0, 90, 180, 270]) {
                rotate([0, 0, ang]) {
                    translate([0, back_y, 0])
                        snap_ridge_45(frame_snap_len);
                    translate([0, back_y - 0.8, 3.78])
                        linear_extrude(height = 0.84)
                            square([frame_snap_len, 1.6], center = true);
                }
            }
        }

        // Display window through front band & retainer wall
        translate([0, 0, -0.1])
            linear_extrude(height = z_frame_back + 0.12)
                rounded_rect_2d(window_w, window_h, window_r);

        // Rim pocket: diffuser and pixel grid flange locate inside it
        translate([0, 0, z_frame_back])
            linear_extrude(height = 5.0)
                rounded_rect_2d(frame_rim_in_w, frame_rim_in_w, 2.0);

        // Subtle 0.4 mm front inner shadow chamfer
        rect_taper_3d(
            window_w + 0.8, window_h + 0.8, window_r + 0.4, -0.02,
            window_w, window_h, window_r, 0.42
        );
    }
}

accent_ring();
