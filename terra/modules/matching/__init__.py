"""Two-sided matching -- PRD Epics D and E.

Real. Haversine distance (PRD D-01) plus attribute filtering (D-02, D-04),
ranked by condition relevance then proximity (D-03).

>>> WHAT THIS MODULE MUST NEVER DO <<<
No transport cost, no Rp/km tariff, no net-value-after-shipping, no shipment
consolidation across farmers. Distance is used to FILTER and to RANK, and for
nothing else. PRD §3.2 and §6.4 ("Explicitly NOT included") cut that feature
deliberately; context.md repeats it. If a future change wants to multiply
`jarak_km` by a rate, that is the excluded module coming back.

PUBLISHES:
    MatchingService.pindai_permintaan_aktif(penawaran) -> int
    MatchingService.ketersediaan_pembeli(penawaran, jenis_usaha)
                                                     -> KetersediaanPembeli

CONSUMES (see ports.py):
    listings (offers and demands), onboarding (buyer profiles),
    trust (reputation shown alongside each match), notifications (E-03)

OWNS TABLES: kecocokan
"""
