"""Check regression against baseline taking noise into account.

Логика: регрессия засчитывается, только если текущая медиана хуже
базовой за пределами порога И выйдет за base_median + k * base_stddev.
Это отсекает ложные срабатывания на шумных раннерах.

Использование:
    python scripts/check_regressions.py \
        --baseline baseline.json --current current.json \
        --threshold 20 --sigma 3
"""

from __future__ import annotations

import argparse
import json
import sys

from pathlib import Path


def load(path: str) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {b["fullname"]: b["stats"] for b in data.get("benchmarks", [])}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--current", required=True)
    parser.add_argument(
        "--threshold",
        type=float,
        default=20.0,
        help="максимально допустимое замедление медианы, %%",
    )
    parser.add_argument(
        "--sigma",
        type=float,
        default=3.0,
        help="сколько стандартных отклонений baseline считать нормой шума",
    )
    args = parser.parse_args()

    baseline = load(args.baseline)
    current = load(args.current)

    failures = []

    for name, cur in current.items():
        base = baseline.get(name)
        if base is None:
            print(f"SKIP  {name}: no baseline (new benchmark)")
            continue

        base_med, base_std = base["median"], base.get("stddev", 0.0)
        cur_med = cur["median"]

        delta_pct = (cur_med - base_med) / base_med * 100.0 if base_med else 0.0
        sigma_limit = base_med + args.sigma * base_std

        if delta_pct > args.threshold and cur_med > sigma_limit:
            failures.append((name, delta_pct, cur_med, sigma_limit))
            print(f"FAIL  {name}: {delta_pct:+.1f}% ({cur_med:.6g} > {sigma_limit:.6g})")
        else:
            print(f"OK    {name}: {delta_pct:+.1f}%")

    if failures:
        print(f"\n{len(failures)} regression(s) detected")
        return 1

    print("\nNo regressions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
