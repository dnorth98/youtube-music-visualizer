// ============================================================================
// Part 2: Burnt-Orange Accent Frame (02_accent_ring.stl) — FRONT-LOADING SNAP-IN
//
// Designed to lock rock-solid into already-printed 01_main_shell.stl with ZERO glue:
//   - Front band (199.6 mm) + rear wall (199.5 mm) fit with 0.10 mm/side in 199.8 mm opening.
//   - 4 long 45-deg snap ridges (202.8 mm crest at Z = 3.80, 110 mm span) click 1.50 mm deep
//     into the shell's 203.4 mm V-groove (0.30 mm clearance).
//   - Rear locating rim (196.0 mm ID, Z = 3.8 .. 5.6 mm) interlocks tightly around the
//     195.6 mm pixel grid & diffuser so rear clamping physically blocks inward unclipping.
// Print orientation: front face down (textured plate), zero supports.
// ============================================================================

include <config.scad>
use <common.scad>

module snap_ridge_45(len = frame_snap_len) {
    // Oriented along X (crest = len, tapered base = len + 2*taper = 110 mm).
    // Z = 2.15 -> +0.00, Z = 3.80 -> +1.65 (101.40 mm crest), Z = 5.45 -> +0.00 (45 deg).
    taper = 15.0;
    peak  = (frame_snap_peak_w - frame_body_back_w) / 2; // 1.65 mm
    hull() {
        translate([0, -0.5, 2.15])
            cube([len + 2 * taper, 1.0, 0.05], center = true);
        translate([0, peak - 0.1, 3.80])
            cube([len, 0.2, 0.05], center = true);
        translate([0, -0.5, 5.45])
            cube([len + 2 * taper, 1.0, 0.05], center = true);
    }
}

module accent_ring() {
    back_y = frame_body_back_w / 2; // 99.75 mm
    taper  = 15.0;

    difference() {
        union() {
            // 1. Flush front band (Z = 0 .. 2.0 mm, 199.6 x 199.6 mm)
            linear_extrude(height = front_lip_t)
                rounded_rect_2d(frame_band_w, frame_band_w, frame_band_r);

            // 2. Straight retainer wall (Z = 2.0 .. 3.8 mm, 199.5 x 199.5 mm)
            translate([0, 0, front_lip_t - 0.01])
                linear_extrude(height = z_frame_back - front_lip_t + 0.01)
                    rounded_rect_2d(frame_body_back_w, frame_body_back_w, frame_body_back_r);

            // 3. Locating rim for diffuser + pixel grid (Z = 3.8 .. 5.6 mm)
            translate([0, 0, z_frame_back - 0.01])
                linear_extrude(height = frame_rim_end - z_frame_back + 0.01)
                    rounded_rect_2d(frame_rim_out_w, frame_rim_out_w, 3.1);

            // 4. 4 deep V-groove snap ridges + full-height solid backing (Z = 3.8 .. 5.5 mm)
            for (ang = [0, 90, 180, 270]) {
                rotate([0, 0, ang]) {
                    translate([0, back_y, 0])
                        snap_ridge_45(frame_snap_len);
                    translate([0, back_y - 0.85, 3.78])
                        linear_extrude(height = 1.72)
                            square([frame_snap_len + 2 * taper, 1.7], center = true);
                }
            }
        }

        // Display window through front band & retainer wall
        translate([0, 0, -0.1])
            linear_extrude(height = z_frame_back + 0.12)
                rounded_rect_2d(window_w, window_h, window_r);

        // Rim pocket: diffuser & pixel grid interlock inside (0.20 mm/side clearance)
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
