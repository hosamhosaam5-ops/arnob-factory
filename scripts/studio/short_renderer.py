"""Real 9:16 vertical short renderer for the merged Arnob+Muse studio.

Draws the original short characters (Zaatar the cat, Simsim the mouse,
Rayhan the dog, Laymouna the duck) as flat programmatic shapes with PIL,
composes scenes from a JSON storyboard, burns Arabic captions inside the
safe zones from short_9x16, synthesizes a simple original music bed, and
encodes an MP4 with ffmpeg. No external assets, no network, $0.
"""
from __future__ import annotations

import json
import math
import struct
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1920
FPS = 12
OUTLINE = (51, 38, 29)
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _ellipse(d, box, fill, width=7):
    d.ellipse(box, fill=fill, outline=OUTLINE, width=width)


def _eye(d, cx, cy, r=17, look=0):
    _ellipse(d, [cx - r, cy - r - 6, cx + r, cy + r + 6], (255, 255, 255), 5)
    d.ellipse([cx - 8 + look, cy - 8, cx + 8 + look, cy + 10], fill=OUTLINE)
    d.ellipse([cx - 3 + look, cy - 6, cx + 4 + look, cy + 1], fill=(255, 255, 255))


def draw_zaatar(d, x, y, s=1.0, bounce=0, look=0):
    """Cat: sage body, folded right ear, leaf spot, dotted yellow scarf."""
    y += bounce
    body, cream = (127, 169, 155), (243, 229, 195)
    # tail
    d.line([(x + 95 * s, y + 120 * s), (x + 175 * s, y + 60 * s),
            (x + 185 * s, y - 30 * s)], fill=(78, 122, 103), width=int(26 * s))
    d.ellipse([x + 168 * s, y - 52 * s, x + 202 * s, y - 18 * s], fill=cream, outline=OUTLINE, width=5)
    _ellipse(d, [x - 105 * s, y + 10 * s, x + 105 * s, y + 215 * s], body)
    _ellipse(d, [x - 62 * s, y + 70 * s, x + 62 * s, y + 205 * s], cream, 5)
    # ears: left upright, right folded (signature)
    d.polygon([(x - 88 * s, y - 78 * s), (x - 78 * s, y - 165 * s), (x - 18 * s, y - 112 * s)],
              fill=body, outline=OUTLINE)
    d.polygon([(x + 88 * s, y - 78 * s), (x + 96 * s, y - 128 * s), (x + 34 * s, y - 112 * s)],
              fill=body, outline=OUTLINE)
    d.polygon([(x + 96 * s, y - 128 * s), (x + 118 * s, y - 104 * s), (x + 70 * s, y - 96 * s)],
              fill=(242, 167, 167), outline=OUTLINE)
    _ellipse(d, [x - 100 * s, y - 125 * s, x + 100 * s, y + 60 * s], body)
    # leaf spot on forehead
    d.ellipse([x - 72 * s, y - 112 * s, x - 34 * s, y - 84 * s], fill=(78, 122, 103), outline=OUTLINE, width=4)
    _eye(d, x - 38 * s, y - 45 * s, int(17 * s), look)
    _eye(d, x + 38 * s, y - 45 * s, int(17 * s), look)
    _ellipse(d, [x - 52 * s, y - 8 * s, x + 2 * s, y + 34 * s], cream, 4)
    _ellipse(d, [x - 2 * s, y - 8 * s, x + 52 * s, y + 34 * s], cream, 4)
    d.polygon([(x - 13 * s, y - 12 * s), (x + 13 * s, y - 12 * s), (x, y + 4 * s)],
              fill=(217, 108, 117), outline=OUTLINE)
    for side in (-1, 1):
        for dy in (0, 14):
            d.line([(x + side * 55 * s, y + (2 + dy) * s), (x + side * 105 * s, y + (-4 + dy) * s)],
                   fill=OUTLINE, width=max(3, int(4 * s)))
    # scarf
    d.rounded_rectangle([x - 78 * s, y + 42 * s, x + 78 * s, y + 82 * s], radius=int(14 * s),
                        fill=(233, 180, 76), outline=OUTLINE, width=6)
    for dx in (-50, -16, 18, 52):
        d.ellipse([x + (dx - 7) * s, y + 55 * s, x + (dx + 7) * s, y + 69 * s], fill=(255, 243, 196))


