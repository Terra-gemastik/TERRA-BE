"""Trust & verification -- PRD Epic F.

Real. Reputation is derived from logged events (transactions, mismatch
reports, cancellations), never from free-text reviews -- PRD F-06 acceptance
is explicit that the proposal rejects review-only trust systems (§4.7.2).

Both directions are tracked (F-06): farmers accumulate a description-accuracy
score from mismatch reports, buyers accumulate a reliability score from
cancellations-after-agreement. That second half comes straight from the
interview finding that buyer-side cancellation is itself a reliability
problem.

PUBLISHES:
    TrustService.ringkasan(id)              -> RingkasanReputasi | None
    TrustService.ringkasan_banyak(ids)      -> dict[str, RingkasanReputasi]
    TrustService.riwayat_transaksi(id)      -> list[RingkasanTransaksi]

CONSUMES (see ports.py): nothing required -- degrades to inferring role from
transaction side if onboarding is absent.

OWNS TABLES: transaksi, laporan_ketidaksesuaian, reputasi
"""
