"""Write the OpenAPI schema to `openapi.json` at the repo root.

The mobile app generates its TypeScript types from this file rather than from
anyone's memory of what the API returns, so it has to be re-exported after any
request/response change:

    python -m scripts.export_openapi
    cp openapi.json ../TERRA-FE/openapi.json

    # then, in the mobile repo:
    npm run generate:api      # openapi.json -> src/api/schema.d.ts
    npm run typecheck         # renamed or removed fields surface as errors

No database connection is needed -- the schema is built from the route
definitions alone.
"""

from __future__ import annotations

import json
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
KELUARAN = REPO_ROOT / "openapi.json"


def main() -> int:
    from terra.main import app

    skema = app.openapi()
    KELUARAN.write_text(
        json.dumps(skema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    jumlah = len(skema.get("paths", {}))
    print(f"OpenAPI {skema['info']['version']} -> {KELUARAN.name} ({jumlah} endpoint)")
    print("Salin ke aplikasi mobile lalu jalankan `npm run generate:api` di sana.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
