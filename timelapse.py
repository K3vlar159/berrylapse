#!/usr/bin/env python3
"""
Timelapse capture script for Raspberry Pi Zero W + Arducam IMX219.

Button behavior:
- Main button (GPIO 5 by default):
    SHORT press/release  -> toggle recording: start a NEW clip if idle,
    or stop (finalize) the current clip if recording.
    LONG press (hold >= HOLD_TIME seconds) -> stop any active recording
    and safely shut down the Pi.
- Photo button (GPIO 27 by default):
    Takes a single JPEG photo. Only works while NOT recording video

LED (GPIO 17 by default):
- ON at LED_BRIGHTNESS once the script has finished starting up and is
  ready to record.
- Blinks every LED_BLINK_INTERVAL seconds while a clip is being recorded.
- double blink when photo is captured

Usage:
    python3 timelapse.py

Rrepackage a clip into an mp4 container at
25fps (no re-encoding, just sets playback speed):
    ffmpeg -r 25 -i clip_00001.h264 -c copy output.mp4
"""

import os
import re
import time
import signal
import subprocess
import threading

from gpiozero import PWMLED, Button

# ---------- CONFIG ----------
SPEEDUP = 5
PLAYBACK_FPS = 25
OUTPUT_DIR = "/home/k3vlar/timelapse"
CLIP_PREFIX = "clip"
LED_PIN = 17
BUTTON_PIN = 5
PHOTO_BUTTON_PIN = 27           # second button — takes a JPEG photo (only when idle)
HOLD_TIME = 2                   # seconds to hold button before shutdown triggers
RESOLUTION = (1920, 1080)
BITRATE = 8_000_000             # bits/sec, adjust for quality vs file size
LED_BLINK_INTERVAL = 4.0        # seconds between LED blinks while recording
LED_BLINK_TIME = 0.25
LED_BRIGHTNESS = 0.1
PHOTO_LED_BLINK_TIME = 0.1     # LED flash to confirm a photo was taken
PHOTO_RESOLUTION = (1920, 1080) # full sensor resolution — set None to use rpicam-still's default
DENOISE_MODE = "cdn_off"         # off / cdn_off / cdn_fast / cdn_hq — runs on the ISP, free on CPU
# -----------------------------

INTERVAL = SPEEDUP/PLAYBACK_FPS
FRAMERATE = 1.0 / INTERVAL

os.makedirs(OUTPUT_DIR, exist_ok=True)

status_led = PWMLED(LED_PIN)
button = Button(BUTTON_PIN, pull_up=True, hold_time=HOLD_TIME)
photo_button = Button(PHOTO_BUTTON_PIN, pull_up=True)

running = True          # overall program loop (False only on real shutdown/Ctrl+C)
recording = False       # whether a clip is currently being recorded
shutdown_requested = False
held_triggered = False  # guards against a long-hold also firing the short-press toggle
proc = None              # current rpicam-vid subprocess
blink_thread = None
photo_taking = False    # guards against overlapping photo captures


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


def next_photo_number():
    """Find the next unused photo number so we never overwrite an old photo."""
    existing = os.listdir(OUTPUT_DIR)
    numbers = [
        int(m.group())
        for f in existing
        if f.startswith("photo")
        for m in [re.search(r"\d+", f)]
        if m
    ]
    return (max(numbers) + 1) if numbers else 1


def take_photo():
    global photo_taking
    if recording:
        print("Photo button ignored — camera is busy recording video.")
        return
    if photo_taking:
        return  # already mid-capture, ignore extra presses
    photo_taking = True
    try:
        photo_num = next_photo_number()
        outfile = os.path.join(OUTPUT_DIR, f"photo_{photo_num:05d}.jpg")
        print(f"Taking photo: {outfile}")
        status_led.off()
        cmd = ["rpicam-still", "-n", "--immediate", "-o", outfile]
        if PHOTO_RESOLUTION is not None:
            cmd += ["--width", str(PHOTO_RESOLUTION[0]),
                    "--height", str(PHOTO_RESOLUTION[1])]
        subprocess.run(cmd, check=False)
        # quick double-flash to confirm the photo was saved
        for _ in range(2):
            status_led.value = LED_BRIGHTNESS
            time.sleep(PHOTO_LED_BLINK_TIME)
            status_led.off()
            time.sleep(PHOTO_LED_BLINK_TIME)
        status_led.value = LED_BRIGHTNESS  # back to ready
        print("Photo saved.")
    finally:
        photo_taking = False


def blink_loop():
    """While recording: LED blinks. Stops (and caller restores solid ON) once recording ends."""
    while recording:
        status_led.value = LED_BRIGHTNESS
        time.sleep(LED_BLINK_TIME)
        status_led.off()
        time.sleep(max(0, LED_BLINK_INTERVAL - LED_BLINK_TIME))


def start_recording():
    global proc, recording, blink_thread
    clip_num = next_clip_number()
    outfile = os.path.join(OUTPUT_DIR, f"{CLIP_PREFIX}_{clip_num:05d}.h264")
    cmd = [
        "rpicam-vid",
        "-t", "0",
        "--framerate", f"{FRAMERATE:.4f}",
        "--width", str(RESOLUTION[0]),
        "--height", str(RESOLUTION[1]),
        "--bitrate", str(BITRATE),
        "--denoise", DENOISE_MODE,
        "-n",
        "-o", outfile,
    ]
    print(f"Starting recording: {outfile}")
    proc = subprocess.Popen(cmd)
    recording = True
    blink_thread = threading.Thread(target=blink_loop, daemon=True)
    blink_thread.start()


def stop_recording():
    global proc, recording
    if proc is not None and proc.poll() is None:
        print("Stopping recording, finalizing clip...")
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    recording = False
    # blink_loop's own thread will exit on its next check; give it a moment,
    # then restore solid ON to show we're ready for the next clip
    time.sleep(LED_BLINK_TIME + 0.05)
    status_led.value = LED_BRIGHTNESS
    print("Clip saved. Ready — press again to start the next clip.")


def on_button_released():
    global held_triggered
    if held_triggered:
        # this release follows a long hold that already triggered shutdown —
        # don't also toggle recording
        held_triggered = False
        return
    if recording:
        stop_recording()
    else:
        start_recording()


def on_button_held():
    global held_triggered, running, shutdown_requested
    held_triggered = True
    shutdown_requested = True
    running = False
    print("Long press detected — stopping and shutting down...")


button.when_released = on_button_released
button.when_held = on_button_held
photo_button.when_released = take_photo


def handle_sigterm(signum, frame):
    global running
    running = False


signal.signal(signal.SIGTERM, handle_sigterm)
signal.signal(signal.SIGINT, handle_sigterm)

print("Ready. Short-press the button to start recording a clip, "
      "press again to stop. Hold 2s to shut down.")
status_led.value = LED_BRIGHTNESS  # solid ON = ready to record

try:
    while running:
        time.sleep(0.2)
        if recording and proc is not None and proc.poll() is not None:
            print("rpicam-vid exited unexpectedly.")
            recording = False
            status_led.value = LED_BRIGHTNESS
finally:
    if recording:
        stop_recording()
    status_led.off()
    print("Exiting.")
    if shutdown_requested:
        os.system("sudo shutdown -h now")
