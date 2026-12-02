// ============================================================================
// Neo-Retro Hi-Fi 32x32 LED Matrix Visualizer — Shared Parametric Config
// Target Printer: Bambu Lab P2S (256 x 256 x 256 mm build volume)
//
// Coordinate System (Assembly / Front-View Print-Face-Down):
//   Origin (0, 0, 0) : Center of the front face of the display bezel (build plate)
//   +X               : RIGHT when viewed from the BACK (= LEFT when viewed from the front).
//                      Right-handed axes with +Z pointing into the case.
//   +Y               : Up (top of visualizer)
//   +Z               : Front-to-back depth (Z = 0 front face -> +Z rear)
// ============================================================================

// --- LED Matrix Panel (P6 32x32 HUB75) ---
panel_w         = 192.0;    // Outer panel width (mm)
panel_h         = 192.0;    // Outer panel height (mm)
panel_d         = 12.8;     // Panel thickness including LEDs (mm)
panel_tol       = 0.6;      // Total pocket clearance -> 192.6 x 192.6 mm
panel_pocket_w  = panel_w + panel_tol;
panel_pocket_h  = panel_h + panel_tol;

// --- 32x32 Pixel Grid & Diffuser ---
grid_cells      = 32;
pixel_pitch     = 6.0;      // 32 * 6.0 = 192.0 mm
grid_wall       = 0.84;     // 2x 0.40 mm nozzle perimeters
grid_depth      = 4.0;      // Cell baffle depth (Z = 4.4 .. 8.4 mm)
grid_flange_t   = 1.2;      // Outer retention flange thickness
grid_outer_w    = 195.6;    // Fits inside the 196.4 mm frame rim (0.4 mm per side)
grid_outer_h    = 195.6;

diffuser_w      = 195.6;
diffuser_h      = 195.6;
diffuser_t      = 0.60;     // Default 0.60 mm (CLI exports 0.40 / 0.60 / 0.80)
rabbet_w        = 196.4;
rabbet_h        = 196.4;

// --- Neo-Retro Outer Shell & Tilt ---
shell_w         = 228.0;    // Fits comfortably inside P2S 256 mm plate
shell_h_top     = 114.0;    // +Y top bezel edge (+18.0 mm above panel)
shell_h_bot_0   = -126.0;   // -Y bottom chin edge at Z=0 (-30.0 mm chin -> 240 mm total H)
shell_r         = 14.0;     // Soft Neo-Retro corner radius
tilt_deg        = 10.0;     // Integrated upward desk viewing tilt

// --- Accent Frame (burnt orange, GLUE-FREE, front-loading snap-in) ---
// Fits the already-printed 01_main_shell.stl without any shell reprint:
//   - Front band (199.4 mm) + rear wall (199.0 mm) slide straight in from the
//     FRONT through the shell's 199.8 mm bezel opening.
//   - 4 midpoint 45-deg snap ridges (201.4 mm peak at Z = 3.4) flex the frame
//     sides inward ~0.8 mm during insertion and click open into the shell's
//     203.4 mm 45-deg undercut groove.
//   - Rear locating rim (Z = 3.8 .. 5.2 mm) centers the diffuser & pixel grid.
front_lip_t     = 2.0;      // Bezel face thickness = frame band thickness
window_w        = 191.6;    // Display window (frame inner edge, reveals all 32x32 pixels)
window_h        = 191.6;
window_r        = 1.2;

frame_open_w    = 199.8;    // Already-printed shell bezel opening
frame_open_r    = 5.3;
frame_seat_w    = 203.4;    // Already-printed shell 45-deg undercut width
frame_seat_r    = 7.1;
frame_clear     = 0.10;     // Tight 0.10 mm/side clearance frame <-> shell (zero rattle)
frame_band_w    = frame_open_w - 2 * frame_clear;  // 199.6
frame_band_r    = frame_open_r - frame_clear;      // 5.2
frame_body_back_w = 199.5;  // Z = 2.0 .. 3.8 body width (clears 199.8 mm opening)
frame_body_back_r = 5.15;
frame_snap_peak_w = 202.8;  // +-101.40 mm ridge peak at Z = 3.80 (1.50 mm catch/side in 203.4 mm V-groove!)
frame_snap_len    = 80.0;   // Crest length of each snap ridge (+15 mm taper each end = 110 mm)
frame_flange_w  = frame_seat_w - 2 * frame_clear;  // Legacy alias
frame_flange_r  = frame_seat_r - frame_clear;
frame_chamfer_t = (frame_seat_w - frame_open_w) / 2; // 1.8 mm (45 deg)
frame_rim_in_w  = 196.0;    // 0.20 mm/side interlock around 195.6 mm grid -> blocks inward unclipping!
frame_rim_out_w = 198.6;
frame_rim_end   = 5.6;      // Rear locating rim end Z (captures diffuser + pixel grid flange)

