#!/usr/bin/env python3
"""
Timelapse capture prototype for Raspberry Pi Zero W + Arducam IMX219.

Captures a JPEG still every INTERVAL seconds using picamera2.

Usage:
    python3 timelapse.py
"""

import os
import time

from picamera2 import Picamera2

OUTPUT_DIR = "/home/k3vlar/timelapse"
INTERVAL = 0.6  # target seconds between stills

os.makedirs(OUTPUT_DIR, exist_ok=True)

picam2 = Picamera2()
picam2.configure(picam2.create_still_configuration())
picam2.start()

frame = 0
try:
    while True:
        start = time.time()
        outfile = os.path.join(OUTPUT_DIR, f"frame_{frame:05d}.jpg")
        picam2.capture_file(outfile)
        frame += 1
        elapsed = time.time() - start
        time.sleep(max(0, INTERVAL - elapsed))
except KeyboardInterrupt:
    pass
finally:
    picam2.stop()
