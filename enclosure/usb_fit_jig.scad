// ============================================================================
// Fast Test Jig: Top-Left USB-C Cup & R/B Alignment Swatch (test_usb_jig.stl)
//
// Shares exact geometry with rear_cover_assembly() and registers against the
// top-left corner of the shell's rear rabbet + M3 corner hole so you can verify
// the drop-down USB-C cup and R/B pinholes in ~10 minutes (~12 g) before
// printing the full rear cover.
// ============================================================================

include <config.scad>
use <rear_cover.scad>

cover_z_out_jig = 46.7 + cover_t; // 49.2 mm

module usb_fit_jig_assembly() {
    difference() {
        intersection() {
            rear_cover_assembly();
            // Keep top-left rabbet frame + lower R/B & USB-C cup band,
            // clipped above Z = 42.0 so no 25.5 mm clamp stays are included.
            translate([-108.5, 12.0, 42.0])
                cube([90.5, 96.5, 8.0]);
        }
        // Lightweight cutout between top edge and USB-C cup (strictly clear of
        // corner boss at [-101.5, +101.5], cup housing up to Y=41.2, and R/B labels)
        translate([-94.0, 46.0, 41.5])
            cube([68.0, 48.0, 9.0]);
    }
}

module usb_fit_jig_print() {
    translate([0, 0, cover_z_out_jig])
        rotate([0, 180, 0])
            usb_fit_jig_assembly();
}

usb_fit_jig_print();
