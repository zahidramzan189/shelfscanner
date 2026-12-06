# Database schema

PostgreSQL 15+, managed by Alembic (`apps/api/alembic`). `alembic check` passes: models and migrations are in sync. The column reference below is **generated from the SQLAlchemy models**, so it matches the code.

## Entity relationships (core)

```mermaid
erDiagram
  users ||--|| user_profiles : has
  users ||--o{ user_roles : ""
  roles ||--o{ user_roles : ""
  roles ||--o{ role_permissions : ""
  permissions ||--o{ role_permissions : ""
  users ||--o{ refresh_sessions : "logs in"
  users ||--o{ email_verification_tokens : ""
  users ||--o{ password_reset_tokens : ""
  users ||--|| user_preferences : ""
  users ||--|| notification_preferences : ""
  books ||--o{ book_authors : ""
  authors ||--o{ book_authors : ""
  books ||--o{ book_genres : ""
  genres ||--o{ book_genres : ""
  publishers ||--o{ books : publishes
  books ||--o{ book_editions : "ISBNs live here"
  books ||--o{ book_images : "covers + embeddings"
  users ||--o{ user_books : "library"
  books ||--o{ user_books : ""
  user_books ||--o{ reading_progress : "progress log"
  users ||--o{ user_favorites : ""
  users ||--o{ user_collections : ""
  user_collections ||--o{ collection_books : ""
  users ||--o{ reading_goals : ""
  users ||--o{ book_ratings : ""
  users ||--o{ book_reviews : ""
  users ||--o{ scan_history : scans
  scan_history ||--o{ scan_candidates : "ranked matches"
  books ||--o{ scan_candidates : ""
  users ||--o{ recommendations : "cached recs"
  users ||--o{ search_history : ""
  users ||--o{ chat_conversations : ""
  chat_conversations ||--o{ chat_messages : ""
  users ||--o{ notifications : ""
```

## Design notes

- **ISBNs belong to editions**, not works: one `books` row (the work) can have several `book_editions`, each with a unique ISBN-10 and ISBN-13. Both are checksum-validated and cross-checked on write.
- **Duplicate detection**: same normalised title plus at least one shared normalised author means the same work (`normalized_title`, `authors.normalized_name`).
- **Embeddings**: `books.text_embedding` (384-d) and `book_images.image_embedding` (512-d) are `vector(n)` with HNSW cosine indexes when `USE_PGVECTOR=true`, JSON arrays otherwise. Each row stores the model ID (`text_model`, `image_model`), so vectors from different models are never compared.
- **Images are not stored in PostgreSQL**: only storage keys. Covers, thumbnails, scan photos, avatars and ORB feature files (`.npz`) live in object storage.
- **Tokens are stored as HMAC-SHA256 digests** (refresh, verification, reset). Passwords use bcrypt (cost 12) over a SHA-256 pre-hash.
- **Soft deletes**: `users.deleted_at`, `books.deleted_at`, `scan_history.deleted_at`, `chat_conversations.deleted_at`.
- **Cascades**: user-owned data is `ON DELETE CASCADE` from `users`; references that must survive (audit actor, created_by, best_book) are `SET NULL`.
- **Extra indexes created in SQL**: `ix_books_fts` (GIN full-text over title, subtitle and description), plus HNSW indexes when pgvector is enabled.
- **Reference data**: roles (`user`, `moderator`, `admin`) and permissions are inserted by migration `0001`.
- **Sensitive data minimisation**: no plaintext secrets, no payment data, scan photos re-encoded without EXIF/GPS, IPs kept only in sessions and audit logs.

## Tables

### `api_request_logs`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | INTEGER | no | PK |
| `method` | VARCHAR(8) | no |  |
| `route` | VARCHAR(160) | no |  |
| `status_code` | INTEGER | no |  |
| `latency_ms` | FLOAT | no |  |
| `user_id` | CHAR(32) | yes |  |
| `created_at` | DATETIME | no |  |