// --- Z-Stack Depths (Front Z = 0 -> Back +Z) ---
z_frame_back      = front_lip_t + frame_chamfer_t;    // 3.8 mm
z_diffuser_front  = z_frame_back;                     // 3.8 mm
z_diffuser_end    = z_diffuser_front + diffuser_t;    // 4.4 mm
z_grid_flange_end = z_diffuser_end + grid_flange_t;   // 5.6 mm
z_grid_back       = z_diffuser_end + grid_depth;      // 8.4 mm
z_rabbet_chamfer  = z_frame_back + (frame_seat_w - panel_pocket_w) / 2; // 9.2 mm
z_panel_front     = z_grid_back;                      // 8.4 mm
z_panel_back      = z_panel_front + panel_d;          // 21.2 mm
rear_cavity_d     = 26.0;                               // Exact UGREEN adapter clearance
z_cover_in        = z_panel_back + rear_cavity_d;       // 47.2 mm (matches printed shell 46.7..47.2)
cover_t           = 2.5;                                // Rear cover plate thickness
z_cover_out       = z_cover_in + cover_t;               // 49.7 mm
z_heel_end        = 68.0;                               // Integrated stabilizer heel rear

// --- Rear Cover & Fasteners (7 x M3x12 into panel inserts, 4 x M3x8 into heat-set inserts) ---
cover_w         = 216.0;
cover_h         = 216.0;
cover_r         = 10.0;
cover_rabbet_w  = 216.6;
cover_rabbet_h  = 216.6;
cover_rabbet_r  = 10.3;

corner_boss_xy  = 101.5;
corner_boss_positions = [
    [-corner_boss_xy,  corner_boss_xy],
    [ corner_boss_xy,  corner_boss_xy],
    [-corner_boss_xy, -corner_boss_xy],
    [ corner_boss_xy, -corner_boss_xy]
];
m3_pilot_d      = 2.85;     // Self-tapping M3 pilot (used only if use_heat_inserts = false)

// Rear cover corner fastening: M3 x 6 x 5 heat-set inserts (6 mm long, 5 mm OD)
use_heat_inserts   = true;
insert_hole_d      = 4.2;   // Typical for 5.0 mm OD knurled M3 inserts in PLA/PETG
insert_hole_depth  = 8.5;   // 6 mm insert + 2.5 mm screw-tip relief (accepts M3x8 or M3x10)
corner_boss_d      = 10.0;  // >= 2.9 mm wall around the insert
m3_clear_d      = 3.4;      // M3 clearance shaft
m3_cbore_d      = 7.2;      // Fits M3 SHCS head + hex driver

// 7 solid full-depth flat clamp stays pressing onto the LED panel perimeter frame
// (replaces precision brass-insert screw tunnels -> zero hole alignment required):
//   - Top/bottom/mid pads sit squarely on the 192x192 panel's flat black plastic rim
//   - Top-left corner omitted for Interstate 75 W clearance
//   - Panel is retained horizontally by the shell's 192.6 mm pocket and clamped forward by these 7 stays
panel_clamp_size = 12.0;
panel_clamp_r    = 3.0;
panel_clamp_positions = [
    [  84.0,  86.0 ],  // TR
    [   0.0,  87.0 ],  // TC
    [ -88.0,   0.0 ],  // ML
    [  88.0,   0.0 ],  // MR
    [ -84.0, -86.0 ],  // BL
    [   0.0, -87.0 ],  // BC
    [  84.0, -86.0 ]   // BR
];
panel_standoff_positions = panel_clamp_positions; // Legacy alias for assembly.scad
standoff_od     = panel_clamp_size;

// --- Rear Electronics Alignment (Interstate 75 W at rear top-left = -X, +Y) ---
// Calibrated from test jig photos (UGREEN 90-deg port sits flush with rear cover):
usbc_x          = -33.15;
usbc_y          =  29.20;
usbc_port_w     =  8.2;                 // Snug oval around 5.7 mm UGREEN silver barrel
usbc_port_h     = 14.2;                 // Snug oval around 11.2 mm UGREEN silver barrel
usbc_cutout_w   = usbc_port_w;          // Legacy alias
usbc_cutout_h   = usbc_port_h;
cable_channel_w = 12.5;
cable_channel_d = 2.2;
heel_notch_w    = 14.0;

