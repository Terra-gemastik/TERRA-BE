"""Shared infrastructure.

`core` is the one package every module is allowed to import. It holds things
that are genuinely common vocabulary (domain enums, cross-module DTOs) or
genuinely infrastructural (config, database connections, event logging).

`core` must never import from `terra.modules.*` -- with exactly one deliberate
exception, `core/deps.py`, which is the wiring file where modules are bound to
each other. Keeping that import direction one-way is what makes a module
deletable.
"""
