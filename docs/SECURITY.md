# Security and privacy

| Control | Implementation |
|---|---|
| Password storage | bcrypt (cost 12) over SHA-256 pre-hash. Never logged, never returned. |
| Session security | HttpOnly cookies, short-lived JWT, server-side session check, refresh rotation with reuse detection, per-device revocation |
| CSRF | Double-submit token (`ss_csrf` cookie == `X-CSRF-Token` header) on all unsafe methods with cookie auth; `SameSite=Lax` cookies |
| CORS | Explicit origin allow-list (`CORS_ORIGINS`); the browser normally never makes cross-origin API calls thanks to the Next.js proxy |
| Brute force | Per-IP rate limits (login, register, password emails, scans per user), account lockout, uniform error messages, timing equalisation |
| Input validation | Pydantic schemas with lengths, ranges and enums on every input; DB check constraints (rating 1–5, progress 0–100, status enum) |
| SQL injection | SQLAlchemy expressions and bound parameters only. The one dynamic identifier (admin table counts) comes from model metadata, never from input. |
| XSS | React escaping. The assistant's markdown is rendered by a whitelist renderer that builds elements and never uses `dangerouslySetInnerHTML` (covered by a unit test). `X-Content-Type-Options: nosniff`. |
| File uploads | Size cap read before buffering more (`MAX_UPLOAD_MB`), declared MIME allow-list, **real format detection with Pillow**, decompression-bomb limit, minimum dimensions, server-generated storage keys (no user filenames), path-traversal guard, re-encoding that strips EXIF/GPS and payloads |
| Access isolation | Every query on user data filters by owner. Cross-user access returns 404. Scan images are served only to their owner (tests cover library, collections, scans, scan images and notifications). |
| Authorization | Permission dependencies on every admin route; UI visibility is not relied on |
| Secrets | Environment variables only; `.env.example` has no real values; production start-up **fails** with the dev `SECRET_KEY`, insecure cookies or a non-SMTP mail backend |
| Error handling | Uniform error envelope with request ID; stack traces only in server logs |
| Headers | `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` (camera only from self), HSTS when `COOKIE_SECURE=true` |
| Audit | `audit_logs`: registration, verification, logins and failures, lockouts, refresh-token reuse, password events, catalog writes, admin changes, moderation |
| Privacy | Scan photos auto-deleted after `scan_image_retention_days` (results kept); users can delete scans, conversations, notes and library entries; no analytics trackers |
| Test-only endpoints | `/_test/last-email` is mounted only when `ENVIRONMENT=test` **and** `EMAIL_BACKEND=memory` |

## Reporting

Please report vulnerabilities privately to the maintainers. Don't open a public issue.

## Checklist before going live

- [ ] Strong `SECRET_KEY`, `COOKIE_SECURE=true`, HTTPS at the proxy
- [ ] SMTP with SPF/DKIM for the sender domain
- [ ] `REDIS_URL` set (shared rate limits across API replicas)
- [ ] Database backups enabled and a restore tested
- [ ] Real terms/privacy page replacing the template in `app/(public)/terms`
- [ ] `pip-audit` / `npm audit` in your release process
