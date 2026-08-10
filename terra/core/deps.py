"""THE WIRING FILE.

This is the only module in the codebase that imports from more than one
feature module, and the only place where any module learns that another one
exists. Everything else talks through Protocols declared in its own
`ports.py`.

TWO PROPERTIES THIS FILE MAINTAINS
----------------------------------
1. **A deleted module does not crash the app.** Every module import sits in
   its own try/except. If `terra/modules/notifications/` is deleted, matching
   still runs -- it gets `NotifikasiKosong` instead, matches are still found
   and recorded, nothing is dispatched. Each fallback lives in the *consumer's*
   ports.py, so it exists exactly when the consumer does.

2. **Construction order breaks the cycles.** `listings` triggers `matching`
   (E-02) and `matching` reads `listings`. `onboarding` shows reputation from
   `trust` (A-04) and `trust` asks `onboarding` for a role. Both cycles are
   resolved by building a read-only instance first and the full instance
   second -- see `_bangun` below. No lazy proxies, no service locator.

WHERE TO SWAP AN IMPLEMENTATION
-------------------------------
    get_pengklasifikasi()  -> mock YOLO      -> real model
    get_penyimpanan()      -> mock storage   -> S3/Blob/Cloudinary
    get_pengirim()         -> logged push    -> FCM/Expo

Those three functions are the entire placeholder surface of the application.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import Depends
from psycopg import AsyncConnection

from terra.core.config import get_settings
from terra.core.db import get_conn
from terra.core.storage import PenyimpananCitra, PenyimpananMock

logger = logging.getLogger(__name__)

Koneksi = Annotated[AsyncConnection, Depends(get_conn)]


# ===========================================================================
# Placeholder implementations -- the three swap points
# ===========================================================================
def get_pengklasifikasi():
    """PLACEHOLDER #1. See modules/classification/pengklasifikasi_mock.py."""
    from terra.core.errors import LayananTidakTersedia
    from terra.modules.classification.pengklasifikasi_mock import PengklasifikasiMock

    pengaturan = get_settings()
    if pengaturan.use_mock_classifier:
        return PengklasifikasiMock(pengaturan.confidence_threshold)

    # Fail loudly rather than silently falling back to the mock: a demo that
    # claims to run a real model while running the fake one is worse than one
    # that refuses to start.
    raise LayananTidakTersedia(
        "USE_MOCK_CLASSIFIER=false tetapi belum ada implementasi model asli. "
        "Buat PengklasifikasiYOLO lalu kembalikan di sini "
        "(lihat modules/classification/pengklasifikasi_mock.py)."
    )


def get_penyimpanan() -> PenyimpananCitra:
    """PLACEHOLDER #3. See core/storage.py."""
    return PenyimpananMock()


def get_pengirim():
    """PLACEHOLDER #2. See modules/notifications/pengirim.py."""
    from terra.modules.notifications.pengirim import PengirimLog

    return PengirimLog()


# ===========================================================================
# Module availability
# ===========================================================================
MODUL_TERSEDIA: dict[str, bool] = {}


def _tersedia(nama: str, ada: bool) -> bool:
    MODUL_TERSEDIA[nama] = ada
    if not ada:
        logger.warning(
            "Modul '%s' tidak ditemukan -- fitur terkait dinonaktifkan, "
            "aplikasi tetap berjalan.",
            nama,
        )
    return ada


try:
    from terra.modules.onboarding.ports import ReputasiKosong
    from terra.modules.onboarding.repository import PenggunaRepository
    from terra.modules.onboarding.service import OnboardingService

    ADA_ONBOARDING = _tersedia("onboarding", True)
except ImportError:  # pragma: no cover
    ADA_ONBOARDING = _tersedia("onboarding", False)

try:
    from terra.modules.listings.ports import (
        KlasifikasiKosong,
        PencocokanKosong,
    )
    from terra.modules.listings.ports import PenggunaKosong as ListPenggunaKosong
    from terra.modules.listings.repository import ListingsRepository
    from terra.modules.listings.service import ListingsService

    ADA_LISTINGS = _tersedia("listings", True)
except ImportError:  # pragma: no cover
    ADA_LISTINGS = _tersedia("listings", False)

try:
    from terra.modules.classification.ports import PenggunaKosong as KlsPenggunaKosong
    from terra.modules.classification.repository import KlasifikasiRepository
    from terra.modules.classification.service import ClassificationService

    ADA_KLASIFIKASI = _tersedia("classification", True)
except ImportError:  # pragma: no cover
    ADA_KLASIFIKASI = _tersedia("classification", False)

