// ============================================================================
// Part 7: MAX9814 Mic Carrier (07_mic_carrier.stl) — GLUE-FREE
// The MAX9814 board slides into two U-rails on the carrier's front face, from
// the carrier's bottom end, until it hits the stops at the top of the rails.
// Assembly: shell face-down, BEFORE the LED panel goes in.
//   1. Slide the board into the carrier, capsule facing away from the tray.
//   2. Lower the carrier into the panel pocket and slide it, bottom end first,
//      down into the chin slot behind the grille until it bottoms out.
//      The slot floor now blocks the board from sliding back out of its rails.
//   3. Feed the wires through the hole at the slot's top-left.
//   4. When the LED panel goes in, its bottom edge blocks the carrier's tongue,
//      trapping the carrier.
// Assembly coordinates match the shell (front Z = 0). For printing, the tray's
// back face goes down on the plate; the 0.75 mm rail lips are the only overhang.
// ============================================================================

include <config.scad>
use <common.scad>

rail_wall          = 1.0;
rail_lip           = 0.75;  // Front lip & rear seat ledge overlap at each PCB X edge
lip_t              = 0.8;
pcb_clear          = 0.15;  // Side clearance per X edge (and top stop)
pcb_solder_lift    = 1.1;   // Raises PCB off tray front -> 2.5 mm clearance to tray back (2.7 mm to slot wall), 0.4-0.5 mm capsule gap
window_inset_x     = 0.65;  // Back cutout inset from PCB X edges (clears 0.60 mm seat ledge & exposes pin row)
window_top_inset_y = 0.5;   // Back cutout inset from PCB top edge (bottom opens through carrier for slide-in)
leg_d              = 1.2;   // Stays inside the rail-wall zone so it never blocks the PCB

module mic_carrier_assembly() {
    pcb_x0 = mic_pcb_cx - mic_pcb_w / 2;
    pcb_x1 = mic_pcb_cx + mic_pcb_w / 2;
    pcb_y0 = mic_grille_y - mic_pcb_h / 2;
    pcb_y1 = pcb_y0 + mic_pcb_h;
    pcb_z1 = mic_tray_z0 - pcb_solder_lift; // PCB back face lifted off tray front (9.7 mm)
    pcb_z0 = pcb_z1 - mic_pcb_t;            // PCB front face (8.1 mm -> 0.4-0.5 mm clear of shell lip for 7.2 mm board+mic)
    cx0    = mic_pcb_cx - mic_carrier_w / 2;
    cx1    = mic_pcb_cx + mic_carrier_w / 2;
    ry0    = mic_carrier_y0;             // Rails run from the carrier bottom...
    ry1    = pcb_y1 + pcb_clear;         // ...to just above the PCB top edge

    difference() {
        union() {
            // Tray plate with tongue up to the panel edge
            translate([cx0, mic_carrier_y0, mic_tray_z0])
                cube([mic_carrier_w, mic_carrier_y1 - mic_carrier_y0, mic_tray_t]);

            for (side = [0, 1]) {
                wx     = (side == 0) ? pcb_x0 - pcb_clear - rail_wall : pcb_x1 + pcb_clear;
                lx     = (side == 0) ? pcb_x0 - pcb_clear : pcb_x1 + pcb_clear - rail_lip;
                lx_lip = (side == 0) ? lx - 0.01 : lx; // 0.01 mm overlap into rail wall on both sides
                rail_h = mic_tray_z0 - (pcb_z0 - lip_t) + 0.01;
                // Rail wall (tray front to front rail lip)
                translate([wx, ry0, pcb_z0 - lip_t])
                    cube([rail_wall, ry1 - ry0 + 1.0, rail_h]);
                // Rear seat ledge (supports outer 0.60 mm of PCB back; zero print overhang)
                translate([lx_lip, ry0, pcb_z1])
                    cube([rail_lip + 0.01, ry1 - ry0 + 1.0, pcb_solder_lift + 0.01]);
                // Front rail lip over the PCB front face
                translate([lx_lip, ry0, pcb_z0 - lip_t])
                    cube([rail_lip + 0.01, ry1 - ry0 + 1.0, lip_t]);
                // Top stop (closes the rail end; PCB slides in from the bottom)
                translate([lx_lip, ry1, pcb_z0 - lip_t])
                    cube([rail_lip + 0.01, 1.0, rail_h]);
            }

            // Standoff legs to the shell's front lip (outside the PCB footprint)
            for (lx = [cx0 + 0.1, cx1 - leg_d - 0.1])
                for (ly = [mic_carrier_y0 + 0.2, -103.6])
                    translate([lx, ly, mic_slot_z0 + 0.2])
                        cube([leg_d, 1.2, mic_tray_z0 - mic_slot_z0 - 0.2 + 0.01]);
        }

        // Notch at the top-left so wires reach the pass-through hole
        translate([mic_wire_hole[0], mic_wire_hole[1], mic_tray_z0 - 0.1])
            cylinder(d = mic_wire_hole_d + 1.0, h = mic_tray_t + 0.2, $fn = 24);

        // Open-bottom window behind the PCB so header solder joints slide in freely
        // (2.5 mm clearance to tray back face, 2.7 mm to shell slot rear wall)
        translate([pcb_x0 + window_inset_x, mic_carrier_y0 - 0.1, mic_tray_z0 - 0.1])
            cube([
                mic_pcb_w - 2 * window_inset_x,
                (pcb_y1 - window_top_inset_y) - (mic_carrier_y0 - 0.1),
                mic_tray_t + 0.2
            ]);
    }
}

module mic_carrier_print() {
    // Back face (Z = mic_tray_z1) down on the plate
    translate([0, 0, mic_tray_z1])
        rotate([0, 180, 0])
            translate([-mic_pcb_cx, -(mic_carrier_y0 + mic_carrier_y1) / 2, 0])
                mic_carrier_assembly();
}

mic_carrier_print();
