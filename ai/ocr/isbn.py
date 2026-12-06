"""ISBN-10 / ISBN-13 normalisation, validation, conversion and extraction from OCR text."""
from __future__ import annotations

import re

# OCR commonly confuses these glyphs with digits.
_OCR_DIGIT_FIXES = str.maketrans({"O": "0", "o": "0", "D": "0", "I": "1", "l": "1", "|": "1",
                                  "S": "5", "B": "8", "Z": "2", "G": "6"})

_ISBN_CANDIDATE = re.compile(
    r"(?:ISBN(?:-1[03])?[:\s]*)?((?:97[89][\s\-]?)?(?:[0-9OoIlSBZDG|][\s\-]?){9}[0-9Xx])"
)


def normalize_isbn(raw: str) -> str:
    """Strip separators/whitespace and upper-case a trailing x."""
    return re.sub(r"[^0-9Xx]", "", raw or "").upper()


def is_valid_isbn10(isbn: str) -> bool:
    isbn = normalize_isbn(isbn)
    if not re.fullmatch(r"\d{9}[\dX]", isbn):
        return False
    total = sum((10 - i) * (10 if ch == "X" else int(ch)) for i, ch in enumerate(isbn))
    return total % 11 == 0


def is_valid_isbn13(isbn: str) -> bool:
    isbn = normalize_isbn(isbn)
    if not re.fullmatch(r"97[89]\d{10}", isbn):
        return False
    total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(isbn[:12]))
    return (10 - total % 10) % 10 == int(isbn[12])


def is_valid_isbn(isbn: str) -> bool:
    n = normalize_isbn(isbn)
    return is_valid_isbn10(n) if len(n) == 10 else is_valid_isbn13(n) if len(n) == 13 else False


def isbn10_to_isbn13(isbn10: str) -> str | None:
    n = normalize_isbn(isbn10)
    if not is_valid_isbn10(n):
        return None
    core = "978" + n[:9]
    total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(core))
    return core + str((10 - total % 10) % 10)


def isbn13_to_isbn10(isbn13: str) -> str | None:
    n = normalize_isbn(isbn13)
    if not is_valid_isbn13(n) or not n.startswith("978"):
        return None
    core = n[3:12]
    total = sum((10 - i) * int(ch) for i, ch in enumerate(core))
    check = (11 - total % 11) % 11
    return core + ("X" if check == 10 else str(check))


def to_isbn13(isbn: str) -> str | None:
    n = normalize_isbn(isbn)
    if len(n) == 13 and is_valid_isbn13(n):
        return n
    if len(n) == 10:
        return isbn10_to_isbn13(n)
    return None


def extract_isbns(text: str) -> list[str]:
    """Return unique checksum-valid ISBN-13s found in free OCR text (ISBN-10s are converted)."""
    found: list[str] = []
    for match in _ISBN_CANDIDATE.finditer(text or ""):
        raw = match.group(1)
        # Only apply glyph fixes inside a candidate, never to the whole text.
        fixed = normalize_isbn(raw.translate(_OCR_DIGIT_FIXES))
        isbn13 = to_isbn13(fixed)
        if isbn13 and isbn13 not in found:
            found.append(isbn13)
    return found
