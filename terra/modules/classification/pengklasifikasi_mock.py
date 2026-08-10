"""Mock classifier -- PLACEHOLDER #1.

=============================================================================
TODO: REPLACE THIS FILE WITH THE REAL YOLO MODEL
-----------------------------------------------------------------------------
WHAT THIS IS
    A stand-in for the trained Ultralytics YOLO model. Per PRD §3.3 the model
    is a separate track (proposal Sprint 3) and does not exist yet, so this
    returns plausible, varied, deterministic fake results in exactly the shape
    the real model must return.

WHAT SWAPS IN
    Create `pengklasifikasi_yolo.py` next to this file:

        from ultralytics import YOLO
        from .pengklasifikasi import Deteksi, HasilKlasifikasi

        class PengklasifikasiYOLO:
            def __init__(self, jalur_model: str) -> None:
                self._model = YOLO(jalur_model)          # e.g. models/terra_yolo.pt

            async def klasifikasi(self, *, citra, komoditas, pemicu) -> HasilKlasifikasi:
                hasil = self._model.predict(citra, verbose=False)
                ...map boxes -> Deteksi, map class ids -> KondisiKode...
                return HasilKlasifikasi(..., sumber_placeholder=False)

    Then in `terra/core/deps.py::get_pengklasifikasi`, return
    `PengklasifikasiYOLO(...)` when `USE_MOCK_CLASSIFIER=false`. That function
    is the only place that names an implementation.

WHAT THE INTEGRATION WILL NEED
    * Trained weights at `models/terra_yolo.pt` (gitignored -- too large).
    * A class-id -> KondisiKode mapping agreed with whoever trains the model.
      The training class order must be recorded somewhere permanent; a silent
      reordering between training runs is the likeliest way this breaks.
    * `ultralytics` in requirements.txt. NOTE: it pulls in torch (~2GB), which
      does not fit in a Vercel serverless function. Realistically inference
      moves to a separate always-on host (HF Spaces, Modal, Railway, a GPU
      box) and `PengklasifikasiYOLO` becomes a thin HTTP client. THE PROTOCOL
      DOES NOT CHANGE EITHER WAY -- that is the point of this seam.
    * Latency budget: PRD NF-01 gives the whole call < 5s on 4G.

WHAT IS ALREADY REAL AND SHOULD NOT BE REBUILT
    Confidence thresholding and the manual fallback (B-06/B-07), plain-language
    labelling (B-08), geotag verification (F-02), persistence, and event
    logging all live in `service.py` and work identically against the real
    model.
=============================================================================

DESIGN OF THE FAKE
    Deterministic in the image bytes: the same photo always yields the same
    result, so a demo is repeatable and a screenshot stays true. Different
    photos yield different results, so the demo does not look broken
    (context.md: "vary the mock output plausibly").

    Roughly 1 in 8 results lands below the confidence threshold on purpose --
    the low-confidence branch (PRD B-06) is a P0 requirement, and it needs to
    be reachable in a live demo without hunting for a special photo.
"""

from __future__ import annotations

import hashlib
import random

from terra.core.domain import (
    KONDISI_PER_KOMODITAS,
    KondisiKode,
    Komoditas,
    Pemicu,
    TingkatKeparahan,
)

from .pengklasifikasi import Deteksi, HasilKlasifikasi

# Condition codes that tend to travel together on the same fruit.
_PASANGAN_LAZIM: dict[KondisiKode, list[KondisiKode]] = {
    KondisiKode.K2: [KondisiKode.K3, KondisiKode.K4],
    KondisiKode.K3: [KondisiKode.K4],
    KondisiKode.K4: [KondisiKode.K3],
    KondisiKode.K5: [KondisiKode.K2],
    KondisiKode.K1: [KondisiKode.K2],
}

_KEPARAHAN_BERAT = {KondisiKode.K3, KondisiKode.K5}


