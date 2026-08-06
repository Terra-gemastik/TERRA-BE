"""TERRA backend -- two-sided matching platform for unsold harvest.

Built for GEMASTIK 2026. API-only: the client is a React Native app built
separately by a teammate, and there is no web frontend of any kind.

Layout:
    terra/core/      shared infrastructure (config, db, enums, wiring)
    terra/modules/   one self-contained folder per PRD feature area
    terra/db/        schema + seed data

See README.md at the repository root.
"""

__version__ = "0.1.0"