// Interstate 75 W onboard buttons (from the rear photo; used only in the hardware mockup)
// A & B sit ~12 mm from panel top, ~22.3 mm and ~27.5 mm from rear-left
btn_a_pos       = [-73.7, 84.0];
btn_b_pos       = [-68.5, 84.0];
// RST & BOOT pinholes calibrated from toothpick test-jig photos (+1.0 mm right -> dead center):
rst_pos         = [-70.8, 25.5];
boot_pos        = [-66.0, 25.5];
pinhole_d       = 2.4;

// --- Side A/B Buttons (6x6x5 mm 2-pin tactile switches behind the right wall) ---
// The onboard Interstate 75 W A/B switches are NOT used. Two external tactile
// switches are wired to spare header pins (A1/GP27 and INT/GP19 -> ⊖ GND) and read
// by firmware with internal pull-ups. Each sits in a cradle molded into the
// shell's inner right wall, actuator facing the wall; a printed cap slides
// through the wall and presses it.
// Side-button geometry below is written for the +X wall, then MIRRORED to the -X
// wall (the case's right side seen from the front, next to the Interstate 75 W)
// with mirror([1, 0, 0]) wherever it's used.
side_btn_ys       = [70.0, 54.0]; // [A (upper), B (lower)] Y centers
side_btn_z        = 33.0;         // Depth of button centers (inside full-width rear cavity)
side_wall_in_x    = 105.0;        // Inner face of the wall (rear cavity half-width), pre-mirror
side_wall_out_x   = shell_w / 2;  // 114.0 outer face

sw_body_w         = 6.0;          // QTEATAK 6x6 mm body
sw_body_h         = 4.0;          // Body height (without plunger)
sw_plunger_h      = 1.1;          // Plunger height above body
sw_plunger_d      = 3.5;
sw_pocket_w       = 6.2;          // Snug cradle; dab of CA / hot glue to fix

side_cap_hole_d   = 5.5;          // Through-wall bore (teardrop for support-free printing)
side_cap_shaft_d  = 5.0;
side_cap_flange_d = 7.0;          // Inside the wall; stops the cap falling out
side_cap_flange_t = 1.0;
side_cap_proud    = 1.5;          // Button stands 1.5 mm proud of the side wall
side_cap_gap      = 0.2;          // Free play between cap flange and switch plunger

sw_plunger_x      = side_wall_in_x - side_cap_flange_t - side_cap_gap; // 103.8
sw_body_front_x   = sw_plunger_x - sw_plunger_h;                       // 102.7
sw_body_back_x    = sw_body_front_x - sw_body_h;                       //  98.7

// --- MAX9814 Electret Mic & Lower-Right Acoustic Grille (GLUE-FREE carrier) ---
// The MAX9814 board snaps into a printed carrier (07_mic_carrier.stl). Before
// the LED panel goes in, the carrier slides DOWN (-Y) out of the panel pocket
// into a slot in the chin behind the grille. Once the panel is installed, its
// bottom edge blocks the carrier's tongue, so the carrier is trapped.
mic_grille_x    = -84.0;    // Lower-right of the bezel as seen from the FRONT (= -X)
mic_grille_y    = -111.0;   // Centered vertically in the 30 mm bottom chin
mic_grille_d    = 11.5;
mic_hole_d      = 1.3;
mic_pcb_w       = 26.0;     // Adafruit MAX9814 board
mic_pcb_h       = 14.0;
mic_pcb_t       = 1.6;
mic_capsule_dx  = 6.5;      // Capsule offset from PCB center, toward the case's outer edge (MEASURE YOURS)
mic_pcb_cx      = mic_grille_x + mic_capsule_dx; // -77.5

mic_slot_w      = 30.0;                     // Slot in chin (X)
mic_slot_y0     = mic_grille_y - mic_pcb_h / 2 - 1.6; // -119.6 (slot bottom)
mic_slot_z0     = front_lip_t;              // 2.0 (front lip stays intact)
mic_slot_z1     = 12.4;                     // Slot roof
mic_tray_t      = 1.4;
mic_tray_z1     = mic_slot_z1 - 0.2;        // Tray back face (12.2)
mic_tray_z0     = mic_tray_z1 - mic_tray_t; // Tray front face; PCB back rests here (10.8)
mic_carrier_w   = mic_slot_w - 0.6;         // 29.4
mic_carrier_y0  = mic_slot_y0 + 0.3;        // Bottom edge of carrier
mic_carrier_y1  = -(panel_h / 2) - 0.6;     // Tongue top: stopped by panel bottom edge (-96.6)
mic_wire_hole   = [mic_pcb_cx + 13.0, -100.0]; // Wire pass-through from slot into rear cavity
mic_wire_hole_d = 4.5;

// --- Resolution ---
$fn = 48;