def draw_simsim(d, x, y, s=1.0, bounce=0, look=0):
    """Mouse: tan body, cheek dots, spiral tail, coral scarf."""
    y += bounce
    body, cream = (201, 162, 126), (255, 240, 214)
    pts = [(x - 70 * s, y + 120 * s), (x - 140 * s, y + 90 * s), (x - 165 * s, y + 30 * s)]
    d.line(pts, fill=(229, 138, 165), width=max(4, int(9 * s)))
    d.arc([x - 195 * s, y - 12 * s, x - 140 * s, y + 42 * s], 0, 320,
          fill=(229, 138, 165), width=max(4, int(9 * s)))
    for side in (-1, 1):
        _ellipse(d, [x + side * 78 * s - 46 * s, y - 118 * s, x + side * 78 * s + 46 * s, y - 28 * s], body)
        _ellipse(d, [x + side * 78 * s - 28 * s, y - 100 * s, x + side * 78 * s + 28 * s, y - 46 * s],
                 (244, 184, 193), 4)
    _ellipse(d, [x - 82 * s, y + 25 * s, x + 82 * s, y + 205 * s], body)
    _ellipse(d, [x - 48 * s, y + 85 * s, x + 48 * s, y + 195 * s], cream, 5)
    _ellipse(d, [x - 88 * s, y - 82 * s, x + 88 * s, y + 70 * s], body)
    _ellipse(d, [x - 42 * s, y + 2 * s, x + 42 * s, y + 62 * s], cream, 4)
    _eye(d, x - 34 * s, y - 28 * s, int(16 * s), look)
    _eye(d, x + 34 * s, y - 28 * s, int(16 * s), look)
    d.ellipse([x - 12 * s, y + 6 * s, x + 12 * s, y + 28 * s], fill=(229, 138, 165), outline=OUTLINE, width=4)
    d.rounded_rectangle([x - 11 * s, y + 40 * s, x + 11 * s, y + 62 * s], radius=5,
                        fill=(255, 255, 255), outline=OUTLINE, width=4)
    for dx, dy in ((-62, 18), (-50, 34), (-70, 38)):
        d.ellipse([x + (dx - 6) * s, y + (dy - 6) * s, x + (dx + 6) * s, y + (dy + 6) * s],
                  fill=(122, 78, 45))
    d.rounded_rectangle([x - 66 * s, y + 58 * s, x + 66 * s, y + 94 * s], radius=int(13 * s),
                        fill=(231, 111, 81), outline=OUTLINE, width=6)


