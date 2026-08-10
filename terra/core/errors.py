"""Domain exceptions.

Services raise these; `terra/main.py` maps them to HTTP status codes. Keeping
the mapping in one place means service code never imports FastAPI, which in
turn means services stay testable without an HTTP layer and a module's logic
can be lifted out or rewritten without dragging web framework concerns along.
"""

from __future__ import annotations


class TerraError(Exception):
    """Base for every expected, user-facing error condition."""

    status_code = 400

    def __init__(self, pesan: str, *, detail: dict | None = None) -> None:
        super().__init__(pesan)
        self.pesan = pesan
        self.detail = detail or {}


class TidakDitemukan(TerraError):
    """Requested entity does not exist."""

    status_code = 404


class ValidasiDomain(TerraError):
    """Input is well-formed but violates a domain rule (e.g. daun + cacat_mutu)."""

    status_code = 422


class KonflikStatus(TerraError):
    """Operation is not allowed from the entity's current state."""

    status_code = 409


class TidakBerwenang(TerraError):
    """Missing or unrecognised credentials."""

    status_code = 401


class DilarangAkses(TerraError):
    """Authenticated, but not permitted to touch this resource."""

    status_code = 403


class LayananTidakTersedia(TerraError):
    """A dependency (database, model server) is unavailable."""

    status_code = 503


class KonfigurasiSalah(TerraError):
    """An editable config file is malformed -- names the offending entry.

    Raised by the recommendation rule loader so that a non-engineer editing
    `config/rule_base.yaml` gets told which rule broke, not a stack trace.
    """

    status_code = 500
