from __future__ import annotations

from typing import Final

import numpy as np
import pytest

from mckit.box import Box
from mckit.numeric_format import NumericFormat
from mckit.surface import BOX, RCC, Cone, Cylinder, GQuadratic, Plane, Sphere, Torus, create_surface
from mckit.transformation import Transformation, calc_z_rotation

from tests import pass_through_pickle


@pytest.fixture(
    scope="module",
    params=[
        {},
        {
            "translation": [1, 2, -3],
            "indegrees": True,
            "rotation": [30, 60, 90, 120, 30, 90, 90, 90, 0],
        },
    ],
)
def transform(request):
    return Transformation(**request.param)


@pytest.fixture(scope="module")
def box():
    return Box([0, 0, 0], 2, 2, 2)


def assert_mcnp_repr(desc, answer):
    if "\n" in desc:
        assert desc.split() == answer.split()
    else:
        assert desc == answer


def assert_same_state(left, right):
    """The surfaces carry the same non-geometry state."""
    assert left.transformation == right.transformation
    assert left.modifier == right.modifier
    assert left._extra == right._extra


def _numeric_gradient(surf, point, eps: float = 1e-6):
    """Returns the central-difference gradient of the surface function."""
    x = np.asarray(point, dtype=float)
    return np.array(
        [
            (surf._func(x + eps * step)[0] - surf._func(x - eps * step)[0]) / (2 * eps)
            for step in np.eye(3)
        ]
    )


@pytest.mark.parametrize(
    "surf, point",
    [
        (Plane([1, 2, 3], -1.5), [0.5, -0.25, 0.75]),
        (Sphere([1, 2, 3], 5), [2.0, 3.0, 4.0]),
        (Cylinder([1, 0, 0], [0, 0, 1], 2), [3.0, 1.0, -2.0]),
        (Cone([0, 0, 0], [0, 0, 1], 0.5, 1), [1.0, 2.0, 3.0]),
        (Torus([0, 0, 0], [0, 0, 1], 4, 1, 2), [5.0, 1.0, 0.5]),
        (GQuadratic(np.eye(3), [1, 2, 3], -4), [0.3, -0.2, 0.5]),
        # The top plane is the active term here, so the gradient must be +x (#549).
        (RCC([-0.75, 0, 0], [1.5, 0, 0], 0.75), [1.0, 0.0, 0.0]),
    ],
)
def test_func_gradient_matches_finite_difference(surf, point):
    """Analytic gradient of the surface function must match the numerical one."""
    _, grad = surf._func(point)
    np.testing.assert_allclose(grad, _numeric_gradient(surf, point), rtol=1e-4, atol=1e-4)


@pytest.mark.parametrize(
    "cls, kind, params, expected",
    [
        (Plane, "PX", [5.3], {"_v": [1, 0, 0], "_k": -5.3}),  # 0
        (Plane, "PY", [5.4], {"_v": [0, 1, 0], "_k": -5.4}),  # 1
        (Plane, "PZ", [5.5], {"_v": [0, 0, 1], "_k": -5.5}),
        (
            Plane,
            "P",
            [3.2, -1.4, 5.7, -4.8],
            {"_v": [0.47867947, -0.20942227, 0.8526478], "_k": 0.7180192041541256},
        ),
        (Plane, "X", [5.6, 6.7], {"_v": [1, 0, 0], "_k": -5.6}),
        (Plane, "Y", [5.7, 6.8], {"_v": [0, 1, 0], "_k": -5.7}),
        (Plane, "Z", [5.8, -6.9], {"_v": [0, 0, 1], "_k": -5.8}),
        (Plane, "X", [5.6, 6.7, 5.6, -7.9], {"_v": [1, 0, 0], "_k": -5.6}),
        (Plane, "Y", [5.7, 6.8, 5.7, 6.2], {"_v": [0, 1, 0], "_k": -5.7}),
        (Plane, "Z", [5.8, -6.9, 5.8, -9.9], {"_v": [0, 0, 1], "_k": -5.8}),
        (Sphere, "SO", [6.1], {"_center": [0, 0, 0], "_radius": 6.1}),
        (Sphere, "SX", [-3.4, 6.2], {"_center": [-3.4, 0, 0], "_radius": 6.2}),  # 10
        (Sphere, "SY", [3.5, 6.3], {"_center": [0, 3.5, 0], "_radius": 6.3}),
        (Sphere, "SZ", [-3.6, 6.4], {"_center": [0, 0, -3.6], "_radius": 6.4}),
        (
            Sphere,
            "S",
            [3.7, -3.8, 3.9, 6.5],
            {"_center": [3.7, -3.8, 3.9], "_radius": 6.5},
        ),
        (Cylinder, "CX", [6.6], {"_pt": [0, 0, 0], "_axis": [1, 0, 0], "_radius": 6.6}),
        (Cylinder, "CY", [6.7], {"_pt": [0, 0, 0], "_axis": [0, 1, 0], "_radius": 6.7}),
        (Cylinder, "CZ", [6.8], {"_pt": [0, 0, 0], "_axis": [0, 0, 1], "_radius": 6.8}),
        (
            Cylinder,
            "C/X",
            [4.0, -4.1, 6.9],
            {"_pt": [0, 4.0, -4.1], "_axis": [1, 0, 0], "_radius": 6.9},
        ),
        (
            Cylinder,
            "C/Y",
            [-4.2, 4.3, 7.0],
            {"_pt": [-4.2, 0, 4.3], "_axis": [0, 1, 0], "_radius": 7.0},
        ),
        (
            Cylinder,
            "C/Z",
            [4.4, 4.5, 7.1],
            {"_pt": [4.4, 4.5, 0], "_axis": [0, 0, 1], "_radius": 7.1},
        ),
        (
            Cylinder,
            "X",
            [1.2, 3.4, 8.4, 3.4],
            {"_pt": [0, 0, 0], "_axis": [1, 0, 0], "_radius": 3.4},
        ),  # 20
        (
            Cylinder,
            "Y",
            [1.2, 3.4, 8.4, 3.4],
            {"_pt": [0, 0, 0], "_axis": [0, 1, 0], "_radius": 3.4},
        ),
        (
            Cylinder,
            "Z",
            [1.2, 3.4, 8.4, 3.4],
            {"_pt": [0, 0, 0], "_axis": [0, 0, 1], "_radius": 3.4},
        ),
        (
            Cone,
            "KX",
            [4.6, 0.33],
            {"_apex": [4.6, 0, 0], "_axis": [1, 0, 0], "_t2": 0.33, "_sheet": 0},
        ),
        (
            Cone,
            "KY",
            [4.7, 0.33],
            {"_apex": [0, 4.7, 0], "_axis": [0, 1, 0], "_t2": 0.33, "_sheet": 0},
        ),
        (
            Cone,
            "KZ",
            [-4.8, 0.33],
            {"_apex": [0, 0, -4.8], "_axis": [0, 0, 1], "_t2": 0.33, "_sheet": 0},
        ),
        (
            Cone,
            "K/X",
            [4.9, -5.0, 5.1, 0.33],
            {"_apex": [4.9, -5.0, 5.1], "_axis": [1, 0, 0], "_t2": 0.33, "_sheet": 0},
        ),
        (
            Cone,
            "K/Y",
            [-5.0, -5.1, 5.2, 0.33],
            {"_apex": [-5.0, -5.1, 5.2], "_axis": [0, 1, 0], "_t2": 0.33, "_sheet": 0},
        ),
        (
            Cone,
            "K/Z",
            [5.3, 5.4, 5.5, 0.33],
            {"_apex": [5.3, 5.4, 5.5], "_axis": [0, 0, 1], "_t2": 0.33, "_sheet": 0},
        ),
        (
            Cone,
            "KX",
            [4.6, 0.33, +1],
            {"_apex": [4.6, 0, 0], "_axis": [1, 0, 0], "_t2": 0.33, "_sheet": +1},
        ),
        (
            Cone,
            "KY",
            [4.7, 0.33, +1],
            {"_apex": [0, 4.7, 0], "_axis": [0, 1, 0], "_t2": 0.33, "_sheet": +1},
        ),  # 30
        (
            Cone,
            "KZ",
            [-4.8, 0.33, +1],
            {"_apex": [0, 0, -4.8], "_axis": [0, 0, 1], "_t2": 0.33, "_sheet": +1},
        ),
        (
            Cone,
            "X",
            [-1.0, 1.0, 1.0, 2.0],
            {"_apex": [-3.0, 0, 0], "_axis": [1, 0, 0], "_t2": 0.25, "_sheet": +1},
        ),
        (
            Cone,
            "X",
            [-2.5, 4.5, -0.5, 3.5],
            {"_apex": [6.5, 0, 0], "_axis": [1, 0, 0], "_t2": 0.25, "_sheet": -1},
        ),
        (
            Cone,
            "X",
            [1.0, 2.0, -1.0, 1.0],
            {"_apex": [-3.0, 0, 0], "_axis": [1, 0, 0], "_t2": 0.25, "_sheet": +1},
        ),
        (
            Cone,
            "X",
            [-0.5, 3.5, -2.5, 4.5],
            {"_apex": [6.5, 0, 0], "_axis": [1, 0, 0], "_t2": 0.25, "_sheet": -1},
        ),
        (
            Cone,
            "Y",
            [-1.0, 1.0, 1.0, 2.0],
            {"_apex": [0, -3.0, 0], "_axis": [0, 1, 0], "_t2": 0.25, "_sheet": +1},
        ),
        (
            Cone,
            "Y",
            [-2.5, 4.5, -0.5, 3.5],
            {"_apex": [0, 6.5, 0], "_axis": [0, 1, 0], "_t2": 0.25, "_sheet": -1},
        ),
        (
            Cone,
            "Y",
            [1.0, 2.0, -1.0, 1.0],
            {"_apex": [0, -3.0, 0], "_axis": [0, 1, 0], "_t2": 0.25, "_sheet": +1},
        ),
        (
            Cone,
            "Y",
            [-0.5, 3.5, -2.5, 4.5],
            {"_apex": [0, 6.5, 0], "_axis": [0, 1, 0], "_t2": 0.25, "_sheet": -1},
        ),
        (
            Cone,
            "Z",
            [-1.0, 1.0, 1.0, 2.0],
            {"_apex": [0, 0, -3.0], "_axis": [0, 0, 1], "_t2": 0.25, "_sheet": +1},
        ),  # 40
        (
            Cone,
            "Z",
            [-2.5, 4.5, -0.5, 3.5],
            {"_apex": [0, 0, 6.5], "_axis": [0, 0, 1], "_t2": 0.25, "_sheet": -1},
        ),
        (
            Cone,
            "Z",
            [1.0, 2.0, -1.0, 1.0],
            {"_apex": [0, 0, -3.0], "_axis": [0, 0, 1], "_t2": 0.25, "_sheet": +1},
        ),
        (
            Cone,
            "Z",
            [-0.5, 3.5, -2.5, 4.5],
            {"_apex": [0, 0, 6.5], "_axis": [0, 0, 1], "_t2": 0.25, "_sheet": -1},
        ),
        (
            Cone,
            "K/X",
            [4.9, -5.0, 5.1, 0.33, +1],
            {"_apex": [4.9, -5.0, 5.1], "_axis": [1, 0, 0], "_t2": 0.33, "_sheet": +1},
        ),
        (
            Cone,
            "K/Y",
            [-5.0, -5.1, 5.2, 0.33, +1],
            {"_apex": [-5.0, -5.1, 5.2], "_axis": [0, 1, 0], "_t2": 0.33, "_sheet": +1},
        ),
        (
            Cone,
            "K/Z",
            [5.3, 5.4, 5.5, 0.33, +1],
            {"_apex": [5.3, 5.4, 5.5], "_axis": [0, 0, 1], "_t2": 0.33, "_sheet": +1},
        ),
        (
            Cone,
            "KX",
            [4.6, 0.33, -1],
            {"_apex": [4.6, 0, 0], "_axis": [1, 0, 0], "_t2": 0.33, "_sheet": -1},
        ),
        (
            Cone,
            "KY",
            [4.7, 0.33, -1],
            {"_apex": [0, 4.7, 0], "_axis": [0, 1, 0], "_t2": 0.33, "_sheet": -1},
        ),
        (
            Cone,
            "KZ",
            [-4.8, 0.33, -1],
            {"_apex": [0, 0, -4.8], "_axis": [0, 0, 1], "_t2": 0.33, "_sheet": -1},
        ),
        (
            Cone,
            "K/X",
            [4.9, -5.0, 5.1, 0.33, -1],
            {"_apex": [4.9, -5.0, 5.1], "_axis": [1, 0, 0], "_t2": 0.33, "_sheet": -1},
        ),  # 50
        (
            Cone,
            "K/Y",
            [-5.0, -5.1, 5.2, 0.33, -1],
            {"_apex": [-5.0, -5.1, 5.2], "_axis": [0, 1, 0], "_t2": 0.33, "_sheet": -1},
        ),
        (
            Cone,
            "K/Z",
            [5.3, 5.4, 5.5, 0.33, -1],
            {"_apex": [5.3, 5.4, 5.5], "_axis": [0, 0, 1], "_t2": 0.33, "_sheet": -1},
        ),
        (
            Torus,
            "TX",
            [1, 2, -3, 5, 0.5, 0.8],
            {"_center": [1, 2, -3], "_axis": [1, 0, 0], "_R": 5, "_a": 0.5, "_b": 0.8},
        ),
        (
            Torus,
            "TY",
            [-4, 5, -6, 3, 0.9, 0.2],
            {"_center": [-4, 5, -6], "_axis": [0, 1, 0], "_R": 3, "_a": 0.9, "_b": 0.2},
        ),
        (
            Torus,
            "TZ",
            [0, -3, 5, 1, 0.1, 0.2],
            {"_center": [0, -3, 5], "_axis": [0, 0, 1], "_R": 1, "_a": 0.1, "_b": 0.2},
        ),
        (
            GQuadratic,
            "SQ",
            [0.5, -2.5, 3.0, 1.1, -1.3, -5.4, -7.0, 3.2, -1.7, 8.4],
            {
                "_m": np.diag([0.5, -2.5, 3.0]),
                "_v": 2 * np.array([1.1 - 0.5 * 3.2, -1.3 - 2.5 * 1.7, -5.4 - 3.0 * 8.4]),
                "_k": 0.5 * 3.2**2
                - 2.5 * 1.7**2
                + 3.0 * 8.4**2
                - 7.0
                - 2 * (1.1 * 3.2 + 1.3 * 1.7 - 5.4 * 8.4),
            },
        ),
        (
            GQuadratic,
            "GQ",
            [1, 2, 3, 4, 5, 6, 7, 8, 9, -10],
            {"_m": [[1, 2, 3], [2, 2, 2.5], [3, 2.5, 3]], "_v": [7, 8, 9], "_k": -10},
        ),
    ],
)
def test_surface_creation(cls, kind, params, expected):
    surf = create_surface(kind, *params)
    assert isinstance(surf, cls)
    for attr_name, attr_value in expected.items():
        surf_attr = getattr(surf, attr_name)
        np.testing.assert_array_almost_equal(surf_attr, attr_value)


@pytest.mark.parametrize(
    "tr",
    [
        None,
        Transformation([0, 0, 0], [20.0, 70.0, 90, 110.0, 20.0, 90, 90, 90, 0], indegrees=True),
    ],
)
@pytest.mark.parametrize(
    "cls, kind, params",
    [
        (Plane, "P", [3.2, -1.4, 5.7, -4.8]),
        (Plane, "P", [3.28434343457632, -1.48888888888888, 5.7341411411414, -4.8]),
        (
            Plane,
            "P",
            [
                -0.176628496439844,
                -0.005226281717615,
                0.984263714776080,
                342.264078203542790,
            ],
        ),
        (Sphere, "S", [3.7, -3.8, 3.9, 6.5]),
        (Cylinder, "CX", [6.6]),
        (Cylinder, "CY", [6.7]),
        (Cylinder, "CZ", [6.8]),
        (Cylinder, "C/X", [4.0, -4.1, 6.9]),
        (Cylinder, "C/Y", [-4.2, 4.3, 7.0]),
        (Cylinder, "C/Z", [4.4, 4.5, 7.1]),
        (Cylinder, "C/X", [72.4, 157.0, 25.5]),
        (Cylinder, "X", [1.2, 3.4, 8.4, 3.4]),
        (Cylinder, "Y", [1.2, 3.4, 8.4, 3.4]),
        (Cylinder, "Z", [1.2, 3.4, 8.4, 3.4]),
        (Cone, "KX", [4.6, 0.33]),
        (Cone, "KY", [4.7, 0.33]),
        (Cone, "KX", [4.77777777777777777, 0.333333333333333]),
        (Cone, "KZ", [-4.8, 0.33]),
        (Cone, "K/X", [4.9, -5.0, 5.1, 0.33]),
        (Cone, "K/Y", [-5.0, -5.1, 5.2, 0.33]),
        (Cone, "K/Z", [5.3, 5.4, 5.5, 0.33]),
        (Cone, "KX", [4.6, 0.33, +1]),
        (Cone, "KY", [4.7, 0.33, +1]),
        (Cone, "KZ", [-4.8, 0.33, +1]),
        (Cone, "X", [-1.0, 1.0, 1.0, 2.0]),
        (Cone, "X", [-2.5, 4.5, -0.5, 3.5]),
        (Cone, "X", [1.0, 2.0, -1.0, 1.0]),
        (Cone, "X", [-0.5, 3.5, -2.5, 4.5]),
        (Cone, "Y", [-1.0, 1.0, 1.0, 2.0]),
        (Cone, "Y", [-2.5, 4.5, -0.5, 3.5]),
        (Cone, "Y", [1.0, 2.0, -1.0, 1.0]),
        (Cone, "Y", [-0.52222989232331345, 3.5, -2.5, 4.5]),
        (Cone, "Z", [-1.0, 1.0, 1.0, 2.0]),
        (Cone, "Z", [-2.5, 4.5, -0.5, 3.5]),
        (Cone, "Z", [1.0, 2.0, -1.0, 1.0]),
        (Cone, "Z", [-0.5, 3.5, -2.5, 4.5]),
        (Cone, "K/X", [4.9, -5.0, 5.1, 0.33, +1]),
        (Cone, "K/Y", [-5.0, -5.1, 5.2, 0.33, +1]),
        (Cone, "K/Z", [5.3, 5.4, 5.5, 0.33, +1]),
        (Cone, "KX", [4.6, 0.33, -1]),
        (Cone, "KY", [4.7, 0.33, -1]),
        (Cone, "KZ", [-4.8, 0.33, -1]),
        (Cone, "K/X", [4.9, -5.0, 5.1, 0.33, -1]),
        (Cone, "K/Y", [-5.0, -5.1, 5.2, 0.33, -1]),
        (Cone, "K/Z", [5.3, 5.4, 5.5, 0.33, -1]),
        (Torus, "TX", [1, 2, -3, 5, 0.5, 0.8]),
        (Torus, "TY", [-4, 5, -6, 3, 0.9, 0.2]),
        (Torus, "TZ", [0, -3, 5, 1, 0.1, 0.2]),
        (
            GQuadratic,
            "SQ",
            [0.5, -2.5841834141234512351, 3.0, 1.1, -1.3, -5.4, -7.0, 3.2, -1.7, 8.4],
        ),
        (GQuadratic, "GQ", [1, 2, 3, 4, 5, 6, 7, 8, 9, -10]),
    ],
)
def test_surface_copy(cls, kind, params, tr):
    options = {"transform": tr} if tr else {}
    surf = create_surface(kind, *params, **options)
    surf_cpy = surf.copy()
    assert id(surf) != id(surf_cpy)
    assert isinstance(surf_cpy, surf.__class__)
    assert surf == surf_cpy