def draw_rayhan(d, x, y, s=1.0, bounce=0, look=0, wag=0):
    """Dog: caramel body, eye patch, spotted ear, blue bandana."""
    y += bounce
    body, cream, dark = (201, 139, 94), (247, 227, 195), (122, 78, 45)
    d.line([(x + 105 * s, y + 130 * s), (x + (175 + wag) * s, y + 55 * s)],
           fill=dark, width=int(24 * s))
    _ellipse(d, [x - 115 * s, y + 15 * s, x + 115 * s, y + 220 * s], body)
    _ellipse(d, [x - 66 * s, y + 80 * s, x + 66 * s, y + 210 * s], cream, 5)
    for side in (-1, 1):
        _ellipse(d, [x + side * 108 * s - 42 * s, y - 105 * s, x + side * 108 * s + 42 * s, y + 55 * s], dark)
    for dx, dy in ((-118, -60), (-96, -18)):
        d.ellipse([x + (dx - 13) * s, y + (dy - 13) * s, x + (dx + 13) * s, y + (dy + 13) * s], fill=cream)
    _ellipse(d, [x - 108 * s, y - 118 * s, x + 108 * s, y + 62 * s], body)
    _ellipse(d, [x - 88 * s, y - 92 * s, x - 8 * s, y - 8 * s], (138, 90, 54), 4)
    _eye(d, x - 46 * s, y - 48 * s, int(17 * s), look)
    _eye(d, x + 46 * s, y - 48 * s, int(17 * s), look)
    _ellipse(d, [x - 62 * s, y - 6 * s, x + 62 * s, y + 58 * s], cream, 4)
    _ellipse(d, [x - 26 * s, y - 14 * s, x + 26 * s, y + 20 * s], OUTLINE, 4)
    d.arc([x - 30 * s, y + 12 * s, x + 30 * s, y + 52 * s], 15, 165, fill=OUTLINE, width=max(4, int(6 * s)))
    d.polygon([(x - 80 * s, y + 58 * s), (x + 80 * s, y + 58 * s), (x, y + 140 * s)],
              fill=(77, 150, 255), outline=OUTLINE)
    d.line([(x - 58 * s, y + 74 * s), (x + 58 * s, y + 74 * s)], fill=(255, 255, 255), width=max(4, int(7 * s)))


def draw_laymouna(d, x, y, s=1.0, bounce=0, look=0):
    """Duck: yellow body, three head feathers, leaf bow, purple scarf."""
    y += bounce
    body, cream, orange = (246, 216, 96), (255, 243, 196), (242, 140, 40)
    for side in (-1, 1):
        d.ellipse([x + side * 58 * s - 26 * s, y + 198 * s, x + side * 58 * s + 26 * s, y + 224 * s],
                  fill=orange, outline=OUTLINE, width=5)
    _ellipse(d, [x - 100 * s, y + 20 * s, x + 100 * s, y + 212 * s], body)
    _ellipse(d, [x - 60 * s, y + 82 * s, x + 60 * s, y + 200 * s], cream, 5)
    for side in (-1, 1):
        d.ellipse([x + side * 88 * s - 34 * s, y + 62 * s, x + side * 88 * s + 34 * s, y + 168 * s],
                  fill=(233, 180, 76), outline=OUTLINE, width=6)
    _ellipse(d, [x - 90 * s, y - 112 * s, x + 90 * s, y + 58 * s], body)
    for dx, h in ((-30, 46), (0, 60), (30, 46)):
        d.line([(x + dx * s, y - 104 * s), (x + dx * 1.5 * s, y - (104 + h) * s)],
               fill=(233, 180, 76), width=int(15 * s))
        d.ellipse([x + dx * 1.5 * s - 11 * s, y - (118 + h) * s, x + dx * 1.5 * s + 11 * s, y - (96 + h) * s],
                  fill=(233, 180, 76), outline=OUTLINE, width=4)
    # leaf bow
    d.ellipse([x + 38 * s, y - 128 * s, x + 82 * s, y - 100 * s], fill=(95, 168, 107), outline=OUTLINE, width=4)
    d.ellipse([x + 62 * s, y - 140 * s, x + 100 * s, y - 108 * s], fill=(95, 168, 107), outline=OUTLINE, width=4)
    _eye(d, x - 36 * s, y - 48 * s, int(17 * s), look)
    _eye(d, x + 36 * s, y - 48 * s, int(17 * s), look)
    _ellipse(d, [x - 52 * s, y - 16 * s, x + 52 * s, y + 30 * s], orange, 5)
    d.line([(x - 50 * s, y + 8 * s), (x + 50 * s, y + 8 * s)], fill=OUTLINE, width=max(3, int(5 * s)))
    for side in (-1, 1):
        d.ellipse([x + side * 66 * s - 18 * s, y - 14 * s, x + side * 66 * s + 18 * s, y + 16 * s],
                  fill=(246, 166, 91))
    d.rounded_rectangle([x - 72 * s, y + 48 * s, x + 72 * s, y + 86 * s], radius=int(13 * s),
                        fill=(142, 108, 200), outline=OUTLINE, width=6)
    for dx in (-44, -14, 16, 46):
        d.ellipse([x + (dx - 7) * s, y + 60 * s, x + (dx + 7) * s, y + 74 * s], fill=(255, 255, 255))


