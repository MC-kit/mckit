from __future__ import annotations

from dataclasses import fields

from mckit.numeric_format import NumericFormat


def test_geouned_defaults() -> None:
    fmt = NumericFormat()

    assert fmt == NumericFormat.geouned()
    assert fmt.P_abc == "14.7e"
    assert fmt.P_d == "14.7e"
    assert fmt.P_xyz == "14.7e"
    assert fmt.S_r == "14.7e"
    assert fmt.S_xyz == "14.7e"
    assert fmt.C_r == "12f"
    assert fmt.C_xyz == "12f"
    assert fmt.K_xyz == "13.6e"
    assert fmt.K_tan2 == "13.6e"
    assert fmt.T_r == "14.7e"
    assert fmt.T_xyz == "14.7e"
    assert fmt.GQ_1to6 == "18.15f"
    assert fmt.GQ_7to9 == "18.15f"
    assert fmt.GQ_10 == "18.15f"


def test_exact_preset_uses_full_precision_spec() -> None:
    fmt = NumericFormat.exact()

    for field in fields(fmt):
        assert getattr(fmt, field.name) == ".17g"