@pytest.mark.parametrize(
    "kind, params, name",
    [("PX", [1], 2), ("CX", [1], 3), ("SO", [1], 4), ("KX", [1, 2], 5)],
)
def test_surface_name(kind, params, name):
    surf = create_surface(kind, *params, name=name)
    assert surf.name() == name


class TestPlane:
    @pytest.mark.parametrize(
        "norm, offset, v, k",
        [
            ([0, 0, 1], -2, np.array([0, 0, 1]), -2),
            ([1, 0, 0], -2, np.array([1, 0, 0]), -2),
            ([0, 1, 0], -2, np.array([0, 1, 0]), -2),
        ],
    )
    def test_init(self, transform, norm, offset, v, k):
        surf = Plane(norm, offset, transform=transform)
        surf = surf.apply_transformation()
        v, k = transform.apply2plane(v, k)
        np.testing.assert_array_almost_equal(v, surf._v)
        np.testing.assert_array_almost_equal(k, surf._k)

    @pytest.mark.parametrize(
        "point, expected",
        [
            ([1, 0, 0], [+1]),
            ([-1, 0, 0], [-1]),
            ([0.1, 0, 0], [+1]),
            ([-0.1, 0, 0], [-1]),
            ([1.0e-6, 100, -300], [+1]),
            ([-1.0e-6, 200, -500], [-1]),
            (
                np.array(
                    [
                        [1, 0, 0],
                        [-1, 0, 0],
                        [0.1, 0, 0],
                        [-0.1, 0, 0],
                        [1.0e-6, 100, -300],
                        [-1.0e-6, 200, -500],
                    ]
                ),
                np.array([1, -1, 1, -1, 1, -1]),
            ),
        ],
    )
    def test_point_test(self, point, expected):
        surf = Plane([1, 0, 0], 0)
        result = surf.test_points(point)
        np.testing.assert_array_equal(result, expected)

    @pytest.mark.parametrize(
        "norm, offset, ans",
        [
            ([1, 0, 0], 0, 0),
            ([1, 0, 0], 1.001, 1),
            ([1, 0, 0], -1.001, -1),
            ([1, 0, 0], 0.999, 0),
            ([1, 0, 0], -0.999, 0),
            ([0, 1, 0], 0, 0),
            ([0, 1, 0], 1.001, 1),
            ([0, 1, 0], -1.001, -1),
            ([0, 1, 0], 0.999, 0),
            ([0, 1, 0], -0.999, 0),
            ([0, 0, 1], 0, 0),
            ([0, 0, 1], 1.001, 1),
            ([0, 0, 1], -1.001, -1),
            ([0, 0, 1], 0.999, 0),
            ([0, 0, 1], -0.999, 0),
            ([1, 1, 1], -2.999, 0),
            ([1, 1, 1], -3.001, -1),
            ([1, 1, 1], 2.999, 0),
            ([1, 1, 1], 3.001, 1),
        ],
    )
    def test_box_test(self, box, norm, offset, ans):
        surf = Plane(norm, offset)
        assert surf.test_box(box) == ans

    @pytest.mark.parametrize("norm, offset", [([0, 0, 1], -2), ([1, 0, 0], -2), ([0, 1, 0], -2)])
    def test_transform(self, transform, norm, offset):
        ans_surf = Plane(norm, offset, transform=transform)
        surf = Plane(norm, offset).transform(transform)
        assert surf == ans_surf, (
            "Passing transformation through __init__ or method transform should be equivalent"
        )
        ans_surf_tr = ans_surf.apply_transformation()
        surf_tr = surf.apply_transformation()
        assert surf_tr == ans_surf_tr, (
            "Surfaces with applied transformation also should be equivalent (invariant)"
        )

    @pytest.mark.parametrize(
        "norm, offset, options",
        [
            ([0, 0, 1], -2, {}),
            ([1, 0, 0], -2, {"name": 3}),
            ([0, 1, 0], -2, {"name": 4, "comments": ["abc", "def"]}),
        ],
    )
    def test_pickle(self, transform, norm, offset, options):
        surf = Plane(norm, offset, transform=transform, **options)
        surf_un = pass_through_pickle(surf)
        assert surf.is_close_to(surf_un)
        assert surf == surf_un
        np.testing.assert_array_almost_equal(surf._v, surf_un._v)
        np.testing.assert_almost_equal(surf._k, surf_un._k)
        if transform:
            surf = surf.apply_transformation()
            surf_un = pass_through_pickle(surf)
            assert surf_un.is_close_to(surf)
            assert surf == surf_un
            np.testing.assert_array_almost_equal(surf._v, surf_un._v)
            np.testing.assert_almost_equal(surf._k, surf_un._k)
        assert_same_state(surf, surf_un)

    surfs: Final = [
        create_surface("PX", 5.0, name=1),  # 0
        create_surface("PX", 5.0 + 1.0e-12, name=1),  # 1
        create_surface("PX", 5.0 - 1.0e-12, name=1),  # 2
        create_surface("PX", 5.0 + 1.0e-11, name=1),  # 3
        create_surface("PY", 5.0, name=2),  # 4
        create_surface("PY", 5.0 + 1.0e-12, name=2),  # 5
        create_surface("PY", 5.0 - 1.0e-12, name=2),  # 6
        create_surface("PY", 5.0 + 1.0e-11, name=2),  # 7
        create_surface("PZ", 5.0, name=3),  # 8
        create_surface("PZ", 5.0 + 1.0e-12, name=3),  # 9
        create_surface("PZ", 5.0 - 1.0e-12, name=3),  # 10
        create_surface("PZ", 5.0 + 1.0e-11, name=3),  # 11
        create_surface("P", 1, 5.0e-13, -5.0e-13, 5.0, name=4),  # 12
        create_surface("P", -5.0e-13, 1, 5.0e-13, 5.0 + 1.0e-12, name=4),  # 13
        create_surface("P", 5.0e-13, -5.0e-13, 1, 5.0 - 1.0e-12, name=4),  # 14
        create_surface("P", 1, 1, 0, -4, name=5),  # 15
        create_surface("P", 2, 2, 0, -8, name=5),  # 16
    ]

    eq_matrix: Final = [
        [1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0],
        [1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0],
        [1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
        [1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0],
        [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1],
    ]

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_close(self, i1: int, s1: Plane, i2: int, s2: Plane) -> None:
        result = s1.is_close_to(s2)
        assert result == bool(self.eq_matrix[i1][i2])

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_hash(self, i1, s1, i2, s2):
        if self.eq_matrix[i1][i2]:
            assert hash(s1.round()) == hash(s2.round())

    @pytest.mark.parametrize("coeffs", [[0, 2, 1, 3], [4, -1, 2, 0], [-1, 0, 0, 5], [-4, -4, 3, 3]])
    def test_reverse(self, coeffs):
        plane = create_surface("P", *coeffs)
        answer = create_surface("P", *[-c for c in coeffs])
        assert plane.reverse() == answer

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 PX 5",
                    "1 PX 5.0000000000010001",
                    "1 PX 4.9999999999989999",
                    "1 PX 5.00000000001",
                    "2 PY 5",
                    "2 PY 5.0000000000010001",
                    "2 PY 4.9999999999989999",
                    "2 PY 5.00000000001",
                    "3 PZ 5",
                    "3 PZ 5.0000000000010001",
                    "3 PZ 4.9999999999989999",
                    "3 PZ 5.00000000001",
                    "4 P 1 4.9999999999999999e-13 -4.9999999999999999e-13 5",
                    "4 P -4.9999999999999999e-13 1 4.9999999999999999e-13 5.0000000000010001",
                    "4 P 4.9999999999999999e-13 -4.9999999999999999e-13 1 4.9999999999989999",
                    "5 P 0.70710678118654746 0.70710678118654746 0 -2.8284271247461898",
                    "5 P 0.70710678118654746 0.70710678118654746 0 -2.8284271247461898",
                ],
                strict=False,
            )
        ),
    )
    def test_mcnp_repr_exact(self, surface, answer):
        desc = surface.mcnp_repr(numeric_format=NumericFormat.exact())
        assert desc == answer

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 PX  5.0000000e+00",
                    "1 PX  5.0000000e+00",
                    "1 PX  5.0000000e+00",
                    "1 PX  5.0000000e+00",
                    "2 PY  5.0000000e+00",
                    "2 PY  5.0000000e+00",
                    "2 PY  5.0000000e+00",
                    "2 PY  5.0000000e+00",
                    "3 PZ  5.0000000e+00",
                    "3 PZ  5.0000000e+00",
                    "3 PZ  5.0000000e+00",
                    "3 PZ  5.0000000e+00",
                    "4 P  1.0000000e+00  5.0000000e-13 -5.0000000e-13  5.0000000e+00",
                    "4 P -5.0000000e-13  1.0000000e+00  5.0000000e-13  5.0000000e+00",
                    "4 P  5.0000000e-13 -5.0000000e-13  1.0000000e+00  5.0000000e+00",
                    "5 P  7.0710678e-01  7.0710678e-01  0.0000000e+00 -2.8284271e+00",
                    "5 P  7.0710678e-01  7.0710678e-01  0.0000000e+00 -2.8284271e+00",
                ],
                strict=False,
            )
        ),
    )
    def test_mcnp_repr(self, surface, answer):
        desc = surface.mcnp_repr()
        assert desc == answer

    def test_init_does_not_round_parameters(self):
        offset = 5.0 + 1.0e-12
        plane = create_surface("PX", offset, name=1)

        assert plane._k == -offset
        assert plane._get_k() == plane._k
        np.testing.assert_array_equal(plane._get_v(), [1.0, 0.0, 0.0])
        assert plane.mcnp_repr(numeric_format=NumericFormat.exact()) == ("1 PX 5.0000000000010001")

    def test_round_still_snaps_on_demand(self):
        plane = create_surface("PX", 5.0 + 1.0e-12, name=1)
        rounded = plane.round()

        assert plane._k == -(5.0 + 1.0e-12)
        assert rounded._k == -5.0

    def test_mcnp_repr_matches_geouned_reference(self):
        # Numeric tail of GEOUNED's cylinder_box.mcnp plane card 5.
        plane = Plane([0.94664926, 9.5825876e-09, 0.32226569], 88.839591, name=5)

        assert plane.mcnp_repr() == (
            "5 P  9.4664926e-01  9.5825876e-09  3.2226569e-01 -8.8839591e+01"
        )

    def test_mcnp_repr_normalizes_negative_zero(self):
        assert create_surface("PX", 0.0, name=1).mcnp_repr() == "1 PX  0.0000000e+00"


class TestSphere:
    @pytest.mark.parametrize("center, radius, c, r", [([1, 2, 3], 5, np.array([1, 2, 3]), 5)])
    def test_init(self, transform, center, radius, c, r):
        surf = Sphere(center, radius, transform=transform).apply_transformation()
        c = transform.apply2point(c)
        np.testing.assert_array_almost_equal(c, surf._center)
        np.testing.assert_array_almost_equal(r, surf._radius)

    @pytest.mark.parametrize(
        "point, expected",
        [
            (np.array([1, 2, 3]), [-1]),
            (np.array([5.999, 2, 3]), [-1]),
            (np.array([6.001, 2, 3]), [+1]),
            (np.array([1, 6.999, 3]), [-1]),
            (np.array([1, 7.001, 3]), [+1]),
            (np.array([1, 2, 7.999]), [-1]),
            (np.array([1, 2, 8.001]), [+1]),
            (np.array([-3.999, 2, 3]), [-1]),
            (np.array([-4.001, 2, 3]), [+1]),
            (np.array([1, 2.999, 3]), [-1]),
            (np.array([1, -3.001, 3]), [+1]),
            (np.array([1, 2, -1.999]), [-1]),
            (np.array([1, 2, -2.001]), [+1]),
            (
                np.array(
                    [
                        [1, 2, 3],
                        [5.999, 2, 3],
                        [6.001, 2, 3],
                        [1, 6.999, 3],
                        [1, 7.001, 3],
                        [1, 2, 7.999],
                        [1, 2, 8.001],
                        [-3.999, 2, 3],
                        [-4.001, 2, 3],
                        [1, 2.999, 3],
                        [1, -3.001, 3],
                        [1, 2, -1.999],
                        [1, 2, -2.001],
                    ]
                ),
                np.array([-1, -1, +1, -1, +1, -1, +1, -1, +1, -1, +1, -1, +1]),
            ),
        ],
    )
    def test_point_test(self, point, expected):
        surf = Sphere([1, 2, 3], 5)
        result = surf.test_points(point)
        np.testing.assert_array_equal(result, expected)

    @pytest.mark.parametrize(
        "center, radius, ans",
        [
            (np.array([0, 0, 0]), 1.8, -1),
            (np.array([0, 0, 0]), 1.7, 0),
            (np.array([0, 0, -2]), 0.999, +1),
            (np.array([0, 0, -2]), 1.001, 0),
            (np.array([-2, -2, -2]), 1.7, +1),
            (np.array([-2, -2, -2]), 1.8, 0),
            (np.array([-2, -2, -2]), 5.1, 0),
            (np.array([-2, -2, -2]), 5.2, -1),
            (np.array([-2, 0, -2]), 1.4, +1),
            (np.array([-2, 0, -2]), 1.5, 0),
            (np.array([-2, 0, -2]), 4.3, 0),
            (np.array([-2, 0, -2]), 4.4, -1),
        ],
    )
    def test_box_test(self, box, center, radius, ans):
        surf = Sphere(center, radius)
        assert surf.test_box(box) == ans

    @pytest.mark.parametrize("center, radius", [([1, 2, 3], 5)])
    def test_transform(self, transform, center, radius):
        ans_surf = Sphere(center, radius, transform=transform)
        surf = Sphere(center, radius)
        surf_tr = surf.transform(transform)
        np.testing.assert_array_almost_equal(ans_surf._center, surf_tr._center)
        np.testing.assert_almost_equal(ans_surf._radius, surf_tr._radius)

    @pytest.mark.parametrize(
        "center, radius, options",
        [
            ([1, 2, 3], 5, {}),
            ([1, 2, 3], 5, {"name": 2}),
            ([1, 2, 3], 5, {"name": 3, "comment": ["abc", "def"]}),
        ],
    )
    def test_pickle(self, center, radius, options):
        surf = Sphere(center, radius, **options)
        surf_un = pass_through_pickle(surf)
        np.testing.assert_array_almost_equal(surf._center, surf_un._center)
        np.testing.assert_almost_equal(surf._radius, surf_un._radius)
        assert surf == surf_un
        assert_same_state(surf, surf_un)

    surfs: Final = [
        create_surface("SO", 1.0, name=1),  # 0
        create_surface("SO", 1.0 + 5.0e-13, name=1),  # 1
        create_surface("SO", 2.0, name=1),  # 2
        create_surface("SX", 5.0, 4.0, name=2),  # 3
        create_surface("SX", 5.0 + 1.0e-12, 4.0, name=2),  # 4
        create_surface("SX", 5.0 - 1.0e-12, 4.0 + 1.0e-12, name=2),  # 5
        create_surface("SY", 5.0, 4.0, name=2),  # 6
        create_surface("SY", 5.0 + 1.0e-12, 4.0, name=2),  # 7
        create_surface("SY", 5.0 - 1.0e-12, 4.0 + 1.0e-12, name=2),  # 8
        create_surface("SZ", 5.0, 4.0, name=2),  # 9
        create_surface("SZ", 5.0 + 1.0e-12, 4.0, name=2),  # 10
        create_surface("SZ", 5.0 - 1.0e-12, 4.0 + 1.0e-12, name=2),  # 11
        create_surface("S", 5.0, 1.0e-13, -1.0e-13, 4.0 + 1.0e-12, name=3),  # 12
        create_surface("S", 1.0e-13, 5.0, -1.0e-13, 4.0 - 1.0e-12, name=3),  # 13
        create_surface("S", 1.0e-13, -1.0e-13, 5.0, 4.0 + 1.0e-12, name=3),  # 14
        create_surface("S", 4.3, 8.2, -1.4, 3.5, name=4),  # 15
        create_surface(
            "S", 4.3 - 1.0e-12, 8.2 + 1.0e-12, -1.4 - 1.0e-12, 3.5 + 1.0e-12, name=4
        ),  # 16
    ]

    eq_matrix: Final = [
        [1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0],
        [0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0],
        [0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 1, 0, 0],
        [0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1],
    ]

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_round_equality(self, i1, s1, i2, s2):
        s1, s2 = s1.round(), s2.round()
        if self.eq_matrix[i1][i2]:
            assert s1 == s2
        else:
            assert s1 != s2

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_hash(self, i1, s1, i2, s2):
        if self.eq_matrix[i1][i2]:
            assert hash(s1.round()) == hash(s2.round())

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 SO 1",
                    "1 SO 1.0000000000005",
                    "1 SO 2",
                    "2 SX 5 4",
                    "2 SX 5.0000000000010001 4",
                    "2 SX 4.9999999999989999 4.0000000000010001",
                    "2 SY 5 4",
                    "2 SY 5.0000000000010001 4",
                    "2 SY 4.9999999999989999 4.0000000000010001",
                    "2 SZ 5 4",
                    "2 SZ 5.0000000000010001 4",
                    "2 SZ 4.9999999999989999 4.0000000000010001",
                    "3 SX 5 4.0000000000010001",
                    "3 SY 5 3.9999999999989999",
                    "3 SZ 5 4.0000000000010001",
                    "4 S 4.2999999999999998 8.1999999999999993 -1.3999999999999999 3.5",
                    "4 S 4.2999999999989997 8.2000000000009994 -1.400000000001 3.5000000000010001",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr_exact(self, surface, answer):
        desc = surface.mcnp_repr(numeric_format=NumericFormat.exact())
        assert desc == answer

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 SO  1.0000000e+00",
                    "1 SO  1.0000000e+00",
                    "1 SO  2.0000000e+00",
                    "2 SX  5.0000000e+00  4.0000000e+00",
                    "2 SX  5.0000000e+00  4.0000000e+00",
                    "2 SX  5.0000000e+00  4.0000000e+00",
                    "2 SY  5.0000000e+00  4.0000000e+00",
                    "2 SY  5.0000000e+00  4.0000000e+00",
                    "2 SY  5.0000000e+00  4.0000000e+00",
                    "2 SZ  5.0000000e+00  4.0000000e+00",
                    "2 SZ  5.0000000e+00  4.0000000e+00",
                    "2 SZ  5.0000000e+00  4.0000000e+00",
                    "3 SX  5.0000000e+00  4.0000000e+00",
                    "3 SY  5.0000000e+00  4.0000000e+00",
                    "3 SZ  5.0000000e+00  4.0000000e+00",
                    "4 S  4.3000000e+00  8.2000000e+00 -1.4000000e+00  3.5000000e+00",
                    "4 S  4.3000000e+00  8.2000000e+00 -1.4000000e+00  3.5000000e+00",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr(self, surface, answer):
        desc = surface.mcnp_repr()
        assert desc == answer
        assert surface.mcnp_repr(pretty=True) == answer


