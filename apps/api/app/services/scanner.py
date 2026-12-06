from __future__ import annotations

import hashlib
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ai.preprocessing.image_ops import ImageValidationError, decode_and_validate, resize_max, thumbnail, to_jpeg_bytes
from ai.recognition.pipeline import PIPELINE_VERSION, recognize
from app.core.config import get_settings
from app.core.errors import AppError, NotFound
from app.models import Book, BookImage, ScanCandidate, ScanHistory, User, UserBook
from app.services.audit import inference_log
from app.services.catalog import DbCatalogView, get_book
from app.services.storage import get_storage, new_key, thumb_key_for


def upload(db: Session, user: User, data: bytes, declared_type: str | None) -> ScanHistory:
    s = get_settings()
    if declared_type and declared_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise AppError("Only JPEG, PNG or WebP images are accepted", code="unsupported_media_type", status_code=415)
    try:
        decoded = decode_and_validate(data, max_bytes=s.max_upload_mb * 1024 * 1024)
    except ImageValidationError as exc:
        raise AppError(str(exc), code="invalid_image", status_code=422) from exc
    img = resize_max(decoded.bgr, 2000)  # re-encode: strips EXIF/GPS metadata and any embedded payloads
    key = new_key("scans", "jpg", owner=user.id)
    storage = get_storage()
    storage.put(key, to_jpeg_bytes(img, 90), "image/jpeg")
    storage.put(thumb_key_for(key), thumbnail(img), "image/jpeg")
    scan = ScanHistory(user_id=user.id, image_key=key, thumb_key=thumb_key_for(key),
                       image_sha256=hashlib.sha256(data).hexdigest(), processing_status="uploaded")
    db.add(scan)
    db.flush()
    return scan


def get_owned(db: Session, user: User, scan_id: uuid.UUID) -> ScanHistory:
    scan = db.get(ScanHistory, scan_id)
    if not scan or scan.user_id != user.id or scan.deleted_at:
        raise NotFound("Scan not found")  # 404 (not 403) so other users' scan IDs are not revealed
    return scan


def run_recognition(db: Session, user: User, scan: ScanHistory) -> ScanHistory:
    if not scan.image_key:
        raise AppError("The image for this scan has been deleted; please scan again", code="image_deleted", status_code=410)
    data = get_storage().get(scan.image_key)
    if data is None:
        raise AppError("Scan image is missing; please scan again", code="image_missing", status_code=410)
    scan.processing_status = "processing"
    scan.error = None
    for c in list(scan.candidates):
        scan.candidates.remove(c)
    db.flush()
    t0 = time.perf_counter()
    try:
        with inference_log(db, "recognition", None, user.id) as info:
            result = recognize(data, DbCatalogView(db))
            info.update(model=result.image_model, status=result.status, candidates=len(result.candidates),
                        ocr_engine=result.ocr.engine)
    except ImageValidationError as exc:
        scan.processing_status, scan.error = "failed", str(exc)[:255]
        return scan
    except Exception:
        scan.processing_status, scan.error = "failed", "Recognition failed due to an internal error"
        raise
    finally:
        scan.processing_ms = round((time.perf_counter() - t0) * 1000, 1)
    summary = result.summary()
    for rank, c in enumerate(result.candidates, start=1):
        scan.candidates.append(ScanCandidate(book_id=c.book_id, rank=rank, confidence=c.confidence,
                                             visual_similarity=c.visual_similarity, text_score=c.text_score,
                                             geometric_inliers=c.inliers, isbn_match=c.isbn_match, evidence=c.evidence))
    best = result.best
    scan.recognition_status = result.status
    # Only commit to a "best" book when the evidence actually supports it.
    scan.best_book_id = best.book_id if best and result.status != "uncertain" else None
    scan.confidence = best.confidence if best else 0.0
    scan.ocr_text = result.ocr.full_text[:5000] or None
    scan.details = {k: v for k, v in summary.items() if k != "candidates"}
    scan.pipeline_version = PIPELINE_VERSION
    scan.processing_status = "completed"
    scan.confirmation_status = "pending"
    scan.confirmed_book_id = None
    return scan


def confirm(db: Session, user: User, scan: ScanHistory, book_id: uuid.UUID, add_to_library: bool,
            status: str = "want_to_read") -> ScanHistory:
    if scan.processing_status != "completed":
        raise AppError("Recognition has not completed for this scan", code="scan_not_ready", status_code=409)
    book = get_book(db, book_id)
    scan.confirmed_book_id = book.id
    # "corrected" = the user picked a different book than our best guess; these rows are the
    # labelled examples used for error analysis (see ai/evaluation and docs/MODEL_EVALUATION.md).
    scan.confirmation_status = "confirmed" if scan.best_book_id == book.id else "corrected"
    if add_to_library:
        ub = db.query(UserBook).filter_by(user_id=user.id, book_id=book.id).one_or_none()
        if not ub:
            db.add(UserBook(user_id=user.id, book_id=book.id, status=status, source="scan"))
    return scan


def reject(scan: ScanHistory) -> ScanHistory:
    scan.confirmation_status = "rejected"
    scan.confirmed_book_id = None
    return scan


def delete_scan(db: Session, scan: ScanHistory) -> None:
    storage = get_storage()
    for key in (scan.image_key, scan.thumb_key):
        if key:
            storage.delete(key)
    scan.image_key = scan.thumb_key = None
    scan.image_deleted_at = scan.deleted_at = datetime.now(timezone.utc)


def scan_out(scan: ScanHistory) -> dict:
    from app.services.presenters import book_card, file_url
    return {
        "id": scan.id, "created_at": scan.created_at, "processing_status": scan.processing_status,
        "recognition_status": scan.recognition_status, "confidence": scan.confidence,
        "confirmation_status": scan.confirmation_status, "error": scan.error,
        "image_url": file_url(scan.image_key), "thumbnail_url": file_url(scan.thumb_key),
        "image_available": scan.image_key is not None,
        "best_book": book_card(scan.best_book) if scan.best_book else None,
        "confirmed_book": book_card(scan.confirmed_book) if scan.confirmed_book else None,
        "ocr_text": scan.ocr_text, "processing_ms": scan.processing_ms, "pipeline_version": scan.pipeline_version,
        "details": scan.details,
        "candidates": [{"rank": c.rank, "confidence": round(c.confidence, 4), "visual_similarity": c.visual_similarity,
                        "text_score": c.text_score, "geometric_inliers": c.geometric_inliers, "isbn_match": c.isbn_match,
                        "evidence": c.evidence, "book": book_card(c.book)} for c in scan.candidates],
    }


__all__ = ["upload", "run_recognition", "confirm", "reject", "delete_scan", "scan_out", "get_owned", "Book", "BookImage"]
