# Benchmark comparison

* baseline: `a18d7090e8d07ad0d54716d70617b43fad083da9` (.cache/benchmarks/baseline.json)
* current:  `1c96bdcd767e9eb62e5cfdb04558eb69dc2f2a35` (.cache/benchmarks/current.json)
* threshold: ±15.0%

| Benchmark | baseline | current | Δ | ratio |
|---|---|---|---|---|
| `benchmarks/test_mcnp_reading.py::test_mcnp_reading | 11.353 s | 5.339 s | -53.0% | x0.47` |
| `benchmarks/test_shape.py::test_bounding_box[137-cell0] | 345.744 ms | 349.629 ms | +1.1% | x1.01` |
| `benchmarks/test_shape.py::test_bounding_box[146-cell1] | 1.136 s | 1.156 s | +1.8% | x1.02` |
| `benchmarks/test_shape.py::test_bounding_box[146-cell2] | 1.156 s | 1.175 s | +1.6% | x1.02` |
| `benchmarks/test_shape.py::test_bounding_box[159-cell3] | 1.505 s | 1.520 s | +0.9% | x1.01` |
| `benchmarks/test_shape.py::test_bounding_box[194-cell4] | 3.951 s | 4.028 s | +1.9% | x1.02` |
| `benchmarks/test_shape.py::test_bounding_box[226-cell5] | 4.894 s | 4.924 s | +0.6% | x1.01` |
| `benchmarks/test_shape.py::test_bounding_box[227-cell6] | 1.467 s | 1.486 s | +1.3% | x1.01` |
| `benchmarks/test_shape.py::test_bounding_box[470-cell7] | 3.196 s | 3.216 s | +0.6% | x1.01` |
| `benchmarks/test_shape.py::test_bounding_box[482-cell8] | 3.364 s | 3.398 s | +1.0% | x1.01` |
| `benchmarks/test_shape.py::test_bounding_box[503-cell9] | 3.457 s | 3.493 s | +1.1% | x1.01` |
| `benchmarks/test_shape.py::test_universe_bounding_box | 49.100 s | 48.418 s | -1.4% | x0.99` |
| `benchmarks/test_shape.py::test_cell_volume[137-cell0] | 333.612 ms | 319.084 ms | -4.4% | x0.96` |
| `benchmarks/test_shape.py::test_cell_volume[146-cell1] | 2.107 s | 2.037 s | -3.3% | x0.97` |
| `benchmarks/test_shape.py::test_cell_volume[146-cell2] | 2.090 s | 2.106 s | +0.8% | x1.01` |
| `benchmarks/test_shape.py::test_cell_volume[159-cell3] | 1.254 s | 1.266 s | +1.0% | x1.01` |
| `benchmarks/test_shape.py::test_cell_volume[194-cell4] | 7.738 s | 7.812 s | +1.0% | x1.01` |
| `benchmarks/test_shape.py::test_cell_volume[226-cell5] | 9.021 s | 9.118 s | +1.1% | x1.01` |
| `benchmarks/test_shape.py::test_cell_volume[227-cell6] | 4.799 s | 5.120 s | +6.7% | x1.07` |
| `benchmarks/test_shape.py::test_cell_volume[470-cell7] | 12.307 s | 13.101 s | +6.4% | x1.06` |
| `benchmarks/test_shape.py::test_cell_volume[482-cell8] | 8.467 s | 8.965 s | +5.9% | x1.06` |
| `benchmarks/test_shape.py::test_cell_volume[503-cell9] | 9.675 s | 10.304 s | +6.5% | x1.07` |

## ✅ Improvements
- `benchmarks/test_mcnp_reading.py::test_mcnp_reading`: -53.0%
