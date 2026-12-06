# AI/ML pipeline

Everything lives in the framework-free `ai/` package and is imported by the API.

## 1. Book recognition (`ai/recognition/pipeline.py`)

```mermaid
flowchart TD
  A[Image bytes] --> B[decode_and_validate\nreal format check, size, min side, EXIF rotation, decompression-bomb guard]
  B --> C[preprocess\nresize → colour-edge cover detection + perspective warp → bilateral denoise → CLAHE → deskew]
  C --> D[Image embedding\n512-d CoverFeatureEmbedder or CLIP]
  D --> E[Visual shortlist\ncosine kNN: pgvector or NumPy]
  C --> F[OCR\nTesseract LSTM, 2 passes, or EasyOCR]
  F --> G[ISBN extraction\nglyph repair + checksum validation]
  G --> H[ISBN lookup\ncatalog, else Open Library / Google Books import]
  F --> I[Fuzzy title/author matching\nrapidfuzz]
  B --> J[ORB keypoints on the original photo]
  J --> K[Geometric verification\nratio test + RANSAC homography inliers vs every shortlisted cover]
  E & H & I & K --> L[Calibrated fusion\nnoisy-OR of per-signal probabilities]
  L --> M{best confidence}
  M -->|≥ 0.75| N[confident]
  M -->|0.45 – 0.75| O[possible + alternatives]
  M -->|< 0.45| P[uncertain: no best book is claimed]
```

### Signals and calibration

| Signal | Raw value | Probability mapping |
|---|---|---|
| ISBN (checksum-valid, found in catalog) | exact match | 0.98 |
| Geometric verification | RANSAC inliers `n`, best rival `r` | `ramp(n, 15, 60) × ramp(n / max(r,10), 1.1, 2.0)`: needs both enough inliers and a clear margin over the next cover |
| OCR text | fuzzy score 0–1 | `ramp(s, 0.55, 0.95)` |
| Global visual embedding | cosine | `ramp(c, 0.70, 0.93)`, ×0.75 if the top two are within 0.02 |

`confidence = 1 − (1 − 0.5·p_vis)(1 − 0.95·p_geo)(1 − 0.9·p_txt)(1 − p_isbn)`. The weights below 1 keep any single non-ISBN signal from claiming certainty on its own. Thresholds were tuned on the synthetic evaluation set (MODEL_EVALUATION.md), including **open-set probes** (books not in the catalog) to keep false "confident" answers at zero.

### Why geometric verification

The first version used only the global 512-d descriptor. On simulated photos it reached **20% top-1** without OCR, because background clutter and imperfect cover detection dominate a global descriptor. Adding ORB + RANSAC raised visual-only top-1 to 100% on the same data. A planar cover seen from any angle is related to the catalog cover by one homography, so a high consistent-inlier count is very hard to get by accident. Verification is exhaustive for catalogs ≤ 300 books and limited to the top 40 candidates (visual + OCR shortlist) above that.

### Models

| Component | Default (no extra installs) | Optional upgrade |
|---|---|---|
| Image embedding | `cover-features@1.0`: HSV histogram + luminance thumbnail + gradient-orientation grid, 512-d. Hand-engineered, no weights. | `IMAGE_EMBEDDER=clip`: OpenCLIP ViT-B/32 (laion2b), 512-d |
| OCR | Tesseract 5 LSTM | `OCR_ENGINE=easyocr` (CRAFT + CRNN) |
| Local features | ORB (1500 kp) + BFMatcher + RANSAC | — |
| Text embedding | `lexical-hash@1.0`: hashed word 1–2-grams + char 4-grams with a small concept-expansion table, 384-d. **Lexical, not neural.** | `TEXT_EMBEDDER=minilm`: all-MiniLM-L6-v2, 384-d |

Optional models need `pip install -r apps/api/requirements-ml-extra.txt` and their weights (downloaded on first use from Hugging Face / OpenCLIP). After switching, **re-index**: run `python -m app.reindex`. Stored vectors carry their model ID and stale ones are ignored.

## 2. Recommendations (`ai/recommendations/engine.py`)

- **Implicit feedback matrix** (`services/recommendations.py`): want-to-read 1.5, reading 2, finished 3, stopped −1, favourite +3, rating adds (r−3), confirmed scan +1.
- **Content-based**: cosine between a candidate and the weighted centroid of liked books' text embeddings (45%), genre affinity from onboarding plus library (35%), author affinity (20%); ×0.6 if outside preferred languages.
- **Item-item collaborative filtering**: cosine similarity between item columns. Enabled only with ≥ 3 users and ≥ 10 interactions; cached for 10 minutes.
- **Hybrid**: per-list max-normalised blend, 60% content + 40% CF. Falls back to content-only, then to **popularity** for users with neither preferences nor activity.
- Every recommendation carries human-readable `reasons` and its score `components`.
- **Similar books**: 55% text cosine + 30% genre Jaccard + 15% shared author.

## 3. Semantic search

Query → text embedding → cosine similarity (pgvector `<=>` + HNSW, or NumPy) → filters (genre, language, year) → pagination. Keyword search uses PostgreSQL `websearch_to_tsquery` over a GIN index plus normalised title/author matching and exact ISBN lookup.

## 4. Assistant (RAG)

Retrieve up to 6 catalog records (semantic + keyword) → JSON context → system prompt that forbids facts not in the records and claims of having read the book → stream from Anthropic Messages API or any OpenAI-compatible endpoint. With no provider configured, the assistant says so and lists the retrieved books. It never imitates an LLM.

## 5. Operations

- Every inference is logged in `model_inference_logs` (kind, model, latency, success). The admin console shows averages and failures.
- `ai/inference/registry.py` exposes the active models and a health check (embeds a synthetic input, checks the OCR engine).
- `model_versions` stores evaluation reports (attached by the seed script from `docs/eval_*.json`).
- User confirmations and corrections in `scan_history` are labelled data for error analysis and future fine-tuning.

## Path to better models

1. Collect confirmed and corrected scans (with consent) as real (photo, book) pairs.
2. Switch to CLIP embeddings for the shortlist; keep geometric verification as the precision stage.
3. Fine-tune CLIP's image tower with a contrastive loss on those pairs (add a training module under `ai/training/`). Evaluate on held-out *real* photos with the same harness.
4. Replace the lexical text embedder with MiniLM, or a fine-tuned bi-encoder, and re-run `recommendation_eval` on exported real interactions.
