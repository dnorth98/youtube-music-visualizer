"""Pytest configuration for host-side verification of RP2350 MicroPython firmware."""

import sys
from pathlib import Path

FIRMWARE_DIR = Path(__file__).resolve().parents[1]
if str(FIRMWARE_DIR) not in sys.path:
    sys.path.insert(0, str(FIRMWARE_DIR))
