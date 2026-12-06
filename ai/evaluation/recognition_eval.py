"""Recognition evaluation harness.

Builds an in-memory catalog from ai/datasets/seed_catalog.json with synthetic
covers, simulates N photos per book at a given difficulty, runs the full
recognition pipeline, and reports:

    top-1 / top-5 accuracy, accuracy of "confident" decisions (precision),
    coverage (share of scans given a confident answer), false-confident rate,
    per-stage latency, and results with/without OCR (ablation).

It also runs open-set probes: photos of covers NOT in the catalog, to measure
how often the system wrongly claims a confident match.

Usage:
    python -m ai.evaluation.recognition_eval --photos 3 --difficulty medium --out docs/eval_recognition.json
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
import zlib
from pathlib import Path

import numpy as np

from ai.computer_vision.local_features import extract as extract_local
from ai.embeddings.image import get_image_embedder
from ai.ocr.engine import BaseOcrEngine, get_engine
from ai.preprocessing.image_ops import decode_and_validate
from ai.recognition.pipeline import preprocess, recognize
from ai.datasets.synthetic_covers import render_cover, simulate_photo
from ai.semantic_search.vector_index import VectorIndex

ROOT = Path(__file__).resolve().parents[1]
UNSEEN = [("The Glass Orchard", "Imani Okafor"), ("Salt and Static", "R. Lindqvist"),
          ("Quiet Machines", "Teodor Varga"), ("Harbor of Small Lights", "Mei Tanaka"),
          ("The Cartographer's Daughter", "Lucia Ferraz"), ("Northbound", "Sam Achterberg")]


class MemoryCatalog:
    def __init__(self, books: list[dict], embedder) -> None:
        self.books = books
        vecs, self._local = [], {}
        for b in books:
            png = np.asarray(render_cover(b["title"], b["authors"][0]))[:, :, ::-1].copy()
            img, _, _ = preprocess(png)
            vecs.append(embedder.embed(img))
            self._local[b["id"]] = extract_local(png)
        self.index = VectorIndex(embedder.dim).build([b["id"] for b in books], np.stack(vecs))

    def isbn_lookup(self, isbn13):
        return None

    def visual_search(self, vector, k):
        return [(h.key, h.score) for h in self.index.search(vector, k)]

    def local_features(self, book_id):
        return self._local.get(book_id)

    def size(self):
        return len(self.books)

    def text_entries(self):
        return [(b["id"], b["title"], b["authors"]) for b in self.books]


def run(photos: int, difficulty: str, use_ocr: bool, books: list[dict], catalog: MemoryCatalog) -> dict:
    ocr = get_engine() if use_ocr else BaseOcrEngine()
    rows, lat = [], []
    for b in books:
        cover = render_cover(b["title"], b["authors"][0])
        for p in range(photos):
            data = simulate_photo(cover, seed=zlib.crc32(f"{b['id']}-{p}-{difficulty}".encode()), difficulty=difficulty)
            t = time.perf_counter()
            res = recognize(data, catalog, ocr_engine=ocr)
            lat.append((time.perf_counter() - t) * 1000)
            ids = [c.book_id for c in res.candidates]
            rows.append({"truth": b["id"], "top1": ids[0] if ids else None, "in_top5": b["id"] in ids[:5],
                         "status": res.status, "conf": res.best.confidence if res.best else 0.0})
    n = len(rows)
    confident = [r for r in rows if r["status"] == "confident"]
    open_set = []
    for title, author in UNSEEN:
        for p in range(photos):
            res = recognize(simulate_photo(render_cover(title, author), seed=p, difficulty=difficulty), catalog, ocr_engine=ocr)
            open_set.append(res.status)
    return {
        "difficulty": difficulty, "ocr": use_ocr, "ocr_engine": ocr.name, "scans": n,
        "top1_accuracy": round(sum(r["top1"] == r["truth"] for r in rows) / n, 4),
        "top5_accuracy": round(sum(r["in_top5"] for r in rows) / n, 4),
        "confident_coverage": round(len(confident) / n, 4),
        "confident_precision": round(sum(r["top1"] == r["truth"] for r in confident) / len(confident), 4) if confident else None,
        "open_set_probes": len(open_set),
        "open_set_false_confident_rate": round(open_set.count("confident") / len(open_set), 4),
        "latency_ms_median": round(statistics.median(lat), 1),
        "latency_ms_p95": round(float(np.percentile(lat, 95)), 1),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", type=int, default=2)
    ap.add_argument("--difficulty", nargs="+", default=["easy", "medium", "hard"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()
    data = json.loads((ROOT / "datasets" / "seed_catalog.json").read_text())["books"]
    books = [{**b, "id": i} for i, b in enumerate(data)]
    if args.limit:
        books = books[: args.limit]
    embedder = get_image_embedder()
    catalog = MemoryCatalog(books, embedder)
    report = {"dataset": "synthetic covers from seed_catalog.json (not real photos)", "catalog_size": len(books),
              "image_model": embedder.model_id, "results": []}
    for diff in args.difficulty:
        for use_ocr in (False, True):
            r = run(args.photos, diff, use_ocr, books, catalog)
            print(json.dumps(r))
            report["results"].append(r)
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