class TestCylinder:
    @pytest.mark.parametrize(
        "point, axis, radius, pt, ax, rad",
        [([1, 2, 3], [1, 2, 3], 5, [0, 0, 0], np.array([1, 2, 3]) / np.sqrt(14), 5)],
    )
    def test_init(self, transform, point, axis, radius, pt, ax, rad):
        surf = Cylinder(point, axis, radius, transform=transform).apply_transformation()
        pt = transform.apply2point(pt)
        ax = transform.apply2vector(ax)
        pt = pt - ax * np.dot(ax, pt)
        np.testing.assert_array_almost_equal(pt, surf._pt)
        np.testing.assert_array_almost_equal(ax, surf._axis)
        np.testing.assert_array_almost_equal(rad, surf._radius)

    @pytest.mark.parametrize(
        "point, expected",
        [
            ([0, 3, 4], [-1]),
            ([-2, 3, 2.001], [-1]),
            ([-3, 3, 1.999], [+1]),
            ([2, 3, 5.999], [-1]),
            ([3, 3, 6.001], [+1]),
            ([4, 1.001, 4], [-1]),
            ([-4, 0.999, 4], [+1]),
            ([-5, 4.999, 4], [-1]),
            ([5, 5.001, 4], [+1]),
            (
                np.array(
                    [
                        [0, 3, 4],
                        [-2, 3, 2.001],
                        [-3, 3, 1.999],
                        [2, 3, 5.999],
                        [3, 3, 6.001],
                        [4, 1.001, 4],
                        [-4, 0.999, 4],
                        [-5, 4.999, 4],
                        [5, 5.001, 4],
                    ]
                ),
                [-1, -1, +1, -1, +1, -1, +1, -1, +1],
            ),
        ],
    )
    def test_point_test(self, point, expected):
        surf = Cylinder([-1, 3, 4], [1, 0, 0], 2)
        result = surf.test_points(point)
        np.testing.assert_array_equal(result, expected)

    @pytest.mark.parametrize(
        "point, axis, radius, ans",
        [
            ([0, 0, 0], [1, 0, 0], 0.5, 0),
            ([0, 0, 0], [1, 0, 0], 1.4, 0),
            ([0, 0, 0], [1, 0, 0], 1.5, -1),
            ([0, 1, 1], [1, 0, 0], 0.001, 0),
            ([0, 1, 1], [1, 0, 0], 2.8, 0),
            ([0, 1, 1], [1, 0, 0], 2.9, -1),
            ([0, 2, 0], [1, 0, 0], 0.999, +1),
            ([0, 2, 0], [1, 0, 0], 1.001, 0),
            ([0, 2, 0], [1, 0, 0], 3.1, 0),
            ([0, 2, 0], [1, 0, 0], 3.2, -1),
            ([0, 0, 0], [0, 1, 0], 0.5, 0),
            ([0, 0, 0], [0, 1, 0], 1.4, 0),
            ([0, 0, 0], [0, 1, 0], 1.5, -1),
            ([1, 0, 1], [0, 1, 0], 0.001, 0),
            ([1, 0, 1], [0, 1, 0], 2.8, 0),
            ([1, 0, 1], [0, 1, 0], 2.9, -1),
            ([2, 0, 0], [0, 1, 0], 0.999, +1),
            ([2, 0, 0], [0, 1, 0], 1.001, 0),
            ([2, 0, 0], [0, 1, 0], 3.1, 0),
            ([2, 0, 0], [0, 1, 0], 3.2, -1),
        ],
    )
    def test_box_test(self, box, point, axis, radius, ans):
        surf = Cylinder(point, axis, radius)
        assert surf.test_box(box) == ans

    @pytest.mark.parametrize(
        "point, axis, radius", [([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 5)]
    )
    def test_transform(self, transform, point, axis, radius):
        ans_surf = Cylinder(point, axis, radius, transform=transform)
        surf = Cylinder(point, axis, radius)
        surf_tr = surf.transform(transform)
        np.testing.assert_array_almost_equal(ans_surf._pt, surf_tr._pt)
        np.testing.assert_array_almost_equal(ans_surf._axis, surf_tr._axis)
        np.testing.assert_almost_equal(ans_surf._radius, surf_tr._radius)

    @pytest.mark.parametrize(
        "point, axis, radius, options",
        [
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 5, {}),
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 5, {"name": 1}),
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 5, {"name": 2}),
        ],
    )
    def test_pickle(self, point, axis, radius, options):
        surf = Cylinder(point, axis, radius, **options)
        surf_un = pass_through_pickle(surf)
        np.testing.assert_array_almost_equal(surf._pt, surf_un._pt)
        np.testing.assert_array_almost_equal(surf._axis, surf_un._axis)
        np.testing.assert_almost_equal(surf._radius, surf_un._radius)
        assert surf == surf_un
        assert_same_state(surf, surf_un)

    surfs: Final = [
        create_surface("CX", 1.0, name=1),  # 0
        create_surface("CX", 1.0 + 5.0e-13, name=1),  # 1
        create_surface("CY", 1.0, name=1),  # 2
        create_surface("CY", 1.0 + 5.0e-13, name=1),  # 3
        create_surface("CZ", 1.0, name=1),  # 4
        create_surface("CZ", 1.0 + 5.0e-13, name=1),  # 5
        create_surface("C/X", 1, -2, 3, name=2),  # 6
        create_surface("C/X", 1 - 5.0e-13, -2 + 1.0e-12, 3 - 1.0e-12, name=2),  # 7
        create_surface("C/Y", 1, -2, 3, name=2),  # 8
        create_surface("C/Y", 1 - 5.0e-13, -2 + 1.0e-12, 3 - 1.0e-12, name=2),  # 9
        create_surface("C/Z", 1, -2, 3, name=2),  # 10
        create_surface("C/Z", 1 - 5.0e-13, -2 + 1.0e-12, 3 - 1.0e-12, name=2),  # 11
        Cylinder([0, 1, -2], [2, 1.0e-13, -1.0e-13], 3, name=3),  # 12
        Cylinder([5, 1, -2], [1 + 1.0e-13, -1.0e-13, 2.0e-13], 3, name=3),  # 13
        Cylinder([1, 0, -2], [1.0e-13, 2, -1.0e-13], 3, name=3),  # 14
        Cylinder([1, 5, -2], [-1.0e-13, 1 + 1.0e-13, 2.0e-13], 3, name=3),  # 15
        Cylinder([1, -2, 0], [1.0e-13, -1.0e-13, 2], 3, name=3),  # 16
        Cylinder([1, -2, 5], [-1.0e-13, 1.0e-13, 1 + 2.0e-13], 3, name=3),  # 17
        Cylinder([0, 1, -2], [-1, 1.0e-13, -1.0e-13], 3, name=4),  # 18
        Cylinder([1, 0, -2], [1.0e-13, -2, -1.0e-13], 3, name=4),  # 19
        Cylinder([1, -2, 0], [1.0e-13, 1.0e-13, -2], 3, name=4),  # 20
    ]

    eq_matrix: Final = [
        [1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1],
        [0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1],
        [0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1],
    ]

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_round_equality(self, i1, s1, i2, s2):
        s1, s2 = s1.round(), s2.round()
        result = s1 == s2
        assert result == bool(self.eq_matrix[i1][i2])

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_hash(self, i1, s1, i2, s2):
        if self.eq_matrix[i1][i2]:
            assert hash(s1.round()) == hash(s2.round())

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 CX 1",
                    "1 CX 1",
                    "1 CY 1",
                    "1 CY 1",
                    "1 CZ 1",
                    "1 CZ 1",
                    "2 C/X 1 -2 3",
                    "2 C/X 1 -2 3",
                    "2 C/Y 1 -2 3",
                    "2 C/Y 1 -2 3",
                    "2 C/Z 1 -2 3",
                    "2 C/Z 1 -2 3",
                    "3 C/X 1 -2 3",
                    "3 C/X 1 -2 3",
                    "3 C/Y 1 -2 3",
                    "3 C/Y 1 -2 3",
                    "3 C/Z 1 -2 3",
                    "3 C/Z 1 -2 3",
                    "4 C/X 1 -2 3",
                    "4 C/Y 1 -2 3",
                    "4 C/Z 1 -2 3",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_rounded_repr_exact(self, surface, answer):
        desc = surface.round().mcnp_repr(numeric_format=NumericFormat.exact())
        assert desc == answer

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 CX 1",
                    "1 CX 1.0000000000005",
                    "1 CY 1",
                    "1 CY 1.0000000000005",
                    "1 CZ 1",
                    "1 CZ 1.0000000000005",
                    "2 C/X 1 -2 3",
                    "2 C/X 0.99999999999949996 -1.9999999999989999 2.9999999999989999",
                    "2 C/Y 1 -2 3",
                    "2 C/Y 0.99999999999949996 -1.9999999999989999 2.9999999999989999",
                    "2 C/Z 1 -2 3",
                    "2 C/Z 0.99999999999949996 -1.9999999999989999 2.9999999999989999",
                    "3 C/X 1 -2 3",
                    "3 C/X 1.0000000000005 -2.0000000000010001 3",
                    "3 C/Y 1 -2 3",
                    "3 C/Y 1.0000000000005 -2.0000000000010001 3",
                    "3 C/Z 1 -2 3",
                    "3 C/Z 1.0000000000005 -2.0000000000005 3",
                    "4 C/X 1 -2 3",
                    "4 C/Y 1 -2 3",
                    "4 C/Z 1 -2 3",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr_exact(self, surface, answer):
        desc = surface.mcnp_repr(numeric_format=NumericFormat.exact())
        assert desc == answer

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 CX     1.000000",
                    "1 CX     1.000000",
                    "1 CY     1.000000",
                    "1 CY     1.000000",
                    "1 CZ     1.000000",
                    "1 CZ     1.000000",
                    "2 C/X     1.000000    -2.000000     3.000000",
                    "2 C/X     1.000000    -2.000000     3.000000",
                    "2 C/Y     1.000000    -2.000000     3.000000",
                    "2 C/Y     1.000000    -2.000000     3.000000",
                    "2 C/Z     1.000000    -2.000000     3.000000",
                    "2 C/Z     1.000000    -2.000000     3.000000",
                    "3 C/X     1.000000    -2.000000     3.000000",
                    "3 C/X     1.000000    -2.000000     3.000000",
                    "3 C/Y     1.000000    -2.000000     3.000000",
                    "3 C/Y     1.000000    -2.000000     3.000000",
                    "3 C/Z     1.000000    -2.000000     3.000000",
                    "3 C/Z     1.000000    -2.000000     3.000000",
                    "4 C/X     1.000000    -2.000000     3.000000",
                    "4 C/Y     1.000000    -2.000000     3.000000",
                    "4 C/Z     1.000000    -2.000000     3.000000",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr(self, surface, answer):
        desc = surface.mcnp_repr()
        assert desc == answer
        assert surface.mcnp_repr(pretty=True) == answer


