"""Numeric formats used when writing MCNP cards.

The field names and defaults mirror ``geouned.GEOUNED.utils.data_classes.NumericFormat``
so that mckit output can reproduce the precision used by GEOUNED.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

__all__ = ["NumericFormat"]


@dataclass(frozen=True, slots=True)
class NumericFormat:
    """Per-surface numeric format specifications.

    Each value is a Python format specification string applied to a raw float
    with :func:`format`.  The defaults are the GEOUNED defaults.
    """

    P_abc: str = "14.7e"
    P_d: str = "14.7e"
    P_xyz: str = "14.7e"
    S_r: str = "14.7e"
    S_xyz: str = "14.7e"
    C_r: str = "12f"
    C_xyz: str = "12f"
    K_xyz: str = "13.6e"
    K_tan2: str = "13.6e"
    T_r: str = "14.7e"
    T_xyz: str = "14.7e"
    GQ_1to6: str = "18.15f"
    GQ_7to9: str = "18.15f"
    GQ_10: str = "18.15f"

    @classmethod
    def geouned(cls) -> NumericFormat:
        """Return the GEOUNED-compatible defaults."""
        return cls()

    @classmethod
    def exact(cls) -> NumericFormat:
        """Return a format that preserves the full double precision."""
        return cls(**{field.name: ".17g" for field in fields(cls)})
