"""Model registry: which models are active, and whether they are healthy."""
from __future__ import annotations

import time

import numpy as np

from ai.embeddings.image import get_image_embedder
from ai.embeddings.text import get_text_embedder
from ai.ocr.engine import get_engine
from ai.recognition.pipeline import PIPELINE_VERSION


def active_models() -> list[dict]:
    img, txt, ocr = get_image_embedder(), get_text_embedder(), get_engine()
    return [
        {"name": img.name, "version": img.version, "kind": "image_embedding", "dim": img.dim},
        {"name": txt.name, "version": txt.version, "kind": "text_embedding", "dim": txt.dim},
        {"name": ocr.name, "version": "n/a", "kind": "ocr", "dim": None},
        {"name": "orb-ransac", "version": "1.0", "kind": "geometric_verification", "dim": None},
        {"name": "recognition-pipeline", "version": PIPELINE_VERSION, "kind": "pipeline", "dim": None},
    ]


def health_check() -> dict:
    """Run each model on a tiny synthetic input and time it."""
    out = {}
    t = time.perf_counter()
    try:
        v = get_image_embedder().embed(np.full((96, 64, 3), 128, np.uint8))
        out["image_embedding"] = {"ok": bool(np.isfinite(v).all()), "ms": round((time.perf_counter() - t) * 1000, 1)}
    except Exception as exc:
        out["image_embedding"] = {"ok": False, "error": type(exc).__name__}
    t = time.perf_counter()
    try:
        v = get_text_embedder().embed_one("health check")
        out["text_embedding"] = {"ok": bool(np.isfinite(v).all()), "ms": round((time.perf_counter() - t) * 1000, 1)}
    except Exception as exc:
        out["text_embedding"] = {"ok": False, "error": type(exc).__name__}
    eng = get_engine()
    out["ocr"] = {"ok": eng.available(), "engine": eng.name}
    return out
