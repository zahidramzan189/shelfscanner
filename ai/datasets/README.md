# Datasets

## `seed_catalog.json`: development catalog (58 books)

- **Fields:** title, authors, first-publication year, genres, one-line description.
- **Provenance:** titles, authors, years and genres are public bibliographic facts. Descriptions are original summaries written for this project (CC0).
- **Deliberately omitted:** ISBNs, publishers, page counts. They are edition-specific, and inventing them would put false data in the catalog. Import real editions by ISBN (Admin → Books) to get them from Open Library / Google Books.
- Seeded rows are marked `metadata_source = "seed:curated"`.

## `synthetic_covers.py`: generated covers and simulated photos

- `render_cover(title, author)`: deterministic cover (palette, motif and typography seeded from the title). Real cover art is copyrighted and not redistributed.
- `simulate_photo(cover, seed, difficulty)`: places the cover in a cluttered scene with random perspective (±60 px × level), lighting gradient, brightness and contrast jitter, Gaussian blur, sensor noise and JPEG compression (q 55–85). Levels: `easy` 0.4, `medium` 1.0, `hard` 1.6.
- Seeded covers are stored with `source = "synthetic"`.

**Limitations:** synthetic covers share a template (title panel, author bar, a few fonts), so they are *more* alike than real covers in layout and *less* varied in texture, gloss and wear. Simulated photos don't model specular glare, page curl, motion blur, partial occlusion by hands, or spines. Accuracy measured on this data is not a claim about real photos.

## Real data you can add

- Confirmed / corrected scans in `scan_history` (photo + verified book) form a labelled real-photo dataset over time. Use only with users' consent and the retention policy.
- Interaction data for the recommender can be exported from `user_books`, `user_favorites` and `book_ratings`.