### `audit_logs`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `actor_id` | CHAR(32) | yes | FK → `users.id` (SET NULL), indexed |
| `action` | VARCHAR(64) | no | indexed |
| `target_type` | VARCHAR(32) | yes |  |
| `target_id` | VARCHAR(64) | yes |  |
| `ip_address` | VARCHAR(64) | yes |  |
| `details` | JSON | yes |  |
| `created_at` | DATETIME | no | indexed |

### `authors`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `name` | VARCHAR(200) | no |  |
| `normalized_name` | VARCHAR(200) | no | unique, indexed |
| `bio` | TEXT | yes |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

### `background_jobs`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `name` | VARCHAR(64) | no | indexed |
| `status` | VARCHAR(16) | no |  |
| `started_at` | DATETIME | no | indexed |
| `finished_at` | DATETIME | yes |  |
| `details` | JSON | yes |  |
| `error` | VARCHAR(500) | yes |  |

### `book_authors`

| Column | Type | Null | Notes |
|---|---|---|---|
| `book_id` | CHAR(32) | no | PK, FK → `books.id` (CASCADE) |
| `author_id` | CHAR(32) | no | PK, FK → `authors.id` (CASCADE), indexed |
| `position` | INTEGER | no |  |

### `book_editions`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `book_id` | CHAR(32) | no | FK → `books.id` (CASCADE), indexed |
| `isbn_10` | VARCHAR(10) | yes | unique |
| `isbn_13` | VARCHAR(13) | yes | unique |
| `edition_name` | VARCHAR(120) | yes |  |
| `format` | VARCHAR(32) | yes |  |
| `publisher_id` | CHAR(32) | yes | FK → `publishers.id` (SET NULL) |
| `published_date` | VARCHAR(32) | yes |  |
| `page_count` | INTEGER | yes |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

Unique: (isbn_13); (isbn_10)

### `book_genres`

| Column | Type | Null | Notes |
|---|---|---|---|
| `book_id` | CHAR(32) | no | PK, FK → `books.id` (CASCADE) |
| `genre_id` | INTEGER | no | PK, FK → `genres.id` (CASCADE), indexed |

### `book_images`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `book_id` | CHAR(32) | no | FK → `books.id` (CASCADE) |
| `kind` | VARCHAR(16) | no |  |
| `is_primary` | BOOLEAN | no |  |
| `storage_key` | VARCHAR(255) | no |  |
| `thumb_key` | VARCHAR(255) | yes |  |
| `width` | INTEGER | yes |  |
| `height` | INTEGER | yes |  |
| `source` | VARCHAR(64) | yes |  |
| `image_embedding` | vector(512) / JSON | yes |  |
| `image_model` | VARCHAR(64) | yes |  |
| `local_features_key` | VARCHAR(255) | yes |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

### `book_ratings`

| Column | Type | Null | Notes |
|---|---|---|---|
| `user_id` | CHAR(32) | no | PK, FK → `users.id` (CASCADE) |
| `book_id` | CHAR(32) | no | PK, FK → `books.id` (CASCADE), indexed |
| `rating` | INTEGER | no |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

Checks: `rating BETWEEN 1 AND 5`

### `book_reviews`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `book_id` | CHAR(32) | no | FK → `books.id` (CASCADE), indexed |
| `body` | TEXT | no |  |
| `is_hidden` | BOOLEAN | no |  |
| `hidden_reason` | VARCHAR(255) | yes |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

Unique: (user_id, book_id)

### `books`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `title` | VARCHAR(500) | no | indexed |
| `subtitle` | VARCHAR(500) | yes |  |
| `normalized_title` | VARCHAR(500) | no | indexed |
| `description` | TEXT | yes |  |
| `language` | VARCHAR(12) | no | indexed |
| `page_count` | INTEGER | yes |  |
| `publication_year` | INTEGER | yes | indexed |
| `published_date` | VARCHAR(32) | yes |  |
| `publisher_id` | CHAR(32) | yes | FK → `publishers.id` (SET NULL) |
| `average_rating` | FLOAT | yes |  |
| `ratings_count` | INTEGER | yes |  |
| `metadata_source` | VARCHAR(64) | no |  |
| `source_id` | VARCHAR(128) | yes |  |
| `attribution` | VARCHAR(255) | yes |  |
| `text_embedding` | vector(384) / JSON | yes |  |
| `text_model` | VARCHAR(64) | yes |  |
| `created_by_id` | CHAR(32) | yes | FK → `users.id` (SET NULL) |
| `deleted_at` | DATETIME | yes | indexed |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

