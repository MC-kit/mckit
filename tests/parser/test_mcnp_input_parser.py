from __future__ import annotations

from typing import NamedTuple

import re

from pathlib import Path

import numpy as np
import pytest

from mckit.numeric_format import NumericFormat
from mckit.parser.mcnp_input_parser import (
    MissedCellsError,
    ParseResult,
    from_file,
    from_text,
    parse_transformations,
)
from mckit.parser.mcnp_section_parser import split_to_cards


class TExpected(NamedTuple):
    title: str
    cells: list[int]
    surfaces: list[int]


@pytest.mark.parametrize(
    "text, expected",
    [
        (
            """test 1
1 0 1 imp:n=0
2 0 -1 imp:n=1.0

1 so 100
""",
            TExpected("test 1", [1, 2], [1]),
        )
    ],
)
def test_parser_basic_functionality(text: str, expected: TExpected):
    result: ParseResult = from_text(text)
    assert expected.title == result.title
    actual_cells = [c.name() for c in result.cells]
    assert expected.cells == actual_cells
    actual_cells = [c.name() for c in result.universe.cells]
    assert expected.cells == actual_cells
    assert result.surfaces is not None
    actual_surfaces = [s.name() for s in result.surfaces]
    assert expected.surfaces == actual_surfaces


# noinspection DuplicatedCode
@pytest.mark.parametrize(
    "parse_file, expected",
    [
        (
            "parser1.txt",
            {
                "title": "mcnp parsing test file",
                "cells": {
                    1: {
                        "geometry": [1, 2, "C", "I", 3, "I"],
                        "IMPN": 1,
                        "MAT": {"composition": 1, "density": 2.0},
                        "name": 1,
                    },
                    2: {
                        "geometry": [1, 2, "C", 3, 4, "I", "U", "I"],
                        "VOL": 1,
                        "MAT": {"composition": 2, "density": 3.5},
                        "name": 2,
                    },
                    3: {
                        "geometry": [2, 2, "#", "I", 1, "C", 3, "U", "C", "I"],
                        "IMPN": 1,
                        "IMPP": 1,
                        "name": 3,
                    },
                    4: {"reference": 1, "RHO": -3.0, "name": 4},
                    5: {"geometry": [5, "C", 6, "C", "I"], "IMPN": 1, "name": 5},
                },
                "surfaces": {
                    1: {"kind": "SX", "params": [4, 5], "transform": 1, "name": 1},
                    2: {"kind": "PX", "params": [1], "modifier": "*", "name": 2},
                    3: {"kind": "S", "params": [1, 2, -3, 4], "name": 3},
                    4: {"kind": "PY", "params": [-5], "name": 4},
                    5: {"name": 5, "kind": "RCC", "params": [0, 0, 0, 1, 0, 0, 5]},
                    6: {
                        "name": 6,
                        "kind": "BOX",
                        "params": [-1, -1, -1, 2, 0, 0, 0, 2, 0, 0, 0, 2],
                    },
                },
                "data": {
                    "MODE": ["N", "P"],
                    "M": {
                        1: {"atomic": [(1001, {}, 0.1), (1002, {}, 0.9)], "name": 1},
                        2: {
                            "weight": [
                                (6012, {"lib": "50C"}, 0.5),
                                (8016, {"lib": "21C"}, 0.5),
                            ],
                            "name": 2,
                        },
                        3: {
                            "atomic": [(1001, {}, 0.1), (1002, {}, 0.9)],
                            "gas": 1,
                            "name": 3,
                        },
                        4: {
                            "atomic": [(1001, {}, 0.1)],
                            "weight": [(1002, {}, 0.9)],
                            "gas": 1,
                            "nlib": "50C",
                            "name": 4,
                        },
                    },
                    "TR": {1: {"translation": [1, 2, 3], "name": 1}},
                },
            },
        ),
        (
            "parser2.txt",
            {
                "title": "mcnp parsing test file 2",
                "cells": {
                    1: {
                        "geometry": [1, "C", 2, "I", 3, "C", "U"],
                        "MAT": {"composition": 1, "density": 0.5},
                        "IMPN": 1,
                        "name": 1,
                    },
                    2: {
                        "geometry": [
                            1,
                            2,
                            "C",
                            3,
                            4,
                            "I",
                            5,
                            6,
                            "C",
                            "U",
                            "I",
                            "U",
                            "I",
                            7,
                            "U",
                        ],
                        "MAT": {"composition": 2, "concentration": 1.0e24},
                        "U": 1,
                        "IMPN": 2,
                        "TRCL": 1,
                        "name": 2,
                    },
                    3: {
                        "geometry": [8, 9, "I", 10, "C", "I"],
                        "FILL": {"universe": 1},
                        "name": 3,
                    },
                    4: {
                        "geometry": [10, 11, "C", "I", 12, "I"],
                        "name": 4,
                        "TRCL": {
                            "translation": [1, 2, 3],
                            "rotation": [30, 60, 90, 120, 30, 90, 90, 90, 0],
                        },
                    },
                    5: {
                        "reference": 3,
                        "name": 5,
                        "TRCL": {
                            "translation": [1, 2, 3],
                            "indegrees": True,
                            "rotation": [30, 60, 90, 120, 30, 90, 90, 90, 0],
                        },
                    },
                    6: {
                        "geometry": [16, 17, "C", "I", 18, "I"],
                        "FILL": {"universe": 1, "transform": 2},
                        "name": 6,
                        "comment": ["comment 1", "comment 2", "comment 3"],
                    },
                    7: {
                        "geometry": [19, 20, "C", "I", 21, "I"],
                        "name": 7,
                        "FILL": {
                            "universe": 1,
                            "transform": {
                                "translation": [1, 2, 3],
                                "rotation": [30, 60, 90, 120, 30, 90, 90, 90, 0],
                            },
                        },
                    },
                    8: {
                        "geometry": [22, 23, "C", "I", 24, "I"],
                        "FILL": {
                            "universe": 1,
                            "transform": {
                                "translation": [1, 2, 3],
                                "rotation": [30, 60, 90, 120, 30, 90, 90, 90, 0],
                                "indegrees": True,
                            },
                        },
                        "name": 8,
                    },
                },
                "surfaces": {
                    1: {"kind": "PX", "params": [1], "modifier": "*", "name": 1},
                    2: {"kind": "PY", "params": [2], "modifier": "+", "name": 2},
                    3: {"kind": "PZ", "params": [3], "name": 3},
                    4: {
                        "kind": "P",
                        "params": [1, 2, -3, -5],
                        "name": 4,
                        "comment": ["comment 4"],
                    },
                    5: {"kind": "SO", "params": [3], "name": 5},
                    6: {"kind": "SX", "params": [4, 5], "name": 6},
                    7: {"kind": "SY", "params": [-4, 5], "name": 7},
                    8: {"kind": "SZ", "params": [2.0, 6.3], "name": 8},
                    9: {"kind": "S", "params": [-1, 2.3, -4.1, 6], "name": 9},
                    10: {"kind": "CX", "params": [2, 5], "name": 10},
                    11: {"kind": "CY", "params": [2, 5], "name": 11},
                    12: {"kind": "CZ", "params": [2, 5], "name": 12},
                    13: {"kind": "C/X", "params": [2, 3, 5], "name": 13},
                    14: {"kind": "C/Y", "params": [2, 3, 5], "name": 14},
                    15: {"kind": "C/Z", "params": [2, 3, 5], "name": 15},
                    16: {"kind": "KX", "params": [2, 0.5], "name": 16},
                    17: {"kind": "KY", "params": [2, 0.5], "name": 17},
                    18: {"kind": "KZ", "params": [2, 0.5], "name": 18},
                    19: {"kind": "K/X", "params": [1, 2, 3, 0.5], "name": 19},
                    20: {"kind": "K/Y", "params": [1, 2, 3, 0.5], "name": 20},
                    21: {"kind": "K/Z", "params": [1, 2, 3, 0.5], "name": 21},
                    22: {"kind": "TX", "params": [1, 2, 3, 4, 5, 8], "name": 22},
                    23: {"kind": "TY", "params": [1, 2, 3, 4, 5, 8], "name": 23},
                    24: {"kind": "TZ", "params": [1, 2, 3, 4, 5, 8], "name": 24},
                    25: {
                        "kind": "SQ",
                        "params": [1, 2, 3, 4, 5, 6, 7, 8, 9],
                        "name": 25,
                    },
                    26: {
                        "kind": "GQ",
                        "params": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
                        "name": 26,
                        "comment": ["comment 5"],
                    },
                },
                "data": {
                    "TR": {
                        1: {
                            "translation": [1, 2, 3],
                            "name": 1,
                            "comment": ["comment 6"],
                            "rotation": [1, 1, 1, 2, 2, 2, 3, 3, 3],
                            "inverted": True,
                        },
                        2: {
                            "translation": [1, 2, 3],
                            "indegrees": True,
                            "inverted": True,
                            "rotation": [30, 60, 90, 120, 30, 90, 90, 90, 0],
                            "name": 2,
                        },
                        3: {
                            "translation": [1, 2, 3],
                            "indegrees": True,
                            "name": 3,
                            "rotation": [30, 60, 90, 120, 30, 90, 90, 90, 0],
                        },
                        4: {
                            "translation": [1, 2, 3],
                            "indegrees": True,
                            "name": 4,
                            "rotation": [30, 60, 90, 120, 30, 90],
                        },
                        5: {
                            "translation": [1, 2, 3],
                            "indegrees": True,
                            "name": 5,
                            "rotation": [30, 60, 90, 120, 30],
                        },
                        6: {
                            "translation": [1, 2, 3],
                            "indegrees": True,
                            "name": 6,
                            "rotation": [30, 60, 90],
                        },
                        7: {"translation": [1, 2, 3], "indegrees": True, "name": 7},
                    }
                },
            },
        ),
    ],
)
def test_mcnp_parser(parse_file, expected, data):
    parse_file = data / "parser" / parse_file
    result: ParseResult = from_file(parse_file)
    assert expected["title"] == result.sections.title
    # TODO dvp: organize correct comparison of result with expected data
    # assert expected['cells'] == result.cells
    # assert expected['surfaces'] == result.surfaces
    # assert expected['data'] == result.data


