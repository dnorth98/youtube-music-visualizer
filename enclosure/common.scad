// ============================================================================
// Common 2D/3D Geometry Helpers — CGAL-fast, Zero-3D-Minkowski Primitives
// ============================================================================

include <config.scad>

// Rounded rectangle centered at origin in 2D
module rounded_rect_2d(w, h, r) {
    r_clamped = min(r, min(w, h) / 2 - 0.01);
    if (r_clamped <= 0.01) {
        square([w, h], center = true);
    } else {
        offset(r = r_clamped)
            square([w - 2 * r_clamped, h - 2 * r_clamped], center = true);
    }
}

// Vertical stadium / pill slot centered at origin in 2D (h >= w)
module stadium_2d(w, h) {
    if (h >= w) {
        hull() {
            translate([0,  (h - w) / 2]) circle(d = w, $fn = 32);
            translate([0, -(h - w) / 2]) circle(d = w, $fn = 32);
        }
    } else {
        hull() {
            translate([ (w - h) / 2, 0]) circle(d = h, $fn = 32);
            translate([-(w - h) / 2, 0]) circle(d = h, $fn = 32);
        }
    }
}

// Dieter-Rams-inspired circular dot-matrix acoustic grille in 2D
module dieter_rams_grille_2d(outer_d = 11.5, hole_d = 1.3) {
    // Center dot
    circle(d = hole_d, $fn = 16);
    // Inner ring (6 dots)
    for (i = [0 : 5]) {
        a = i * 60;
        translate([2.6 * cos(a), 2.6 * sin(a)])
            circle(d = hole_d, $fn = 16);
    }
    // Outer ring (12 dots)
    for (i = [0 : 11]) {
        a = i * 30 + 15;
        translate([5.0 * cos(a), 5.0 * sin(a)])
            circle(d = hole_d, $fn = 16);
    }
}

// Bottom Y coordinate of the tilted Neo-Retro body at depth z
// Slopes upward (+Y) as +Z goes back so that resting flat on the desk
// tilts the front display UPWARD by tilt_deg (80-deg front-to-desk interior angle).
function body_y_bottom(z) = shell_h_bot_0 + z * tan(tilt_deg);

// Height of body cross-section at depth z (top stays fixed at +shell_h_top)
function body_h_at(z) = shell_h_top - body_y_bottom(z);

// Center Y of body cross-section at depth z
function body_cy_at(z) = (shell_h_top + body_y_bottom(z)) / 2;

// 2D outer silhouette of the tilted body at depth z (for thin-slice hulling)
module body_profile_2d(z) {
    translate([0, body_cy_at(z)])
        rounded_rect_2d(shell_w, body_h_at(z), shell_r);
}

// Solid tilted main body block from z0 to z1
module tilted_body_solid(z0, z1) {
    eps = 0.05;
    hull() {
        translate([0, 0, z0])
            linear_extrude(height = eps)
                body_profile_2d(z0);
        translate([0, 0, z1 - eps])
            linear_extrude(height = eps)
                body_profile_2d(z1);
    }
}

// 45-degree tapered rectangular loft from [w0, h0, r0] at z0 to [w1, h1, r1] at z1
module rect_taper_3d(w0, h0, r0, z0, w1, h1, r1, z1) {
    eps = 0.02;
    hull() {
        translate([0, 0, z0])
            linear_extrude(height = eps)
                rounded_rect_2d(w0, h0, r0);
        translate([0, 0, z1 - eps])
            linear_extrude(height = eps)
                rounded_rect_2d(w1, h1, r1);
    }
}
