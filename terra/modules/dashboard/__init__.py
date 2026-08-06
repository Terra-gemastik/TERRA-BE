"""Impact dashboard -- PRD Epic I.

Real. Aggregates the signed-in user's own transaction history (I-02) into
cumulative value recovered, volume diverted from waste, and successful
connections (I-01).

Owns no tables and no data. It reads everything through ports -- slightly
slower than cross-table SQL, and the right call here: dashboard is P1 and
sits downstream of P0 modules, so it must never be the reason a rewrite of
`trust` or `listings` breaks.

CONSUMES (see ports.py): trust (transactions), listings (offers).
OWNS TABLES: none.
"""
