"""Onboarding & profile -- PRD Epic A.

PUBLISHES (what other modules may rely on, via their own ports):
    OnboardingService.ambil(id_pengguna)        -> RingkasanPengguna
    OnboardingService.ambil_banyak(ids)         -> dict[str, RingkasanPengguna]

CONSUMES (see ports.py):
    reputation summary, for A-04

OWNS TABLES: profil_petani, profil_pembeli (and writes `pengguna`)
"""
