"""Offline recommendation evaluation (leave-k-out) on synthetic interaction data.

There is no real user-interaction dataset in this repository, so users are
simulated: each synthetic user has 1-2 favourite genres and interacts mostly
with books in those genres (plus noise). Each user's interactions are split
80/20; models are trained on the 80% and scored on whether they rank the held-out
20% highly. Reported: Precision@K, Recall@K, NDCG@K for a popularity baseline,
content-based, item-item CF and hybrid.

These numbers characterise the algorithms on simulated taste; they are NOT
production metrics. Re-run on exported real interactions once they exist:
    python -m ai.evaluation.recommendation_eval --users 300 --k 10 --out docs/eval_recommendations.json
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from ai.embeddings.text import book_document, get_text_embedder
from ai.evaluation.metrics import mean, ndcg_at_k, precision_at_k, recall_at_k
from ai.recommendations.engine import BookFeatures, ItemItemCF, UserProfile, content_based, hybrid

ROOT = Path(__file__).resolve().parents[1]


def simulate(books: list[dict], n_users: int, seed: int = 7) -> dict[int, dict[int, float]]:
    r = random.Random(seed)
    genres = sorted({g for b in books for g in b["genres"]})
    users = {}
    for u in range(n_users):
        favs = set(r.sample(genres, r.choice([1, 2])))
        pool = [b["id"] for b in books if favs & set(b["genres"])]
        others = [b["id"] for b in books if b["id"] not in pool]
        n = r.randint(5, 12)
        chosen = set(r.sample(pool, min(len(pool), int(n * 0.8)))) | set(r.sample(others, min(len(others), n - int(n * 0.8))))
        users[u] = {i: r.choice([1.0, 2.0, 3.0]) for i in chosen}
    return users


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=300)
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    raw = json.loads((ROOT / "datasets" / "seed_catalog.json").read_text())["books"]
    books = [{**b, "id": i} for i, b in enumerate(raw)]
    emb = get_text_embedder()
    vecs = emb.embed([book_document(b["title"], b["authors"], b["genres"], b["description"]) for b in books])
    feats = [BookFeatures(b["id"], set(b["authors"]), set(b["genres"]), "en", vecs[i]) for i, b in enumerate(books)]

    users = simulate(books, args.users)
    rng = random.Random(11)
    train, test = {}, {}
    for u, items in users.items():
        ids = list(items)
        rng.shuffle(ids)
        cut = max(1, int(len(ids) * 0.8))
        train[u] = {i: items[i] for i in ids[:cut]}
        test[u] = set(ids[cut:])

    cf = ItemItemCF().fit(train)
    pop = [i for i, _ in Counter(i for t in train.values() for i in t).most_common()]
    k = args.k
    scores = {m: {"precision": [], "recall": [], "ndcg": []} for m in ("popularity", "content", "item_cf", "hybrid")}
    for u in users:
        if not test[u]:
            continue
        prof = UserProfile(interactions=train[u])
        c = content_based(prof, feats, k=50)
        f = cf.recommend(train[u], k=50)
        ranked = {
            "popularity": [i for i in pop if i not in train[u]][:k],
            "content": [r.book_id for r in c][:k],
            "item_cf": [r.book_id for r in f][:k],
            "hybrid": [r.book_id for r in hybrid(c, f, cf.ready, k=k)],
        }
        for m, lst in ranked.items():
            scores[m]["precision"].append(precision_at_k(lst, test[u], k))
            scores[m]["recall"].append(recall_at_k(lst, test[u], k))
            scores[m]["ndcg"].append(ndcg_at_k(lst, test[u], k))
    report = {"dataset": f"synthetic users ({args.users}) over seed catalog — simulated, not production",
              "k": k, "text_embedder": emb.model_id,
              "results": {m: {f"{name}@{k}": round(mean(v), 4) for name, v in s.items()} for m, s in scores.items()}}
    print(json.dumps(report, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
