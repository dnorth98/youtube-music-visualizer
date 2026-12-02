// ============================================================================
// Practice Jig: 6-Hole M3x6x5 Heat-Set Insert Test Block (test_heat_insert_jig.stl)
//
// Tiny 38.0 x 25.5 x 11.0 mm block replicating the exact M3x6x5 heat-set insert
// bore geometry from main_shell.scad (Ø4.2 x 8.5 mm blind bore + 0.6 mm 45-deg
// lead-in chamfer) so you can dial in iron temperature and plunge depth before
// pressing the 4 inserts into the main shell.
// ============================================================================

include <config.scad>
use <common.scad>

jig_w = 38.0;
jig_d = 25.5;
jig_h = insert_hole_depth + 2.5; // 11.0 mm total height (2.5 mm solid floor)

module heat_insert_jig() {
    difference() {
        linear_extrude(height = jig_h)
            rounded_rect_2d(jig_w, jig_d, 4.0);

        for (hx = [-12.5, 0.0, 12.5]) {
            for (hy = [-6.25, 6.25]) {
                translate([hx, hy, jig_h - insert_hole_depth])
                    cylinder(d = insert_hole_d, h = insert_hole_depth + 0.2, $fn = 32);
                translate([hx, hy, jig_h - 0.6])
                    cylinder(d1 = insert_hole_d, d2 = insert_hole_d + 1.2, h = 0.62, $fn = 32);
            }
        }
    }
}

heat_insert_jig();
