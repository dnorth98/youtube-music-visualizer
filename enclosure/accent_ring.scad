// ============================================================================
// Part 2: Burnt-Orange Accent Frame (02_accent_ring.stl) — GLUE-FREE
// Loaded from the BACK of the shell:
//   - 2.0 mm front band fills the bezel opening, flush with the face, and frames
//     the display window.
//   - A 45-deg chamfered flange bears on the matching seat in the shell, so the
//     frame can't come out the front.
//   - A rim on the back locates the diffuser and pixel grid.
// The LED panel, screwed to the rear cover, clamps the stack forward:
// panel -> grid -> diffuser -> frame -> shell seat.
// Print orientation: front face down (textured plate), zero supports
// (the chamfer grows outward at 45 deg, and the rim sits on top).
// ============================================================================

include <config.scad>
use <common.scad>

module accent_ring() {
    difference() {
        union() {
            // Front band (Z = 0 .. 2.0)
            linear_extrude(height = front_lip_t)
                rounded_rect_2d(frame_band_w, frame_band_w, frame_band_r);
            // 45-deg chamfered flange (Z = 2.0 .. 3.8)
            rect_taper_3d(
                frame_band_w, frame_band_w, frame_band_r, front_lip_t - 0.01,
                frame_flange_w, frame_flange_w, frame_flange_r, z_frame_back
            );
            // Locating rim for diffuser + grid flange (Z = 3.8 .. 5.6)
            translate([0, 0, z_frame_back - 0.01])
                linear_extrude(height = z_grid_flange_end - z_frame_back + 0.01)
                    rounded_rect_2d(frame_rim_out_w, frame_rim_out_w, 3.1);
        }
        // Display window through the band and flange
        translate([0, 0, -0.1])
            linear_extrude(height = z_frame_back + 0.12)
                rounded_rect_2d(window_w, window_h, window_r);
        // Rim pocket: diffuser and grid flange sit inside it
        translate([0, 0, z_frame_back])
            linear_extrude(height = 5)
                rounded_rect_2d(frame_rim_in_w, frame_rim_in_w, 2.0);
        // Subtle 0.4 mm front inner chamfer for a crisp shadow line
        rect_taper_3d(
            window_w + 0.8, window_h + 0.8, window_r + 0.4, -0.02,
            window_w, window_h, window_r, 0.42
        );
    }
}

accent_ring();
