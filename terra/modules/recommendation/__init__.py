"""Rule-based recommendation -- PRD Epic C.

Real, not a placeholder. The rules themselves live in
`config/rule_base.yaml` (PRD C-04: "a static, editable rule table, not
ML-based"), which non-engineers on the team edit directly.

PRD C-01 acceptance and NF-06: every option returned carries the id of the
rule that produced it. If an option cannot name its rule, it is a bug.

PUBLISHES: nothing. Nobody depends on recommendation.

CONSUMES (see ports.py):
    listings (the offer being advised on)
    matching (C-03: does a buyer for this option actually exist nearby?)

OWNS TABLES: none.
"""