class TestCone:
    @pytest.mark.parametrize(
        "apex, axis, tan2, ap, ax, t2",
        [
            (
                [1, 2, 3],
                [1, 2, 3],
                0.25,
                [1, 2, 3],
                np.array([1, 2, 3]) / np.sqrt(14),
                0.25,
            )
        ],
    )
    def test_init(self, transform, apex, axis, tan2, ap, ax, t2):
        surf = Cone(apex, axis, tan2, transform=transform).apply_transformation()
        ap = transform.apply2point(ap)
        ax = transform.apply2vector(ax)
        np.testing.assert_array_almost_equal(ap, surf._apex)
        np.testing.assert_array_almost_equal(ax, surf._axis)
        np.testing.assert_array_almost_equal(t2, surf._t2)

    @pytest.mark.parametrize("sheet, case", [(0, 0), (1, 1), (-1, 2)])
    @pytest.mark.parametrize(
        "point, expected",
        [
            ([0, 1, 2], ([-1], [-1], [+1])),
            ([0, 1, 0.3], ([-1], [-1], [+1])),
            ([0, 1, 0.2], ([+1], [+1], [+1])),
            ([0, 1, 3.7], ([-1], [-1], [+1])),
            ([0, 1, 3.8], ([+1], [+1], [+1])),
            ([0, 2.7, 2], ([-1], [-1], [+1])),
            ([0, 2.8, 2], ([+1], [+1], [+1])),
            ([0, -0.7, 2], ([-1], [-1], [+1])),
            ([0, -0.8, 2], ([+1], [+1], [+1])),
            ([-6, 1, 0.3], ([-1], [+1], [-1])),
            ([-6, 1, 0.2], ([+1], [+1], [+1])),
            ([-6, 1, 3.7], ([-1], [+1], [-1])),
            ([-6, 1, 3.8], ([+1], [+1], [+1])),
            ([-6, 2.7, 2], ([-1], [+1], [-1])),
            ([-6, 2.8, 2], ([+1], [+1], [+1])),
            ([-6, -0.7, 2], ([-1], [+1], [-1])),
            ([-6, -0.8, 2], ([+1], [+1], [+1])),
            ([3, 1, -1.4], ([-1], [-1], [+1])),
            ([3, 1, -1.5], ([+1], [+1], [+1])),
            ([3, 1, 5.4], ([-1], [-1], [+1])),
            ([3, 1, 5.5], ([+1], [+1], [+1])),
            ([3, 4.4, 2], ([-1], [-1], [+1])),
            ([3, 4.5, 2], ([+1], [+1], [+1])),
            ([3, -2.4, 2], ([-1], [-1], [+1])),
            ([3, -2.5, 2], ([+1], [+1], [+1])),
            (
                np.array(
                    [
                        [0, 1, 2],
                        [0, 1, 0.3],
                        [0, 1, 0.2],
                        [0, 1, 3.7],
                        [0, 1, 3.8],
                        [0, 2.7, 2],
                        [0, 2.8, 2],
                        [0, -0.7, 2],
                        [0, -0.8, 2],
                        [-6, 1, 0.3],
                        [-6, 1, 0.2],
                        [-6, 1, 3.7],
                        [-6, 1, 3.8],
                        [-6, 2.7, 2],
                        [-6, 2.8, 2],
                        [-6, -0.7, 2],
                        [-6, -0.8, 2],
                        [3, 1, -1.4],
                        [3, 1, -1.5],
                        [3, 1, 5.4],
                        [3, 1, 5.5],
                        [3, 4.4, 2],
                        [3, 4.5, 2],
                        [3, -2.4, 2],
                        [3, -2.5, 2],
                    ]
                ),
                (
                    [
                        -1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                    ],
                    [
                        -1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                    ],
                    [
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        -1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                        +1,
                    ],
                ),
            ),
        ],
    )
    def test_point_test(self, sheet, case, point, expected):
        surf = Cone([-3, 1, 2], [1, 0, 0], 1.0 / 3.0, sheet)
        result = surf.test_points(point)
        np.testing.assert_array_equal(result, expected[case])

    @pytest.mark.parametrize(
        "params",
        [
            ([0, 0, 0], [1, 0, 0], 0.25, 0),
            ([0, 0, 0], [1, 0, 0], 0.25, -1, 0),
            ([0, 0, 0], [1, 0, 0], 0.25, +1, 0),
            ([0, 1.4, 0], [1, 0, 0], 0.25, 0),
            ([0, 1.4, 0], [1, 0, 0], 0.25, -1, 0),
            ([0, 1.4, 0], [1, 0, 0], 0.25, +1, 0),
            ([0, 1.6, 0], [1, 0, 0], 0.25, +1),
            ([0, 1.6, 0], [1, 0, 0], 0.25, -1, +1),
            ([0, 1.6, 0], [1, 0, 0], 0.25, +1, +1),
            ([0, -1.4, 0], [1, 0, 0], 0.25, 0),
            ([0, -1.4, 0], [1, 0, 0], 0.25, -1, 0),
            ([0, -1.4, 0], [1, 0, 0], 0.25, +1, 0),
            ([0, -1.6, 0], [1, 0, 0], 0.25, +1),
            ([0, -1.6, 0], [1, 0, 0], 0.25, -1, +1),
            ([0, -1.6, 0], [1, 0, 0], 0.25, +1, +1),
            ([-1, 1.9, 0], [1, 0, 0], 0.25, 0),
            ([-1, 1.9, 0], [1, 0, 0], 0.25, -1, +1),
            ([-1, 1.9, 0], [1, 0, 0], 0.25, +1, 0),
            ([1, 2.1, 0], [1, 0, 0], 0.25, +1),
            ([1, 2.1, 0], [1, 0, 0], 0.25, -1, +1),
            ([1, 2.1, 0], [1, 0, 0], 0.25, +1, +1),
            ([3.9, 0, 0], [1, 0, 0], 0.25, -1),
            ([3.9, 0, 0], [1, 0, 0], 0.25, -1, -1),
            ([3.9, 0, 0], [1, 0, 0], 0.25, +1, +1),
            ([-3.9, 0, 0], [1, 0, 0], 0.25, -1),
            ([-3.9, 0, 0], [1, 0, 0], 0.25, -1, +1),
            ([-3.9, 0, 0], [1, 0, 0], 0.25, +1, -1),
            ([0, 0, -3.9], [0, 0, 1], 0.25, -1),
            ([0, 0, -3.9], [0, 0, 1], 0.25, -1, +1),
            ([0, 0, -3.9], [0, 0, 1], 0.25, +1, -1),
            ([0, 0, 3.9], [0, 0, 1], 0.25, -1),
            ([0, 0, 3.9], [0, 0, 1], 0.25, -1, -1),
            ([0, 0, 3.9], [0, 0, 1], 0.25, +1, +1),
            ([0, -3.9, 0], [0, 1, 0], 0.25, -1),
            ([0, -3.9, 0], [0, 1, 0], 0.25, -1, +1),
            ([0, -3.9, 0], [0, 1, 0], 0.25, +1, -1),
            ([3.8, 0, 0], [1, 0, 0], 0.25, 0),
            ([3.8, 0, 0], [1, 0, 0], 0.25, -1, 0),
            ([3.8, 0, 0], [1, 0, 0], 0.25, +1, +1),
            ([-3.8, 0, 0], [1, 0, 0], 0.25, 0),
            ([-3.8, 0, 0], [1, 0, 0], 0.25, -1, +1),
            ([-3.8, 0, 0], [1, 0, 0], 0.25, +1, 0),
            ([0, 0, -3.8], [0, 0, 1], 0.25, 0),
            ([0, 0, -3.8], [0, 0, 1], 0.25, -1, +1),
            ([0, 0, -3.8], [0, 0, 1], 0.25, +1, 0),
            ([0, 0, 3.8], [0, 0, 1], 0.25, 0),
            ([0, 0, 3.8], [0, 0, 1], 0.25, -1, 0),
            ([0, 0, 3.8], [0, 0, 1], 0.25, +1, +1),
            ([0, -3.8, 0], [0, 1, 0], 0.25, 0),
            ([0, -3.8, 0], [0, 1, 0], 0.25, -1, +1),
            ([0, -3.8, 0], [0, 1, 0], 0.25, +1, 0),
        ],
    )
    def test_box_test(self, box, params):
        *param, ans = params
        surf = Cone(*param)
        assert surf.test_box(box) == ans

    @pytest.mark.parametrize(
        "apex, axis, t2", [([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 0.25)]
    )
    def test_transform(self, transform, apex, axis, t2):
        ans_surf = Cone(apex, axis, t2, transform=transform)
        surf = Cone(apex, axis, t2)
        surf_tr = surf.transform(transform)
        self.assert_cone(ans_surf, surf_tr)

    @staticmethod
    def assert_cone(ans_surf, surf_tr):
        np.testing.assert_array_almost_equal(ans_surf._apex, surf_tr._apex)
        np.testing.assert_array_almost_equal(ans_surf._axis, surf_tr._axis)
        np.testing.assert_almost_equal(ans_surf._t2, surf_tr._t2)
        assert ans_surf._sheet == surf_tr._sheet
        assert_same_state(ans_surf, surf_tr)

    @pytest.mark.parametrize(
        "apex, axis, t2, sheet, options",
        [
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 0.25, 0, {"name": 1}),
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 0.25, 0, {}),
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 0.25, -1, {"name": 1}),
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 0.25, -1, {}),
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 0.25, +1, {"name": 1}),
            ([1, 2, 3], np.array([1, 2, 3]) / np.sqrt(14), 0.25, +1, {}),
        ],
    )
    def test_pickle(self, apex, axis, t2, sheet, options):
        surf = Cone(apex, axis, t2, sheet, **options)
        surf_un = pass_through_pickle(surf)
        self.assert_cone(surf, surf_un)
        assert surf == surf_un

    surfs: Final = [
        create_surface("KX", 4, 0.25, name=1),  # 0
        create_surface("KX", 4 - 1.0e-12, 0.25 + 1.0e-13, name=1),  # 1
        create_surface("KY", 4, 0.25, name=1),  # 2
        create_surface("KY", 4 - 1.0e-12, 0.25 + 1.0e-13, name=1),  # 3
        create_surface("KZ", 4, 0.25, name=1),  # 4
        create_surface("KZ", 4 - 1.0e-12, 0.25 + 1.0e-13, name=1),  # 5
        create_surface("K/X", 3, 2, -4, 0.25, name=2),  # 6
        create_surface("K/X", 3 - 1.0e-12, 2 + 1.0e-12, -4 + 1.0e-12, 0.25 - 1.0e-13, name=2),  # 7
        create_surface("K/Y", 3, 2, -4, 0.25, name=2),  # 8
        create_surface("K/Y", 3 - 1.0e-12, 2 + 1.0e-12, -4 + 1.0e-12, 0.25 - 1.0e-13, name=2),  # 9
        create_surface("K/Z", 3, 2, -4, 0.25, name=2),  # 10
        create_surface("K/Z", 3 - 1.0e-12, 2 + 1.0e-12, -4 + 1.0e-12, 0.25 - 1.0e-13, name=2),  # 11
        Cone([3, 2, -4], [1, 1.0e-13, -1.0e-13], 0.25, name=3),  # 12
        Cone([3, 2, -4], [1.0e-13, 1, -1.0e-13], 0.25, name=3),  # 13
        Cone([3, 2, -4], [1.0e-13, -1.0e-13, 1], 0.25, name=3),  # 14
        Cone([3, 2, -4], [-1, 1.0e-13, -1.0e-13], 0.25, name=4),  # 15
        Cone([3, 2, -4], [1.0e-13, -1, -1.0e-13], 0.25, name=4),  # 16
        Cone([3, 2, -4], [1.0e-13, -1.0e-13, -1], 0.25, name=4),  # 17
        create_surface("K/X", 3, 2, -4, 0.25, 1, name=5),  # 18
        create_surface(
            "K/X",
            3 - 1.0e-12,
            2 + 1.0e-12,
            -4 + 1.0e-12,
            0.25 - 1.0e-13,  # 19
            1,
            name=5,
        ),
        create_surface("K/Y", 3, 2, -4, 0.25, 1, name=5),  # 20
        create_surface(
            "K/Y",
            3 - 1.0e-12,
            2 + 1.0e-12,
            -4 + 1.0e-12,
            0.25 - 1.0e-13,  # 21
            1,
            name=5,
        ),
        create_surface("K/Z", 3, 2, -4, 0.25, 1, name=5),  # 22
        create_surface(
            "K/Z",
            3 - 1.0e-12,
            2 + 1.0e-12,
            -4 + 1.0e-12,
            0.25 - 1.0e-13,  # 23
            1,
            name=5,
        ),
        Cone([3, 2, -4], [1, 1.0e-13, -1.0e-13], 0.25, sheet=1, name=6),  # 24
        Cone([3, 2, -4], [1.0e-13, 1, -1.0e-13], 0.25, sheet=1, name=6),  # 25
        Cone([3, 2, -4], [1.0e-13, -1.0e-13, 1], 0.25, sheet=1, name=6),  # 26
        Cone([3, 2, -4], [-1, 1.0e-13, -1.0e-13], 0.25, sheet=1, name=7),  # 27
        Cone([3, 2, -4], [1.0e-13, -1, -1.0e-13], 0.25, sheet=1, name=7),  # 28
        Cone([3, 2, -4], [1.0e-13, -1.0e-13, -1], 0.25, sheet=1, name=7),  # 29
    ]

    @pytest.mark.parametrize("surf", surfs)
    @pytest.mark.parametrize("box", [Box([3, 2, -4], 10, 10, 10)])
    def test_transform2(self, transform, surf, box):
        points = box.generate_random_points(10000)
        test = surf.test_points(points)
        new_pts = transform.apply2point(points)
        new_surf = surf.transform(transform)
        new_test = new_surf.test_points(new_pts)
        np.testing.assert_array_equal(test, new_test)

    eq_matrix: Final = [
        [
            1,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            1,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
            0,
            0,
            1,
            0,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            0,
        ],
        [
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
        ],
    ]

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_round_equality(self, i1, s1, i2, s2):
        if i1 < i2:
            s1, s2 = s1.round(), s2.round()
            if self.eq_matrix[i1][i2]:
                assert s1 == s2, f"Rounded surfaces {i1} and {i2}, should be equal "
                assert s2 == s1, "Equality result shouldn't depend on order"
            else:
                assert s1 != s2, f"Rounded surfaces {i1} and {i2}, should not be equal "
                assert s2 != s1, "Inequality result shouldn't depend on order"

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_round_hash(self, i1, s1, i2, s2):
        if i1 < i2:
            s1, s2 = s1.round(), s2.round()
            if self.eq_matrix[i1][i2]:
                assert hash(s1) == hash(s2), "The hash should be equal for equal objects"

    @pytest.mark.parametrize("surf", surfs)
    def test_copy(self, surf):
        copied_surf = surf.copy()
        assert surf == copied_surf, "The copy should be exactly equal to the original"
        assert copied_surf == surf, "Equality result shouldn't depend on order"

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 KX 4 0.25",
                    "1 KX 4 0.25",
                    "1 KY 4 0.25",
                    "1 KY 4 0.25",
                    "1 KZ 4 0.25",
                    "1 KZ 4 0.25",
                    "2 K/X 3 2 -4 0.25",
                    "2 K/X 3 2 -4 0.25",
                    "2 K/Y 3 2 -4 0.25",
                    "2 K/Y 3 2 -4 0.25",
                    "2 K/Z 3 2 -4 0.25",
                    "2 K/Z 3 2 -4 0.25",
                    "3 K/X 3 2 -4 0.25",
                    "3 K/Y 3 2 -4 0.25",
                    "3 K/Z 3 2 -4 0.25",
                    "4 K/X 3 2 -4 0.25",
                    "4 K/Y 3 2 -4 0.25",
                    "4 K/Z 3 2 -4 0.25",
                    "5 K/X 3 2 -4 0.25 1",
                    "5 K/X 3 2 -4 0.25 1",
                    "5 K/Y 3 2 -4 0.25 1",
                    "5 K/Y 3 2 -4 0.25 1",
                    "5 K/Z 3 2 -4 0.25 1",
                    "5 K/Z 3 2 -4 0.25 1",
                    "6 K/X 3 2 -4 0.25 1",
                    "6 K/Y 3 2 -4 0.25 1",
                    "6 K/Z 3 2 -4 0.25 1",
                    "7 K/X 3 2 -4 0.25 -1",
                    "7 K/Y 3 2 -4 0.25 -1",
                    "7 K/Z 3 2 -4 0.25 -1",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_rounded_repr_exact(self, surface, answer):
        desc = surface.round().mcnp_repr(numeric_format=NumericFormat.exact())
        assert desc == answer

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 KX 4 0.25",
                    "1 KX 3.9999999999989999 0.25000000000009998",
                    "1 KY 4 0.25",
                    "1 KY 3.9999999999989999 0.25000000000009998",
                    "1 KZ 4 0.25",
                    "1 KZ 3.9999999999989999 0.25000000000009998",
                    "2 K/X 3 2 -4 0.25",
                    "2 K/X 2.9999999999989999 2.0000000000010001 -3.9999999999989999 0.2499999999999",
                    "2 K/Y 3 2 -4 0.25",
                    "2 K/Y 2.9999999999989999 2.0000000000010001 -3.9999999999989999 0.2499999999999",
                    "2 K/Z 3 2 -4 0.25",
                    "2 K/Z 2.9999999999989999 2.0000000000010001 -3.9999999999989999 0.2499999999999",
                    "3 K/X 3 2 -4 0.25",
                    "3 K/Y 3 2 -4 0.25",
                    "3 K/Z 3 2 -4 0.25",
                    "4 K/X 3 2 -4 0.25",
                    "4 K/Y 3 2 -4 0.25",
                    "4 K/Z 3 2 -4 0.25",
                    "5 K/X 3 2 -4 0.25 1",
                    "5 K/X 2.9999999999989999 2.0000000000010001 -3.9999999999989999 0.2499999999999 1",
                    "5 K/Y 3 2 -4 0.25 1",
                    "5 K/Y 2.9999999999989999 2.0000000000010001 -3.9999999999989999 0.2499999999999 1",
                    "5 K/Z 3 2 -4 0.25 1",
                    "5 K/Z 2.9999999999989999 2.0000000000010001 -3.9999999999989999 0.2499999999999 1",
                    "6 K/X 3 2 -4 0.25 1",
                    "6 K/Y 3 2 -4 0.25 1",
                    "6 K/Z 3 2 -4 0.25 1",
                    "7 K/X 3 2 -4 0.25 -1",
                    "7 K/Y 3 2 -4 0.25 -1",
                    "7 K/Z 3 2 -4 0.25 -1",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr_exact(self, surface, answer):
        desc = surface.mcnp_repr(numeric_format=NumericFormat.exact())
        assert_mcnp_repr(desc, answer)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 KX  4.000000e+00  2.500000e-01",
                    "1 KX  4.000000e+00  2.500000e-01",
                    "1 KY  4.000000e+00  2.500000e-01",
                    "1 KY  4.000000e+00  2.500000e-01",
                    "1 KZ  4.000000e+00  2.500000e-01",
                    "1 KZ  4.000000e+00  2.500000e-01",
                    "2 K/X  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "2 K/X  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "2 K/Y  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "2 K/Y  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "2 K/Z  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "2 K/Z  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "3 K/X  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "3 K/Y  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "3 K/Z  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "4 K/X  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "4 K/Y  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "4 K/Z  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01",
                    "5 K/X  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "5 K/X  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "5 K/Y  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "5 K/Y  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "5 K/Z  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "5 K/Z  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "6 K/X  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "6 K/Y  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "6 K/Z  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 1",
                    "7 K/X  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 -1",
                    "7 K/Y  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 -1",
                    "7 K/Z  3.000000e+00  2.000000e+00 -4.000000e+00  2.500000e-01 -1",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr(self, surface, answer):
        desc = surface.mcnp_repr()
        assert_mcnp_repr(desc, answer)
        assert_mcnp_repr(surface.mcnp_repr(pretty=True), answer)


