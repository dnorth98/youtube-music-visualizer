// ============================================================================
// Part 3: Matte-Black 32x32 Pixel Grid Baffle (03_pixel_grid.stl)
// Print orientation: Flange-side down (Z = 0 on build plate), zero supports.
// ============================================================================

include <config.scad>
use <common.scad>

module pixel_grid() {
    core_w = grid_cells * pixel_pitch; // 192.0 mm
    core_h = grid_cells * pixel_pitch; // 192.0 mm

    union() {
        // 1. Front perimeter retention flange (195.6 x 195.6 x 1.2 mm)
        linear_extrude(height = grid_flange_t)
            difference() {
                rounded_rect_2d(grid_outer_w, grid_outer_h, 1.5);
                square([core_w - grid_wall, core_h - grid_wall], center = true);
            }

        // 2. 32x32 grid ribs (33 vertical + 33 horizontal ribs at 6.0 mm pitch)
        linear_extrude(height = grid_depth) {
            // Vertical ribs (along Y)
            for (i = [0 : grid_cells]) {
                x = -core_w / 2 + i * pixel_pitch;
                // Clamp outermost ribs slightly inward so core stays 192.0 mm exact
                x_pos = (i == 0) ? (-core_w / 2 + grid_wall / 2)
                      : (i == grid_cells) ? (core_w / 2 - grid_wall / 2)
                      : x;
                translate([x_pos, 0])
                    square([grid_wall, core_h], center = true);
            }
            // Horizontal ribs (along X)
            for (j = [0 : grid_cells]) {
                y = -core_h / 2 + j * pixel_pitch;
                y_pos = (j == 0) ? (-core_h / 2 + grid_wall / 2)
                      : (j == grid_cells) ? (core_h / 2 - grid_wall / 2)
                      : y;
                translate([0, y_pos])
                    square([core_w, grid_wall], center = true);
            }
        }
    }
}

pixel_grid();