try:
    from terra.modules.matching.ports import (
        ListingKosong as MatchListingKosong,
    )
    from terra.modules.matching.ports import (
        NotifikasiKosong,
    )
    from terra.modules.matching.ports import PenggunaKosong as MatchPenggunaKosong
    from terra.modules.matching.ports import ReputasiKosong as MatchReputasiKosong
    from terra.modules.matching.repository import KecocokanRepository
    from terra.modules.matching.service import MatchingService

    ADA_PENCOCOKAN = _tersedia("matching", True)
except ImportError:  # pragma: no cover
    ADA_PENCOCOKAN = _tersedia("matching", False)

try:
    from terra.modules.trust.ports import PenawaranKosong as TrustPenawaranKosong
    from terra.modules.trust.ports import PenggunaKosong as TrustPenggunaKosong
    from terra.modules.trust.repository import TrustRepository
    from terra.modules.trust.service import TrustService

    ADA_TRUST = _tersedia("trust", True)
except ImportError:  # pragma: no cover
    ADA_TRUST = _tersedia("trust", False)

try:
    from terra.modules.notifications.repository import NotifikasiRepository
    from terra.modules.notifications.service import NotificationsService

    ADA_NOTIFIKASI = _tersedia("notifications", True)
except ImportError:  # pragma: no cover
    ADA_NOTIFIKASI = _tersedia("notifications", False)

try:
    from terra.modules.recommendation.ports import (
        PenawaranKosong as RekPenawaranKosong,
    )
    from terra.modules.recommendation.ports import (
        PencocokanKosong as RekPencocokanKosong,
    )
    from terra.modules.recommendation.service import RecommendationService

    ADA_REKOMENDASI = _tersedia("recommendation", True)
except ImportError:  # pragma: no cover
    ADA_REKOMENDASI = _tersedia("recommendation", False)

try:
    from terra.modules.community.ports import ListingKosong as KomListingKosong
    from terra.modules.community.ports import PenggunaKosong as KomPenggunaKosong
    from terra.modules.community.repository import KomunitasRepository
    from terra.modules.community.service import CommunityService

    ADA_KOMUNITAS = _tersedia("community", True)
except ImportError:  # pragma: no cover
    ADA_KOMUNITAS = _tersedia("community", False)

try:
    from terra.modules.dashboard.ports import ListingKosong as DashListingKosong
    from terra.modules.dashboard.ports import TransaksiKosong
    from terra.modules.dashboard.service import DashboardService

    ADA_DASHBOARD = _tersedia("dashboard", True)
except ImportError:  # pragma: no cover
    ADA_DASHBOARD = _tersedia("dashboard", False)


# ===========================================================================
# Construction
# ===========================================================================
class _Rakitan:
    """Everything wired up for one request.

    Built once per request and cached on the connection object, so a request
    touching two modules does not build the graph twice. The whole thing is
    cheap -- these are plain objects over one connection -- but doing it twice
    would also mean two reputation recomputations for no reason.
    """

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

        # -- Phase 1: read-only instances, used only as ports for others.
        # These get null-object ports themselves, which is safe because the
        # methods other modules call on them never touch a port.
        onboarding_baca = (
            OnboardingService(PenggunaRepository(conn), ReputasiKosong())
            if ADA_ONBOARDING
            else None
        )
        listings_baca = (
            ListingsService(
                conn,
                ListingsRepository(conn),
                KlasifikasiKosong(),
                ListPenggunaKosong(),
                PencocokanKosong(),
            )
            if ADA_LISTINGS
            else None
        )

        # -- Phase 2: leaf services (no dependence on other modules).
        self.notifikasi = (
            NotificationsService(conn, NotifikasiRepository(conn), get_pengirim())
            if ADA_NOTIFIKASI
            else None
        )

        # -- Phase 3: services depending only on phase 1 and 2.
        self.trust = (
            TrustService(
                conn,
                TrustRepository(conn),
                onboarding_baca or TrustPenggunaKosong(),
                listings_baca or TrustPenawaranKosong(),
            )
            if ADA_TRUST
            else None
        )

        self.pencocokan = (
            MatchingService(
                conn,
                KecocokanRepository(conn),
                listings_baca or MatchListingKosong(),
                onboarding_baca or MatchPenggunaKosong(),
                self.trust or MatchReputasiKosong(),
                self.notifikasi or NotifikasiKosong(),
            )
            if ADA_PENCOCOKAN
            else None
        )

        self.klasifikasi = (
            ClassificationService(
                conn,
                KlasifikasiRepository(conn),
                get_pengklasifikasi(),
                get_penyimpanan(),
                onboarding_baca or KlsPenggunaKosong(),
            )
            if ADA_KLASIFIKASI
            else None
        )

        # -- Phase 4: the full instances, now that their dependencies exist.
        self.listings = (
            ListingsService(
                conn,
                ListingsRepository(conn),
                self.klasifikasi or KlasifikasiKosong(),
                onboarding_baca or ListPenggunaKosong(),
                self.pencocokan or PencocokanKosong(),
            )
            if ADA_LISTINGS
            else None
        )

        self.onboarding = (
            OnboardingService(
                PenggunaRepository(conn), self.trust or ReputasiKosong()
            )
            if ADA_ONBOARDING
            else None
        )

        self.rekomendasi = (
            RecommendationService(
                conn,
                listings_baca or RekPenawaranKosong(),
                self.pencocokan or RekPencocokanKosong(),
            )
            if ADA_REKOMENDASI
            else None
        )

        self.komunitas = (
            CommunityService(
                conn,
                KomunitasRepository(conn),
                listings_baca or KomListingKosong(),
                onboarding_baca or KomPenggunaKosong(),
            )
            if ADA_KOMUNITAS
            else None
        )

        self.dashboard = (
            DashboardService(
                self.trust or TransaksiKosong(),
                listings_baca or DashListingKosong(),
            )
            if ADA_DASHBOARD
            else None
        )