class PengklasifikasiMock:
    """Satisfies `Pengklasifikasi`. Returns fabricated results."""

    def __init__(self, ambang_keyakinan: float = 0.60) -> None:
        # Used only to place ~1/8 of results below the threshold; the service,
        # not the classifier, decides what to do about a low score.
        self._ambang = ambang_keyakinan

    async def klasifikasi(
        self,
        *,
        citra: list[bytes],
        komoditas: Komoditas,
        pemicu: Pemicu,
    ) -> HasilKlasifikasi:
        acak = self._acak_dari_citra(citra, komoditas, pemicu)

        kondisi = self._pilih_kondisi(acak, komoditas, pemicu)
        keparahan = self._pilih_keparahan(acak, kondisi)
        keyakinan = self._pilih_keyakinan(acak, kondisi, keparahan)
        deteksi = self._buat_deteksi(acak, kondisi, keyakinan)

        return HasilKlasifikasi(
            jenis_kondisi=kondisi,
            tingkat_keparahan=keparahan,
            skor_keyakinan=round(keyakinan, 3),
            deteksi=deteksi,
            sumber_placeholder=True,
        )

    # -- internals ---------------------------------------------------------
    def _acak_dari_citra(
        self, citra: list[bytes], komoditas: Komoditas, pemicu: Pemicu
    ) -> random.Random:
        """Seed the RNG from the image content, so results are reproducible."""
        pencerna = hashlib.sha256()
        for berkas in citra:
            pencerna.update(berkas)
        pencerna.update(komoditas.value.encode())
        pencerna.update(pemicu.value.encode())
        return random.Random(int(pencerna.hexdigest()[:16], 16))

    def _pilih_kondisi(
        self, acak: random.Random, komoditas: Komoditas, pemicu: Pemicu
    ) -> list[KondisiKode]:
        tersedia = KONDISI_PER_KOMODITAS[komoditas]
        cacat = [k for k in tersedia if k is not KondisiKode.K0]

        if pemicu is Pemicu.kelebihan_pasokan:
            # Oversupply: produce is usually fine, there is just no buyer.
            # Occasionally a minor defect shows up, which is realistic and
            # keeps the demo from looking canned.
            if acak.random() < 0.82 or not cacat:
                return [KondisiKode.K0]
            return [acak.choice(cacat)]

        utama = acak.choice(cacat) if cacat else KondisiKode.K0
        kondisi = [utama]

        # ~30% of defective produce shows a second, related defect.
        if acak.random() < 0.30:
            kandidat = [
                k for k in _PASANGAN_LAZIM.get(utama, []) if k in tersedia and k != utama
            ]
            if kandidat:
                kondisi.append(acak.choice(kandidat))

        return kondisi

    def _pilih_keparahan(
        self, acak: random.Random, kondisi: list[KondisiKode]
    ) -> TingkatKeparahan:
        if kondisi == [KondisiKode.K0]:
            return TingkatKeparahan.tidak_ada

        # Rot and pest damage skew worse than cosmetic defects.
        if any(k in _KEPARAHAN_BERAT for k in kondisi):
            bobot = [0.0, 0.25, 0.45, 0.30]
        elif len(kondisi) > 1:
            bobot = [0.0, 0.30, 0.50, 0.20]
        else:
            bobot = [0.0, 0.55, 0.35, 0.10]

        return acak.choices(list(TingkatKeparahan), weights=bobot, k=1)[0]

    def _pilih_keyakinan(
        self,
        acak: random.Random,
        kondisi: list[KondisiKode],
        keparahan: TingkatKeparahan,
    ) -> float:
        # ~1 in 8 photos comes back uncertain, so the B-06 branch is reachable.
        if acak.random() < 0.125:
            return acak.uniform(0.30, self._ambang - 0.01)

        # Clear-cut cases read as more confident than ambiguous ones.
        if kondisi == [KondisiKode.K0]:
            return acak.uniform(0.84, 0.97)
        if keparahan is TingkatKeparahan.berat:
            return acak.uniform(0.80, 0.96)
        if len(kondisi) > 1:
            return acak.uniform(0.64, 0.85)
        return acak.uniform(0.70, 0.93)

    def _buat_deteksi(
        self, acak: random.Random, kondisi: list[KondisiKode], keyakinan: float
    ) -> list[Deteksi]:
        deteksi: list[Deteksi] = []
        for kode in kondisi:
            for _ in range(acak.randint(1, 3)):
                lebar = round(acak.uniform(0.08, 0.34), 3)
                tinggi = round(acak.uniform(0.08, 0.34), 3)
                deteksi.append(
                    Deteksi(
                        kelas=kode,
                        keyakinan=round(
                            min(0.99, max(0.05, keyakinan + acak.uniform(-0.08, 0.05))), 3
                        ),
                        kotak=[
                            round(acak.uniform(lebar / 2, 1 - lebar / 2), 3),
                            round(acak.uniform(tinggi / 2, 1 - tinggi / 2), 3),
                            lebar,
                            tinggi,
                        ],
                    )
                )
        return deteksi
