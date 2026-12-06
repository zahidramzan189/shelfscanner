"""Deterministic synthetic book covers + camera-photo simulation.

Why synthetic: real cover art is copyrighted and this repository cannot ship
it. For development and evaluation we render a distinct, deterministic cover
per catalog entry (palette, motif and typography seeded from the title) and
then simulate phone photos of it (perspective, background clutter, blur,
noise, lighting, JPEG artefacts).

Evaluation numbers produced on this data measure the pipeline on *these*
covers only; they are not a claim about accuracy on real-world photos.
"""
from __future__ import annotations

import hashlib
import io
import os
import random

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

_FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation",
              "/usr/share/fonts/dejavu", "/Library/Fonts", "/System/Library/Fonts/Supplemental",
              os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts")]
# Linux (DejaVu/Liberation), Windows (Georgia/Arial/Times) and macOS names. Without any
# TrueType font Pillow's tiny bitmap font is used and covers become far less distinctive.
_FONT_FILES = ["DejaVuSerif-Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSerif-Bold.ttf",
               "LiberationSans-Bold.ttf", "georgiab.ttf", "arialbd.ttf", "timesbd.ttf",
               "Georgia Bold.ttf", "Arial Bold.ttf", "DejaVuSans.ttf", "arial.ttf"]


def _font(size: int, idx: int = 0) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = _FONT_FILES[idx:] + _FONT_FILES[:idx]
    for d in _FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)  # Pillow >= 10.1 scales its built-in font


def _rng(key: str) -> random.Random:
    return random.Random(int(hashlib.sha256(key.encode()).hexdigest()[:16], 16))


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render_cover(title: str, author: str, size: tuple[int, int] = (600, 900)) -> Image.Image:
    r = _rng(title + "|" + author)
    w, h = size
    base = tuple(r.randint(20, 200) for _ in range(3))
    accent = tuple(r.randint(80, 255) for _ in range(3))
    img = Image.new("RGB", size, base)
    d = ImageDraw.Draw(img)
    # vertical gradient
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(base[i] * (1 - 0.5 * t) + accent[i] * 0.25 * t) for i in range(3)))
    motif = r.randint(0, 3)
    for _ in range(r.randint(4, 9)):
        col = tuple(r.randint(0, 255) for _ in range(3))
        x0, y0 = r.randint(-100, w), r.randint(int(h * 0.35), h)
        s = r.randint(60, 260)
        if motif == 0:
            d.ellipse([x0, y0, x0 + s, y0 + s], fill=col)
        elif motif == 1:
            d.rectangle([x0, y0, x0 + s, y0 + s // 2], fill=col)
        elif motif == 2:
            d.polygon([(x0, y0), (x0 + s, y0), (x0 + s // 2, y0 - s)], fill=col)
        else:
            d.line([(x0, y0), (x0 + s, y0 - s)], fill=col, width=r.randint(6, 24))
    # title panel for legibility
    panel_top = int(h * r.uniform(0.06, 0.14))
    d.rectangle([30, panel_top, w - 30, panel_top + int(h * 0.36)], fill=(250, 248, 240) if sum(accent) > 380 else (18, 22, 34))
    fg = (20, 20, 30) if sum(accent) > 380 else (245, 240, 230)
    font_idx = r.randint(0, 1)
    tsize = 64 if len(title) < 18 else 50 if len(title) < 34 else 40
    tfont = _font(tsize, font_idx)
    y = panel_top + 24
    for line in _wrap(d, title.upper(), tfont, w - 100)[:4]:
        lw = d.textlength(line, font=tfont)
        d.text(((w - lw) / 2, y), line, font=tfont, fill=fg)
        y += int(tsize * 1.15)
    afont = _font(34, 1 - font_idx)
    aw = d.textlength(author, font=afont)
    d.rectangle([0, h - 110, w, h], fill=(12, 14, 22))
    d.text(((w - aw) / 2, h - 80), author, font=afont, fill=(235, 230, 220))
    return img


def simulate_photo(cover: Image.Image, seed: int, difficulty: str = "medium") -> bytes:
    """Place the cover in a cluttered scene with perspective, blur, noise and lighting changes."""
    r = random.Random(seed)
    nr = np.random.default_rng(seed)
    lvl = {"easy": 0.4, "medium": 1.0, "hard": 1.6}[difficulty]
    cov = cv2.cvtColor(np.asarray(cover), cv2.COLOR_RGB2BGR)
    ch, cw = cov.shape[:2]
    W, H = 1000, 1300
    bg = np.full((H, W, 3), [r.randint(60, 200) for _ in range(3)], np.uint8)
    for _ in range(12):  # background clutter
        c = tuple(int(x) for x in nr.integers(0, 255, 3))
        cv2.rectangle(bg, tuple(int(x) for x in nr.integers(0, W, 2)), tuple(int(x) for x in nr.integers(0, W, 2)), c, -1)
    bg = cv2.GaussianBlur(bg, (31, 31), 0)
    scale = r.uniform(0.75, 0.95)
    tw, th = int(W * scale * 0.8), int(H * scale * 0.8)
    ox, oy = (W - tw) // 2 + r.randint(-40, 40), (H - th) // 2 + r.randint(-40, 40)
    j = 60 * lvl
    dst = np.float32([[ox + r.uniform(-j, j), oy + r.uniform(-j, j)], [ox + tw + r.uniform(-j, j), oy + r.uniform(-j, j)],
                      [ox + tw + r.uniform(-j, j), oy + th + r.uniform(-j, j)], [ox + r.uniform(-j, j), oy + th + r.uniform(-j, j)]])
    src = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    m = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(cov, m, (W, H))
    mask = cv2.warpPerspective(np.full((ch, cw), 255, np.uint8), m, (W, H))
    scene = np.where(mask[..., None] > 0, warped, bg)
    # lighting gradient + brightness/contrast jitter
    grad = np.linspace(1 - 0.25 * lvl * r.random(), 1 + 0.15 * lvl * r.random(), W)[None, :, None]
    scene = np.clip(scene.astype(np.float32) * grad * r.uniform(0.8, 1.15) + r.uniform(-20, 20) * lvl, 0, 255)
    k = r.choice([1, 3, 5] if lvl < 1.5 else [3, 5, 7])
    if k > 1:
        scene = cv2.GaussianBlur(scene, (k, k), 0)
    scene = np.clip(scene + nr.normal(0, 6 * lvl, scene.shape), 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", scene, [cv2.IMWRITE_JPEG_QUALITY, r.randint(55, 85)])
    return buf.tobytes()


def cover_png_bytes(title: str, author: str) -> bytes:
    buf = io.BytesIO()
    render_cover(title, author).save(buf, format="PNG")
    return buf.getvalue()
