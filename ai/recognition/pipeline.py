"""Multi-evidence book recognition pipeline.

Stages (each recorded with timings in ``RecognitionResult.stages``):
  1. decode + validate         (ai.preprocessing.image_ops)
  2. preprocess                resize, CLAHE contrast, bilateral denoise, deskew
  3. cover detection           largest quad → perspective warp (ai.computer_vision)
  4. visual embedding          512-d image vector (ai.embeddings.image)
  5. catalog visual search     nearest covers by cosine similarity
  6. OCR                       text lines + checksum-valid ISBNs (ai.ocr)
  7. ISBN lookup               exact catalog match (strongest evidence)
  8. OCR text matching         fuzzy title/author matching against the catalog
  9. fusion + ranking          calibrated per-signal probabilities combined with noisy-OR
 10. decision                  confident / possible / uncertain — never forced

Stage 5b, geometric verification, re-scores the shortlist with ORB keypoint
matching + RANSAC homography inliers (ai.computer_vision.local_features).

The pipeline is storage-agnostic: the API passes a ``CatalogView``.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np
from rapidfuzz import fuzz

from ai.computer_vision.cover_detection import detect_cover
from ai.computer_vision.local_features import LocalFeatures, count_inliers, extract as extract_local
from ai.embeddings.image import ImageEmbedder, get_image_embedder
from ai.ocr.engine import BaseOcrEngine, OcrResult, run_ocr
from ai.preprocessing.image_ops import decode_and_validate, deskew, denoise, enhance_contrast, resize_max

PIPELINE_VERSION = "1.0.0"

# Calibration constants — tuned on the synthetic evaluation set (see ai/evaluation/recognition_eval.py).
VISUAL_LOW, VISUAL_HIGH = 0.70, 0.93       # cosine → probability ramp
TEXT_LOW, TEXT_HIGH = 0.55, 0.95           # fuzzy score → probability ramp
GEO_LOW, GEO_HIGH = 15, 60                 # RANSAC inliers → probability ramp
GEO_RATIO_LOW, GEO_RATIO_HIGH = 1.1, 2.0   # inliers vs best competing cover (distinctiveness)
CONFIDENT, POSSIBLE = 0.75, 0.45           # decision thresholds
VERIFY_ALL_UP_TO = 300                     # catalogs this small are verified exhaustively
SHORTLIST = 40                             # otherwise: top visual + text candidates
MARGIN_PENALTY_BELOW = 0.02                # visual top-1 vs top-2 cosine gap considered ambiguous


class CatalogView(Protocol):
    def isbn_lookup(self, isbn13: str) -> object | None: ...
    def visual_search(self, vector: np.ndarray, k: int) -> list[tuple[object, float]]: ...
    def text_entries(self) -> list[tuple[object, str, list[str]]]: ...  # (book_id, title, authors)
    def local_features(self, book_id: object) -> LocalFeatures | None: ...
    def size(self) -> int: ...


@dataclass
class Candidate:
    book_id: object
    confidence: float
    visual_similarity: float | None = None
    text_score: float | None = None
    isbn_match: bool = False
    inliers: int | None = None
    evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"book_id": str(self.book_id), "confidence": round(self.confidence, 4),
                "visual_similarity": None if self.visual_similarity is None else round(self.visual_similarity, 4),
                "text_score": None if self.text_score is None else round(self.text_score, 4),
                "isbn_match": self.isbn_match, "geometric_inliers": self.inliers, "evidence": self.evidence}


@dataclass
class RecognitionResult:
    status: str  # confident | possible | uncertain
    candidates: list[Candidate]
    ocr: OcrResult
    cover_detected: bool
    image_model: str
    stages: list[dict]
    processed_image: np.ndarray | None = None
    image_vector: np.ndarray | None = None

    @property
    def best(self) -> Candidate | None:
        return self.candidates[0] if self.candidates else None

    def summary(self) -> dict:
        return {"status": self.status, "pipeline_version": PIPELINE_VERSION, "image_model": self.image_model,
                "cover_detected": self.cover_detected, "stages": self.stages, "ocr": self.ocr.to_dict(),
                "candidates": [c.to_dict() for c in self.candidates]}


def _ramp(x: float, lo: float, hi: float) -> float:
    return float(np.clip((x - lo) / (hi - lo), 0.0, 1.0))


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s.lower()).split())


def text_match_score(ocr_lines: list[str], title: str, authors: list[str]) -> float:
    """0..1 similarity between OCR'd cover text and a catalog title/author pair."""
    if not ocr_lines:
        return 0.0
    lines = [_norm(l) for l in ocr_lines if l.strip()]
    full = " ".join(lines)
    t = _norm(title)
    if not t:
        return 0.0
    line_best = max(fuzz.ratio(l, t) for l in lines) / 100
    # token_set_ratio rewards a title whose words all appear somewhere in the OCR text,
    # but is too permissive for very short titles, so it is down-weighted there.
    set_score = fuzz.token_set_ratio(t, full) / 100 * (0.95 if len(t) >= 6 else 0.6)
    title_score = max(line_best, set_score)
    author_score = 0.0
    for a in authors:
        an = _norm(a)
        if an:
            surname = an.split()[-1]
            author_score = max(author_score, fuzz.token_set_ratio(an, full) / 100,
                               1.0 if len(surname) >= 4 and re.search(rf"\b{re.escape(surname)}\b", full) else 0.0)
    return 0.75 * title_score + 0.25 * author_score if author_score else 0.85 * title_score


