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

rail_wall  = 1.0;
rail_lip   = 0.75;  // Lip overlapping the PCB front face at each X edge
lip_t      = 0.8;
pcb_clear  = 0.15;
leg_d      = 1.2;   // Stays inside the rail-wall zone so it never blocks the PCB

module mic_carrier_assembly() {
    pcb_x0 = mic_pcb_cx - mic_pcb_w / 2;
    pcb_x1 = mic_pcb_cx + mic_pcb_w / 2;
    pcb_y0 = mic_grille_y - mic_pcb_h / 2;
    pcb_y1 = pcb_y0 + mic_pcb_h;
    pcb_z1 = mic_tray_z0;                // PCB back face on tray front
    pcb_z0 = pcb_z1 - mic_pcb_t;         // PCB front face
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
                wx = (side == 0) ? pcb_x0 - pcb_clear - rail_wall : pcb_x1 + pcb_clear;
                lx = (side == 0) ? pcb_x0 - pcb_clear : pcb_x1 + pcb_clear - rail_lip;
                // Rail wall
                translate([wx, ry0, pcb_z0 - lip_t])
                    cube([rail_wall, ry1 - ry0 + 1.0, mic_pcb_t + lip_t + 0.01]);
                // Rail lip over the PCB front face
                translate([lx, ry0, pcb_z0 - lip_t])
                    cube([rail_lip + 0.01, ry1 - ry0 + 1.0, lip_t]);
                // Top stop (closes the rail end; PCB slides in from the bottom)
                translate([lx, ry1, pcb_z0 - lip_t])
                    cube([rail_lip + 0.01, 1.0, lip_t + mic_pcb_t + 0.01]);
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

        // Window behind the PCB for header pins / solder joints
        translate([pcb_x0 + 2.0, pcb_y0 + 2.0, mic_tray_z0 - 0.1])
            cube([mic_pcb_w - 4.0, mic_pcb_h - 4.0, mic_tray_t + 0.2]);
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