DRAWERS = {"zaatar": draw_zaatar, "simsim": draw_simsim,
           "rayhan": draw_rayhan, "laymouna": draw_laymouna}
SCALES = {"zaatar": 1.0, "simsim": 0.62, "rayhan": 1.12, "laymouna": 0.82}


def draw_mic(d, x, y, s=1.0, tilt=0):
    d.line([(x, y + 60 * s), (x + tilt * s, y + 210 * s)], fill=(90, 90, 110), width=int(18 * s))
    _ellipse(d, [x - 58 * s, y - 95 * s, x + 58 * s, y + 70 * s], (231, 111, 81))
    for dy in (-55, -20, 15):
        d.arc([x - 52 * s, y + (dy - 22) * s, x + 52 * s, y + (dy + 22) * s], 0, 180,
              fill=(255, 243, 196), width=max(4, int(7 * s)))
    d.rounded_rectangle([x - 70 * s, y + 58 * s, x + 70 * s, y + 92 * s], radius=int(12 * s),
                        fill=(77, 150, 255), outline=OUTLINE, width=6)


def background(d, t):
    d.rectangle([0, 0, WIDTH, HEIGHT], fill=(168, 216, 234))
    d.ellipse([760, 90, 1010, 340], fill=(255, 224, 130), outline=OUTLINE, width=6)
    for cx, cy in ((180, 240), (520, 160)):
        for dx, dy, r in ((0, 0, 70), (80, 12, 55), (-80, 14, 52)):
            d.ellipse([cx + dx - r, cy + dy - r * 0.55, cx + dx + r, cy + dy + r * 0.55],
                      fill=(255, 255, 255))
    d.rectangle([0, 1330, WIDTH, HEIGHT], fill=(126, 190, 110))
    d.ellipse([-220, 1240, 700, 1520], fill=(141, 203, 122))
    d.ellipse([480, 1260, 1320, 1540], fill=(141, 203, 122))
    for i in range(14):
        fx = (i * 173 + 60) % WIDTH
        fy = 1420 + (i * 97) % 330
        col = [(231, 111, 81), (246, 216, 96), (255, 255, 255)][i % 3]
        for a in range(5):
            px = fx + 16 * math.cos(a * 1.256)
            py = fy + 16 * math.sin(a * 1.256)
            d.ellipse([px - 13, py - 13, px + 13, py + 13], fill=col)
        d.ellipse([fx - 9, fy - 9, fx + 9, fy + 9], fill=(233, 180, 76))


def caption(d, text, speaker=""):
    if not text:
        return
    font = _font(64)
    label = f"{speaker}: {text}" if speaker else text
    box = d.textbbox((0, 0), label, font=font, direction="rtl", language="ar")
    w = box[2] - box[0]
    while w > WIDTH - 140 and font.size > 34:
        font = _font(font.size - 6)
        box = d.textbbox((0, 0), label, font=font, direction="rtl", language="ar")
        w = box[2] - box[0]
    x = (WIDTH - w) / 2 - box[0]
    y = 1560
    d.rounded_rectangle([60, y - 26, WIDTH - 60, y + 118], radius=36,
                        fill=(255, 255, 255), outline=OUTLINE, width=6)
    d.text((x, y), label, font=font, fill=OUTLINE, direction="rtl", language="ar")


