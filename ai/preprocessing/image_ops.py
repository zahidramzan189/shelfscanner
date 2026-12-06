"""Image decoding, validation and preprocessing.

Everything here works on numpy BGR arrays (OpenCV convention).
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
MIN_SIDE = 64
MAX_PIXELS = 40_000_000  # guards against decompression bombs


class ImageValidationError(ValueError):
    """Raised when an uploaded image is unusable."""


@dataclass
class DecodedImage:
    bgr: np.ndarray
    format: str
    mime_type: str
    width: int
    height: int


def decode_and_validate(data: bytes, max_bytes: int = 10 * 1024 * 1024) -> DecodedImage:
    """Decode bytes, verify the real format (not the client-declared MIME type) and apply EXIF rotation."""
    if not data:
        raise ImageValidationError("Empty file")
    if len(data) > max_bytes:
        raise ImageValidationError(f"File exceeds {max_bytes // (1024 * 1024)} MB limit")
    try:
        Image.MAX_IMAGE_PIXELS = MAX_PIXELS
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        img = Image.open(io.BytesIO(data))
        fmt = img.format or ""
        if fmt not in ALLOWED_FORMATS:
            raise ImageValidationError(f"Unsupported image format: {fmt or 'unknown'}")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ImageValidationError("File is not a valid image") from exc
    w, h = img.size
    if min(w, h) < MIN_SIDE:
        raise ImageValidationError(f"Image too small ({w}x{h}); minimum side is {MIN_SIDE}px")
    bgr = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
    return DecodedImage(bgr=bgr, format=fmt, mime_type=ALLOWED_FORMATS[fmt], width=w, height=h)


def resize_max(bgr: np.ndarray, max_side: int = 1280) -> np.ndarray:
    h, w = bgr.shape[:2]
    scale = max_side / max(h, w)
    if scale >= 1:
        return bgr
    return cv2.resize(bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)


def enhance_contrast(bgr: np.ndarray) -> np.ndarray:
    """CLAHE on the L channel — improves faded or unevenly lit covers."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)


def denoise(bgr: np.ndarray) -> np.ndarray:
    return cv2.bilateralFilter(bgr, d=5, sigmaColor=50, sigmaSpace=50)


def estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate dominant text skew in degrees from near-horizontal Hough lines."""
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=80,
                            minLineLength=max(20, gray.shape[1] // 6), maxLineGap=10)
    if lines is None:
        return 0.0
    angles = []
    for x1, y1, x2, y2 in np.asarray(lines).reshape(-1, 4):
        ang = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        if -20 < ang < 20:
            angles.append(ang)
    return float(np.median(angles)) if angles else 0.0


def deskew(bgr: np.ndarray, max_angle: float = 15.0) -> tuple[np.ndarray, float]:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    angle = estimate_skew_angle(gray)
    if abs(angle) < 0.5 or abs(angle) > max_angle:
        return bgr, 0.0
    h, w = bgr.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    rotated = cv2.warpAffine(bgr, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return rotated, angle


def ocr_binarize(bgr: np.ndarray) -> np.ndarray:
    """Grayscale + upscale + adaptive threshold for OCR on noisy photos."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    if max(gray.shape) < 1000:
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    gray = cv2.fastNlMeansDenoising(gray, h=10)
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10)


def to_jpeg_bytes(bgr: np.ndarray, quality: int = 85) -> bytes:
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ImageValidationError("Failed to encode image")
    return buf.tobytes()


def thumbnail(bgr: np.ndarray, max_side: int = 320) -> bytes:
    return to_jpeg_bytes(resize_max(bgr, max_side), quality=80)
