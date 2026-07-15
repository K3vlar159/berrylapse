#!/usr/bin/env python3
"""
Timelapse capture script for Raspberry Pi Zero W + Arducam IMX219.

NOTE: an earlier picamera2-based JPEG-per-frame approach couldn't keep up
with the target interval on the Pi Zero W's CPU (~0.7s/frame actual vs a
0.6s target). This version offloads encoding to the VideoCore GPU via
rpicam-vid's hardware H.264 encoder instead of capturing individual JPEGs.

Usage:
    python3 timelapse.py

Repackage the recorded clip into an mp4 container at 25fps
(no re-encoding, just sets playback speed):
    ffmpeg -r 25 -i clip.h264 -c copy output.mp4
"""

import os
import subprocess

OUTPUT_DIR = "/home/k3vlar/timelapse"
INTERVAL = 0.5
FRAMERATE = 1.0 / INTERVAL
RESOLUTION = (1920, 1080)
BITRATE = 8_000_000  # bits/sec

os.makedirs(OUTPUT_DIR, exist_ok=True)

outfile = os.path.join(OUTPUT_DIR, "clip.h264")
cmd = [
    "rpicam-vid",
    "-t", "0",
    "--framerate", f"{FRAMERATE:.4f}",
    "--width", str(RESOLUTION[0]),
    "--height", str(RESOLUTION[1]),
    "--bitrate", str(BITRATE),
    "-n",
    "-o", outfile,
]

print(f"Recording to {outfile} — Ctrl+C to stop.")
subprocess.run(cmd)
