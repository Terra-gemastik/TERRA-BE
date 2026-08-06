"""Feature modules -- one folder per PRD feature area.

    onboarding      Epic A    profiles and signup
    listings        §8        farmer offers + buyer demands (the shared nouns)
    classification  Epic B    photo -> condition label       [MOCK IMPL]
    recommendation  Epic C    rule-base lookup
    matching        Epic D/E  Haversine + attribute matching, both directions
    trust           Epic F    reputation, mismatch reports
    notifications   Epic H    match/urgency alerts           [LOGGED, NOT PUSHED]
    community       Epic G    share cards, regional board
    dashboard       Epic I    impact aggregation

THE RULE THAT KEEPS THESE INDEPENDENT

A module may import from `terra.core`. A module may NOT import from another
module -- not its service, not its repository, not its schemas.

When module A needs something module B has, A declares the shape it needs as a
Protocol in its own `ports.py`, and `terra/core/deps.py` passes in B's service
at construction time. B's service satisfies the Protocol structurally; it
never learns that A exists.

The payoff: `rm -rf terra/modules/<anything>` and the rest of the app still
starts. Every port has a no-op fallback in deps.py, so a missing module
degrades its feature instead of crashing the process. `terra/main.py` skips
routers it cannot import.

WHY `listings` EXISTS

PRD §8's two nouns -- `PenawaranPetani` and `PermintaanPembeli` -- are read by
six other modules. Parking them inside `matching` would mean deleting
`matching` breaks everything, which fails the test above. They get their own
small module instead.
"""
