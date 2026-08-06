"""The classifier contract.

This file is the seam. Everything the rest of TERRA knows about condition
classification is in here: one Protocol and the shape it returns. The mock and
the eventual YOLO implementation both satisfy it, and no caller can tell them
apart except by the `sumber_placeholder` flag.

Shapes follow PRD B-05 and the `PenawaranPetani` fields in PRD §8
(`jenis_kondisi`, `tingkat_keparahan`, `skor_keyakinan`), so persisting a
result never needs a translation step.
"""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field

from terra.core.domain import KondisiKode, Komoditas, Pemicu, TingkatKeparahan


class Deteksi(BaseModel):
    """One detected region, shaped like a YOLO detection.

    `kotak` is [x_center, y_center, width, height], normalised 0-1 -- the
    Ultralytics `xywhn` convention, so the real model's output maps straight
    across with no rescaling.
    """

    kelas: KondisiKode
    keyakinan: float = Field(ge=0.0, le=1.0)
    kotak: list[float] = Field(min_length=4, max_length=4)


class HasilKlasifikasi(BaseModel):
    """What every classifier returns. PRD B-05."""

    jenis_kondisi: list[KondisiKode] = Field(min_length=1)
    tingkat_keparahan: TingkatKeparahan
    skor_keyakinan: float = Field(ge=0.0, le=1.0)
    deteksi: list[Deteksi] = Field(default_factory=list)
    # True while the result comes from the mock. Persisted, surfaced in the
    # API response, and shown in /docs -- so nobody ever mistakes placeholder
    # output for model output, in a demo or in the database.
    sumber_placeholder: bool = True


class Pengklasifikasi(Protocol):
    """Implement this to swap the model in. Nothing else needs to change."""

    async def klasifikasi(
        self,
        *,
        citra: list[bytes],
        komoditas: Komoditas,
        pemicu: Pemicu,
    ) -> HasilKlasifikasi:
        """Classify 1-3 photos of a single commodity.

        Args:
            citra: raw image bytes, in capture order. PRD B-01 allows 1-3.
            komoditas: what the farmer says this is (PRD B-03). A real model
                may use this to select weights or to filter classes.
            pemicu: cacat_mutu or kelebihan_pasokan (PRD B-04). Relevant
                because the oversupply path expects mostly K0.

        Returns:
            HasilKlasifikasi. Never None, never an exception for "unclear
            photo" -- an unrecognisable photo comes back as a low confidence
            score, which routes the user to the manual fallback (PRD B-06 and
            the §6.2 edge case list).
        """
        ...
