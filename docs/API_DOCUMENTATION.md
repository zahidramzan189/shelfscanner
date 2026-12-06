# API documentation

Interactive docs: **`/api/v1/docs`** (Swagger UI) and **`/api/v1/redoc`**. The OpenAPI document is also exported to [`openapi.json`](openapi.json).

## Conventions

- Base path `/api/v1`. JSON in and out, except uploads (`multipart/form-data`, field `file`) and the assistant stream (`text/event-stream`).
- **Auth**: HTTP-only cookies set by `/auth/login` and `/auth/register`. Browsers reach the API through the web app's `/api` proxy. Unsafe methods (`POST/PUT/PATCH/DELETE`) must send `X-CSRF-Token` equal to the `ss_csrf` cookie.
- **Errors** always look like:
  ```json
  {"error": {"code": "duplicate_isbn", "message": "A book with this ISBN already exists", "details": {...}, "request_id": "…"}}
  ```
  Common codes: `validation_error` (422), `not_authenticated` / `session_expired` (401), `csrf_failed` / `permission_denied` / `email_not_verified` (403), `not_found` (404), `conflict` codes (409), `account_locked` (423), `rate_limited` (429, with `Retry-After`).
- **Pagination**: `?page=1&size=20` (size ≤ 100). Responses: `{items, total, page, size}`.
- **Authorization**: other users' private objects return **404**, never 403, so their IDs aren't revealed.