class TestTorus:
    @pytest.mark.parametrize(
        "center, axis, R, A, B, c, ax, r, a, b",
        [([1, 2, 3], [0, 0, 1], 4, 2, 1, [1, 2, 3], [0, 0, 1], 4, 2, 1)],
    )
    def test_init(self, transform, center, axis, R, A, B, c, ax, r, a, b):
        surf = Torus(center, axis, R, A, B, transform=transform).round()
        c = transform.apply2point(c)
        ax = transform.apply2vector(ax)
        np.testing.assert_array_almost_equal(c, surf._center)
        np.testing.assert_array_almost_equal(ax, surf._axis)
        np.testing.assert_array_almost_equal(r, surf._R)
        np.testing.assert_almost_equal(a, surf._a)
        np.testing.assert_almost_equal(b, surf._b)

    @pytest.fixture
    def torus(self, request):
        return [
            Torus([0, 0, 0], [1, 0, 0], 4, 2, 1),
            Torus([0, 0, 0], [1, 0, 0], -1, 1, 2),
            Torus([0, 0, 0], [1, 0, 0], 1, 1, 2),
        ]

    @pytest.mark.parametrize(
        "case_no, point, expected",
        [
            (0, [0, 0, 0], [1]),
            (0, [0, 0, 2.99], [1]),
            (0, [0, 0, 5.01], [1]),
            (0, [0, 0, 3.01], [-1]),
            (0, [0, 0, 4.99], [-1]),
            (0, [0, 2.99, 0], [1]),
            (0, [0, 5.01, 0], [1]),
            (0, [0, 3.01, 0], [-1]),
            (0, [0, 4.99, 0], [-1]),
            (0, [2.01, 0, 4], [1]),
            (0, [1.99, 0, 4], [-1]),
            (0, [2.01, 4, 0], [1]),
            (0, [1.99, 4, 0], [-1]),
            (
                0,
                np.array(
                    [
                        [0, 0, 0],
                        [0, 0, 2.99],
                        [0, 0, 5.01],
                        [0, 0, 3.01],
                        [0, 0, 4.99],
                        [0, 2.99, 0],
                        [0, 5.01, 0],
                        [0, 3.01, 0],
                        [0, 4.99, 0],
                        [2.01, 0, 4],
                        [1.99, 0, 4],
                        [2.01, 4, 0],
                        [1.99, 4, 0],
                    ]
                ),
                [1, 1, 1, -1, -1, 1, 1, -1, -1, 1, -1, 1, -1],
            ),
            (1, [0, 0, 0], [-1]),
            (1, [0, 0.999, 0], [-1]),
            (1, [0, 1.001, 0], [+1]),
            (1, [0, 2.999, 0], [+1]),
            (1, [0, 3.001, 0], [+1]),
            (2, [0, 0, 0], [-1]),
            (2, [0, 0.999, 0], [-1]),
            (2, [0, 1.001, 0], [-1]),
            (2, [0, 2.999, 0], [-1]),
            (2, [0, 3.001, 0], [+1]),
        ],
    )
    def test_point_test(self, torus, case_no, point, expected):
        surf = torus[case_no]
        result = surf.test_points(point)
        np.testing.assert_array_equal(result, expected)

    @pytest.mark.parametrize(
        "point, axis, radius, a, b, ans",
        [
            ([0, 0, 0], [1, 0, 0], 1, 0.5, 0.5, 0),
            ([0, 0, 0], [1, 0, 0], 1.91, 0.5, 0.5, 0),
            ([0, 0, 0], [1, 0, 0], 1.92, 0.5, 0.5, +1),
            ([1.4, 0, 0], [1, 0, 0], 1, 0.5, 0.5, 0),
            ([1.6, 0, 0], [1, 0, 0], 1, 0.5, 0.5, +1),
            ([0.5, 3, 0], [1, 0, 0], 1.6, 0.5, 0.5, 0),
            ([0.5, 3, 0], [1, 0, 0], 1.4, 0.5, 0.5, +1),
            ([0, 3, 0], [1, 0, 0], 3, 1.4, 1.4, 0),
            ([0, 3, 0], [1, 0, 0], 3, 1.55, 1.55, -1),
            ([0, 0, 0], [1, 0, 0], 1, 1.4, 1.4, 0),
            ([0, 0, 0], [1, 0, 0], 1, 1.5, 1.5, -1),
            ([0, 0, 0], [1, 0, 0], -1, 1.4, 1.4, 0),
            ([0, 0, 0], [1, 0, 0], -1, 2.6, 2.6, 0),
            ([0, 0, 0], [1, 0, 0], -1, 2.7, 2.7, -1),
            ([0, 0, 0], [1, 0, 0], 1.41, 1.42, 2, -1),
            ([0, 0, 0], [1, 0, 0], 1.41, 1.40, 2, 0),
            ([0, 0, 0], [0, 1, 1], 2.2, 0.5, 0.5, 0),
            ([0, 0, 0], [0, 1, 1], 2.3, 0.5, 0.5, +1),
            ([0, 0, 0], [1, 1, 1], 1, 1.9, 1.9, 0),
            ([0, 0, 0], [1, 1, 1], 1, 2.1, 2.1, -1),
            ([0, 0, 0], [0, 1, 0], 1, 0.5, 0.5, 0),
            ([0, 0, 0], [0, 1, 0], 1.91, 0.5, 0.5, 0),
            ([0, 0, 0], [0, 1, 0], 1.92, 0.5, 0.5, +1),
            ([0, 1.4, 0], [0, 1, 0], 1, 0.5, 0.5, 0),
            ([0, 1.6, 0], [0, 1, 0], 1, 0.5, 0.5, +1),
            ([3, 0.5, 0], [0, 1, 0], 1.6, 0.5, 0.5, 0),
            ([3, 0.5, 0], [0, 1, 0], 1.4, 0.5, 0.5, +1),
            ([3, 0, 0], [0, 1, 0], 3, 1.4, 1.4, 0),
            ([3, 0, 0], [0, 1, 0], 3, 1.55, 1.55, -1),
            ([0, 0, 0], [0, 1, 0], 1, 1.4, 1.4, 0),
            ([0, 0, 0], [0, 1, 0], 1, 1.5, 1.5, -1),
        ],
    )
    def test_box_test(self, box, point, axis, radius, a, b, ans):
        surf = Torus(point, axis, radius, a, b)
        assert surf.test_box(box) == ans

    @pytest.mark.parametrize("point, axis, radius, a, b", [([1, 2, 3], [0, 0, 1], 4, 2, 1)])
    def test_transform(self, transform, point, axis, radius, a, b):
        ans_surf = Torus(point, axis, radius, a, b, transform=transform)
        surf = Torus(point, axis, radius, a, b)
        surf_tr = surf.transform(transform)
        self.assert_torus(ans_surf, surf_tr)

    @staticmethod
    def assert_torus(ans_surf, surf_tr):
        np.testing.assert_array_almost_equal(ans_surf._center, surf_tr._center)
        np.testing.assert_array_almost_equal(ans_surf._axis, surf_tr._axis)
        np.testing.assert_almost_equal(ans_surf._R, surf_tr._R)
        np.testing.assert_almost_equal(ans_surf._a, surf_tr._a)
        np.testing.assert_almost_equal(ans_surf._b, surf_tr._b)
        assert_same_state(surf_tr, ans_surf)

    @pytest.mark.parametrize(
        "point, axis, radius, a, b, options",
        [
            ([1, 2, 3], [0, 0, 1], 4, 2, 1, {}),
            ([1, 2, 3], [0, 0, 1], 4, 2, 1, {"name": 4}),
        ],
    )
    def test_pickle(self, point, axis, radius, a, b, options):
        surf = Torus(point, axis, radius, a, b, **options)
        surf_un = pass_through_pickle(surf)
        self.assert_torus(surf, surf_un)
        assert surf == surf_un

    surfs: Final = [
        Torus([1, 2, 3], [1, 0, 0], 4, 2, 1, name=1),
        Torus(
            [1 - 1.0e-13, 2 + 1.0e-12, 3 - 1.0e-12],
            [1, 1.0e-13, -3e-13],
            4 - 1.0e-12,
            2 + 1.0e-13,
            1 - 5.0e-13,
            name=1,
        ),
        Torus([1, 2, 3], [-1, 0, 0], 4, 2, 1, name=1),
        Torus([1, 2, 3], [0, 2, 0], 4, 2, 1, name=2),
        Torus(
            [1 - 1.0e-13, 2 + 1.0e-12, 3 - 1.0e-12],
            [1.0e-13, 1, -3e-13],
            4 - 1.0e-12,
            2 + 1.0e-13,
            1 - 5.0e-13,
            name=2,
        ),
        Torus([1, 2, 3], [0, -1, 0], 4, 2, 1, name=2),
        Torus([1, 2, 3], [0, 0, 1], 4, 2, 1, name=3),
        Torus(
            [1 - 1.0e-13, 2 + 1.0e-12, 3 - 1.0e-12],
            [1.0e-13, -3e-13, 3],
            4 - 1.0e-12,
            2 + 1.0e-13,
            1 - 5.0e-13,
            name=3,
        ),
        Torus([1, 2, 3], [0, 0, -1], 4, 2, 1, name=3),
    ]

    eq_matrix: Final = [
        [1, 1, 1, 0, 0, 0, 0, 0, 0],
        [1, 1, 1, 0, 0, 0, 0, 0, 0],
        [1, 1, 1, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 1, 1, 1, 0, 0, 0],
        [0, 0, 0, 1, 1, 1, 0, 0, 0],
        [0, 0, 0, 1, 1, 1, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 1, 1, 1],
        [0, 0, 0, 0, 0, 0, 1, 1, 1],
        [0, 0, 0, 0, 0, 0, 1, 1, 1],
    ]

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_round_equality(self, i1, s1, i2, s2):
        if i1 < i2:
            s1, s2 = s1.round(), s2.round()
            if self.eq_matrix[i1][i2]:
                assert s1 == s2
            else:
                assert s1 != s2

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_hash(self, i1, s1, i2, s2):
        if self.eq_matrix[i1][i2]:
            s1, s2 = s1.round(), s2.round()
            assert hash(s1) == hash(s2)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 TX 1 2 3 4 2 1",
                    "1 TX 1 2 3 4 2 1",
                    "1 TX 1 2 3 4 2 1",
                    "2 TY 1 2 3 4 2 1",
                    "2 TY 1 2 3 4 2 1",
                    "2 TY 1 2 3 4 2 1",
                    "3 TZ 1 2 3 4 2 1",
                    "3 TZ 1 2 3 4 2 1",
                    "3 TZ 1 2 3 4 2 1",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_rounded_repr_exact(self, surface, answer):
        desc = surface.round().mcnp_repr(numeric_format=NumericFormat.exact())
        assert_mcnp_repr(desc, answer)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 TX 1 2 3 4 2 1",
                    (
                        "1 TX 0.99999999999989997 2.0000000000010001 2.9999999999989999 "
                        "3.9999999999989999 2.0000000000000999 0.99999999999949996"
                    ),
                    "1 TX 1 2 3 4 2 1",
                    "2 TY 1 2 3 4 2 1",
                    (
                        "2 TY 0.99999999999989997 2.0000000000010001 2.9999999999989999 "
                        "3.9999999999989999 2.0000000000000999 0.99999999999949996"
                    ),
                    "2 TY 1 2 3 4 2 1",
                    "3 TZ 1 2 3 4 2 1",
                    (
                        "3 TZ 0.99999999999989997 2.0000000000010001 2.9999999999989999 "
                        "3.9999999999989999 2.0000000000000999 0.99999999999949996"
                    ),
                    "3 TZ 1 2 3 4 2 1",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr_exact(self, surface, answer):
        desc = surface.mcnp_repr(numeric_format=NumericFormat.exact())
        assert_mcnp_repr(desc, answer)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    (
                        "1 TX  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                    (
                        "1 TX  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                    (
                        "1 TX  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                    (
                        "2 TY  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                    (
                        "2 TY  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                    (
                        "2 TY  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                    (
                        "3 TZ  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                    (
                        "3 TZ  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                    (
                        "3 TZ  1.0000000e+00  2.0000000e+00  3.0000000e+00 "
                        " 4.0000000e+00  2.0000000e+00  1.0000000e+00"
                    ),
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr(self, surface, answer):
        desc = surface.mcnp_repr()
        assert_mcnp_repr(desc, answer)
        assert_mcnp_repr(surface.mcnp_repr(pretty=True), answer)


class TestGQuadratic:
    @pytest.mark.parametrize(
        "m, v, k, _m, _v, _k",
        [
            (
                [[1, 0, 0], [0, 2, 0], [0, 0, 3]],
                [1, 2, 3],
                -4,
                np.diag([1, 2, 3]),
                [1, 2, 3],
                -4,
            )
        ],
    )
    def test_init(self, transform, m, v, k, _m, _v, _k):
        surf = GQuadratic(m, v, k, transform=transform).apply_transformation()
        _m, _v, _k = transform.apply2gq(_m, _v, _k)
        np.testing.assert_array_almost_equal(_m, surf._m)
        np.testing.assert_array_almost_equal(_v, surf._v)
        np.testing.assert_array_almost_equal(_k, surf._k)

    @pytest.mark.parametrize(
        "point, expected",
        [
            (np.array([0, 0, 0]), [-1]),
            (np.array([-0.999, 0, 0]), [-1]),
            (np.array([0.999, 0, 0]), [-1]),
            (np.array([-1.001, 0, 0]), [+1]),
            (np.array([1.001, 0, 0]), [+1]),
            (np.array([0, 0.999, 0]), [-1]),
            (np.array([0, 1.001, 0]), [+1]),
            (np.array([0, 0, -0.999]), [-1]),
            (
                np.array(
                    [
                        [0, 0, 0],
                        [-0.999, 0, 0],
                        [0.999, 0, 0],
                        [-1.001, 0, 0],
                        [1.001, 0, 0],
                        [0, 0.999, 0],
                        [0, 1.001, 0],
                        [0, 0, -0.999],
                    ]
                ),
                np.array([-1, -1, -1, 1, 1, -1, 1, -1]),
            ),
        ],
    )
    def test_point_test(self, point, expected):
        surf = GQuadratic(np.diag([1, 1, 1]), [0, 0, 0], -1)
        result = surf.test_points(point)
        np.testing.assert_array_equal(result, expected)

    @pytest.mark.parametrize("mult", [1, 1e3, 1e7, 1.0e-3, 1.0e-7])
    @pytest.mark.parametrize(
        "m, v, k, ans",
        [
            (np.diag([1, 1, 1]), np.array([0, 0, 0]), -1, 0),
            (np.diag([1, 1, 1]), np.array([0, 0, 0]), -0.1, 0),
            (np.diag([1, 1, 1]), np.array([0, 0, 0]), -3.01, -1),
            (np.diag([1, 1, 1]), -2 * np.array([1, 1, 1]), 3 - 0.1, 0),
            (np.diag([1, 1, 1]), -2 * np.array([2, 2, 2]), 12 - 3.01, 0),
            (np.diag([1, 1, 1]), -2 * np.array([2, 2, 2]), 12 - 2.99, +1),
            (np.diag([1, 1, 1]), -2 * np.array([2, 0, 0]), 4 - 1.01, 0),
            (np.diag([1, 1, 1]), -2 * np.array([2, 0, 0]), 4 - 0.99, +1),
            (np.diag([1, 1, 1]), -2 * np.array([100, 0, 100]), 20000 - 2, +1),
        ],
    )
    def test_box_test(self, box, m, v, k, ans, mult):
        surf = GQuadratic(m * mult, v * mult, k * mult)
        assert surf.test_box(box) == ans

    @pytest.mark.parametrize("m, v, k", [(np.diag([1, 2, 3]), [1, 2, 3], -4)])
    def test_transform(self, transform, m, v, k):
        ans_surf = GQuadratic(m, v, k, transform=transform)
        surf = GQuadratic(m, v, k)
        surf_tr = surf.transform(transform)
        self.assert_gq(ans_surf, surf_tr)
        self.assert_gq(ans_surf.apply_transformation(), surf_tr.apply_transformation())

    @staticmethod
    def assert_gq(ans_surf, surf_tr):
        # np.testing.assert_array_almost_equal(ans_surf._m, surf_tr._m)
        # np.testing.assert_array_almost_equal(ans_surf._v, surf_tr._v)
        # np.testing.assert_almost_equal(ans_surf._k, surf_tr._k)
        assert surf_tr == ans_surf
        assert_same_state(surf_tr, ans_surf)
        # TODO dvp: move out of class and generalize for all the surfaces

    @pytest.mark.parametrize(
        "m, v, k, options",
        [
            (np.diag([1, 2, 3]), [1, 2, 3], -4, {}),
            (np.diag([1, 2, 3]), [1, 2, 3], -4, {"name": 5}),
        ],
    )
    def test_pickle(self, m, v, k, options):
        surf = GQuadratic(m, v, k, **options)
        surf_un = pass_through_pickle(surf)
        self.assert_gq(surf, surf_un)

    surfs: Final = [
        GQuadratic(np.diag([1, 1, 1]), -2 * np.array([1, 1, 1]), 3, name=1),
        GQuadratic(
            np.diag([1, 1, 1]) + 1.0e-13,
            -2 * np.array([1, 1, 1]) + 1.0e-13,
            3 - 1.0e-13,
            name=1,
        ),
        GQuadratic(-np.diag([1, 1, 1]), 2 * np.array([1, 1, 1]), -3, name=1),
        GQuadratic([[1, 0.25, 0.3], [0.25, 2, 0.4], [0.3, 0.4, 3]], [1, 2, 3], -4, name=2),
        GQuadratic(
            [[-1, -0.25, -0.3], [-0.25, -2, -0.4], [-0.3, -0.4, -3]],
            [-1, -2, -3],
            4,
            name=2,
        ),
        GQuadratic(
            np.array([[1, 0.25, 0.3], [0.25, 2, 0.4], [0.3, 0.4, 3]]) - 1.0e-13,
            np.array([1, 2, 3]) + 5.0e-13,
            -4 + 2e-12,
            name=2,
        ),
    ]

    eq_matrix: Final = [
        [1, 1, 0, 0, 0, 0],
        [1, 1, 0, 0, 0, 0],
        [0, 0, 1, 0, 0, 0],
        [0, 0, 0, 1, 0, 1],
        [0, 0, 0, 0, 1, 0],
        [0, 0, 0, 1, 0, 1],
    ]

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_round_equality(self, i1, s1, i2, s2):
        s1, s2 = s1.round(), s2.round()
        if self.eq_matrix[i1][i2]:
            assert s1 == s2
        else:
            assert s1 != s2

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_hash(self, i1, s1, i2, s2):
        if self.eq_matrix[i1][i2]:
            s1, s2 = s1.round(), s2.round()
            assert hash(s1) == hash(s2)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 GQ 1 1 1 0 0 0 -2 -2 -2 3",
                    "1 GQ 1 1 1 0 0 0 -2 -2 -2 3",
                    "1 GQ -1 -1 -1 0 0 0 2 2 2 -3",
                    "2 GQ 1 2 3 0.5 0.80000000000000004 0.59999999999999998 1 2 3 -4",
                    "2 GQ -1 -2 -3 -0.5 -0.80000000000000004 -0.59999999999999998 -1 -2 -3 4",
                    "2 GQ 1 2 3 0.5 0.80000000000000004 0.59999999999999998 1 2 3 -4",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_rounded_repr_exact(self, surface, answer):
        desc = surface.round().mcnp_repr(numeric_format=NumericFormat.exact())
        assert_mcnp_repr(desc, answer)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 GQ 1 1 1 0 0 0 -2 -2 -2 3",
                    (
                        "1 GQ 1.0000000000000999 1.0000000000000999 1.0000000000000999 "
                        "2.0000000000000001e-13 2.0000000000000001e-13 2.0000000000000001e-13 "
                        "-1.9999999999999001 -1.9999999999999001 -1.9999999999999001 "
                        "2.9999999999999001"
                    ),
                    "1 GQ -1 -1 -1 0 0 0 2 2 2 -3",
                    "2 GQ 1 2 3 0.5 0.80000000000000004 0.59999999999999998 1 2 3 -4",
                    "2 GQ -1 -2 -3 -0.5 -0.80000000000000004 -0.59999999999999998 -1 -2 -3 4",
                    (
                        "2 GQ 0.99999999999989997 1.9999999999999001 2.9999999999999001 "
                        "0.49999999999979999 0.79999999999980009 0.59999999999980003 "
                        "1.0000000000005 2.0000000000005 3.0000000000005 -3.9999999999979998"
                    ),
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr_exact(self, surface, answer):
        desc = surface.mcnp_repr(numeric_format=NumericFormat.exact())
        assert_mcnp_repr(desc, answer)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    (
                        "1 GQ  1.000000000000000  1.000000000000000  1.000000000000000 "
                        " 0.000000000000000  0.000000000000000  0.000000000000000 "
                        "-2.000000000000000 -2.000000000000000 -2.000000000000000 "
                        " 3.000000000000000"
                    ),
                    (
                        "1 GQ  1.000000000000100  1.000000000000100  1.000000000000100 "
                        " 0.000000000000200  0.000000000000200  0.000000000000200 "
                        "-1.999999999999900 -1.999999999999900 -1.999999999999900 "
                        " 2.999999999999900"
                    ),
                    (
                        "1 GQ -1.000000000000000 -1.000000000000000 -1.000000000000000 "
                        " 0.000000000000000  0.000000000000000  0.000000000000000 "
                        " 2.000000000000000  2.000000000000000  2.000000000000000 "
                        "-3.000000000000000"
                    ),
                    (
                        "2 GQ  1.000000000000000  2.000000000000000  3.000000000000000 "
                        " 0.500000000000000  0.800000000000000  0.600000000000000 "
                        " 1.000000000000000  2.000000000000000  3.000000000000000 "
                        "-4.000000000000000"
                    ),
                    (
                        "2 GQ -1.000000000000000 -2.000000000000000 -3.000000000000000 "
                        "-0.500000000000000 -0.800000000000000 -0.600000000000000 "
                        "-1.000000000000000 -2.000000000000000 -3.000000000000000 "
                        " 4.000000000000000"
                    ),
                    (
                        "2 GQ  0.999999999999900  1.999999999999900  2.999999999999900 "
                        " 0.499999999999800  0.799999999999800  0.599999999999800 "
                        " 1.000000000000500  2.000000000000500  3.000000000000500 "
                        "-3.999999999998000"
                    ),
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr(self, surface, answer):
        desc = surface.mcnp_repr()
        assert_mcnp_repr(desc, answer)
        assert_mcnp_repr(surface.mcnp_repr(pretty=True), answer)


