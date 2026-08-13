"""Recommendation logic -- PRD Epic C.

Lookup, not inference. Given an offer, find every rule in the knowledge base
that fires for it, pool the options, order them, and annotate each with
whether a buyer for it exists nearby.
"""

from __future__ import annotations

from psycopg import AsyncConnection

from terra.core import events
from terra.core.domain import (
    KondisiPenyimpanan,
    RingkasanPenawaran,
)
from terra.core.errors import TidakDitemukan

from .ports import PortPenawaran, PortPencocokan
from .rules import Aturan, Opsi, muat
from .schemas import OpsiRekomendasi, RekomendasiResponse

MAKS_OPSI = 3  # PRD C-01: 2-3 options

# Beyond this many days in open storage, freshness-dependent options are
# pushed down the list (PRD C-05).
BATAS_HARI_TERBUKA = 3


class RecommendationService:
    def __init__(
        self,
        conn: AsyncConnection,
        penawaran: PortPenawaran,
        pencocokan: PortPencocokan,
    ) -> None:
        self._conn = conn
        self._penawaran = penawaran
        self._pencocokan = pencocokan

    async def untuk_penawaran(self, id_penawaran: str) -> RekomendasiResponse:
        penawaran = await self._penawaran.ambil_penawaran(id_penawaran)
        if penawaran is None:
            raise TidakDitemukan(f"Penawaran {id_penawaran} tidak ditemukan.")

        basis = muat()
        aturan_cocok = basis.cari(
            penawaran.komoditas,
            penawaran.jenis_kondisi,
            penawaran.tingkat_keparahan,
        )

        if not aturan_cocok:
            # PRD C-01 acceptance: no recommendation without an explicit rule.
            # Returning nothing with a reason beats inventing something.
            await events.catat(
                self._conn,
                events.JenisPeristiwa.recommendation_shown,
                id_pengguna=penawaran.id_petani,
                id_penawaran=id_penawaran,
                jumlah_opsi=0,
                id_aturan=[],
            )
            return RekomendasiResponse(
                id_penawaran=id_penawaran,
                komoditas=penawaran.komoditas,
                jenis_kondisi=penawaran.jenis_kondisi,
                tingkat_keparahan=penawaran.tingkat_keparahan,
                sisa_jendela_hari=penawaran.sisa_jendela_hari,
                opsi=[],
                catatan=(
                    "Belum ada aturan penyaluran untuk kombinasi komoditas dan "
                    "kondisi ini di basis pengetahuan. Tambahkan aturannya di "
                    "config/rule_base.yaml."
                ),
                versi_basis_aturan=basis.versi,
            )

        terpilih = self._urutkan(aturan_cocok, penawaran)[:MAKS_OPSI]

        opsi_akhir: list[OpsiRekomendasi] = []
        for aturan, opsi, penyesuaian in terpilih:
            ketersediaan = await self._pencocokan.ketersediaan_pembeli(
                penawaran, opsi.jenis_usaha_pembeli
            )
            opsi_akhir.append(
                OpsiRekomendasi(
                    nama=opsi.nama,
                    nilai_estimasi=opsi.nilai_estimasi,
                    tingkat_upaya=opsi.tingkat_upaya,
                    catatan=opsi.catatan,
                    jenis_usaha_pembeli=opsi.jenis_usaha_pembeli,
                    ketersediaan_pembeli=ketersediaan,
                    keterangan_pembeli=self._keterangan_pembeli(opsi, ketersediaan),
                    id_aturan=aturan.id,
                    dasar_aturan=self._dasar(aturan, penawaran),
                    penyesuaian=penyesuaian,
                )
            )

        await events.catat(
            self._conn,
            events.JenisPeristiwa.recommendation_shown,
            id_pengguna=penawaran.id_petani,
            id_penawaran=id_penawaran,
            jumlah_opsi=len(opsi_akhir),
            id_aturan=[o.id_aturan for o in opsi_akhir],
        )

        return RekomendasiResponse(
            id_penawaran=id_penawaran,
            komoditas=penawaran.komoditas,
            jenis_kondisi=penawaran.jenis_kondisi,
            tingkat_keparahan=penawaran.tingkat_keparahan,
            sisa_jendela_hari=penawaran.sisa_jendela_hari,
            opsi=opsi_akhir,
            versi_basis_aturan=basis.versi,
        )

    # -- internals ---------------------------------------------------------
    def _urutkan(
        self, aturan_cocok: list[Aturan], penawaran: RingkasanPenawaran
    ) -> list[tuple[Aturan, Opsi, str | None]]:
        """Pool options from every firing rule and order them.

        Order is `prioritas` from the rule file, plus the PRD C-05 adjustment
        for produce that is too old for freshness-dependent options. Nothing
        else -- and specifically nothing distance- or cost-derived (§3.2).
        """
        lewat_segar = self._melewati_batas_kesegaran(penawaran)

        gabungan: list[tuple[int, int, Aturan, Opsi, str | None]] = []
        for aturan in aturan_cocok:
            for urutan, opsi in enumerate(aturan.opsi):
                penyesuaian: str | None = None
                prioritas = opsi.prioritas
                if lewat_segar and opsi.butuh_kesegaran:
                    # Push down rather than hide: the farmer may still know
                    # something the stored fields do not capture.
                    prioritas += 50
                    penyesuaian = (
                        "Diturunkan peringkatnya karena panen sudah cukup lama "
                        "atau disimpan terbuka, sedangkan opsi ini menuntut "
                        "produk yang masih segar (C-05)."
                    )
                gabungan.append((prioritas, urutan, aturan, opsi, penyesuaian))

        gabungan.sort(key=lambda baris: (baris[0], baris[1]))

        # More than one rule can fire for the same offer -- produce that is
        # both badly bruised and partly rotten matches the bruising rule and
        # the rot rule at once -- and two rules may route to the same place.
        # Show each destination once. The sort already put the
        # highest-priority copy first, so keeping the first occurrence keeps
        # the better one (and its rule id, which is what the farmer is shown
        # as the basis for the recommendation).
        terlihat: set[str] = set()
        unik: list[tuple[Aturan, Opsi, str | None]] = []
        for _, _, aturan, opsi, penyesuaian in gabungan:
            if opsi.nama in terlihat:
                continue
            terlihat.add(opsi.nama)
            unik.append((aturan, opsi, penyesuaian))
        return unik

    def _melewati_batas_kesegaran(self, penawaran: RingkasanPenawaran) -> bool:
        """PRD C-05: is this produce too aged for freshness-dependent options?

        Only fires when B-09's optional inputs were actually supplied -- an
        offer with no storage information is never penalised on a guess.
        """
        if penawaran.sisa_jendela_hari is not None and penawaran.sisa_jendela_hari <= 2:
            return True
        return (
            penawaran.kondisi_penyimpanan is KondisiPenyimpanan.terbuka
            and penawaran.lama_sejak_panen is not None
            and penawaran.lama_sejak_panen >= BATAS_HARI_TERBUKA
        )

    def _keterangan_pembeli(self, opsi: Opsi, ketersediaan) -> str:
        """PRD C-03 wording, including the explicit no-match case."""
        if not opsi.jenis_usaha_pembeli:
            return (
                "Opsi mandiri -- tidak memerlukan pembeli, dikerjakan sendiri "
                "oleh petani."
            )
        if ketersediaan.ada:
            jarak = ketersediaan.jarak_terdekat_km
            bagian_jarak = f", terdekat {jarak} km" if jarak is not None else ""
            return (
                f"{ketersediaan.jumlah} pembeli cocok berada dalam jangkauan"
                f"{bagian_jarak}."
            )
        return "Belum ada pembeli cocok di sekitar -- opsi ini bersifat informasi saja."

    def _dasar(self, aturan: Aturan, penawaran: RingkasanPenawaran) -> str:
        """Human-readable trace of why this rule fired (NF-06)."""
        kondisi = ", ".join(
            k.value for k in penawaran.jenis_kondisi if k in aturan.jenis_kondisi
        )
        return (
            f"Aturan {aturan.id}: {aturan.komoditas.value} dengan kondisi "
            f"{kondisi} dan keparahan {penawaran.tingkat_keparahan.value}."
        )
