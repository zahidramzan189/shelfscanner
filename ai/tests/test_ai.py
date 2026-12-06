import io

import numpy as np
import pytest
from PIL import Image

from ai.computer_vision.local_features import count_inliers, extract
from ai.datasets.synthetic_covers import render_cover, simulate_photo
from ai.embeddings.image import IMAGE_DIM, CoverFeatureEmbedder
from ai.embeddings.text import TEXT_DIM, LexicalHashEmbedder
from ai.evaluation.metrics import ndcg_at_k, precision_at_k, recall_at_k
from ai.ocr.isbn import extract_isbns, is_valid_isbn10, is_valid_isbn13, isbn10_to_isbn13, isbn13_to_isbn10
from ai.preprocessing.image_ops import ImageValidationError, decode_and_validate
from ai.recommendations.engine import BookFeatures, ItemItemCF, UserProfile, content_based, hybrid, similar_books


class TestIsbn:
    def test_valid_isbn13(self):
        assert is_valid_isbn13("978-0-306-40615-7")
        assert not is_valid_isbn13("978-0-306-40615-8")

    def test_valid_isbn10_with_x(self):
        assert is_valid_isbn10("0-8044-2957-X")
        assert is_valid_isbn10("0306406152")
        assert not is_valid_isbn10("0306406153")

    def test_conversion_roundtrip(self):
        assert isbn10_to_isbn13("0306406152") == "9780306406157"
        assert isbn13_to_isbn10("9780306406157") == "0306406152"

    def test_extract_from_noisy_ocr(self):
        text = "Some Title\nISBN 978-O-306-4O615-7\nPrinted in 2001 12345"
        assert extract_isbns(text) == ["9780306406157"]

    def test_extract_rejects_bad_checksum(self):
        assert extract_isbns("ISBN 978-0-306-40615-8") == []


class TestImages:
    def _png(self, size=(200, 300)):
        buf = io.BytesIO()
        Image.new("RGB", size, (200, 10, 10)).save(buf, "PNG")
        return buf.getvalue()

    def test_decode_valid(self):
        d = decode_and_validate(self._png())
        assert d.mime_type == "image/png" and d.width == 200

    def test_rejects_non_image(self):
        with pytest.raises(ImageValidationError):
            decode_and_validate(b"%PDF-1.4 not an image")

    def test_rejects_tiny(self):
        with pytest.raises(ImageValidationError):
            decode_and_validate(self._png((20, 20)))

    def test_rejects_oversize(self):
        with pytest.raises(ImageValidationError):
            decode_and_validate(self._png(), max_bytes=10)


class TestEmbeddings:
    def test_image_embedding_shape_and_norm(self):
        v = CoverFeatureEmbedder().embed(np.asarray(render_cover("Dune", "Frank Herbert"))[:, :, ::-1].copy())
        assert v.shape == (IMAGE_DIM,) and abs(np.linalg.norm(v) - 1) < 1e-4

    def test_text_embedding_relevance(self):
        e = LexicalHashEmbedder()
        q, a, b = e.embed(["robots and artificial intelligence", "A novel about an android machine with a mind",
                           "A regency romance about marriage"])
        assert q.shape == (TEXT_DIM,)
        assert q @ a > q @ b


class TestGeometricVerification:
    def test_same_cover_has_more_inliers_than_other(self):
        dune = render_cover("Dune", "Frank Herbert")
        other = render_cover("Emma", "Jane Austen")
        photo = decode_and_validate(simulate_photo(dune, seed=3)).bgr
        q = extract(photo)
        same = count_inliers(q, extract(np.asarray(dune)[:, :, ::-1].copy()))
        diff = count_inliers(q, extract(np.asarray(other)[:, :, ::-1].copy()))
        assert same > 30 and same > 2 * max(diff, 1)


class TestMetrics:
    def test_precision_recall_ndcg(self):
        ranked, rel = [1, 2, 3, 4], {2, 4, 9}
        assert precision_at_k(ranked, rel, 2) == 0.5
        assert recall_at_k(ranked, rel, 4) == pytest.approx(2 / 3)
        assert ndcg_at_k([2, 4, 9], rel, 3) == pytest.approx(1.0)
        assert ndcg_at_k([], rel, 3) == 0.0


class TestRecommendations:
    def _catalog(self):
        e = LexicalHashEmbedder()
        texts = ["space robots ai", "space empire galaxy", "romance marriage society", "detective murder mystery"]
        v = e.embed(texts)
        return [BookFeatures(1, {"A"}, {"Science Fiction"}, "en", v[0]),
                BookFeatures(2, {"B"}, {"Science Fiction"}, "en", v[1]),
                BookFeatures(3, {"C"}, {"Romance"}, "en", v[2]),
                BookFeatures(4, {"D"}, {"Mystery"}, "en", v[3])]

    def test_cold_start_uses_preferences(self):
        recs = content_based(UserProfile(interactions={}, preferred_genres={"Mystery"}), self._catalog())
        assert recs[0].book_id == 4 and recs[0].reasons

    def test_excludes_seen_and_follows_taste(self):
        recs = content_based(UserProfile(interactions={1: 3.0}), self._catalog())
        assert 1 not in [r.book_id for r in recs]
        assert recs[0].book_id == 2

    def test_similar_books(self):
        cat = self._catalog()
        assert similar_books(cat[0], cat)[0].book_id == 2

    def test_cf_requires_enough_data_then_works(self):
        assert not ItemItemCF().fit({1: {1: 1}}).ready
        data = {u: {1: 1.0, 2: 1.0} for u in range(5)}
        data[99] = {3: 1.0, 4: 1.0}
        cf = ItemItemCF().fit(data)
        assert cf.ready
        assert cf.recommend({1: 1.0})[0].book_id == 2
        assert hybrid([], cf.recommend({1: 1.0}), cf.ready)[0].book_id == 2
