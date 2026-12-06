"""OCR engines behind one interface.

Order of preference (first available wins, overridable with ``OCR_ENGINE``):
  * ``easyocr``    — deep-learning OCR (CRAFT detector + CRNN), needs torch + model download
  * ``tesseract``  — LSTM Tesseract 5 via pytesseract, needs the tesseract binary
If none is available the engine reports ``available=False`` and the pipeline
continues with visual evidence only — it never invents text.
"""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache

import cv2
import numpy as np

from ai.ocr.isbn import extract_isbns
from ai.preprocessing.image_ops import ocr_binarize, resize_max

log = logging.getLogger(__name__)


@dataclass
class OcrLine:
    text: str
    confidence: float  # 0..1
    height: float      # bounding-box height in px — larger text is usually title


@dataclass
class OcrResult:
    engine: str
    available: bool
    lines: list[OcrLine] = field(default_factory=list)
    isbns: list[str] = field(default_factory=list)
    error: str | None = None

    @property
    def full_text(self) -> str:
        return "\n".join(line.text for line in self.lines)

    @property
    def mean_confidence(self) -> float:
        return float(np.mean([l.confidence for l in self.lines])) if self.lines else 0.0

    def to_dict(self) -> dict:
        return {
            "engine": self.engine, "available": self.available, "error": self.error,
            "text": self.full_text, "mean_confidence": round(self.mean_confidence, 4),
            "isbns": self.isbns,
            "lines": [{"text": l.text, "confidence": round(l.confidence, 4), "height": l.height} for l in self.lines],
        }


_CLEAN = re.compile(r"[^\w\s:&'\-.,!?]", re.UNICODE)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", _CLEAN.sub(" ", text)).strip()


class BaseOcrEngine:
    name = "none"

    def available(self) -> bool:
        return False

    def read(self, bgr: np.ndarray) -> list[OcrLine]:  # pragma: no cover - interface
        raise NotImplementedError


class TesseractEngine(BaseOcrEngine):
    name = "tesseract"

    def available(self) -> bool:
        try:
            import pytesseract
            pytesseract.get_tesseract_version()
            return True
        except Exception:
            return False

    def _read_one(self, img: np.ndarray, psm: int) -> list[OcrLine]:
        import pytesseract
        data = pytesseract.image_to_data(img, config=f"--oem 1 --psm {psm}", output_type=pytesseract.Output.DICT)
        groups: dict[tuple, list[int]] = {}
        for i, word in enumerate(data["text"]):
            if word.strip() and float(data["conf"][i]) > 0:
                key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
                groups.setdefault(key, []).append(i)
        lines = []
        for idxs in groups.values():
            text = normalize_text(" ".join(data["text"][i] for i in idxs))
            if len(text) < 2:
                continue
            conf = float(np.mean([float(data["conf"][i]) for i in idxs])) / 100.0
            height = float(np.median([data["height"][i] for i in idxs]))
            lines.append(OcrLine(text=text, confidence=conf, height=height))
        return lines

    def read(self, bgr: np.ndarray) -> list[OcrLine]:
        rgb = cv2.cvtColor(resize_max(bgr, 1600), cv2.COLOR_BGR2RGB)
        # Two passes: natural image (good for stylised cover text) and binarized (good for small print/ISBN).
        candidates = self._read_one(rgb, psm=11) + self._read_one(ocr_binarize(bgr), psm=11)
        best: dict[str, OcrLine] = {}
        for line in candidates:
            k = line.text.lower()
            if k not in best or line.confidence > best[k].confidence:
                best[k] = line
        return sorted(best.values(), key=lambda l: -l.height)


class EasyOcrEngine(BaseOcrEngine):
    name = "easyocr"

    def available(self) -> bool:
        try:
            import easyocr  # noqa: F401
            return True
        except Exception:
            return False

    @staticmethod
    @lru_cache(maxsize=1)
    def _reader():
        import easyocr
        return easyocr.Reader(["en"], gpu=False, verbose=False)

    def read(self, bgr: np.ndarray) -> list[OcrLine]:
        results = self._reader().readtext(cv2.cvtColor(resize_max(bgr, 1600), cv2.COLOR_BGR2RGB))
        lines = []
        for box, text, conf in results:
            ys = [p[1] for p in box]
            t = normalize_text(text)
            if len(t) >= 2:
                lines.append(OcrLine(text=t, confidence=float(conf), height=float(max(ys) - min(ys))))
        return sorted(lines, key=lambda l: -l.height)


_ENGINES = {"tesseract": TesseractEngine, "easyocr": EasyOcrEngine}


@lru_cache(maxsize=1)
def get_engine() -> BaseOcrEngine:
    preferred = os.getenv("OCR_ENGINE", "auto").lower()
    order = [preferred] if preferred in _ENGINES else ["easyocr", "tesseract"]
    for name in order:
        engine = _ENGINES[name]()
        if engine.available():
            log.info("OCR engine selected: %s", name)
            return engine
    log.warning("No OCR engine available; OCR evidence disabled")
    return BaseOcrEngine()


def run_ocr(bgr: np.ndarray, engine: BaseOcrEngine | None = None) -> OcrResult:
    engine = engine or get_engine()
    if not engine.available():
        return OcrResult(engine=engine.name, available=False, error="No OCR engine installed")
    try:
        lines = engine.read(bgr)
    except Exception as exc:  # OCR failure must not kill the scan
        log.exception("OCR failed")
        return OcrResult(engine=engine.name, available=True, error=f"OCR failed: {type(exc).__name__}")
    text = "\n".join(l.text for l in lines)
    return OcrResult(engine=engine.name, available=True, lines=lines, isbns=extract_isbns(text))
