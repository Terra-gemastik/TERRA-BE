"""The matching rules themselves -- pure functions, no database, no I/O.

Kept separate from `service.py` so the logic behind PRD D-02, D-03 and D-04
can be read, reasoned about and tested on its own. Every number this file
produces is reported back through `alasan`, because PRD NF-06 requires any
ranking to be traceable to an explicit computed value rather than asserted.

SCOPE FENCE: the only geographic input here is `jarak_km`, and it is used to
include/exclude (radius) and to rank (proximity). It is never priced. See
PRD §3.2.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from terra.core.domain import (
    URUTAN_KEPARAHAN,
    RingkasanPenawaran,
    RingkasanPermintaan,
    keparahan_dalam_batas,
)

# PRD D-03: "ranked by relevance to condition match, then proximity."
# Condition fit therefore carries most of the weight, and distance breaks ties
# between comparable fits. Exposed as a module constant so the ranking can be
# tuned in one visible place rather than buried in an expression.
BOBOT = {
    "kecocokan_kondisi": 0.45,
    "ruang_keparahan": 0.20,
    "kesesuaian_volume": 0.15,
    "kedekatan": 0.20,
}

ALASAN_KOMODITAS = "komoditas tidak dicari pembeli ini"
ALASAN_KONDISI = "ada kondisi yang tidak diterima pembeli"
ALASAN_KEPARAHAN = "keparahan melebihi batas pembeli"
ALASAN_VOLUME = "volume di bawah minimum pembeli"
ALASAN_RADIUS = "di luar radius pembeli"


@dataclass
class Penilaian:
    """Score plus the full breakdown that produced it."""

    skor: float
    komponen: dict[str, float] = field(default_factory=dict)
    penjelasan: str = ""

    def sebagai_alasan(self, jarak_km: float, radius_km: int) -> dict:
        return {
            "skor_relevansi": self.skor,
            "komponen": self.komponen,
            "bobot": BOBOT,
            "jarak_km": jarak_km,
            "radius_pembeli_km": radius_km,
            "penjelasan": self.penjelasan,
            # Stated explicitly so nobody reading a stored match wonders
            # whether a hidden cost term influenced it.
            "catatan_lingkup": (
                "Jarak dipakai untuk penyaringan radius dan peringkat kedekatan "
                "saja. Tidak ada perhitungan biaya angkut (PRD §3.2)."
            ),
        }


def saring(
    penawaran: RingkasanPenawaran,
    permintaan: RingkasanPermintaan,
    jarak_km: float,
) -> str | None:
    """Return None if this pair is a match, else why it was rejected.

    Implements PRD D-02 (commodity, accepted condition/severity, radius) and
    D-04 (buyer minimum volume).
    """
    if penawaran.komoditas not in permintaan.komoditas_dicari:
        return ALASAN_KOMODITAS

    # Every condition on the offer must be acceptable to the buyer, not just
    # one of them. An offer that is bruised AND partly rotten should not reach
    # a buyer who only agreed to bruising -- that is exactly the misrepresented
    # -condition problem the trust layer exists to prevent (PRD Epic F).
    if not set(penawaran.jenis_kondisi).issubset(set(permintaan.kondisi_diterima)):
        return ALASAN_KONDISI

    if not keparahan_dalam_batas(
        penawaran.tingkat_keparahan, permintaan.keparahan_maksimal
    ):
        return ALASAN_KEPARAHAN

    if penawaran.volume < permintaan.volume_minimum:
        return ALASAN_VOLUME

    if jarak_km > permintaan.radius_maksimal:
        return ALASAN_RADIUS

    return None


def nilai(
    penawaran: RingkasanPenawaran,
    permintaan: RingkasanPermintaan,
    jarak_km: float,
) -> Penilaian:
    """Score a pair that has already passed `saring`."""
    diterima = set(permintaan.kondisi_diterima)
    ditawarkan = set(penawaran.jenis_kondisi)

    # How specifically this buyer wants what is on offer. A buyer who accepts
    # exactly these conditions is a better match than one who accepts
    # everything -- the latter will take it, but the former actually wants it.
    kecocokan_kondisi = len(ditawarkan & diterima) / len(diterima) if diterima else 0.0

    # How close the offer sits to the buyer's severity ceiling. Landing near
    # the ceiling means the buyer's stated tolerance is being used, not
    # exceeded; landing far below means a pickier buyer would also do.
    jarak_keparahan = URUTAN_KEPARAHAN[permintaan.keparahan_maksimal] - URUTAN_KEPARAHAN[
        penawaran.tingkat_keparahan
    ]
    ruang_keparahan = max(0.0, 1.0 - (jarak_keparahan / 3.0))

    # How much of the buyer's need this offer covers. Partial fills are still
    # useful, so this scales rather than gates.
    kesesuaian_volume = (
        min(1.0, penawaran.volume / permintaan.volume_dibutuhkan)
        if permintaan.volume_dibutuhkan > 0
        else 1.0
    )

    # Proximity within the buyer's own radius (PRD D-03 tiebreaker).
    kedekatan = (
        max(0.0, 1.0 - (jarak_km / permintaan.radius_maksimal))
        if permintaan.radius_maksimal > 0
        else 0.0
    )

    komponen = {
        "kecocokan_kondisi": round(kecocokan_kondisi, 3),
        "ruang_keparahan": round(ruang_keparahan, 3),
        "kesesuaian_volume": round(kesesuaian_volume, 3),
        "kedekatan": round(kedekatan, 3),
    }
    skor = round(sum(BOBOT[nama] * nilai_ for nama, nilai_ in komponen.items()), 4)

    return Penilaian(
        skor=skor,
        komponen=komponen,
        penjelasan=(
            f"Kondisi cocok {komponen['kecocokan_kondisi']:.0%}, "
            f"keparahan sesuai batas ({penawaran.tingkat_keparahan.value} "
            f"vs maks {permintaan.keparahan_maksimal.value}), "
            f"volume menutup {komponen['kesesuaian_volume']:.0%} kebutuhan, "
            f"jarak {jarak_km:.1f} km dari radius {permintaan.radius_maksimal} km."
        ),
    )