Checks: `average_rating IS NULL OR (average_rating >= 0 AND average_rating <= 5)`; `page_count IS NULL OR page_count > 0`

### `chat_conversations`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `title` | VARCHAR(120) | no |  |
| `deleted_at` | DATETIME | yes |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

### `chat_messages`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `conversation_id` | CHAR(32) | no | FK → `chat_conversations.id` (CASCADE), indexed |
| `role` | VARCHAR(16) | no |  |
| `content` | TEXT | no |  |
| `cited_book_ids` | JSON | no |  |
| `provider` | VARCHAR(32) | yes |  |
| `model` | VARCHAR(64) | yes |  |
| `input_tokens` | INTEGER | yes |  |
| `output_tokens` | INTEGER | yes |  |
| `created_at` | DATETIME | no | indexed |

### `collection_books`

| Column | Type | Null | Notes |
|---|---|---|---|
| `collection_id` | CHAR(32) | no | PK, FK → `user_collections.id` (CASCADE) |
| `book_id` | CHAR(32) | no | PK, FK → `books.id` (CASCADE), indexed |
| `added_at` | DATETIME | no |  |

### `content_reports`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `reporter_id` | CHAR(32) | yes | FK → `users.id` (SET NULL) |
| `target_type` | VARCHAR(32) | no |  |
| `target_id` | VARCHAR(64) | no |  |
| `reason` | VARCHAR(500) | no |  |
| `status` | VARCHAR(16) | no | indexed |
| `resolution_note` | VARCHAR(500) | yes |  |
| `resolved_by_id` | CHAR(32) | yes | FK → `users.id` (SET NULL) |
| `created_at` | DATETIME | no |  |
| `resolved_at` | DATETIME | yes |  |

### `email_verification_tokens`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `token_hash` | VARCHAR(64) | no | unique |
| `expires_at` | DATETIME | no |  |
| `used_at` | DATETIME | yes |  |
| `created_at` | DATETIME | no |  |

Unique: (token_hash)

### `genres`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | INTEGER | no | PK |
| `name` | VARCHAR(80) | no | unique |
| `slug` | VARCHAR(80) | no | unique, indexed |

Unique: (name)

### `model_inference_logs`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `kind` | VARCHAR(32) | no |  |
| `model` | VARCHAR(96) | yes |  |
| `user_id` | CHAR(32) | yes | FK → `users.id` (SET NULL) |
| `latency_ms` | FLOAT | no |  |
| `success` | BOOLEAN | no |  |
| `details` | JSON | yes |  |
| `created_at` | DATETIME | no |  |

### `model_versions`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | INTEGER | no | PK |
| `name` | VARCHAR(64) | no |  |
| `version` | VARCHAR(64) | no |  |
| `kind` | VARCHAR(32) | no |  |
| `is_active` | BOOLEAN | no |  |
| `metrics` | JSON | yes |  |
| `notes` | VARCHAR(500) | yes |  |
| `created_at` | DATETIME | no |  |

Unique: (name, version)

### `notification_preferences`

| Column | Type | Null | Notes |
|---|---|---|---|
| `user_id` | CHAR(32) | no | PK, FK → `users.id` (CASCADE) |
| `email_security` | BOOLEAN | no |  |
| `email_reading_reminders` | BOOLEAN | no |  |
| `inapp_reading_reminders` | BOOLEAN | no |  |
| `inapp_product_updates` | BOOLEAN | no |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

