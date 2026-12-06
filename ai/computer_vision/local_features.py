"""Local-feature geometric verification (ORB + ratio test + RANSAC homography).

A book cover is a planar object, so a true match between a photo and a
catalog cover is explained by a single homography. The number of RANSAC
inliers is a strong, interpretable signal that is robust to background
clutter, perspective, partial occlusion and lighting — exactly where the
global embedding is weak.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from ai.preprocessing.image_ops import resize_max

N_FEATURES = 1500
RATIO = 0.75


@dataclass
class LocalFeatures:
    points: np.ndarray        # (N, 2) float32 keypoint coordinates
    descriptors: np.ndarray   # (N, 32) uint8 ORB descriptors

    def to_npz_bytes(self) -> bytes:
        import io
        buf = io.BytesIO()
        np.savez_compressed(buf, points=self.points, descriptors=self.descriptors)
        return buf.getvalue()

    @classmethod
    def from_npz_bytes(cls, data: bytes) -> "LocalFeatures":
        import io
        z = np.load(io.BytesIO(data))
        return cls(points=z["points"], descriptors=z["descriptors"])


def extract(bgr: np.ndarray, max_side: int = 800) -> LocalFeatures | None:
    gray = cv2.cvtColor(resize_max(bgr, max_side), cv2.COLOR_BGR2GRAY)
    kps, desc = cv2.ORB_create(N_FEATURES).detectAndCompute(gray, None)
    if desc is None or len(kps) < 10:
        return None
    return LocalFeatures(points=np.float32([k.pt for k in kps]), descriptors=desc)


_matcher = cv2.BFMatcher(cv2.NORM_HAMMING)


def count_inliers(query: LocalFeatures | None, ref: LocalFeatures | None) -> int:
    if query is None or ref is None:
        return 0
    matches = _matcher.knnMatch(query.descriptors, ref.descriptors, k=2)
    good = [m[0] for m in matches if len(m) == 2 and m[0].distance < RATIO * m[1].distance]
    if len(good) < 8:
        return 0
    src = query.points[[m.queryIdx for m in good]]
    dst = ref.points[[m.trainIdx for m in good]]
    _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
    return int(mask.sum()) if mask is not None else 0
