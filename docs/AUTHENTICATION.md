# Authentication and authorization

## Tokens and cookies

| Cookie | Contents | Flags | Lifetime |
|---|---|---|---|
| `ss_access` | HS256 JWT `{sub, roles, sid, type:"access"}` | HttpOnly, SameSite=Lax, Secure in prod, Path=/ | 15 min |
| `ss_refresh` | 64-byte random opaque token (stored server-side as HMAC-SHA256) | HttpOnly, SameSite=Lax, Secure, **Path=/api/v1/auth** | 24 h session cookie, or 30 days with "remember me" |
| `ss_csrf` | random token, readable by JS | SameSite=Lax, Secure | same as refresh |

- Every authenticated request validates the JWT **and** checks that its session (`sid`) is still active, so logout and revocation take effect immediately even though the JWT hasn't expired.
- `POST /auth/refresh` **rotates** the refresh token. The previous hash is kept; presenting an already-rotated token (a sign of theft) **revokes all of the user's sessions**.
- The frontend's `api()` helper silently calls `/auth/refresh` once on a 401 and replays the request.

## Flows

| Flow | Behaviour |
|---|---|
| Register | Validates name, username (`[A-Za-z0-9_]{3,32}`), email, password policy, matching confirmation, terms. Rejects duplicate email/username case-insensitively. Creates profile, preferences, notification preferences and the `user` role, sends a verification email, and signs in. |
| Email verification | Single-use token, 24 h, stored hashed. Issuing a new one invalidates older ones. **Scanning and the assistant require a verified email** (server-enforced, `email_not_verified`). |
| Login | Email **or** username. Same error message for unknown user and wrong password, with a dummy bcrypt check to equalise timing. 5 failures lock the account for 15 minutes (423) and notify the user. Rate-limited per IP (10/min). |
| Forgot password | Always returns the same message (no enumeration). Token: single use, 30 minutes, hashed. |
| Reset password | Enforces policy, revokes **all** sessions, marks email verified (inbox ownership proven), sends a security email. |
| Change password | Requires the current password, rejects reuse of the same password, revokes other sessions, keeps the current one. |
| Sessions | `GET /auth/sessions` lists devices; revoke one or all others. |
| Logout | Revokes the session server-side and clears cookies. |

Password policy (server: `core/security.py`, mirrored in `lib/format.ts`): 10–128 characters, at least 3 of lowercase / uppercase / digit / symbol, must not contain the username or the email's local part. Hashing: bcrypt cost 12 over SHA-256(password), so passphrases longer than 72 bytes keep full entropy.

## Roles and permissions

| Permission | user | moderator | admin |
|---|:-:|:-:|:-:|
| `admin:access`, `analytics:read`, `moderation`, `books:write`, `users:read` | | ✓ | ✓ |
| `users:write`, `settings:write` | | | ✓ |

Enforced with `require_permission(...)` dependencies on every admin and catalog-write endpoint. The UI hides links too, but that is cosmetic. Admins can't deactivate themselves or remove their own admin role.

## Not implemented

Google OAuth is not implemented (it needs registered client credentials and a consent screen). The natural extension point is a `/auth/oauth/google/callback` route that maps a verified Google email to a user and then calls `services.auth.create_session`.
