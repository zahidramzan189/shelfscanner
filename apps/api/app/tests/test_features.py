import io

from PIL import Image

from ai.datasets.synthetic_covers import render_cover, simulate_photo
from app.tests.conftest import make_admin, new_client, register


def test_catalog_list_detail_filters(client, seeded):
    r = client.get("/api/v1/books", params={"genre": "romance", "sort": "title"})
    assert [b["title"] for b in r.json()["items"]] == ["Emma", "Pride and Prejudice"]
    r = client.get("/api/v1/books", params={"q": "austen"})
    assert r.json()["total"] == 2
    detail = client.get(f"/api/v1/books/{seeded['Dune']}").json()
    assert detail["authors"][0]["name"] == "Frank Herbert" and detail["cover_url"]
    assert client.get("/api/v1/books/00000000-0000-0000-0000-000000000000").status_code == 404


def test_book_write_requires_permission_and_validates(client, seeded):
    register(client)
    payload = {"title": "Test Book", "authors": ["Someone"], "isbn_13": "978-0-306-40615-7"}
    assert client.post("/api/v1/books", json=payload).status_code == 403
    make_admin("reader")
    r = client.post("/api/v1/books", json=payload)
    assert r.status_code == 201 and r.json()["isbn_10"] == "0306406152"
    assert client.post("/api/v1/books", json={**payload, "title": "Other"}).json()["error"]["code"] == "duplicate_isbn"
    assert client.post("/api/v1/books", json={"title": "Dune", "authors": ["Frank Herbert"]}).status_code == 409
    bad = client.post("/api/v1/books", json={"title": "X", "authors": ["Y"], "isbn_13": "9780306406158"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_isbn"
    assert client.delete(f"/api/v1/books/{r.json()['id']}").status_code == 204
    assert client.get(f"/api/v1/books/{r.json()['id']}").status_code == 404


def _upload(c, data: bytes, name="photo.jpg", ctype="image/jpeg"):
    return c.post("/api/v1/scanner/upload", files={"file": (name, data, ctype)})


def test_scan_recognize_confirm_and_library(client, seeded):
    register(client)
    photo = simulate_photo(render_cover("Neuromancer", "William Gibson"), seed=5, difficulty="medium")
    up = _upload(client, photo)
    assert up.status_code == 201 and up.json()["processing_status"] == "uploaded"
    res = client.post("/api/v1/scanner/recognize", json={"scan_id": up.json()["id"]}).json()
    assert res["processing_status"] == "completed"
    assert res["recognition_status"] in ("confident", "possible")
    assert res["candidates"][0]["book"]["title"] == "Neuromancer"
    assert res["best_book"]["title"] == "Neuromancer"
    stages = [s["stage"] for s in res["details"]["stages"]]
    assert "geometric_verification" in stages and "ocr" in stages
    conf = client.post(f"/api/v1/scanner/history/{res['id']}/confirm",
                       json={"book_id": str(seeded["Neuromancer"]), "add_to_library": True}).json()
    assert conf["confirmation_status"] == "confirmed" and conf["confirmed_book"]["title"] == "Neuromancer"
    lib = client.get("/api/v1/library").json()
    assert lib["items"][0]["book"]["title"] == "Neuromancer" and lib["items"][0]["source"] == "scan"
    assert client.get("/api/v1/scanner/history").json()["total"] == 1
    # owner can see the image; another user cannot see the scan or its image
    assert client.get(res["image_url"]).status_code == 200
    other = new_client()
    register(other, username="other")
    assert other.get(f"/api/v1/scanner/history/{res['id']}").status_code == 404
    assert other.get(res["image_url"]).status_code == 404


def test_unknown_book_is_reported_as_uncertain(client, seeded):
    register(client)
    photo = simulate_photo(render_cover("A Book Not In Catalog", "Nobody Known"), seed=1)
    scan = _upload(client, photo).json()
    res = client.post("/api/v1/scanner/recognize", json={"scan_id": scan["id"]}).json()
    assert res["recognition_status"] == "uncertain" and res["best_book"] is None


def test_upload_validation(client, seeded):
    register(client)
    assert _upload(client, b"not an image at all").status_code == 422
    assert _upload(client, b"%PDF-1.4", "x.pdf", "application/pdf").status_code == 415
    buf = io.BytesIO()
    Image.new("RGB", (30, 30)).save(buf, "PNG")
    assert _upload(client, buf.getvalue(), "tiny.png", "image/png").status_code == 422


def test_delete_scan_history(client, seeded):
    register(client)
    scan = _upload(client, simulate_photo(render_cover("Dune", "Frank Herbert"), seed=2)).json()
    assert client.delete(f"/api/v1/scanner/history/{scan['id']}").status_code == 204
    assert client.get(f"/api/v1/scanner/history/{scan['id']}").status_code == 404
    assert client.get(scan["image_url"]).status_code == 404


def test_library_progress_goals_and_isolation(client, seeded):
    register(client)
    bid = str(seeded["Dune"])
    assert client.post("/api/v1/library", json={"book_id": bid, "status": "want_to_read"}).status_code == 201
    assert client.post("/api/v1/library", json={"book_id": bid}).status_code == 409
    e = client.post(f"/api/v1/library/{bid}/progress", json={"progress_percent": 40}).json()
    assert e["status"] == "reading" and e["started_at"]
    client.put("/api/v1/reading/goals", json={"year": 2026, "target_books": 12})
    done = client.patch(f"/api/v1/library/{bid}", json={"status": "completed", "rating": 5}).json()
    assert done["progress_percent"] == 100 and done["finished_at"] and done["rating"] == 5
    assert client.put(f"/api/v1/favorites/{bid}").status_code == 204
    stats = client.get("/api/v1/users/me/stats").json()
    assert stats["totals"]["completed"] == 1 and stats["totals"]["favorites"] == 1
    other = new_client()
    register(other, username="other")
    assert other.get("/api/v1/library").json()["total"] == 0
    assert other.patch(f"/api/v1/library/{bid}", json={"status": "reading"}).status_code == 404


def test_collections_are_private(client, seeded):
    register(client)
    col = client.post("/api/v1/collections", json={"name": "Space"}).json()
    client.post(f"/api/v1/collections/{col['id']}/books", json={"book_id": str(seeded["Dune"])})
    assert client.get(f"/api/v1/collections/{col['id']}").json()["books"][0]["title"] == "Dune"
    other = new_client()
    register(other, username="other")
    assert other.get(f"/api/v1/collections/{col['id']}").status_code == 404
    assert other.delete(f"/api/v1/collections/{col['id']}").status_code == 404


def test_recommendations_cold_start_and_after_activity(client, seeded):
    register(client)
    client.patch("/api/v1/users/me/preferences", json={"favorite_genres": ["Mystery"], "onboarding_completed": True})
    recs = client.get("/api/v1/recommendations").json()
    assert recs["items"][0]["book"]["title"] == "Murder on the Orient Express"
    assert recs["items"][0]["reasons"]
    client.post("/api/v1/library", json={"book_id": str(seeded["Pride and Prejudice"]), "status": "completed"})
    titles = [i["book"]["title"] for i in client.get("/api/v1/recommendations", params={"refresh": True}).json()["items"]]
    assert "Pride and Prejudice" not in titles and "Emma" in titles[:3]
    sim = client.get(f"/api/v1/recommendations/similar/{seeded['Emma']}").json()["items"]
    assert sim[0]["book"]["title"] == "Pride and Prejudice"


def test_search_keyword_semantic_suggestions_history(client, seeded):
    register(client)
    assert client.get("/api/v1/search", params={"q": "orient express"}).json()["items"][0]["title"] == "Murder on the Orient Express"
    sem = client.get("/api/v1/search/semantic", params={"q": "books about artificial intelligence and consciousness"}).json()
    top = [i["title"] for i in sem["items"][:2]]
    assert "Klara and the Sun" in top and "Neuromancer" in top
    assert sem["items"][0]["similarity"] > 0
    assert client.get("/api/v1/search/suggestions", params={"q": "neu"}).json()[0]["label"] == "Neuromancer"
    assert len(client.get("/api/v1/search/history").json()) == 2


def test_assistant_retrieval_only_mode_is_honest(client, seeded):
    register(client)
    assert client.get("/api/v1/assistant/status").json()["mode"] == "retrieval_only"
    r = client.post("/api/v1/assistant/chat", json={"message": "Suggest a book about artificial intelligence"}).json()
    assert "not configured" in r["answer"]
    assert any(s["title"] in ("Neuromancer", "Klara and the Sun") for s in r["sources"])
    convs = client.get("/api/v1/assistant/conversations").json()
    assert convs[0]["message_count"] == 2
    detail = client.get(f"/api/v1/assistant/conversations/{r['conversation_id']}").json()
    assert detail["messages"][1]["role"] == "assistant" and detail["messages"][1]["sources"]


def test_assistant_stream(client, seeded):
    register(client)
    with client.stream("POST", "/api/v1/assistant/chat/stream", json={"message": "detective mystery"},
                       headers={"X-CSRF-Token": client.cookies.get("ss_csrf")}) as r:
        body = "".join(r.iter_text())
    assert '"type": "meta"' in body and '"type": "done"' in body


def test_notifications(client):
    register(client)
    n = client.get("/api/v1/notifications").json()
    assert n["unread"] >= 1 and any(i["type"] == "welcome" for i in n["items"])
    first = n["items"][0]["id"]
    assert client.patch(f"/api/v1/notifications/{first}/read").json()["read"] is True
    client.post("/api/v1/notifications/read-all")
    assert client.get("/api/v1/notifications/unread-count").json()["unread"] == 0
    other = new_client()
    register(other, username="other")
    assert other.patch(f"/api/v1/notifications/{first}/read").status_code == 404


def test_admin_authorization(client, seeded):
    register(client)
    for path in ("/api/v1/admin/overview", "/api/v1/admin/users", "/api/v1/admin/system", "/api/v1/admin/audit-logs"):
        assert client.get(path).status_code == 403
    make_admin("reader", "moderator")
    assert client.get("/api/v1/admin/overview").status_code == 200
    assert client.get("/api/v1/admin/reports").status_code == 200
    assert client.get("/api/v1/admin/users").status_code == 200
    assert client.put("/api/v1/admin/settings/registration_open", json={"value": False}).status_code == 403
    make_admin("reader", "admin")
    ov = client.get("/api/v1/admin/overview").json()
    assert ov["users"]["total"] == 1 and ov["catalog"]["books"] == 6
    assert client.get("/api/v1/admin/system").json()["database"]["ok"] is True
    assert client.get("/api/v1/admin/models").json()["health"]["image_embedding"]["ok"] is True
    assert client.put("/api/v1/admin/settings/registration_open", json={"value": "no"}).status_code == 422
    assert client.put("/api/v1/admin/settings/registration_open", json={"value": False}).status_code == 200
    c2 = new_client()
    r = c2.post("/api/v1/auth/register", json={"full_name": "New User", "username": "newbie", "email": "n@example.com",
                                               "password": "Str0ng-Passphrase!", "confirm_password": "Str0ng-Passphrase!",
                                               "accept_terms": True})
    assert r.status_code == 403
    assert client.get("/api/v1/admin/audit-logs").json()["total"] >= 1


def test_admin_cannot_lock_self_out(client):
    register(client)
    make_admin("reader")
    me = client.get("/api/v1/auth/me").json()
    assert client.patch(f"/api/v1/admin/users/{me['id']}", json={"is_active": False}).status_code == 400


def test_moderation_flow(client, seeded):
    register(client)
    rv = client.post(f"/api/v1/books/{seeded['Dune']}/reviews", json={"body": "Spam spam spam"}).json()
    client.post(f"/api/v1/reviews/{rv['id']}/report", json={"reason": "spam"})
    make_admin("reader", "moderator")
    report = client.get("/api/v1/admin/reports").json()[0]
    client.post(f"/api/v1/admin/reports/{report['id']}/resolve", json={"status": "resolved", "hide_content": True})
    assert client.get(f"/api/v1/books/{seeded['Dune']}/reviews").json()["total"] == 0


def test_dashboard_numbers_come_from_db(client, seeded):
    register(client)
    d = client.get("/api/v1/users/me/dashboard").json()
    assert d["stats"]["totals"]["scanned"] == 0 and d["stats"]["totals"]["library"] == 0
    client.post("/api/v1/library", json={"book_id": str(seeded["Emma"]), "status": "reading"})
    d = client.get("/api/v1/users/me/dashboard").json()
    assert d["stats"]["totals"]["reading"] == 1 and d["currently_reading"][0]["book"]["title"] == "Emma"


def test_errors_do_not_leak_internals(client):
    r = client.get("/api/v1/books/not-a-uuid")
    assert r.status_code == 422 and "Traceback" not in r.text
    assert set(r.json()["error"]) >= {"code", "message", "request_id"}


def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/v1/health/ready").json()["database"] == "ok"


def test_worker_jobs(client, seeded, db):
    from datetime import datetime, timedelta, timezone

    from app.models import BackgroundJob, ScanHistory
    from app.workers.jobs import run_job
    register(client)
    scan = _upload(client, simulate_photo(render_cover("Dune", "Frank Herbert"), seed=3)).json()
    db.query(ScanHistory).update({ScanHistory.created_at: datetime.now(timezone.utc) - timedelta(days=400)})
    db.commit()
    assert run_job("cleanup_scan_images")["images_deleted"] == 1
    assert client.get(f"/api/v1/scanner/history/{scan['id']}").json()["image_available"] is False
    run_job("purge_expired_tokens")
    db.expire_all()
    assert {j.status for j in db.query(BackgroundJob)} == {"succeeded"}


def test_cold_start_without_preferences_falls_back_to_popular(client, seeded):
    other = new_client()
    register(other, username="other")
    other.post("/api/v1/library", json={"book_id": str(seeded["Dune"]), "status": "completed"})
    register(client)
    recs = client.get("/api/v1/recommendations").json()
    assert recs["algorithm"] == "popular" and recs["items"][0]["book"]["title"] == "Dune"
