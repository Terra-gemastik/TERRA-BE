"""Vercel serverless entrypoint.

Vercel's @vercel/python runtime looks for a module-level ASGI callable named
`app` in this file. Everything else lives in the `terra` package so that the
application is importable and testable without Vercel in the loop -- locally
you run `uvicorn terra.main:app`, and this file is the only Vercel-specific
piece of code in the repository.

`terra/` sits at the repository root rather than inside `api/`, so the parent
directory is put on sys.path here and mirrored by `includeFiles` in
vercel.json.
"""

import pathlib
import sys

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from terra.main import app  # noqa: E402  (path setup must precede the import)

# Vercel serves this function at /api/index, so we need to set root_path
# This tells FastAPI that all routes should be prefixed with /api
app.root_path = "/api"

# Vercel expects 'app' or 'handler' at module level
handler = app
__all__ = ["app", "handler"]

# Made with Bob
