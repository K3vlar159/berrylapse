# Berrylapse

Chest-mounted timelapse camera for a Raspberry Pi Zero W. Started from a hike where I wanted to timelapse the whole trip, but my phone just couldn't keep up battery-wise. So I figured I'd build a small, cheap camera that could last the whole day and I wouldn't have to babysit it.

![Berrylapse in hand](photos/front_in_palm.jpg)

## Hardware

- Raspberry Pi Zero W
- Arducam IMX219
- LiPo cell + MH-CD42 (5V/2A output)
- USB-C breakout for charging
- 2x button (record / photo) + PWM LED
- 3rd button soldered onto the MH-CD42's KEY pin (10kΩ to GND) — physical power switch
- 3D printed case (see `stl/`)

## Controls

- **Power button** — wired straight to the MH-CD42's KEY pin, this is what actually turns the board on/off. Not software, just hardware.
- **Main button** — short press starts/stops recording a clip
- **Hold ~2s** — safely stops recording and shuts the Pi down
- **Photo button** — takes a JPEG, only works while not recording

LED:
- solid on = ready
- blinking = recording
- double blink = photo taken

## Running it

```
python3 timelapse.py
```

I run it as a systemd service so it starts on its own at boot (needs `GPIOZERO_PIN_FACTORY=lgpio` and `WorkingDirectory` set to the home folder).

## Config

The main knobs are at the top of the script:

- `SPEEDUP` — how many seconds of real time get squeezed into one second of the final video (at 25fps playback)
- `RESOLUTION`, `BITRATE` — quality/file size
- `DENOISE_MODE` — ISP denoise, runs on-chip for free (cdn_off / cdn_fast / cdn_hq)

## Processing a clip

`rpicam-vid` spits out a raw `.h264`, needs repackaging into mp4 (no re-encoding, just sets the framerate):

```
ffmpeg -r 25 -i clip_00001.h264 -c copy output.mp4
```

## Case

`stl/` has the parts to print — front, back, lens, and clip. The clip is optional, the case also has an eyelet for a chain/lanyard so you can just hang it around your neck instead.

The MH-CD42 has its own battery-status LEDs on the board, so I modeled a cutout into the case so you can actually see them.

![Case parts ready for assembly](photos/case_parts.jpg)
![Assembled](photos/assembly_2.jpg)
![Wearing it on a chain](photos/wearing_it_on_chain.jpg)

A photo taken with Berrylapse itself:

![Photo taken with Berrylapse](photos/taken_with_berrylapse.jpg)

## License

GPLv3, see `LICENSE`.