def test_from_text_continue_mode_raises() -> None:
    with pytest.raises(ValueError, match="No cell cards"):
        _ = from_text("continue\nm100\n      1001 0.1\n")


def test_parse_transformations_invalid_card() -> None:
    text_cards = list(split_to_cards("tr1 0 0 0 1"))
    with pytest.raises(ValueError, match=re.escape("Failed to parse card 'tr1 0 0 0 1'")):
        _ = parse_transformations(text_cards)


@pytest.mark.parametrize(
    "text",
    [
        "test\n1 LIKE 3 BUT imp:n=1\n",
        "test\n1 LIKE 3 BUT imp:n=1\n2 0 1 imp:n=1\n\n1 so 10\n",
    ],
)
def test_missed_cells_error(text: str) -> None:
    with pytest.raises(MissedCellsError, match=re.escape("Not found cells: [1]")) as exc_info:
        _ = from_text(text)
    assert exc_info.value.missed_cells == [1]


def test_forward_cell_reference_resolved_in_second_pass() -> None:
    result = from_text("test\n1 LIKE 2 BUT imp:n=1\n2 0 1 imp:n=1\n\n1 so 10\n")
    assert [c.name() for c in result.cells] == [1, 2]


def test_complementary_cell_reference_resolved_in_second_pass(data, cd_tmpdir) -> None:
    inp = data / "parser/complementary-cell.mcnp"
    result = from_file(inp)
    assert [c.name() for c in result.cells] == [1, 2, 3, 4]
    out = Path("complementary-cell-saved.mcnp")
    # Geometry-preservation check needs lossless output; GEOUNED formatting is
    # covered separately by the format tests.
    result.universe.save(out, numeric_format=NumericFormat.exact())
    # save() normalizes the text (drops the title and comments, adds U=0,
    # expands # references), so compare the models semantically.
    result2 = from_file(out)
    assert [c.name() for c in result2.cells] == [1, 2, 3, 4]
    points = np.linspace([-40, -40, -40], [40, 40, 40], 100)
    np.testing.assert_array_equal(
        result.universe.test_points(points), result2.universe.test_points(points)
    )
    out_text = out.read_text(encoding="utf-8")
    first_cell_spec = out_text.split("\n", maxsplit=3)[1]
    assert re.match(r"^1\s+0\s+-10\s+20$", first_cell_spec), (
        "#-marked cell is to be added as inverted CSG expression"
        # TODO @dvp: revise current implementation:
        #   complementary Body is expanded and inverted at the end of Shape._clean_args()
        #   Check if keeping "#" expression with the body number is more consistent (robust, safe)
        #   If yes, then:
        #      1) simplify Shape._clean_args() by principles from  "Five Rows" book
        #      2) allow Body to be assigned to Shape.args[0]
        #      2) stop expansion of Bodies in _clean_args or its simplified part
        #   The desired result is to be
        #   ..., r"^1\s+0\s+-10\s#2$", "#-marked cell is to be printed in the cell 1 spec"
    )


def test_cell_geometry_expression_order_preserved(tmp_path) -> None:
    """Reading and saving a model keeps the original CSG argument order."""
    text = """order
1 0 -10 20 30 imp:n=1
2 0 40 : -50 60 : 70 imp:n=1

10 so 10
20 so 20
30 so 30
40 so 40
50 so 50
60 so 60
70 so 70
"""
    result = from_text(text)
    out = tmp_path / "order.mcnp"
    result.universe.save(out)

    lines = out.read_text(encoding="utf-8").splitlines()
    first_cell = next(line for line in lines if line.startswith("1 "))
    second_cell = next(line for line in lines if line.startswith("2 "))
    assert first_cell.split() == ["1", "0", "-10", "20", "30"]
    assert second_cell.strip() == "2 0 40:-50 60:70"