def preprocess(bgr: np.ndarray) -> tuple[np.ndarray, bool, float]:
    img = resize_max(bgr, 1280)
    det = detect_cover(img)
    img = enhance_contrast(denoise(det.image))
    img, angle = deskew(img)
    return img, det.detected, angle


def recognize(image_bytes: bytes, catalog: CatalogView, *, embedder: ImageEmbedder | None = None,
              ocr_engine: BaseOcrEngine | None = None, top_k: int = 5, max_bytes: int = 10 * 1024 * 1024) -> RecognitionResult:
    stages: list[dict] = []

    def stage(name: str, t0: float, **info) -> None:
        stages.append({"stage": name, "ms": round((time.perf_counter() - t0) * 1000, 1), **info})

    t = time.perf_counter()
    decoded = decode_and_validate(image_bytes, max_bytes=max_bytes)
    stage("decode_validate", t, width=decoded.width, height=decoded.height, format=decoded.format)

    t = time.perf_counter()
    img, cover_detected, angle = preprocess(decoded.bgr)
    stage("preprocess_detect", t, cover_detected=cover_detected, deskew_degrees=round(angle, 2))

    embedder = embedder or get_image_embedder()
    t = time.perf_counter()
    vec = embedder.embed(img)
    visual_hits = catalog.visual_search(vec, max(top_k * 2, 10))
    stage("visual_search", t, model=embedder.model_id, hits=len(visual_hits))

    t = time.perf_counter()
    ocr = run_ocr(img, ocr_engine)
    stage("ocr", t, engine=ocr.engine, available=ocr.available, lines=len(ocr.lines), isbns=len(ocr.isbns))

    t = time.perf_counter()
    cands: dict[object, Candidate] = {}

    def cand(book_id) -> Candidate:
        if book_id not in cands:
            cands[book_id] = Candidate(book_id=book_id, confidence=0.0)
        return cands[book_id]

    for isbn in ocr.isbns:
        book_id = catalog.isbn_lookup(isbn)
        if book_id is not None:
            c = cand(book_id)
            c.isbn_match = True
            c.evidence.append(f"ISBN {isbn} read from image matches catalog")

    for book_id, sim in visual_hits:
        c = cand(book_id)
        c.visual_similarity = max(sim, c.visual_similarity or -1)

    if ocr.lines:
        line_texts = [l.text for l in ocr.lines]
        for book_id, title, authors in catalog.text_entries():
            score = text_match_score(line_texts, title, authors)
            if score >= TEXT_LOW:
                c = cand(book_id)
                c.text_score = score
    stage("candidate_generation", t, candidates=len(cands))

    t = time.perf_counter()
    query_local = extract_local(resize_max(decoded.bgr, 1280))
    if catalog.size() <= VERIFY_ALL_UP_TO:
        to_verify = [e[0] for e in catalog.text_entries()]
    else:
        ranked_pre = sorted(cands.values(), key=lambda c: -max(c.visual_similarity or 0, c.text_score or 0))
        to_verify = [c.book_id for c in ranked_pre[:SHORTLIST]]
    inliers = {}
    for book_id in to_verify:
        n = count_inliers(query_local, catalog.local_features(book_id))
        if n:
            inliers[book_id] = n
    for book_id, n in inliers.items():
        cand(book_id).inliers = n
    stage("geometric_verification", t, verified=len(to_verify), with_inliers=len(inliers))

    t = time.perf_counter()
    sims = sorted([h[1] for h in visual_hits], reverse=True)
    margin = sims[0] - sims[1] if len(sims) > 1 else 1.0
    for c in cands.values():
        p_vis = _ramp(c.visual_similarity, VISUAL_LOW, VISUAL_HIGH) if c.visual_similarity is not None else 0.0
        if p_vis and margin < MARGIN_PENALTY_BELOW and c.visual_similarity == (sims[0] if sims else None):
            p_vis *= 0.75  # two covers look almost identical — don't over-trust vision alone
        p_txt = _ramp(c.text_score, TEXT_LOW, TEXT_HIGH) if c.text_score is not None else 0.0
        p_isbn = 0.98 if c.isbn_match else 0.0
        p_geo = 0.0
        if c.inliers:
            rival = max([n for b, n in inliers.items() if b != c.book_id] or [0])
            p_geo = _ramp(c.inliers, GEO_LOW, GEO_HIGH) * _ramp(c.inliers / max(rival, 10), GEO_RATIO_LOW, GEO_RATIO_HIGH)
        c.confidence = 1 - (1 - p_vis * 0.5) * (1 - p_geo * 0.95) * (1 - p_txt * 0.9) * (1 - p_isbn)
        if p_geo > 0:
            c.evidence.append(f"{c.inliers} geometrically consistent keypoint matches")
        if p_vis > 0.3:
            c.evidence.append(f"cover visual similarity {c.visual_similarity:.3f}")
        if p_txt > 0:
            c.evidence.append(f"OCR text matches title/author ({c.text_score:.2f})")
    ranked = sorted(cands.values(), key=lambda c: -c.confidence)[:top_k]
    ranked = [c for c in ranked if c.confidence > 0.05]
    best = ranked[0].confidence if ranked else 0.0
    status = "confident" if best >= CONFIDENT else "possible" if best >= POSSIBLE else "uncertain"
    stage("fusion_ranking", t, status=status)

    return RecognitionResult(status=status, candidates=ranked, ocr=ocr, cover_detected=cover_detected,
                             image_model=embedder.model_id, stages=stages, processed_image=img, image_vector=vec)
