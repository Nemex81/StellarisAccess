"""Domain-partitioned AST-pure translation catalogs for StellarisAccess."""

from __future__ import annotations

from .common_en import COMMON_EN
from .common_it import COMMON_IT

CATALOG_IT: dict[str, str] = {}
CATALOG_IT.update(COMMON_IT)

CATALOG_EN: dict[str, str] = {}
CATALOG_EN.update(COMMON_EN)

__all__ = ["CATALOG_EN", "CATALOG_IT"]
