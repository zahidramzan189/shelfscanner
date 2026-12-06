"""Book-cover localisation via contour analysis + perspective correction.

Classical CV baseline: find the largest convex quadrilateral that covers a
reasonable share of the frame and warp it to a front-on rectangle. When no
such quad exists (cover fills the frame, cluttered background) the original
image is returned with ``detected=False`` so downstream stages still run.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class CoverDetection:
    image: np.ndarray
    detected: bool
    quad: list[list[int]] | None
    area_ratio: float


def _order_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    d = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(d)]
    rect[3] = pts[np.argmax(d)]
    return rect


def four_point_warp(image: np.ndarray, pts: np.ndarray) -> np.ndarray:
    rect = _order_points(pts.astype("float32"))
    tl, tr, br, bl = rect
    width = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    height = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    dst = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype="float32")
    m = cv2.getPerspectiveTransform(rect, dst)
    return cv2.warpPerspective(image, m, (width, height))


def _edge_support(edge_map: np.ndarray, quad: np.ndarray, samples: int = 40) -> float:
    """Fraction of points along the quad's sides that lie on an edge pixel."""
    h, w = edge_map.shape
    hits = total = 0
    for i in range(4):
        p, q = quad[i].astype(float), quad[(i + 1) % 4].astype(float)
        for t in np.linspace(0.05, 0.95, samples):
            x, y = (p + t * (q - p)).astype(int)
            if 0 <= x < w and 0 <= y < h:
                total += 1
                hits += edge_map[y, x] > 0
    return hits / total if total else 0.0


def detect_cover(bgr: np.ndarray, min_area_ratio: float = 0.2, max_area_ratio: float = 0.98) -> CoverDetection:
    h, w = bgr.shape[:2]
    scale = 600 / max(h, w)
    small = cv2.resize(bgr, (int(w * scale), int(h * scale))) if scale < 1 else bgr.copy()
    s = scale if scale < 1 else 1.0
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)
    frame_area = small.shape[0] * small.shape[1]
    best, best_score, best_area = None, 0.0, 0.0
    # Several edge maps: plain Canny, and Canny on heavier blurs (suppresses cover artwork edges).
    for blur, lo, hi in ((5, 40, 120), (9, 30, 90), (15, 20, 60)):
        g = cv2.GaussianBlur(lab, (blur, blur), 0)
        # Colour edges: a cover often differs from the background in hue but not brightness.
        edges = np.zeros(g.shape[:2], np.uint8)
        for ch in range(3):
            edges |= cv2.Canny(g[:, :, ch], lo if ch == 0 else lo // 2, hi if ch == 0 else hi // 2)
        support_map = cv2.dilate(edges, np.ones((5, 5), np.uint8))
        edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
        contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in sorted(contours, key=cv2.contourArea, reverse=True)[:25]:
            for shape in (c, cv2.convexHull(c)):
                peri = cv2.arcLength(shape, True)
                for eps in (0.02, 0.035, 0.05):
                    approx = cv2.approxPolyDP(shape, eps * peri, True)
                    if len(approx) != 4 or not cv2.isContourConvex(approx):
                        continue
                    area = cv2.contourArea(approx)
                    ratio = area / frame_area
                    if not (min_area_ratio <= ratio <= max_area_ratio):
                        break
                    quad = approx.reshape(4, 2)
                    support = _edge_support(support_map, quad)
                    # Prefer large quads whose four sides are actually backed by edges.
                    score = ratio * support ** 3
                    if support >= 0.6 and score > best_score:
                        best, best_score, best_area = quad, score, area
                    break
    if best is None:
        return CoverDetection(image=bgr, detected=False, quad=None, area_ratio=1.0)
    quad = (best / s).astype(int)
    warped = four_point_warp(bgr, quad)
    if min(warped.shape[:2]) < 48:
        return CoverDetection(image=bgr, detected=False, quad=None, area_ratio=1.0)
    return CoverDetection(image=warped, detected=True, quad=quad.tolist(), area_ratio=float(best_area / frame_area))