class TestBOX:
    @pytest.mark.parametrize(
        "center, dirx, diry, dirz",
        [
            ([0, 0, 1], [2, 0, 0], [0, 3, 0], [0, 0, 4]),
            ([1, 0, 0], [-2, 0, 0], [0, 3, 0], [0, 0, -4]),
            ([0, 1, 0], [10, 0, 0], [0, -5, 0], [0, 0, -6]),
        ],
    )
    def test_init(self, transform, center, dirx, diry, dirz):
        surf = BOX(center, dirx, diry, dirz, transform=transform)
        ac, adx, ady, adz = surf.get_params()
        np.testing.assert_array_almost_equal(center, ac)
        np.testing.assert_array_almost_equal(dirx, adx)
        np.testing.assert_array_almost_equal(diry, ady)
        np.testing.assert_array_almost_equal(dirz, adz)
        assert surf.transformation == transform

        baked = surf.apply_transformation()
        assert baked.transformation is None
        c = transform.apply2point(center)
        dx = transform.apply2vector(dirx)
        dy = transform.apply2vector(diry)
        dz = transform.apply2vector(dirz)
        bc, bdx, bdy, bdz = baked.get_params()
        np.testing.assert_array_almost_equal(c, bc)
        np.testing.assert_array_almost_equal(dx, bdx)
        np.testing.assert_array_almost_equal(dy, bdy)
        np.testing.assert_array_almost_equal(dz, bdz)

    @pytest.mark.parametrize(
        "point, expected",
        [
            ([1, 0.1, 0.1], [-1]),
            ([-1, 0.1, 0.1], [+1]),
            ([0.1, 0.5, 0.1], [-1]),
            ([0.1, -0.5, 0.2], [+1]),
            ([0.1, 0.2, 0.2], [-1]),
            ([-0.1, 0.2, 0.2], [+1]),
            ([1.0e-6, 100, -300], [+1]),
            ([-1.0e-6, 200, -500], [+1]),
            ([2.1, 0.1, 0.1], [+1]),
            ([1.9, 0.2, 0.2], [-1]),
            ([0.1, 1.1, 0.2], [+1]),
            ([0.2, 0.1, 0.6], [+1]),
            ([0.1, 0.1, 0.4], [-1]),
        ],
    )
    def test_point_test(self, point, expected):
        surf = BOX([0, 0, 0], [2, 0, 0], [0, 1, 0], [0, 0, 0.5])
        result = surf.test_points(point)
        np.testing.assert_array_equal(result, expected)

    @pytest.mark.parametrize(
        "center, dirx, diry, dirz, ans",
        [
            ([0, 0, 0], [2, 0, 0], [0, 2, 0], [0, 0, 2], 0),
            ([-2, -2, -2], [4, 0, 0], [0, 4, 0], [0, 0, 4], -1),
            ([-3, -3, -3], [1, 0, 0], [0, 1, 0], [0, 0, 1], +1),
        ],
    )
    def test_box_test(self, box, center, dirx, diry, dirz, ans):
        surf = BOX(center, dirx, diry, dirz)
        assert surf.test_box(box) == ans

    @pytest.mark.parametrize(
        "center, dirx, diry, dirz",
        [
            ([0, 0, 1], [2, 0, 0], [0, 3, 0], [0, 0, 4]),
            ([1, 0, 0], [-2, 0, 0], [0, 3, 0], [0, 0, -4]),
            ([0, 1, 0], [10, 0, 0], [0, -5, 0], [0, 0, -6]),
        ],
    )
    def test_transform(self, transform, center, dirx, diry, dirz):
        surf = BOX(center, dirx, diry, dirz)
        c = transform.apply2point(center)
        dx = transform.apply2vector(dirx)
        dy = transform.apply2vector(diry)
        dz = transform.apply2vector(dirz)

        surf_tr = surf.transform(transform)
        assert surf_tr.transformation == transform
        ac, adx, ady, adz = surf_tr.apply_transformation().get_params()
        np.testing.assert_array_almost_equal(c, ac)
        np.testing.assert_array_almost_equal(dx, adx)
        np.testing.assert_array_almost_equal(dy, ady)
        np.testing.assert_array_almost_equal(dz, adz)

    @pytest.mark.parametrize(
        "center, dirx, diry, dirz, options",
        [
            ([0, 0, 1], [2, 0, 0], [0, 3, 0], [0, 0, 4], {}),
            ([1, 0, 0], [-2, 0, 0], [0, 3, 0], [0, 0, -4], {"name": 3}),
            (
                [0, 1, 0],
                [10, 0, 0],
                [0, -5, 0],
                [0, 0, -6],
                {"name": 4, "comments": ["abc", "def"]},
            ),
        ],
    )
    def test_pickle(self, center, dirx, diry, dirz, options):
        surf = BOX(center, dirx, diry, dirz, **options)
        surf_un = pass_through_pickle(surf)
        ac, adx, ady, adz = surf_un.get_params()
        np.testing.assert_array_almost_equal(center, ac)
        np.testing.assert_array_almost_equal(dirx, adx)
        np.testing.assert_array_almost_equal(diry, ady)
        np.testing.assert_array_almost_equal(dirz, adz)
        assert_same_state(surf, surf_un)

    surfs: Final = [
        create_surface("RPP", -1, 1, -2, 2, -3, 3, name=1),  # 0
        create_surface("BOX", -1, -2, -3, 2, 0, 0, 0, 4, 0, 0, 0, 6, name=1),  # 1
        create_surface("BOX", 1, 2, 3, -2, 0, 0, 0, -4, 0, 0, 0, -6, name=2),  # 2
        create_surface("RPP", -2, 1, -2, 2, -3, 3, name=1),  # 3
        create_surface("BOX", -2, -2, -3, 3, 0, 0, 0, 4, 0, 0, 0, 6, name=1),  # 4
        create_surface("BOX", 1, 2, 3, -3, 0, 0, 0, -4, 0, 0, 0, -6, name=2),  # 5
    ]

    eq_matrix: Final = [
        [1, 1, 0, 0, 0, 0],
        [1, 1, 0, 0, 0, 0],
        [0, 0, 1, 0, 0, 0],
        [0, 0, 0, 1, 1, 0],
        [0, 0, 0, 1, 1, 0],
        [0, 0, 0, 0, 0, 1],
    ]

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_eq(self, i1, s1, i2, s2):
        result = s1 == s2
        assert result == bool(self.eq_matrix[i1][i2])

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_hash(self, i1, s1, i2, s2):
        if self.eq_matrix[i1][i2]:
            assert hash(s1) == hash(s2)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 BOX -1 -2 -3 2 0 0 0 4 0 0 0 6 ",
                    "1 BOX -1 -2 -3 2 0 0 0 4 0 0 0 6 ",
                    "2 BOX 1 2 3 -2 0 0 0 -4 0 0 0 -6 ",
                    "1 BOX -2 -2 -3 3 0 0 0 4 0 0 0 6 ",
                    "1 BOX -2 -2 -3 3 0 0 0 4 0 0 0 6 ",
                    "2 BOX 1 2 3 -3 0 0 0 -4 0 0 0 -6 ",
                ],
                strict=False,
            ),
        ),
    )
    def test_mcnp_repr(self, surface, answer):
        desc = surface.mcnp_repr(True)
        assert desc == answer

    @pytest.mark.parametrize(
        "surface, number, norm, k",
        [
            (surfs[0], 1, [1, 0, 0], -1.0),
            (surfs[0], 2, [-1, 0, 0], -1.0),
            (surfs[0], 3, [0, 1, 0], -2.0),
            (surfs[0], 4, [0, -1, 0], -2.0),
            (surfs[0], 5, [0, 0, 1], -3.0),
            (surfs[0], 6, [0, 0, -1], -3.0),
        ],
    )
    def test_surface(self, surface, number, norm, k):
        s = surface.surface(number)
        np.testing.assert_almost_equal(k, s._k)
        np.testing.assert_array_almost_equal(norm, s._v)


class TestRCC:
    @pytest.mark.parametrize(
        "center, axis, radius",
        [
            ([0, 0, 1], [0, 0, 2], 3),
            ([1, 0, 0], [-2, 0, 0], 1),
            ([0, -1, 0], [10, 0, 0], 1),
        ],
    )
    def test_init(self, transform, center, axis, radius):
        surf = RCC(center, axis, radius, transform=transform)
        ac, axc, rc = surf.get_params()
        np.testing.assert_array_almost_equal(center, ac)
        np.testing.assert_array_almost_equal(axis, axc)
        np.testing.assert_almost_equal(radius, rc)
        assert surf.transformation == transform

        baked = surf.apply_transformation()
        assert baked.transformation is None
        c = transform.apply2point(center)
        a = transform.apply2vector(axis)
        bc, bax, br = baked.get_params()
        np.testing.assert_array_almost_equal(c, bc)
        np.testing.assert_array_almost_equal(a, bax)
        np.testing.assert_almost_equal(radius, br)

    @pytest.mark.parametrize(
        "point, expected",
        [
            ([0, 0, 0], -1),
            ([1, 0, -0.99], -1),
            ([1, 0, -1.01], +1),
            ([1, 0, 0.99], -1),
            ([1, 0, 1.01], +1),
            ([2.99, 0, 0], -1),
            ([4.01, 0, 0], +1),
            ([3.99, 0, 0], -1),
            ([-2.01, 0, 0], +1),
            ([-1.99, 0, 0], -1),
            ([-1.99, 0, -0.99], -1),
            ([-1.99, 0, 0.99], -1),
            ([-2.01, 0, -0.99], +1),
            ([-2.01, 0, 0.99], +1),
            ([-1.99, 0, -1.01], +1),
            ([-1.99, 0, 1.01], +1),
            ([-1.12, -2.12, 0], -1),
            ([-1.13, -2.13, 0], +1),
        ],
    )
    def test_point_test(self, point, expected):
        surf = RCC([1, 0, -1], [0, 0, 2], 3)
        result = surf.test_points(point)
        np.testing.assert_array_equal(result, expected)

    @pytest.mark.parametrize(
        "center, axis, rad, ans",
        [
            ([-2, 0, 0], [4, 0, 0], 0.5, 0),
            ([-2, 0, 0], [4, 0, 0], 3, -1),
            ([-0.75, 0, 0], [1.5, 0, 0], 0.75, 0),
            ([-2, 6, 0], [4, 0, 0], 3, +1),
        ],
    )
    def test_box_test(self, box, center, axis, rad, ans):
        surf = RCC(center, axis, rad)
        assert surf.test_box(box) == ans

    def test_box_test_stable(self, box):
        """Box test must not depend on the optimizer's uninitialized workspace.

        The wrong RCC gradient made SLSQP stall for the ``center2`` case and
        report the box as outside; whether it stalled depended on leftover heap
        contents, so the test failed only intermittently (issue #549).
        """
        surf = RCC([-0.75, 0, 0], [1.5, 0, 0], 0.75)
        assert {surf.test_box(box) for _ in range(10000)} == {0}

    @pytest.mark.parametrize(
        "center, axis, radius",
        [
            ([0, 0, 1], [0, 0, 2], 3),
            ([1, 0, 0], [-2, 0, 0], 1),
            ([0, -1, 0], [10, 0, 0], 1),
        ],
    )
    def test_transform(self, transform, center, axis, radius):
        surf = RCC(center, axis, radius)
        c = transform.apply2point(center)
        a = transform.apply2vector(axis)

        surf_tr = surf.transform(transform)
        assert surf_tr.transformation == transform
        ac, ax, r = surf_tr.apply_transformation().get_params()
        np.testing.assert_array_almost_equal(c, ac)
        np.testing.assert_array_almost_equal(a, ax)
        np.testing.assert_almost_equal(radius, r)

    @pytest.mark.parametrize(
        "center, axis, radius, options",
        [
            ([0, 0, 1], [0, 0, 2], 3, {}),
            ([1, 0, 0], [-2, 0, 0], 1, {"name": 3}),
            ([0, -1, 0], [10, 0, 0], 1, {"name": 4, "comments": ["abc", "def"]}),
        ],
    )
    def test_pickle(self, center, axis, radius, options):
        surf = RCC(center, axis, radius, **options)
        surf_un = pass_through_pickle(surf)
        ac, ax, r = surf_un.get_params()
        np.testing.assert_array_almost_equal(center, ac)
        np.testing.assert_array_almost_equal(axis, ax)
        np.testing.assert_almost_equal(radius, r)
        assert_same_state(surf, surf_un)

    surfs: Final = [
        create_surface("RCC", -1, 1, -2, 2, 0, 0, 4, name=1),  # 0
        create_surface("RCC", -1, 1, -2, 2, 0, 0, 4, name=1),  # 1
        create_surface("RCC", -1, 2, -2, 2, 0, 0, 4, name=2),  # 2
        create_surface("RCC", 1, 2, -2, -2, 0, 0, 4, name=1),  # 3
        create_surface("RCC", -1, 1, -2, 2, 0, 0, 3, name=1),  # 4
        create_surface("RCC", 1, 1, -2, -2, 0, 0, 3, name=2),  # 5
    ]

    eq_matrix: Final = [
        [1, 1, 0, 0, 0, 0],
        [1, 1, 0, 0, 0, 0],
        [0, 0, 1, 0, 0, 0],
        [0, 0, 0, 1, 0, 0],
        [0, 0, 0, 0, 1, 0],
        [0, 0, 0, 0, 0, 1],
    ]

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_eq(self, i1, s1, i2, s2):
        result = s1 == s2
        assert result == bool(self.eq_matrix[i1][i2])

    @pytest.mark.parametrize("i1, s1", list(enumerate(surfs)))
    @pytest.mark.parametrize("i2, s2", list(enumerate(surfs)))
    def test_hash(self, i1, s1, i2, s2):
        if self.eq_matrix[i1][i2]:
            assert hash(s1) == hash(s2)

    @pytest.mark.parametrize(
        "surface, answer",
        list(
            zip(
                surfs,
                [
                    "1 RCC -1 1 -2 2 0 0 4 ",
                    "1 RCC -1 1 -2 2 0 0 4 ",
                    "2 RCC -1 2 -2 2 0 0 4 ",
                    "1 RCC 1 2 -2 -2 0 0 4 ",
                    "1 RCC -1 1 -2 2 0 0 3 ",
                    "2 RCC 1 1 -2 -2 0 0 3 ",
                ],
                strict=False,
            )
        ),
    )
    def test_mcnp_repr(self, surface, answer):
        desc = surface.mcnp_repr(True)
        assert desc == answer

    @pytest.mark.parametrize(
        "surface, number, norm, k",
        [(surfs[0], 2, [1, 0, 0], -1.0), (surfs[0], 3, [-1, 0, 0], -1.0)],
    )
    def test_surface(self, surface, number, norm, k):
        s = surface.surface(number)
        np.testing.assert_almost_equal(k, s._k)
        np.testing.assert_array_almost_equal(norm, s._v)


