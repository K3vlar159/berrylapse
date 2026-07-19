#!/usr/bin/env python3
"""
Timelapse capture script for Raspberry Pi Zero W + Arducam IMX219.

A physical button (GPIO 5 by default) toggles recording:
short press/release starts a NEW clip if idle, or stops (finalizes) the
current clip if recording.

Usage:
    python3 timelapse.py

Repackage a clip into an mp4 container at 25fps
(no re-encoding, just sets playback speed):
    ffmpeg -r 25 -i clip_00001.h264 -c copy output.mp4
"""

import os
import re
import signal
import subprocess

from gpiozero import Button

# ---------- CONFIG ----------
INTERVAL = 0.5
OUTPUT_DIR = "/home/k3vlar/timelapse"
CLIP_PREFIX = "clip"
BUTTON_PIN = 5
RESOLUTION = (1920, 1080)
BITRATE = 8_000_000  # bits/sec, adjust for quality vs file size
# -----------------------------

FRAMERATE = 1.0 / INTERVAL

os.makedirs(OUTPUT_DIR, exist_ok=True)

button = Button(BUTTON_PIN, pull_up=True)

recording = False
proc = None  # current rpicam-vid subprocess


def next_clip_number():
    """Find the next unused clip number so we never overwrite an old clip."""
    existing = os.listdir(OUTPUT_DIR)
    numbers = [
        int(m.group())
        for f in existing
        if f.startswith(CLIP_PREFIX)
        for m in [re.search(r"\d+", f)]
        if m
    ]
    return (max(numbers) + 1) if numbers else 1


def start_recording():
    global proc, recording
    clip_num = next_clip_number()
    outfile = os.path.join(OUTPUT_DIR, f"{CLIP_PREFIX}_{clip_num:05d}.h264")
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
    print(f"Starting recording: {outfile}")
    proc = subprocess.Popen(cmd)
    recording = True


def stop_recording():
    global proc, recording
    if proc is not None and proc.poll() is None:
        print("Stopping recording, finalizing clip...")
        proc.terminate()
        proc.wait()
    recording = False
    print("Clip saved. Ready — press again to start the next clip.")


def on_button_released():
    if recording:
        stop_recording()
    else:
        start_recording()


button.when_released = on_button_released

print("Ready. Press the button to start recording a clip, press again to stop.")

try:
    signal.pause()
except KeyboardInterrupt:
    if recording:
        stop_recording()
