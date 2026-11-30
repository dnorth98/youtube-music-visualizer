// ============================================================================
// Part 4: Matte-White Printed Diffuser Sheet (04_diffuser_*.stl)
// Print orientation: Flat on textured PEI or smooth plate.
// Override thickness via CLI: -D diffuser_t=0.4 / 0.6 / 0.8
// ============================================================================

include <config.scad>
use <common.scad>

module diffuser_panel(t = diffuser_t) {
    linear_extrude(height = t)
        rounded_rect_2d(diffuser_w, diffuser_h, 1.5);
}

diffuser_panel(diffuser_t);
