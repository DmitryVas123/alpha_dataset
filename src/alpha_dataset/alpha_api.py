"""Single import boundary to ALPHA (gpx_model ADR-045).

Every call into ALPHA in this repository goes through ``alpha.library`` via
this module. Internal ``alpha.*`` modules are never imported directly
(enforced by ``tests/test_architecture.py``).
"""

from alpha import library as alpha

__all__ = ["alpha"]
