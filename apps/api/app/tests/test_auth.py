from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.models import PasswordResetToken, User
from app.tests.conftest import PASSWORD, last_token, new_client, register


def test_register_sets_cookies_and_hashes_password(client, db):
    body = register(client, verify=False)
    assert body["email_verified"] is False and body["roles"] == ["user"]
    assert {"ss_access", "ss_refresh", "ss_csrf"} <= set(client.cookies.keys())
    u = db.scalar(select(User).where(User.username == "reader"))
    assert u.password_hash != PASSWORD and u.password_hash.startswith("$2")


def test_register_validation_and_duplicates(client):
    bad = client.post("/api/v1/auth/register", json={"full_name": "X Y", "username": "a b", "email": "nope",
                                                      "password": "x", "confirm_password": "y", "accept_terms": False})
    assert bad.status_code == 422
    weak = client.post("/api/v1/auth/register", json={"full_name": "Weak Pw", "username": "weak", "email": "w@example.com",
                                                       "password": "password", "confirm_password": "password", "accept_terms": True})
    assert weak.status_code == 422 and weak.json()["error"]["code"] == "weak_password"
    register(client)
    c2 = new_client()
    dup = c2.post("/api/v1/auth/register", json={"full_name": "Other", "username": "other", "email": "READER@example.com",
                                                  "password": PASSWORD, "confirm_password": PASSWORD, "accept_terms": True})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "email_taken"
    dup2 = c2.post("/api/v1/auth/register", json={"full_name": "Other", "username": "Reader", "email": "o@example.com",
                                                   "password": PASSWORD, "confirm_password": PASSWORD, "accept_terms": True})
    assert dup2.json()["error"]["code"] == "username_taken"


def test_email_verification_single_use(client):
    register(client, verify=False)
    token = last_token("verify-email")
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).json()["email_verified"] is True
    again = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert again.status_code == 400 and again.json()["error"]["code"] == "invalid_token"


def test_login_with_email_or_username_logout_and_me(client):
    register(client)
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/auth/login", json={"identifier": "reader", "password": PASSWORD}).status_code == 200
    assert client.get("/api/v1/auth/me").json()["username"] == "reader"
    client.post("/api/v1/auth/logout")
    r = client.post("/api/v1/auth/login", json={"identifier": "READER@example.com", "password": PASSWORD})
    assert r.status_code == 200


def test_logout_revokes_session_server_side(client):
    register(client)
    stolen_access = client.cookies.get("ss_access")
    client.post("/api/v1/auth/logout")
    attacker = new_client()
    attacker.cookies.set("ss_access", stolen_access)
    assert attacker.get("/api/v1/auth/me").status_code == 401  # JWT still unexpired, but session revoked


def test_generic_error_and_lockout(client):
    register(client)
    client.post("/api/v1/auth/logout")
    unknown = client.post("/api/v1/auth/login", json={"identifier": "ghost", "password": "whatever"})
    wrong = client.post("/api/v1/auth/login", json={"identifier": "reader", "password": "wrong"})
    assert unknown.json()["error"]["message"] == wrong.json()["error"]["message"]  # no user enumeration
    for _ in range(4):
        client.post("/api/v1/auth/login", json={"identifier": "reader", "password": "wrong"})
    locked = client.post("/api/v1/auth/login", json={"identifier": "reader", "password": PASSWORD})
    assert locked.status_code == 423


def test_login_rate_limit(client):
    codes = [client.post("/api/v1/auth/login", json={"identifier": f"x{i}", "password": "y"}).status_code for i in range(12)]
    assert codes[-1] == 429


def test_csrf_required_for_state_changes(client):
    register(client)
    from fastapi.testclient import TestClient
    from app.main import app
    raw = TestClient(app)
    raw.cookies.update(client.cookies)  # has cookies but will not send the CSRF header
    r = raw.patch("/api/v1/users/me", json={"bio": "hi"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    assert client.patch("/api/v1/users/me", json={"bio": "hi"}).status_code == 200


def test_refresh_rotation_and_reuse_detection(client):
    register(client)
    old_refresh = client.cookies.get("ss_refresh")
    r = client.post("/api/v1/auth/refresh")
    assert r.status_code == 200 and client.cookies.get("ss_refresh") != old_refresh
    attacker = new_client()
    attacker.cookies.set("ss_refresh", old_refresh, path="/api/v1/auth")
    attacker.cookies.set("ss_csrf", client.cookies.get("ss_csrf"))
    assert attacker.post("/api/v1/auth/refresh").status_code == 401
    # reuse of a rotated token revokes every session, including the legitimate one
    assert client.get("/api/v1/auth/me").status_code == 401


def test_password_reset_flow(client, db):
    register(client)
    client.post("/api/v1/auth/logout")
    r = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert r.status_code == 200  # same response for unknown emails
    client.post("/api/v1/auth/forgot-password", json={"email": "reader@example.com"})
    token = last_token("reset-password")
    new_pw = "An0ther-Passphrase!"
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "password": new_pw,
                                                            "confirm_password": new_pw}).status_code == 200
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "password": new_pw,
                                                            "confirm_password": new_pw}).status_code == 400
    assert client.post("/api/v1/auth/login", json={"identifier": "reader", "password": PASSWORD}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"identifier": "reader", "password": new_pw}).status_code == 200


def test_expired_reset_token_rejected(client, db):
    register(client)
    client.post("/api/v1/auth/forgot-password", json={"email": "reader@example.com"})
    token = last_token("reset-password")
    db.execute(update(PasswordResetToken).values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
    db.commit()
    r = client.post("/api/v1/auth/reset-password", json={"token": token, "password": "An0ther-Passphrase!",
                                                         "confirm_password": "An0ther-Passphrase!"})
    assert r.status_code == 400


def test_change_password_signs_out_other_sessions(client):
    register(client)
    other = new_client()
    other.post("/api/v1/auth/login", json={"identifier": "reader", "password": PASSWORD})
    assert other.get("/api/v1/auth/me").status_code == 200
    new_pw = "Changed-Passw0rd!"
    r = client.post("/api/v1/auth/change-password", json={"current_password": PASSWORD, "new_password": new_pw,
                                                          "confirm_password": new_pw})
    assert r.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200
    assert other.get("/api/v1/auth/me").status_code == 401
    assert len(client.get("/api/v1/auth/sessions").json()) == 1


def test_unverified_user_cannot_scan(client):
    register(client, verify=False)
    r = client.get("/api/v1/scanner/history")
    assert r.status_code == 403 and r.json()["error"]["code"] == "email_not_verified"