@pytest.mark.parametrize(
    "a, b, expected",
    [
        (
            create_surface("PX", 0),
            create_surface("PX", 1e-12),
            True,
        ),
        (
            create_surface("PX", 0).transform(Transformation(translation=[0, 0, 0])),
            create_surface("PX", 0).transform(Transformation(translation=[0, 0, 1e-12])),
            True,
        ),
        (
            create_surface("PX", 0),
            create_surface("PX", 1e-11),
            False,
        ),
        (
            create_surface("PX", 0).transform(Transformation(translation=[0, 0, 0])),
            create_surface("PX", 0).transform(Transformation(translation=[1e-11, 0, 0])),
            False,
        ),
    ],
)
def test_plane_is_close(a: Plane, b: Plane, expected: bool) -> None:
    assert a.is_close_to(b) == expected
    assert b.is_close_to(a) == expected


#  Model surfaces with the transformation delayed in the `transformation` attribute:
#  __init__ of every surface kind applies its "transform" kwarg immediately and doesn't store it,
#  so `apply_transformation`/`combine_transformations`/`is_close_to` see it only then.
_tr_1 = Transformation(translation=[0, 1, 0])
_tr_2 = Transformation(translation=[0, 2, 0])


def _delayed_transform(surface, tr):
    surface.transformation = tr
    return surface


@pytest.mark.parametrize(
    "surface",
    [
        create_surface("PX", 5.0),
        create_surface("SO", 1.0),
        create_surface("CY", 1.0),
        create_surface("KZ", 4, 0.25),
        create_surface("GQ", 1, 2, 3, 4, 5, 6, 7, 8, 9, -10),
        create_surface("TX", 0, 0, 0, 2, 1, 0.5),
    ],
    ids=["plane", "sphere", "cylinder", "cone", "gq", "torus"],
)
def test_is_close_to_self(surface):
    assert surface.is_close_to(surface) is True


@pytest.mark.parametrize(
    "a, b",
    [
        (create_surface("PX", 5.0), create_surface("SO", 1.0)),
        (create_surface("SO", 1.0), create_surface("PX", 5.0)),
        (create_surface("CY", 1.0), create_surface("SO", 1.0)),
        (create_surface("KZ", 4, 0.25), create_surface("CY", 1.0)),
        (create_surface("GQ", 1, 2, 3, 4, 5, 6, 7, 8, 9, -10), create_surface("KZ", 4, 0.25)),
        (
            create_surface("TX", 0, 0, 0, 2, 1, 0.5),
            create_surface("GQ", 1, 2, 3, 4, 5, 6, 7, 8, 9, -10),
        ),
    ],
)
def test_is_close_to_other_type(a, b):
    assert a.is_close_to(b) is False


@pytest.mark.parametrize(
    "a, b, expected",
    [
        (Sphere([0, 0, 0], 1.0), Sphere([0, 0, 0], 1.0 + 5e-13), True),
        (Sphere([0, 0, 0], 1.0), Sphere([0, 0, 0], 1.0 + 5e-12), False),
        (
            _delayed_transform(Sphere([0, 0, 0], 1.0), _tr_1),
            _delayed_transform(Sphere([0, 0, 0], 1.0), _tr_1),
            True,
        ),
        (
            _delayed_transform(Sphere([0, 0, 0], 1.0), _tr_1),
            _delayed_transform(Sphere([0, 0, 0], 1.0), _tr_2),
            False,
        ),
        (
            # absent transformations considered equal, see utils.tolerance._call
            _delayed_transform(Sphere([0, 0, 0], 1.0), _tr_1),
            Sphere([0, 0, 0], 1.0),
            True,
        ),
        (Cylinder([0, 0, 0], [0, 0, 1], 2.0), Cylinder([0, 0, 0], [0, 0, 1], 2.0 + 1e-12), True),
        (Cylinder([0, 0, 0], [0, 0, 1], 2.0), Cylinder([0, 0, 0], [0, 0, 1], 2.0 + 1e-11), False),
        (Cone([0, 0, 0], [0, 0, 1], 0.25), Cone([0, 0, 0], [0, 0, 1], 0.25 + 1e-12), True),
        (Cone([0, 0, 0], [0, 0, 1], 0.25), Cone([0, 0, 0], [0, 0, 1], 0.25 + 1e-11), False),
        (
            GQuadratic([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], 1.0),
            GQuadratic([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], 1.0 + 5e-13),
            True,
        ),
        (
            GQuadratic([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], 1.0),
            GQuadratic([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], 1.0 + 5e-12),
            False,
        ),
        (
            Torus([0, 0, 0], [0, 0, 1], 2.0, 1.0, 0.5),
            Torus([0, 0, 0], [0, 0, 1], 2.0 + 1e-12, 1.0, 0.5),
            True,
        ),
        (
            Torus([0, 0, 0], [0, 0, 1], 2.0, 1.0, 0.5),
            Torus([0, 0, 0], [0, 0, 1], 2.0 + 1e-11, 1.0, 0.5),
            False,
        ),
    ],
)
def test_surfaces_is_close(a, b, expected):
    assert a.is_close_to(b) is expected


@pytest.mark.parametrize(
    "factory",
    [
        lambda **options: Plane([1, 0, 0], 5.0, **options),
        lambda **options: Sphere([0, 0, 0], 1.0, **options),
        lambda **options: Cylinder([0, 0, 0], [0, 0, 1], 2.0, **options),
        lambda **options: Cone([0, 0, 0], [0, 0, 1], 0.25, **options),
        lambda **options: GQuadratic([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], 1.0, **options),
        lambda **options: Torus([0, 0, 0], [0, 0, 1], 2.0, 1.0, 0.5, **options),
        lambda **options: RCC([0, 0, 0], [2, 0, 0], 1.0, **options),
        lambda **options: BOX([-1, -1, -1], [2, 0, 0], [0, 2, 0], [0, 0, 2], **options),
    ],
    ids=["plane", "sphere", "cylinder", "cone", "gq", "torus", "rcc", "box"],
)
def test_apply_transformation_of_delayed_transform(factory):
    tr = Transformation(translation=[0, 1, 0])
    surface = factory()
    surface.transformation = tr
    transformed = surface.apply_transformation()
    expected = factory(transform=tr).apply_transformation()
    assert transformed == expected
    assert transformed.transformation is None


@pytest.mark.parametrize(
    "factory",
    [
        lambda **options: Plane([1, 0, 0], 5.0, **options),
        lambda **options: Sphere([0, 0, 0], 1.0, **options),
        lambda **options: Cylinder([0, 0, 0], [0, 0, 1], 2.0, **options),
        lambda **options: Cone([0, 0, 0], [0, 0, 1], 0.25, **options),
        lambda **options: GQuadratic([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], 1.0, **options),
        lambda **options: Torus([0, 0, 0], [0, 0, 1], 2.0, 1.0, 0.5, **options),
        lambda **options: RCC([0, 0, 0], [2, 0, 0], 1.0, **options),
        lambda **options: BOX([-1, -1, -1], [2, 0, 0], [0, 2, 0], [0, 0, 2], **options),
    ],
    ids=["plane", "sphere", "cylinder", "cone", "gq", "torus", "rcc", "box"],
)
def test_apply_transformation_by_default(factory):
    #  Transformation is implemented already at __init__, and no transformation is left in options
    surface = factory()
    assert surface.apply_transformation() is surface


def test_rcc_apply_transformation():
    rcc = RCC([-1, 1, -2], [2, 0, 0], 4.0)
    rcc.transformation = _tr_1
    baked = rcc.apply_transformation()
    assert baked is not rcc
    assert baked.transformation is None
    assert rcc.transformation is _tr_1
    _assert_same_geometry(rcc, baked)


def test_box_apply_transformation():
    box = BOX([-1, -2, -3], [2, 0, 0], [0, 4, 0], [0, 0, 6])
    box.transformation = _tr_1
    baked = box.apply_transformation()
    assert baked is not box
    assert baked.transformation is None
    assert box.transformation is _tr_1
    _assert_same_geometry(box, baked)


def test_macrobody_equality_includes_transformation():
    rcc = RCC([0, 0, 0], [2, 0, 0], 1.0)
    same = RCC([0, 0, 0], [2, 0, 0], 1.0)
    assert rcc == same

    rcc.transformation = _tr_1
    assert rcc != same


def test_macrobody_transform_combines_transformations():
    rcc = RCC([0, 0, 0], [2, 0, 0], 1.0, transform=_tr_1)
    box = BOX([-1, -1, -1], [2, 0, 0], [0, 2, 0], [0, 0, 2], transform=_tr_1)
    expected = _tr_2.apply2transform(_tr_1)

    assert rcc.transform(_tr_2).transformation == expected
    assert box.transform(_tr_2).transformation == expected


@pytest.mark.parametrize(
    "factory",
    [
        lambda **options: Plane([1, 0, 0], 5.0, **options),
        lambda **options: Cylinder([0, 0, 0], [0, 0, 1], 2.0, **options),
    ],
    ids=["plane", "cylinder"],
)
def test_wrong_transformation_type(factory):
    with pytest.raises(TypeError):
        factory(transform="1 2 3")


def test_plane_transform_no_transformation():
    plane = create_surface("PX", 5.0)
    assert plane.transform(None) is plane


def test_combine_transformations():
    plain = create_surface("PX", 5.0)
    assert plain.combine_transformations(_tr_1) is _tr_1
    plane = create_surface("PX", 5.0)
    plane.transformation = _tr_1
    combined = plane.combine_transformations(_tr_2)
    assert combined.mcnp_repr() == _tr_2.apply2transform(_tr_1).mcnp_repr()


_LCS_POINTS = np.array(
    [
        [0.0, 0.0, 0.0],
        [0.5, -0.25, 0.75],
        [1.0, 2.0, 3.0],
        [-1.5, 0.5, 2.5],
    ]
)


def _lcs_boxes():
    return [
        Box([0.25, 0.4, 0.1], 3.0, 2.0, 4.0),
        Box(
            [0.5, 0.5, 0.5],
            3.0,
            2.0,
            4.0,
            ex=[0.0, -1.0, 0.0],
            ey=[1.0, 0.0, 0.0],
            ez=[0.0, 0.0, 1.0],
        ),
    ]


def _assert_same_geometry(left, right):
    assert np.array_equal(left.test_points(_LCS_POINTS), right.test_points(_LCS_POINTS))
    for point in _LCS_POINTS:
        left_value, left_grad = left._func(point)
        right_value, right_grad = right._func(point)
        assert left_value == pytest.approx(right_value, abs=1.0e-10)
        np.testing.assert_allclose(left_grad, right_grad, atol=1.0e-10)
    for box in _lcs_boxes():
        assert left.test_box(box) == right.test_box(box)


_LCS_FACTORIES = [
    lambda **options: Plane([1, 0, 0], 0.5, **options),
    lambda **options: Sphere([0, 0, 0], 1.0, **options),
    lambda **options: Cylinder([0, 0, 0], [0, 0, 1], 2.0, **options),
    lambda **options: Cone([0, 0, 0], [0, 0, 1], 0.25, **options),
    lambda **options: GQuadratic([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], 1.0, **options),
    lambda **options: Torus([0, 0, 0], [0, 0, 1], 2.0, 1.0, 0.5, **options),
    lambda **options: Torus([0, 0, 0], [0, 0, 1], 1.0, 1.0, 1.5, **options),
    lambda **options: RCC([0, 0, 0], [2, 0, 0], 1.0, **options),
    lambda **options: BOX([-1, -1, -1], [2, 0, 0], [0, 2, 0], [0, 0, 2], **options),
]
_LCS_FACTORY_IDS = [
    "plane",
    "sphere",
    "cylinder",
    "cone",
    "gq",
    "torus",
    "degenerate-torus",
    "rcc",
    "box",
]


@pytest.mark.parametrize("factory", _LCS_FACTORIES, ids=_LCS_FACTORY_IDS)
def test_lcs_matches_baked(factory, transform):
    surface = factory(transform=transform)
    baked = surface.apply_transformation()

    assert surface.transformation == transform
    assert baked.transformation is None
    _assert_same_geometry(surface, baked)


@pytest.mark.parametrize("factory", _LCS_FACTORIES, ids=_LCS_FACTORY_IDS)
def test_delayed_lcs_matches_baked(factory, transform):
    surface = factory()
    surface.transformation = transform
    baked = factory(transform=transform).apply_transformation()

    _assert_same_geometry(surface, baked)


@pytest.mark.parametrize("factory", _LCS_FACTORIES, ids=_LCS_FACTORY_IDS)
def test_lcs_survives_pickle(factory, transform):
    surface = factory(transform=transform)
    restored = pass_through_pickle(surface)

    assert restored.transformation == surface.transformation
    _assert_same_geometry(surface, restored)


def test_lcs_translates_geometry():
    sphere = Sphere([0, 0, 0], 1.0, transform=Transformation(translation=[10, 0, 0]))

    assert sphere._func([10, 0, 0])[0] == pytest.approx(-1.0)
    assert sphere._func([0, 0, 0])[0] == pytest.approx(99.0)


def test_lcs_rotates_geometry():
    plane = Plane([1, 0, 0], 0.0, transform=Transformation(rotation=calc_z_rotation(np.pi / 2)))

    # The local normal ex becomes the global normal ey.
    assert plane._func([0, 5, 0])[0] == pytest.approx(5.0)
    assert plane._func([5, 0, 0])[0] == pytest.approx(0.0)


def test_plane_reverse_preserves_lcs(transform):
    plane = Plane([1, 0, 0], 0.5, transform=transform)
    reversed_plane = plane.reverse()

    assert reversed_plane.transformation == transform
    for point in _LCS_POINTS:
        value, grad = plane._func(point)
        reversed_value, reversed_grad = reversed_plane._func(point)
        assert reversed_value == pytest.approx(-value)
        np.testing.assert_allclose(reversed_grad, -grad)


def test_mcnp_repr_bakes_anonymous_transformation(transform):
    surface = Sphere([0, 0, 0], 1.0, transform=transform, name=7)

    assert transform.name() is None
    assert surface.mcnp_repr() == surface.apply_transformation().mcnp_repr()


def test_mcnp_repr_keeps_anonymous_transformation_geometry():
    plane = Plane([1, 0, 0], 0.0, transform=Transformation(translation=[1, 0, 0]), name=1)

    assert plane.mcnp_repr() == "1 PX  1.0000000e+00"


def test_mcnp_repr_keeps_named_transformation():
    plane = Plane([1, 0, 0], 0.0, transform=Transformation(translation=[1, 0, 0], name=3), name=1)

    assert plane.mcnp_repr() == "1 3 PX  0.0000000e+00"


def test_mcnp_words_rejects_anonymous_transformation(transform):
    surface = Sphere([0, 0, 0], 1.0, transform=transform, name=7)

    assert transform.name() is None
    with pytest.raises(ValueError, match="anonymous transformation"):
        surface.mcnp_words()


def test_macrobody_mcnp_words_rejects_anonymous_transformation():
    rcc = RCC(
        [0, 0, 0],
        [2, 0, 0],
        4.0,
        transform=Transformation(translation=[10, 0, 0]),
        name=1,
    )

    with pytest.raises(ValueError, match="anonymous transformation"):
        rcc.mcnp_words()


def test_mcnp_words_keeps_named_transformation():
    plane = Plane([1, 0, 0], 0.0, transform=Transformation(translation=[1, 0, 0], name=3), name=1)

    assert plane.mcnp_words()[:4] == ["1", " ", "3", " "]