### `notifications`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE) |
| `type` | VARCHAR(32) | no |  |
| `title` | VARCHAR(160) | no |  |
| `body` | VARCHAR(1000) | no |  |
| `link` | VARCHAR(255) | yes |  |
| `read_at` | DATETIME | yes |  |
| `created_at` | DATETIME | no | indexed |

### `password_reset_tokens`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `token_hash` | VARCHAR(64) | no | unique |
| `expires_at` | DATETIME | no |  |
| `used_at` | DATETIME | yes |  |
| `created_at` | DATETIME | no |  |

Unique: (token_hash)

### `permissions`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | INTEGER | no | PK |
| `code` | VARCHAR(64) | no | unique |
| `description` | VARCHAR(255) | yes |  |

Unique: (code)

### `platform_settings`

| Column | Type | Null | Notes |
|---|---|---|---|
| `key` | VARCHAR(64) | no | PK |
| `value` | JSON | no |  |
| `updated_by_id` | CHAR(32) | yes | FK → `users.id` (SET NULL) |
| `updated_at` | DATETIME | no |  |

### `publishers`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `name` | VARCHAR(200) | no | unique |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

Unique: (name)

### `reading_goals`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `year` | INTEGER | no |  |
| `month` | INTEGER | yes |  |
| `target_books` | INTEGER | no |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

Unique: (user_id, year, month)

Checks: `target_books > 0`

### `reading_progress`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_book_id` | CHAR(32) | no | FK → `user_books.id` (CASCADE), indexed |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `page` | INTEGER | yes |  |
| `percent` | FLOAT | yes |  |
| `pages_read` | INTEGER | no |  |
| `note` | VARCHAR(500) | yes |  |
| `logged_at` | DATETIME | no | indexed |

### `recommendations`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE) |
| `book_id` | CHAR(32) | no | FK → `books.id` (CASCADE) |
| `rank` | INTEGER | no |  |
| `score` | FLOAT | no |  |
| `algorithm` | VARCHAR(32) | no |  |
| `reasons` | JSON | no |  |
| `components` | JSON | no |  |
| `generated_at` | DATETIME | no |  |

### `refresh_sessions`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `token_hash` | VARCHAR(64) | no | unique |
| `remember_me` | BOOLEAN | no |  |
| `user_agent` | VARCHAR(255) | yes |  |
| `ip_address` | VARCHAR(64) | yes |  |
| `created_at` | DATETIME | no |  |
| `last_used_at` | DATETIME | no |  |
| `expires_at` | DATETIME | no | indexed |
| `revoked_at` | DATETIME | yes |  |
| `previous_token_hash` | VARCHAR(64) | yes | indexed |

Unique: (token_hash)

### `role_permissions`

| Column | Type | Null | Notes |
|---|---|---|---|
| `role_id` | INTEGER | no | PK, FK → `roles.id` (CASCADE) |
| `permission_id` | INTEGER | no | PK, FK → `permissions.id` (CASCADE) |

### `roles`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | INTEGER | no | PK |
| `name` | VARCHAR(32) | no | unique |
| `description` | VARCHAR(255) | yes |  |

Unique: (name)

### `scan_candidates`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `scan_id` | CHAR(32) | no | FK → `scan_history.id` (CASCADE), indexed |
| `book_id` | CHAR(32) | no | FK → `books.id` (CASCADE), indexed |
| `rank` | INTEGER | no |  |
| `confidence` | FLOAT | no |  |
| `visual_similarity` | FLOAT | yes |  |
| `text_score` | FLOAT | yes |  |
| `geometric_inliers` | INTEGER | yes |  |
| `isbn_match` | BOOLEAN | no |  |
| `evidence` | JSON | no |  |

