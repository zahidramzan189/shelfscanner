"""Re-compute embeddings and local features for the whole catalog.

Run after switching IMAGE_EMBEDDER / TEXT_EMBEDDER (stored vectors carry their model ID and
vectors from another model are ignored until re-indexed):

    python -m app.reindex            # text + images
    python -m app.reindex --text     # text embeddings only
"""
from __future__ import annotations

import argparse

from sqlalchemy import select

import app  # noqa: F401
from ai.computer_vision.local_features import extract as extract_local
from ai.embeddings.image import get_image_embedder
from ai.preprocessing.image_ops import decode_and_validate
from ai.recognition.pipeline import preprocess
from app.core.database import SessionLocal
from app.models import Book, BookImage
from app.services.catalog import CatalogCache, refresh_text_embedding
from app.services.storage import get_storage, new_key


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", action="store_true", help="only text embeddings")
    args = ap.parse_args()
    storage, emb = get_storage(), get_image_embedder()
    with SessionLocal() as db:
        books = db.scalars(select(Book).where(Book.deleted_at.is_(None))).all()
        for b in books:
            refresh_text_embedding(b)
        print(f"text: {len(books)} books re-embedded")
        if not args.text:
            n = 0
            for im in db.scalars(select(BookImage).where(BookImage.kind == "cover")):
                data = storage.get(im.storage_key)
                if not data:
                    continue
                bgr = decode_and_validate(data).bgr
                im.image_embedding, im.image_model = emb.embed(preprocess(bgr)[0]), emb.model_id
                lf = extract_local(bgr)
                if lf is not None:
                    im.local_features_key = im.local_features_key or new_key("features", "npz")
                    storage.put(im.local_features_key, lf.to_npz_bytes())
                n += 1
            print(f"images: {n} covers re-indexed with {emb.model_id}")
        db.commit()
    CatalogCache.invalidate()


if __name__ == "__main__":
    main()
