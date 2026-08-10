"""FastAPI application factory.

Two jobs: map domain exceptions to HTTP status codes, and mount whichever
module routers are present. A module that has been deleted is skipped with a
warning rather than taking the process down -- see `terra/core/deps.py` for
the other half of that behaviour.

Static pages are served for documentation purposes only (/, /flows.html).
`/docs` (Swagger UI) remains the primary API contract for the React Native app.
"""

from __future__ import annotations

import importlib
import logging
import pathlib

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse

from terra.core.config import get_settings
from terra.core.db import cek_kesehatan
from terra.core.deps import MODUL_TERSEDIA
from terra.core.errors import TerraError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
)
logger = logging.getLogger("terra")

# Mount order is presentation order in /docs: the forward flow reads
# top-to-bottom the way PRD §10.1 describes it.
MODUL_ROUTER = [
    "onboarding",
    "classification",
    "listings",
    "recommendation",
    "matching",
    "trust",
    "notifications",
    "community",
    "dashboard",
]

DESKRIPSI = """
Backend TERRA — platform dua sisi untuk menyalurkan hasil panen yang tidak
terserap pasar. Dibangun untuk **GEMASTIK 2026**.

API-only. Klien produksinya adalah aplikasi React Native yang dikerjakan
terpisah; halaman ini (`/docs`) adalah kontrak API sekaligus antarmuka
pengujian manual.

### Alur utama

**Maju (petani):** `POST /klasifikasi` → `POST /penawaran` →
`GET /penawaran/{id}/rekomendasi` → `GET /penawaran/{id}/pembeli` →
`GET /penawaran/{id}/kartu`

**Balik (pembeli):** `POST /permintaan` → *petani memublikasikan penawaran
yang cocok* → `GET /notifikasi/saya` → `GET /kecocokan/saya`

### Cara memakai halaman ini

Tekan **Authorize** di kanan atas dan isi salah satu token demo:
`demo-petani-1`, `demo-petani-2`, `demo-pembeli-1` … `demo-pembeli-6`.

### Yang masih placeholder

| Bagian | Status |
|---|---|
| Klasifikasi YOLO | **Tiruan.** Bentuk respons final; hasil dibuat-buat tapi bervariasi dan konsisten per foto. Cek `sumber_placeholder`. |
| Pengiriman push | **Dicatat, tidak dikirim.** Notifikasi tersimpan dan dapat dibaca lewat `GET /notifikasi/saya`. |
| Penyimpanan foto | **Tiruan.** URL foto tidak menunjuk ke berkas nyata. |

Selain tiga hal di atas, seluruh logika bersifat nyata.

### Yang sengaja tidak dibangun

Perhitungan biaya angkut, penyaringan berdasarkan nilai bersih setelah ongkir,
konsolidasi pengiriman antar petani, dan pemrosesan pembayaran — semuanya di
luar lingkup (PRD §3.2). Jarak dipakai untuk menyaring dan mengurutkan saja.
"""


def buat_app() -> FastAPI:
    pengaturan = get_settings()

    app = FastAPI(
        title="TERRA API",
        version="0.1.0",
        description=DESKRIPSI,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        contact={"name": "Tim TERRA — GEMASTIK 2026"},
    )

    _pasang_penangan_galat(app)
    _pasang_router(app)

    @app.get("/", include_in_schema=False, response_class=HTMLResponse)
    async def akar():
        """Serve the main landing page."""
        static_dir = pathlib.Path(__file__).parent.parent / "static"
        html_file = static_dir / "index.html"
        if html_file.exists():
            return html_file.read_text(encoding="utf-8")
        return "<h1>TERRA API</h1><p>Visit <a href='/docs'>/docs</a> for API documentation</p>"

    @app.get("/flows.html", include_in_schema=False, response_class=HTMLResponse)
    async def flows():
        """Serve the flows documentation page."""
        static_dir = pathlib.Path(__file__).parent.parent / "static"
        html_file = static_dir / "flows.html"
        if html_file.exists():
            return html_file.read_text(encoding="utf-8")
        return "<h1>Flows</h1><p>Documentation not found</p>"

    @app.get("/api/info", tags=["Status"], summary="Info layanan")
    async def info() -> dict:
        return {
            "layanan": "TERRA API",
            "versi": app.version,
            "dokumentasi": "/docs",
            "modul_terpasang": [n for n, ada in MODUL_TERSEDIA.items() if ada],
            "modul_tidak_terpasang": [
                n for n, ada in MODUL_TERSEDIA.items() if not ada
            ],
            "placeholder_aktif": {
                "klasifikasi_tiruan": pengaturan.use_mock_classifier,
                "penyimpanan_citra_tiruan": True,
                "pengiriman_push_tiruan": True,
            },
        }

    @app.get("/health", tags=["Status"], summary="Cek kesehatan")
    async def kesehatan() -> JSONResponse:
        basis_data_hidup = await cek_kesehatan()
        return JSONResponse(
            status_code=200 if basis_data_hidup else 503,
            content={
                "status": "sehat" if basis_data_hidup else "basis data tidak terjangkau",
                "basis_data": basis_data_hidup,
            },
        )

    return app


def _pasang_router(app: FastAPI) -> None:
    """Mount each module's router, skipping any that is not installed."""
    for nama in MODUL_ROUTER:
        try:
            modul = importlib.import_module(f"terra.modules.{nama}.router")
        except ImportError as exc:
            logger.warning(
                "Router modul '%s' tidak dipasang (%s). Aplikasi tetap berjalan.",
                nama,
                exc,
            )
            continue
        app.include_router(modul.router)


def _pasang_penangan_galat(app: FastAPI) -> None:
    """Domain exceptions -> HTTP. Services never import FastAPI."""

    @app.exception_handler(TerraError)
    async def _tangani_terra(request: Request, exc: TerraError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"pesan": exc.pesan, "detail": exc.detail},
        )

    @app.exception_handler(Exception)
    async def _tangani_lainnya(request: Request, exc: Exception) -> JSONResponse:
        # Unexpected failures are logged with a stack trace and returned as a
        # generic message -- internals should not leak to a mobile client.
        logger.exception("galat tak tertangani pada %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "pesan": "Terjadi kesalahan internal.",
                "detail": {"jalur": request.url.path},
            },
        )


app = buat_app()
