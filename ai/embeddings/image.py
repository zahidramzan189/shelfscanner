"""Image embedders.

* ``CoverFeatureEmbedder`` (baseline, always available, CPU, no weights):
  a 512-d hand-engineered descriptor = HSV colour histogram (128) + centred
  16x16 luminance thumbnail (256) + 4x4 grid of gradient-orientation
  histograms (128). Each block is L2-normalised and weighted. It is good at
  near-duplicate matching of the *same cover* under blur, noise, lighting and
  mild perspective change, which is the core recognition task. It is not a
  semantic model. See docs/MODEL_EVALUATION.md for measured accuracy.

* ``ClipEmbedder`` (optional): OpenCLIP ViT-B/32 (512-d). Enabled when
  ``IMAGE_EMBEDDER=clip`` and ``open_clip_torch`` + weights are installed.

Both produce 512-d unit vectors so the database column is model-agnostic,
but vectors from different models are NOT comparable — every stored
embedding is tagged with ``model_name`` and the catalog must be re-indexed
after switching models (``python -m app.reindex``).
"""
from __future__ import annotations

import logging
import os
from functools import lru_cache

import cv2
import numpy as np

log = logging.getLogger(__name__)
IMAGE_DIM = 512


def _l2(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


class ImageEmbedder:
    name: str = "base"
    version: str = "0"
    dim: int = IMAGE_DIM

    @property
    def model_id(self) -> str:
        return f"{self.name}@{self.version}"

    def embed(self, bgr: np.ndarray) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError


class CoverFeatureEmbedder(ImageEmbedder):
    name = "cover-features"
    version = "1.0"

    def embed(self, bgr: np.ndarray) -> np.ndarray:
        img = cv2.resize(bgr, (128, 192), interpolation=cv2.INTER_AREA)
        img = cv2.GaussianBlur(img, (3, 3), 0)  # suppress sensor noise before features

        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1, 2], None, [8, 4, 4], [0, 180, 0, 256, 0, 256]).flatten()
        color = _l2(np.sqrt(hist))  # Hellinger mapping

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        thumb = cv2.resize(gray, (16, 16), interpolation=cv2.INTER_AREA).flatten()
        thumb = _l2(thumb - thumb.mean())

        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
        ang = np.mod(ang, 180.0)
        bins = np.minimum((ang / 22.5).astype(int), 7)
        h, w = gray.shape
        grad = []
        for gy_i in range(4):
            for gx_i in range(4):
                sl = (slice(gy_i * h // 4, (gy_i + 1) * h // 4), slice(gx_i * w // 4, (gx_i + 1) * w // 4))
                grad.append(np.bincount(bins[sl].ravel(), weights=mag[sl].ravel(), minlength=8))
        edges = _l2(np.sqrt(np.concatenate(grad)))

        vec = np.concatenate([0.45 * color, 0.35 * thumb, 0.55 * edges]).astype(np.float32)
        assert vec.shape[0] == IMAGE_DIM
        return _l2(vec)


class ClipEmbedder(ImageEmbedder):  # pragma: no cover - requires torch + weights
    name = "openclip-vit-b-32"
    version = "laion2b_s34b_b79k"

    def __init__(self) -> None:
        import open_clip
        import torch
        self._torch = torch
        self.model, _, self.preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained=self.version)
        self.model.eval()

    def embed(self, bgr: np.ndarray) -> np.ndarray:
        from PIL import Image
        img = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        with self._torch.no_grad():
            feats = self.model.encode_image(self.preprocess(img).unsqueeze(0))
        return _l2(feats[0].cpu().numpy().astype(np.float32))


@lru_cache(maxsize=1)
def get_image_embedder() -> ImageEmbedder:
    choice = os.getenv("IMAGE_EMBEDDER", "cover-features").lower()
    if choice == "clip":
        try:
            return ClipEmbedder()
        except Exception as exc:
            log.warning("CLIP unavailable (%s); falling back to cover-features baseline", exc)
    return CoverFeatureEmbedder()
