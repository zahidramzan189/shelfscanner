# Model evaluation

All numbers below were produced by the harnesses in `ai/evaluation/` and saved verbatim in `docs/eval_recognition.json` and `docs/eval_recommendations.json`. Regenerate them with `make eval`. **Both datasets are synthetic** (see `ai/datasets/README.md`). They measure the pipeline's behaviour on controlled data, not accuracy on arbitrary real-world photos.

## Recognition

**Setup:** 58-book catalog with generated covers; 1 simulated phone photo per book per difficulty (perspective, clutter, lighting, blur, noise, JPEG); image model `cover-features@1.0` + ORB/RANSAC verification; OCR Tesseract 5. **Open-set probes:** 6 covers of books *not* in the catalog per configuration, to measure false confident claims.

| Difficulty | OCR | Top-1 | Top-5 | Confident coverage | Precision when confident | Open-set false "confident" | Median latency* |
|---|---|---|---|---|---|---|---|
| easy | off | 100% | 100% | 100% | 100% | 0 / 6 | 1.6 s |
| easy | on | 100% | 100% | 100% | 100% | 0 / 6 | 2.4 s |
| medium | off | 100% | 100% | 96.6% | 100% | 0 / 6 | 1.4 s |
| medium | on | 100% | 100% | 98.3% | 100% | 0 / 6 | 2.4 s |
| hard | off | 98.3% | 98.3% | 93.1% | 100% | 0 / 6 | 1.4 s |
| hard | on | 100% | 100% | 96.6% | 100% | 0 / 6 | 2.3 s |

\* Single CPU core, measured while the API test suite was running on the same machine. In isolation the earlier 20-book run measured ≈0.5 s without OCR and ≈1.5 s with OCR. Verification cost grows linearly with catalog size up to the 300-book exhaustive limit, then stays bounded by the 40-candidate shortlist.

**Reading the table**
- *Confident coverage* is the share of scans that got a "confident" verdict. The rest were "possible", with the right book offered for confirmation. Below 100% means the system chose to ask rather than guess.
- *Precision when confident* stayed at 100%, and no out-of-catalog book was ever claimed confidently. That is the property the thresholds were tuned for.
- OCR adds recall on hard photos (98.3% → 100% top-1) at ~1 s latency.

**Ablation that shaped the design:** with the global embedding alone (before geometric verification was added), top-1 on medium photos was **20%** (15-book quick run), because background clutter dominated the descriptor. Adding ORB + RANSAC verification brought it to 100%. See AI_ML_PIPELINE.md.

**Known gaps:**
- Synthetic covers share one template. Real covers vary far more, which helps discrimination, but real photos add glare, curvature, occlusion and spine-only views, which hurt it.
- Visually near-identical editions (same art, different publisher) can't be separated by vision. ISBN or OCR is required.
- No real-photo benchmark exists yet. The admin dashboard's *top guess confirmed by users* is the live metric to watch, and `confirmed` / `corrected` scans are the dataset to build next.

## Recommendations

**Setup:** 300 simulated users over the same catalog. Each prefers 1–2 genres (80% of their 5–12 interactions in those genres, 20% random). Per-user 80/20 split; models trained on the 80%, scored on the held-out 20%; K = 10; text embedder `lexical-hash@1.0`.

| Algorithm | Precision@10 | Recall@10 | NDCG@10 |
|---|---|---|---|
| Popularity baseline | 0.041 | 0.264 | 0.141 |
| Content-based | 0.077 | 0.439 | 0.313 |
| Item-item CF | 0.082 | 0.489 | 0.353 |
| **Hybrid (60/40)** | **0.085** | **0.492** | **0.368** |

Precision@10 is bounded by the small held-out set (1–3 items per user), so recall and NDCG are the more informative columns. The simulation rewards genre consistency by construction, which favours both CF and content-based methods. The ordering (hybrid > CF > content > popularity) is the useful result; the absolute values are not production metrics.

## Reproducing

```bash
PYTHONPATH=. python -m ai.evaluation.recognition_eval --photos 1 --out docs/eval_recognition.json
PYTHONPATH=. python -m ai.evaluation.recommendation_eval --users 300 --k 10 --out docs/eval_recommendations.json
cd apps/api && python -m app.seed     # attaches the reports to model_versions (visible in Admin → AI models)
```
