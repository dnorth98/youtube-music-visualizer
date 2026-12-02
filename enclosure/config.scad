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
frame_clear     = 0.2;      // Per-side clearance frame <-> shell
frame_band_w    = frame_open_w - 2 * frame_clear;  // 199.4
frame_band_r    = frame_open_r - frame_clear;
frame_body_back_w = 199.0;  // Z = 2.0 .. 3.8 body width (clears 199.8 mm opening)
frame_body_back_r = 4.9;
frame_snap_peak_w = 201.4;  // +-100.70 mm ridge peak at Z = 3.4 (0.8 mm catch/side)
frame_snap_len    = 24.0;   // Length of each midpoint snap ridge
frame_flange_w  = frame_seat_w - 2 * frame_clear;  // Legacy alias
frame_flange_r  = frame_seat_r - frame_clear;
frame_chamfer_t = (frame_seat_w - frame_open_w) / 2; // 1.8 mm (45 deg)
frame_rim_in_w  = rabbet_w;                         // 196.4 (diffuser/grid locate inside)
frame_rim_out_w = 198.6;
frame_rim_end   = 5.2;                              // Rear locating rim end Z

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

// 7 active M3 brass-insert standoffs (ruler-calibrated on user's P6 192x192 panel):
//   - Top/bottom rows: Y = +-87.2 mm, corners X = +-84.5 mm, centers X = 0
//   - Mid-left/mid-right: X = +-88.5 mm, Y = 0
//   - Rear top-left [-84.5, +87.2] omitted for Interstate 75 W clearance
// Each standoff has a 6.4 x 4.2 mm (or 4.2 x 6.4 mm) slotted bore (+-1.7 mm along-slot, +-0.6 mm cross-slot play).
insert_pitch_x  = 84.5;
insert_pitch_y  = 87.2;
insert_mid_x    = 88.5;
panel_standoff_specs = [
    [  insert_pitch_x,  insert_pitch_y, 6.4, 4.2 ],  // TR
    [  0.0,             insert_pitch_y, 4.2, 6.4 ],  // TC
    [ -insert_mid_x,    0.0,            6.4, 4.2 ],  // ML
    [  insert_mid_x,    0.0,            6.4, 4.2 ],  // MR
    [ -insert_pitch_x, -insert_pitch_y, 6.4, 4.2 ],  // BL
    [  0.0,            -insert_pitch_y, 4.2, 6.4 ],  // BC
    [  insert_pitch_x, -insert_pitch_y, 6.4, 4.2 ]   // BR
];
panel_standoff_positions = [ for (s = panel_standoff_specs) [s[0], s[1]] ];
standoff_od     = 10.4;
standoff_cbore_depth = 19.5; // From z_cover_out inward; leaves ~7 mm screw shaft for M3x12

// --- Rear Electronics Alignment (Interstate 75 W at rear top-left = -X, +Y) ---
// Seen from the BACK, +X is to the right, so "N mm from the rear-left edge"
// means x = -96 + N.
// User measurement: UGREEN 90-deg USB-C port center is 65 mm from rear-left, 68 mm from top
usbc_x          = -(panel_w / 2) + 65.0; // -31.0 mm
usbc_y          = (panel_h / 2) - 68.0; // +28.0 mm
usbc_cutout_w   = 16.5;                 // Recessed plug pocket for bulky USB-C cable overmolds
usbc_cutout_h   = 24.0;
cable_channel_w = 12.5;
cable_channel_d = 2.2;
heel_notch_w    = 14.0;

// Interstate 75 W onboard buttons (from the rear photo; used only in the hardware mockup)
// A & B sit ~12 mm from panel top, ~22.3 mm and ~27.5 mm from rear-left
btn_a_pos       = [-73.7, 84.0];
btn_b_pos       = [-68.5, 84.0];
// RST & BOOT sit ~72.5 mm from panel top, ~22.3 mm and ~27.5 mm from rear-left
rst_pos         = [-73.7, 23.5];
boot_pos        = [-68.5, 23.5];
pinhole_d       = 2.4;

// --- Side A/B Buttons (6x6x5 mm 2-pin tactile switches behind the right wall) ---
// The onboard Interstate 75 W A/B switches are NOT used. Two external tactile
// switches are wired to spare header pins (A1/GP27 and A2/GP28 -> GND) and read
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
