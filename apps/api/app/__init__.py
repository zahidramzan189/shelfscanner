"""ShelfScanner API.

The shared ``ai`` package lives at the repository root. In Docker it is copied
next to ``app``; for local development we add the repo root to ``sys.path``
so ``uvicorn app.main:app`` works from ``apps/api`` without extra setup.
"""
import sys
from pathlib import Path

for _candidate in Path(__file__).resolve().parents:
    if (_candidate / "ai" / "__init__.py").exists():
        if str(_candidate) not in sys.path:
            sys.path.insert(0, str(_candidate))
        break
