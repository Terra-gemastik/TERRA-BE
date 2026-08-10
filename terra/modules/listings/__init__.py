"""Farmer offers and buyer demands -- PRD §8's two central nouns.

This module exists so that the entities six other modules read from are not
owned by any one feature. See `terra/modules/__init__.py` for the reasoning.

PUBLISHES:
    ListingsService.ambil_penawaran(id)     -> RingkasanPenawaran | None
    ListingsService.daftar_permintaan_aktif(komoditas=None)
                                            -> list[RingkasanPermintaan]
    ListingsService.daftar_penawaran_petani(id_petani)
                                            -> list[RingkasanPenawaran]

CONSUMES (see ports.py):
    classification (to build an offer from a classification run)
    matching       (to run the reverse scan when an offer is created, E-02)

OWNS TABLES: penawaran_petani, permintaan_pembeli

Also computes `sisa_jendela_hari` from config/shelf_life.yaml (PRD H-02) --
a date lookup, not a logistics calculation.
"""
