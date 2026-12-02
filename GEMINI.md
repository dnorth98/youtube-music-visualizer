# Interstate 75W + Python + 3D Enclosure Rules


## 1. Hardware & Firmware Safety (Interstate 75W)
- **No hardware/flash loops:** Never run `mpremote`, `rshell`, `ampy`, `picotool`, `cmake`, or `ninja` automatically. Write the MicroPython/C++ code and let me flash and test on the Interstate 75W board.
- **Keep firmware lightweight:** Target Pimoroni Interstate 75W (RP2040/RP2350) memory limits. Do not import heavy desktop Python libraries into the microcontroller frontend code.
- **Explicit pinout/matrix config:** Always ask before changing HUB75 LED matrix dimensions (e.g., 64x32, 64x64, 128x64) or color bit-depth settings.


## 2. Python Backend & Execution Discipline
- **No automated test/server loops:** Never run `pytest`, `unittest`, `python -m ...`, or background servers automatically. After editing code, stop and ask me to run the script and paste any tracebacks.
- **One retry max:** If any terminal command or edit fails, stop immediately and show the exact error instead of retrying variations.


## 3. 3D Enclosure / OpenSCAD Rules
- **Never run `openscad` CLI automatically:** Edit only the `.scad` source files. Do not compile, render, or export `.stl` / `.3mf` files via terminal; I will preview (`F5`), render (`F6`), and export STLs in the OpenSCAD desktop app.
- **Scripted CAD only:** Never open, inspect, or generate raw `.stl`, `.obj`, `.step`, or `.3mf` mesh files.
- **Keep tolerances explicit:** Clearly state wall thickness, M2.5/M3 standoff hole diameters, diffuser slot clearance, and USB-C / HUB75 cable tolerances as variables at the top of the `.scad` script.


## 4. Context & Search Protection
- **Never read binary or mesh files:** Never open `.stl`, `.3mf`, `.obj`, `.step`, `.csg`, `.uf2`, `.bin`, `.elf`, or `.venv` files.
- **Targeted edits only:** Only read the specific file and line range needed for the task. Keep replies concise and show only changed code blocks.