def title_banner(d, text):
    font = _font(84)
    box = d.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    w = box[2] - box[0]
    d.rounded_rectangle([(WIDTH - w) / 2 - 44, 300, (WIDTH + w) / 2 + 44, 452],
                        radius=44, fill=(255, 243, 196), outline=OUTLINE, width=7)
    d.text(((WIDTH - w) / 2 - box[0], 326), text, font=font, fill=OUTLINE,
           direction="rtl", language="ar")


def render_frame(scene, t_in_scene, title):
    img = Image.new("RGB", (WIDTH, HEIGHT), (168, 216, 234))
    d = ImageDraw.Draw(img)
    background(d, t_in_scene)
    if scene.get("title"):
        title_banner(d, title)
    if scene.get("cushion"):
        c = scene["cushion"]
        d.rounded_rectangle([c["x"] - 130, c["y"] - 70, c["x"] + 130, c["y"] + 90],
                            radius=48, fill=(142, 108, 200), outline=OUTLINE, width=7)
    for item in scene.get("characters", []):
        name = item["name"]
        x = item["x"] + item.get("moveX", 0) * min(1.0, t_in_scene / max(scene["seconds"], 0.1))
        bounce = -abs(math.sin(t_in_scene * 5 + item.get("phase", 0))) * item.get("bounce", 14)
        kw = {}
        if name == "rayhan":
            kw["wag"] = int(math.sin(t_in_scene * 10) * 26)
        DRAWERS[name](d, x, item["y"], SCALES[name] * item.get("scale", 1.0),
                      bounce=bounce, look=item.get("look", 0), **kw)
    mic = scene.get("mic")
    if mic:
        mx = mic["x"] + mic.get("moveX", 0) * min(1.0, t_in_scene / max(scene["seconds"], 0.1))
        my = mic["y"] + abs(math.sin(t_in_scene * 4)) * mic.get("hop", 0)
        draw_mic(d, mx, my, mic.get("scale", 1.0), tilt=int(math.sin(t_in_scene * 4) * 14))
    caption(d, scene.get("caption", ""), scene.get("speaker", ""))
    return img


def synth_music(path: Path, seconds: float):
    """Simple original pluck melody, generated sample by sample."""
    rate = 22050
    notes = [523.25, 587.33, 659.25, 783.99, 659.25, 587.33, 523.25, 440.0]
    frames = bytearray()
    total = int(seconds * rate)
    for i in range(total):
        t = i / rate
        idx = int(t / 0.5) % len(notes)
        local = t % 0.5
        env = math.exp(-local * 6)
        val = env * (0.55 * math.sin(2 * math.pi * notes[idx] * t)
                     + 0.2 * math.sin(2 * math.pi * notes[idx] * 2 * t))
        if int(t / 2) % 2 == 0:
            val += 0.12 * math.sin(2 * math.pi * 261.63 * t)
        frames += struct.pack("<h", int(max(-1, min(1, val)) * 12000))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(bytes(frames))


def render_short(storyboard: dict, out_path: Path) -> dict:
    scenes = storyboard["scenes"]
    total = sum(s["seconds"] for s in scenes)
    if total > 60:
        raise ValueError("SHORT_TOO_LONG")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    music = out_path.with_suffix(".music.wav")
    synth_music(music, total)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-",
         "-i", str(music), "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", str(out_path)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    frames = 0
    for scene in scenes:
        count = int(scene["seconds"] * FPS)
        for f in range(count):
            img = render_frame(scene, f / FPS, storyboard["title"])
            proc.stdin.write(img.tobytes())
            frames += 1
    proc.stdin.close()
    proc.wait()
    music.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise RuntimeError("FFMPEG_FAILED")
    return {"path": str(out_path), "seconds": total, "frames": frames,
            "width": WIDTH, "height": HEIGHT, "fps": FPS}


if __name__ == "__main__":
    board = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(render_short(board, Path(sys.argv[2])), ensure_ascii=False))