def _rakitan(conn: AsyncConnection) -> _Rakitan:
    rakitan = getattr(conn, "_terra_rakitan", None)
    if rakitan is None:
        rakitan = _Rakitan(conn)
        try:
            conn._terra_rakitan = rakitan  # type: ignore[attr-defined]
        except AttributeError:
            # Some driver builds refuse attribute assignment; rebuilding per
            # dependency is a few object constructions, not a correctness
            # problem.
            pass
    return rakitan


def _wajib(servis, nama: str):
    if servis is None:  # pragma: no cover -- router would not be mounted
        from terra.core.errors import LayananTidakTersedia

        raise LayananTidakTersedia(f"Modul '{nama}' tidak terpasang.")
    return servis


# ===========================================================================
# FastAPI dependencies
#
# Each alias is defined inside its module's availability block: if the module
# is deleted, the alias disappears along with the router that imported it, and
# nothing dangles.
# ===========================================================================
if ADA_ONBOARDING:

    async def get_onboarding(conn: Koneksi) -> "OnboardingService":
        return _wajib(_rakitan(conn).onboarding, "onboarding")

    ServisOnboarding = Annotated[OnboardingService, Depends(get_onboarding)]

if ADA_LISTINGS:

    async def get_listings(conn: Koneksi) -> "ListingsService":
        return _wajib(_rakitan(conn).listings, "listings")

    ServisListings = Annotated[ListingsService, Depends(get_listings)]

if ADA_KLASIFIKASI:

    async def get_klasifikasi(conn: Koneksi) -> "ClassificationService":
        return _wajib(_rakitan(conn).klasifikasi, "classification")

    ServisKlasifikasi = Annotated[ClassificationService, Depends(get_klasifikasi)]

if ADA_PENCOCOKAN:

    async def get_pencocokan(conn: Koneksi) -> "MatchingService":
        return _wajib(_rakitan(conn).pencocokan, "matching")

    ServisPencocokan = Annotated[MatchingService, Depends(get_pencocokan)]

if ADA_TRUST:

    async def get_trust(conn: Koneksi) -> "TrustService":
        return _wajib(_rakitan(conn).trust, "trust")

    ServisTrust = Annotated[TrustService, Depends(get_trust)]

if ADA_NOTIFIKASI:

    async def get_notifikasi(conn: Koneksi) -> "NotificationsService":
        return _wajib(_rakitan(conn).notifikasi, "notifications")

    ServisNotifikasi = Annotated[NotificationsService, Depends(get_notifikasi)]

if ADA_REKOMENDASI:

    async def get_rekomendasi(conn: Koneksi) -> "RecommendationService":
        return _wajib(_rakitan(conn).rekomendasi, "recommendation")

    ServisRekomendasi = Annotated[RecommendationService, Depends(get_rekomendasi)]

if ADA_KOMUNITAS:

    async def get_komunitas(conn: Koneksi) -> "CommunityService":
        return _wajib(_rakitan(conn).komunitas, "community")

    ServisKomunitas = Annotated[CommunityService, Depends(get_komunitas)]

if ADA_DASHBOARD:

    async def get_dashboard(conn: Koneksi) -> "DashboardService":
        return _wajib(_rakitan(conn).dashboard, "dashboard")

    ServisDashboard = Annotated[DashboardService, Depends(get_dashboard)]