### `scan_history`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE) |
| `image_key` | VARCHAR(255) | yes |  |
| `thumb_key` | VARCHAR(255) | yes |  |
| `image_sha256` | VARCHAR(64) | no |  |
| `processing_status` | VARCHAR(16) | no | indexed |
| `recognition_status` | VARCHAR(16) | yes | indexed |
| `best_book_id` | CHAR(32) | yes | FK → `books.id` (SET NULL) |
| `confidence` | FLOAT | yes |  |
| `confirmation_status` | VARCHAR(16) | no | indexed |
| `confirmed_book_id` | CHAR(32) | yes | FK → `books.id` (SET NULL) |
| `ocr_text` | TEXT | yes |  |
| `details` | JSON | yes |  |
| `error` | VARCHAR(255) | yes |  |
| `pipeline_version` | VARCHAR(32) | yes |  |
| `processing_ms` | FLOAT | yes |  |
| `image_deleted_at` | DATETIME | yes |  |
| `deleted_at` | DATETIME | yes | indexed |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

### `search_history`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `query` | VARCHAR(300) | no |  |
| `mode` | VARCHAR(16) | no |  |
| `filters` | JSON | no |  |
| `results_count` | INTEGER | no |  |
| `created_at` | DATETIME | no | indexed |

### `user_books`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `book_id` | CHAR(32) | no | FK → `books.id` (CASCADE), indexed |
| `status` | VARCHAR(16) | no | indexed |
| `current_page` | INTEGER | yes |  |
| `progress_percent` | FLOAT | yes |  |
| `notes` | TEXT | yes |  |
| `started_at` | DATE | yes |  |
| `finished_at` | DATE | yes | indexed |
| `source` | VARCHAR(16) | no |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

Unique: (user_id, book_id)

Checks: `progress_percent IS NULL OR (progress_percent >= 0 AND progress_percent <= 100)`; `status IN ('want_to_read', 'reading', 'completed', 'abandoned')`

### `user_collections`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `user_id` | CHAR(32) | no | FK → `users.id` (CASCADE), indexed |
| `name` | VARCHAR(80) | no |  |
| `description` | VARCHAR(500) | yes |  |
| `is_public` | BOOLEAN | no |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

Unique: (user_id, name)

### `user_favorites`

| Column | Type | Null | Notes |
|---|---|---|---|
| `user_id` | CHAR(32) | no | PK, FK → `users.id` (CASCADE) |
| `book_id` | CHAR(32) | no | PK, FK → `books.id` (CASCADE), indexed |
| `created_at` | DATETIME | no |  |

### `user_preferences`

| Column | Type | Null | Notes |
|---|---|---|---|
| `user_id` | CHAR(32) | no | PK, FK → `users.id` (CASCADE) |
| `favorite_genres` | JSON | no |  |
| `favorite_authors` | JSON | no |  |
| `reading_interests` | JSON | no |  |
| `preferred_languages` | JSON | no |  |
| `yearly_goal` | INTEGER | yes |  |
| `onboarding_completed` | BOOLEAN | no |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

### `user_profiles`

| Column | Type | Null | Notes |
|---|---|---|---|
| `user_id` | CHAR(32) | no | PK, FK → `users.id` (CASCADE) |
| `full_name` | VARCHAR(120) | no |  |
| `bio` | TEXT | yes |  |
| `avatar_key` | VARCHAR(255) | yes |  |
| `timezone` | VARCHAR(64) | no |  |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |

### `user_roles`

| Column | Type | Null | Notes |
|---|---|---|---|
| `user_id` | CHAR(32) | no | PK, FK → `users.id` (CASCADE) |
| `role_id` | INTEGER | no | PK, FK → `roles.id` (CASCADE) |

### `users`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | CHAR(32) | no | PK |
| `email` | VARCHAR(255) | no | unique, indexed |
| `username` | VARCHAR(32) | no | unique, indexed |
| `password_hash` | VARCHAR(255) | no |  |
| `is_active` | BOOLEAN | no |  |
| `email_verified_at` | DATETIME | yes |  |
| `terms_accepted_at` | DATETIME | no |  |
| `failed_login_count` | INTEGER | no |  |
| `locked_until` | DATETIME | yes |  |
| `last_login_at` | DATETIME | yes |  |
| `password_changed_at` | DATETIME | yes |  |
| `deleted_at` | DATETIME | yes | indexed |
| `created_at` | DATETIME | no |  |
| `updated_at` | DATETIME | no |  |