def test_macrobody_mcnp_repr_bakes_anonymous_transformation():
    rcc = RCC(
        [0, 0, 0],
        [2, 0, 0],
        4.0,
        transform=Transformation(translation=[10, 0, 0]),
        name=1,
    )
    box = BOX(
        [0, 0, 0],
        [1, 0, 0],
        [0, 1, 0],
        [0, 0, 1],
        transform=Transformation(translation=[10, 0, 0]),
        name=2,
    )

    assert rcc.mcnp_repr() == rcc.apply_transformation().mcnp_repr()
    assert rcc.mcnp_repr() == "1 RCC 10 0 0 2 0 0 4 "
    assert box.mcnp_repr() == box.apply_transformation().mcnp_repr()
    assert box.mcnp_repr() == "2 BOX 10 0 0 1 0 0 0 1 0 0 0 1 "


def test_macrobody_mcnp_repr_keeps_named_transformation():
    rcc = RCC(
        [0, 0, 0],
        [2, 0, 0],
        4.0,
        transform=Transformation(translation=[10, 0, 0], name=5),
        name=1,
    )

    assert rcc.mcnp_repr() == "1 5 RCC 0 0 0 2 0 0 4 "


def test_macrobody_children_use_local_coordinates():
    tr = Transformation(translation=[10, 0, 0])

    rcc = RCC([0, 0, 0], [2, 0, 0], 4.0, transform=tr)
    assert rcc.transformation == tr
    assert all(child.transformation is None for child in rcc.surfaces)
    assert rcc._func([11, 0, 0])[0] == pytest.approx(-1.0)
    assert rcc.get_params()[0] == pytest.approx([0, 0, 0])

    box = BOX([0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], transform=tr)
    assert box.transformation == tr
    assert all(child.transformation is None for child in box.surfaces)
    assert box._func([10.5, 0.5, 0.5])[0] < 0.0
    assert box.get_params()[0] == pytest.approx([0, 0, 0])


def test_surface_modifier_accessor():
    surface = create_surface("PX", 5.0)
    assert surface.modifier is None
    surface.modifier = "*"
    assert surface.modifier == "*"
    surface.modifier = None
    assert surface.modifier is None


def test_surface_state_propagation():
    """The modifier and extra data propagate to derived surfaces."""
    surface = create_surface("PX", 5.0, modifier="*", comments=["abc"])
    assert_same_state(surface, surface.copy())
    assert_same_state(surface, surface.round())

    transformed = surface.transform(_tr_1)
    assert transformed.transformation == _tr_1
    assert transformed.modifier == surface.modifier
    assert transformed._extra == surface._extra


def test_macrobody_surface_index_error():
    rcc = create_surface("RCC", -1, 1, -2, 2, 0, 0, 4)
    with pytest.raises(ValueError, match="There is no such surface in macrobody"):
        rcc.surface(0)
    box = create_surface("BOX", -1, -2, -3, 2, 0, 0, 0, 4, 0, 0, 0, 6)
    with pytest.raises(ValueError, match="There is no such surface in macrobody"):
        box.surface(7)


def test_surface_eq_mismatches():
    rcc = create_surface("RCC", -1, 1, -2, 2, 0, 0, 4)
    box = create_surface("BOX", -1, -2, -3, 2, 0, 0, 0, 4, 0, 0, 0, 6)
    gq = create_surface("GQ", 1, 2, 3, 4, 5, 6, 7, 8, 9, -10)
    cone = create_surface("KZ", 4, 0.25)
    torus = create_surface("TX", 0, 0, 0, 2, 1, 0.5)
    assert (rcc == create_surface("PX", 5.0)) is False
    assert (box == create_surface("RCC", -1, 1, -2, 2, 0, 0, 3)) is False
    assert (gq == create_surface("PX", 5.0)) is False
    assert (gq == create_surface("GQ", 1, 2, 3, 4, 5, 6, 7, 8.5, 9, -10)) is False
    assert (gq == create_surface("GQ", 2, 2, 3, 4, 5, 6, 7, 8, 9, -10)) is False
    assert (cone == cone) is True  # noqa: PLR0124 - covers the `self is other` shortcut in __eq__
    assert (cone == create_surface("CY", 1.0)) is False
    assert (torus == torus) is True  # noqa: PLR0124 - covers the `self is other` shortcut in __eq__
    assert (torus == create_surface("CX", 1.0)) is False
    assert (torus == create_surface("TX", 0, 0, 1, 2, 1, 0.5)) is False


@pytest.mark.parametrize(
    "surface, exact, rounded",
    [
        (
            Sphere([5.0 + 1.0e-12, 2, 3], 5.0 + 1.0e-12, name=1),
            "1 S 5.0000000000010001 2 3 5.0000000000010001",
            "1 S 5 2 3 5",
        ),
        (
            Cylinder([1, 5.0 + 1.0e-12, 3], [1, 0, 0], 5.0 + 1.0e-12, name=1),
            "1 C/X 5.0000000000010001 3 5.0000000000010001",
            "1 C/X 5 3 5",
        ),
        (
            Cone([5.0 + 1.0e-12, 2, 3], [1, 0, 0], 5.0 + 1.0e-12, name=1),
            "1 K/X 5.0000000000010001 2 3 5.0000000000010001",
            "1 K/X 5 2 3 5",
        ),
        (
            GQuadratic(
                np.diag([5.0 + 1.0e-12, 1, 1]),
                [5.0 + 1.0e-12, 0, 0],
                -(5.0 + 1.0e-12),
                name=1,
            ),
            "1 GQ 5.0000000000010001 1 1 0 0 0 5.0000000000010001 0 0 -5.0000000000010001",
            "1 GQ 5 1 1 0 0 0 5 0 0 -5",
        ),
        (
            Torus(
                [5.0 + 1.0e-12, 2, 3],
                [1, 0, 0],
                5.0 + 1.0e-12,
                5.0 + 1.0e-12,
                5.0 + 1.0e-12,
                name=1,
            ),
            "1 TX 5.0000000000010001 2 3 5.0000000000010001 5.0000000000010001 5.0000000000010001",
            "1 TX 5 2 3 5 5 5",
        ),
    ],
    ids=["sphere", "cylinder", "cone", "gquadratic", "torus"],
)
def test_surface_parameters_are_rounded_only_on_request(surface, exact, rounded):
    assert_mcnp_repr(surface.mcnp_repr(numeric_format=NumericFormat.exact()), exact)
    assert_mcnp_repr(surface.round().mcnp_repr(numeric_format=NumericFormat.exact()), rounded)


@pytest.mark.parametrize(
    "surface, answer",
    [
        (
            Sphere([1, 2, -0.0], 4, name=1),
            "1 S  1.0000000e+00  2.0000000e+00  0.0000000e+00  4.0000000e+00",
        ),
        (
            Cylinder([1, -0.0, 3], [1, 0, 0], 2, name=1),
            "1 C/X     0.000000     3.000000     2.000000",
        ),
        (
            Cone([-0.0, 0, 0], [1, 0, 0], 0.25, name=1),
            "1 KX  0.000000e+00  2.500000e-01",
        ),
        (
            GQuadratic(np.diag([1, 1, 1]), [-0.0, -0.0, -0.0], -1, name=1),
            (
                "1 GQ  1.000000000000000  1.000000000000000  1.000000000000000 "
                " 0.000000000000000  0.000000000000000  0.000000000000000 "
                " 0.000000000000000  0.000000000000000  0.000000000000000 "
                "-1.000000000000000"
            ),
        ),
        (
            Torus([-0.0, 0, 0], [1, 0, 0], 2, 1, 0.5, name=1),
            (
                "1 TX  0.0000000e+00  0.0000000e+00  0.0000000e+00 "
                " 2.0000000e+00  1.0000000e+00  5.0000000e-01"
            ),
        ),
    ],
    ids=["sphere", "cylinder", "cone", "gquadratic", "torus"],
)
def test_surface_mcnp_repr_normalizes_negative_zero(surface, answer):
    assert_mcnp_repr(surface.mcnp_repr(), answer)


def test_cylinder_with_tilted_axis_mcnp_repr():
    #  Non-axis-aligned cylinder is represented as a generic quadratic surface
    surface = Cylinder([1, 2, 3], [0.3, 0.4, 0.5], 2.0)
    assert_mcnp_repr(
        surface.mcnp_repr(),
        "None GQ  0.820000000000000  0.680000000000000  0.500000000000000 "
        "-0.480000000000000 -0.800000000000000 -0.600000000000000 "
        " 1.120000000000000  0.160000000000001 -0.800000000000000 "
        "-3.520000000000000",
    )


def test_cone_with_tilted_axis_mcnp_repr():
    #  Non-axis-aligned cone is represented as a generic quadratic surface
    surface = Cone([1, 2, 3], [0.3, 0.4, 0.5], 0.25)
    assert_mcnp_repr(
        surface.mcnp_repr(),
        "None GQ  0.775000000000000  0.600000000000000  0.375000000000000 "
        "-0.600000000000000 -1.000000000000000 -0.750000000000000 "
        " 1.899999999999999  1.199999999999999  0.499999999999999 "
        "-2.899999999999997",
    )


@pytest.mark.parametrize(
    "axis, answer",
    [
        (
            [0, 1, 0],
            (
                "None TY  0.0000000e+00  0.0000000e+00  0.0000000e+00 "
                " 2.0000000e+00  1.0000000e+00  5.0000000e-01"
            ),
        ),
        (
            [0, 0, 1],
            (
                "None TZ  0.0000000e+00  0.0000000e+00  0.0000000e+00 "
                " 2.0000000e+00  1.0000000e+00  5.0000000e-01"
            ),
        ),
        (
            [0.3, 0.4, 0.5],
            (
                "None  0.0000000e+00  0.0000000e+00  0.0000000e+00 "
                " 2.0000000e+00  1.0000000e+00  5.0000000e-01"
            ),
        ),  # non-axis-aligned: no dedicated kind token is emitted
    ],
    ids=["ty", "tz", "tilted"],
)
def test_torus_mcnp_repr_yz(axis, answer):
    surface = Torus([0, 0, 0], axis, 2.0, 1.0, 0.5)
    assert_mcnp_repr(surface.mcnp_repr(), answer)


def test_create_surface_unknown_kind_without_axis():
    with pytest.raises(ValueError, match="Cannot define axis"):
        create_surface("Q", 1.0)


def test_create_surface_error_points_on_different_sheets():
    #  Axis-symmetric surface specified with two points on different cone sheets
    with pytest.raises(ValueError, match="Points must belong to the one sheet"):
        create_surface("QZ", 1.0, 1.0, 2.0, -1.0)


@pytest.mark.parametrize(
    "params, answer",
    [
        ((1.0, 1.0, 1.0, 2.0), "None PZ  1.0000000e+00"),  # points with the same height -> plane
        ((1.0, 2.0, 3.0, 2.0), "None CZ     2.000000"),  # points with the same radius -> cylinder
        (
            (1.0, 2.0, 3.0, 4.0),
            "None KZ -1.000000e+00  1.000000e+00 1",
        ),  # points on the same cone sheet
    ],
    ids=["plane", "cylinder", "cone"],
)
def test_create_surface_by_points(params, answer):
    #  "QZ" is a stand-in for an axis-symmetric surface kind with no dedicated
    #  spec handler, which makes create_surface fall back to the by-points logic
    #  (see TODO "test and document the following code" in surface.py)
    assert create_surface("QZ", *params).mcnp_repr() == answer


@pytest.mark.parametrize(
    "factory, message",
    [
        (lambda: Sphere([0, 0, 0], -1.0), "Sphere radius must be positive"),
        (lambda: Sphere([0, 0, 0], 0.0), "Sphere radius must be positive"),
        (lambda: Cylinder([0, 0, 0], [1, 0, 0], -2.0), "Cylinder radius must be positive"),
        (lambda: Cylinder([0, 0, 0], [1, 0, 0], 0.0), "Cylinder radius must be positive"),
        (lambda: Cone([0, 0, 0], [1, 0, 0], 0.0, 1), "Cone angle tangent must be positive"),
        (lambda: Torus([0, 0, 0], [1, 0, 0], 2.0, 0.0, 1.0), "Torus minor radii must be positive"),
        (lambda: Torus([0, 0, 0], [1, 0, 0], 2.0, 1.0, -1.0), "Torus minor radii must be positive"),
    ],
    ids=[
        "sphere-negative-radius",
        "sphere-zero-radius",
        "cylinder-negative-radius",
        "cylinder-zero-radius",
        "cone-zero-tangent",
        "torus-zero-a",
        "torus-negative-b",
    ],
)
def test_surface_rejects_non_positive_geometric_parameters(factory, message):
    """Validation lives in the C++ surface constructors."""
    with pytest.raises(ValueError, match=message):
        factory()


@pytest.mark.parametrize(
    "kind, params, message",
    [
        ("SO", (-1.0,), "Sphere radius must be positive"),
        ("RCC", (0, 0, 0, 0, 0, 1, 0), "Cylinder radius must be positive"),
        ("KZ", (0, 0), "Cone angle tangent must be positive"),
        ("TX", (0, 0, 0, 2, 0, 0.5), "Torus minor radii must be positive"),
    ],
    ids=["sphere", "rcc", "cone", "torus"],
)
def test_create_surface_rejects_non_positive_geometric_parameters(kind, params, message):
    with pytest.raises(ValueError, match=message):
        create_surface(kind, *params)


_SURFACE_FACTORIES = [
    lambda **options: Plane([1, 0, 0], 0.5, **options),
    lambda **options: Sphere([0, 0, 0], 1.0, **options),
    lambda **options: Cylinder([0, 0, 0], [0, 0, 1], 2.0, **options),
    lambda **options: Cone([0, 0, 0], [0, 0, 1], 0.25, **options),
    lambda **options: GQuadratic([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 1], 1.0, **options),
    lambda **options: Torus([0, 0, 0], [0, 0, 1], 2.0, 1.0, 0.5, **options),
    lambda **options: RCC([0, 0, 0], [2, 0, 0], 1.0, **options),
    lambda **options: BOX([-1, -1, -1], [2, 0, 0], [0, 2, 0], [0, 0, 2], **options),
]
_SURFACE_FACTORY_IDS = ["plane", "sphere", "cylinder", "cone", "gq", "torus", "rcc", "box"]


@pytest.mark.parametrize("factory", _SURFACE_FACTORIES, ids=_SURFACE_FACTORY_IDS)
def test_surface_hash_eq_contract(factory):
    first = factory()
    second = factory()
    assert first == second
    assert hash(first) == hash(second)

    transformed = factory(transform=_tr_1)
    same_transformed = factory(transform=_tr_1)
    assert transformed == same_transformed
    assert hash(transformed) == hash(same_transformed)
    assert first != transformed
    assert (first == transformed) is False

    delayed = factory()
    delayed.transformation = _tr_1
    assert delayed == transformed
    assert hash(delayed) == hash(transformed)


@pytest.mark.parametrize("factory", _SURFACE_FACTORIES, ids=_SURFACE_FACTORY_IDS)
def test_surface_hash_ignores_metadata(factory):
    plain = factory()
    named = factory(name=7, modifier="*")
    assert plain == named
    assert hash(plain) == hash(named)


@pytest.mark.parametrize("factory", _SURFACE_FACTORIES, ids=_SURFACE_FACTORY_IDS)
def test_surface_identity_transformation_matches_none(factory):
    plain = factory()
    identity = factory(transform=Transformation())
    assert plain == identity
    assert hash(plain) == hash(identity)


@pytest.mark.parametrize("factory", _SURFACE_FACTORIES, ids=_SURFACE_FACTORY_IDS)
def test_surface_eq_non_surface(factory):
    surface = factory()
    other = object()
    assert (surface == other) is False
    assert (surface != other) is True


@pytest.mark.parametrize("factory", _SURFACE_FACTORIES, ids=_SURFACE_FACTORY_IDS)
def test_surface_hash_eq_pickle_round_trip(factory, transform):
    surface = factory(transform=transform)
    restored = pass_through_pickle(surface)
    assert restored == surface
    assert hash(restored) == hash(surface)


def test_surface_transformation_identity_flag_affects_hash_eq():
    near_identity = Transformation(rotation=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0 + 2e-16])
    plain = Plane([1.0, 0.0, 0.0], 0.5)
    transformed = Plane([1.0, 0.0, 0.0], 0.5, transform=near_identity)
    assert np.array_equal(transformed.transformation._u, np.eye(3))
    assert not near_identity._identity
    assert transformed != plain
    assert (transformed == plain) is False
    assert hash(transformed) != hash(plain)


def test_surface_zero_sign_does_not_affect_hash_eq():
    positive = Plane([1.0, 0.0, 0.0], 0.0)
    negative = Plane([1.0, 0.0, 0.0], -0.0)
    assert positive == negative
    assert hash(positive) == hash(negative)


def test_macrobody_children_participate_in_equality():
    rcc = RCC([0, 0, 0], [2, 0, 0], 1.0)
    rcc_other_radius = RCC([0, 0, 0], [2, 0, 0], 1.5)
    assert rcc != rcc_other_radius
    assert (rcc == rcc_other_radius) is False

    box = BOX([-1, -1, -1], [2, 0, 0], [0, 2, 0], [0, 0, 2])
    box_other_size = BOX([-1, -1, -1], [3, 0, 0], [0, 2, 0], [0, 0, 2])
    assert box != box_other_size


@pytest.mark.parametrize(
    "factory",
    [
        lambda: RCC([0, 0, 0], [2, 0, 0], 1.0),
        lambda: BOX([-1, -1, -1], [2, 0, 0], [0, 2, 0], [0, 0, 2]),
    ],
    ids=["rcc", "box"],
)
def test_macrobody_accepts_legacy_pickle_state_with_hash(factory):
    surface = factory()
    args, surf_state = surface.__getstate__()
    restored = type(surface).__new__(type(surface))
    restored.__setstate__((args, 123456789, surf_state))
    assert restored == surface
    assert hash(restored) == hash(surface)