## Endpoints

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/admin/api-usage` | Api Usage |
| `GET` | `/api/v1/admin/audit-logs` | Audit Logs |
| `GET` | `/api/v1/admin/errors` | Errors |
| `GET` | `/api/v1/admin/models` | Models |
| `GET` | `/api/v1/admin/overview` | Overview |
| `GET` | `/api/v1/admin/reports` | Reports |
| `POST` | `/api/v1/admin/reports/{report_id}/resolve` | Resolve |
| `GET` | `/api/v1/admin/scans` | Scans |
| `GET` | `/api/v1/admin/settings` | Get Settings |
| `PUT` | `/api/v1/admin/settings/{key}` | Put Setting |
| `GET` | `/api/v1/admin/system` | System |
| `GET` | `/api/v1/admin/users` | Users |
| `PATCH` | `/api/v1/admin/users/{user_id}` | Update User |
| `POST` | `/api/v1/assistant/chat` | Chat |
| `POST` | `/api/v1/assistant/chat/stream` | Chat Stream |
| `GET` | `/api/v1/assistant/conversations` | Conversations |
| `GET` | `/api/v1/assistant/conversations/{conv_id}` | Conversation |
| `DELETE` | `/api/v1/assistant/conversations/{conv_id}` | Delete Conversation |
| `GET` | `/api/v1/assistant/status` | Status |
| `POST` | `/api/v1/auth/change-password` | Change Password |
| `POST` | `/api/v1/auth/forgot-password` | Forgot Password |
| `POST` | `/api/v1/auth/login` | Login |
| `POST` | `/api/v1/auth/logout` | Logout |
| `GET` | `/api/v1/auth/me` | Me |
| `POST` | `/api/v1/auth/refresh` | Refresh |
| `POST` | `/api/v1/auth/register` | Register |
| `POST` | `/api/v1/auth/resend-verification` | Resend Verification |
| `POST` | `/api/v1/auth/reset-password` | Reset Password |
| `GET` | `/api/v1/auth/sessions` | Sessions |
| `POST` | `/api/v1/auth/sessions/revoke-others` | Revoke Others |
| `DELETE` | `/api/v1/auth/sessions/{session_id}` | Revoke |
| `POST` | `/api/v1/auth/verify-email` | Verify Email |
| `GET` | `/api/v1/authors` | Authors |
| `GET` | `/api/v1/authors/{author_id}` | Author |
| `GET` | `/api/v1/books` | List Books |
| `POST` | `/api/v1/books` | Create Book |
| `POST` | `/api/v1/books/import-isbn` | Import Isbn |
| `GET` | `/api/v1/books/{book_id}` | Get Book |
| `PATCH` | `/api/v1/books/{book_id}` | Update Book |
| `DELETE` | `/api/v1/books/{book_id}` | Delete Book |
| `POST` | `/api/v1/books/{book_id}/cover` | Upload Cover |
| `PUT` | `/api/v1/books/{book_id}/rating` | Rate |
| `GET` | `/api/v1/books/{book_id}/reviews` | Reviews |
| `POST` | `/api/v1/books/{book_id}/reviews` | Write Review |
| `GET` | `/api/v1/collections` | List Collections |
| `POST` | `/api/v1/collections` | Create Collection |
| `GET` | `/api/v1/collections/{cid}` | Get Collection |
| `PATCH` | `/api/v1/collections/{cid}` | Update Collection |
| `DELETE` | `/api/v1/collections/{cid}` | Delete Collection |
| `POST` | `/api/v1/collections/{cid}/books` | Add To Collection |
| `DELETE` | `/api/v1/collections/{cid}/books/{book_id}` | Remove From Collection |
| `GET` | `/api/v1/config/public` | Public Config |
| `GET` | `/api/v1/favorites` | Favorites |
| `PUT` | `/api/v1/favorites/{book_id}` | Add Favorite |
| `DELETE` | `/api/v1/favorites/{book_id}` | Remove Favorite |
| `GET` | `/api/v1/files/{key}` | Serve File |
| `GET` | `/api/v1/genres` | Genres |
| `GET` | `/api/v1/health` | Health |
| `GET` | `/api/v1/health/ready` | Ready |
| `GET` | `/api/v1/library` | List Library |
| `POST` | `/api/v1/library` | Add To Library |
| `PATCH` | `/api/v1/library/{book_id}` | Update Entry |
| `DELETE` | `/api/v1/library/{book_id}` | Remove Entry |
| `POST` | `/api/v1/library/{book_id}/progress` | Progress |
| `GET` | `/api/v1/library/{book_id}/progress` | Progress History |
| `GET` | `/api/v1/notifications` | List Notifications |
| `GET` | `/api/v1/notifications/preferences` | Get Prefs |
| `PATCH` | `/api/v1/notifications/preferences` | Set Prefs |
| `POST` | `/api/v1/notifications/read-all` | Mark All |
| `GET` | `/api/v1/notifications/unread-count` | Unread Count |
| `DELETE` | `/api/v1/notifications/{notification_id}` | Delete |
| `PATCH` | `/api/v1/notifications/{notification_id}/read` | Mark Read |
| `GET` | `/api/v1/reading/goals` | Goals |
| `PUT` | `/api/v1/reading/goals` | Set Goal |
| `DELETE` | `/api/v1/reading/goals/{goal_id}` | Delete Goal |
| `GET` | `/api/v1/recommendations` | Recommendations |
| `GET` | `/api/v1/recommendations/similar/{book_id}` | Similar |
| `POST` | `/api/v1/reviews/{review_id}/report` | Report Review |
| `GET` | `/api/v1/scanner/history` | History |
| `DELETE` | `/api/v1/scanner/history` | Clear History |
| `GET` | `/api/v1/scanner/history/{scan_id}` | Get Scan |
| `DELETE` | `/api/v1/scanner/history/{scan_id}` | Delete Scan |
| `POST` | `/api/v1/scanner/history/{scan_id}/confirm` | Confirm |
| `POST` | `/api/v1/scanner/history/{scan_id}/reject` | Reject |
| `POST` | `/api/v1/scanner/history/{scan_id}/rescan` | Rescan |
| `POST` | `/api/v1/scanner/recognize` | Recognize |
| `POST` | `/api/v1/scanner/upload` | Upload |
| `GET` | `/api/v1/search` | Search |
| `GET` | `/api/v1/search/history` | History |
| `DELETE` | `/api/v1/search/history` | Clear History |
| `GET` | `/api/v1/search/semantic` | Semantic |
| `GET` | `/api/v1/search/suggestions` | Suggestions |
| `GET` | `/api/v1/users/me` | Get Me |
| `PATCH` | `/api/v1/users/me` | Update Me |
| `POST` | `/api/v1/users/me/avatar` | Upload Avatar |
| `GET` | `/api/v1/users/me/dashboard` | Dashboard |
| `GET` | `/api/v1/users/me/preferences` | Get Preferences |
| `PATCH` | `/api/v1/users/me/preferences` | Update Preferences |
| `GET` | `/api/v1/users/me/stats` | Stats |
## Examples

```bash
# register (cookies saved to jar), then read the CSRF cookie for later calls
curl -c jar -H 'Content-Type: application/json' localhost:8000/api/v1/auth/register \
  -d '{"full_name":"Ada Reader","username":"ada","email":"ada@example.com","password":"Str0ng-Passphrase!","confirm_password":"Str0ng-Passphrase!","accept_terms":true}'
CSRF=$(awk '$6=="ss_csrf"{print $7}' jar)

# upload + recognise (email must be verified)
curl -b jar -H "X-CSRF-Token: $CSRF" -F file=@cover.jpg localhost:8000/api/v1/scanner/upload
curl -b jar -H "X-CSRF-Token: $CSRF" -H 'Content-Type: application/json' \
  -d '{"scan_id":"<id>"}' localhost:8000/api/v1/scanner/recognize
```

Recognition response (abridged):

```json
{
  "recognition_status": "confident",
  "confidence": 0.98,
  "best_book": {"title": "Dune", "authors": [{"name": "Frank Herbert"}], "isbn_13": null},
  "candidates": [{"rank": 1, "confidence": 0.98, "geometric_inliers": 147, "text_score": 0.80,
                  "isbn_match": false, "evidence": ["147 geometrically consistent keypoint matches", "OCR text matches title/author (0.80)"]}],
  "details": {"stages": [{"stage": "decode_validate", "ms": 9.8}, "..."], "ocr": {"engine": "tesseract", "isbns": []}}
}
```

Assistant stream events: `{"type":"meta","conversation_id","mode","sources"}` → `{"type":"delta","text"}`* → `{"type":"done"}` (or `{"type":"error"}`).
