"""Сравнение двух файлов бенчмарков pytest-benchmark.

Использование:
    python scripts/compare_benchmarks.py \
        --baseline baseline.json \
        --current current.json \
        --output report.md \
        --threshold 15
"""

from __future__ import annotations

from typing import Any, cast

import argparse
import json
import sys

from pathlib import Path


def load(path: str) -> tuple[dict[Any, Any], Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {b["fullname"]: b["stats"] for b in data.get("benchmarks", [])}, data


def fmt_time(seconds: float) -> str:
    """Человекочитаемое время: ns / us / ms / s."""
    for unit, factor in (("s", 1.0), ("ms", 1e-3), ("us", 1e-6), ("ns", 1e-9)):
        if seconds >= factor:
            return f"{seconds / cast('float', factor):.3f} {unit}"
    return f"{seconds * 1e9:.1f} ns"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--current", required=True)
    parser.add_argument("--output", help="путь к Markdown-отчёту")
    parser.add_argument(
        "--threshold",
        type=float,
        default=15.0,
        help="порог значимой дельты, %% (по умолчанию 15)",
    )
    args = parser.parse_args()

    baseline, base_meta = load(args.baseline)
    current, cur_meta = load(args.current)

    commit = (cur_meta.get("commit_info") or {}).get("id", "unknown")
    base_commit = (base_meta.get("commit_info") or {}).get("id", "unknown")

    rows, regressions, improvements = [], [], []

    for name, cur in current.items():
        base: dict[str, float] | None = baseline.get(name)
        curr_mean: float = cur["mean"]
        if base is None:
            rows.append((name, "—", fmt_time(curr_mean), "—", "new"))
            continue
        base_mean = base["mean"]
        delta_pct = (curr_mean - base_mean) / base_mean * 100.0
        ratio = curr_mean / base_mean if base_mean else float("inf")
        rows.append(
            (
                name,
                fmt_time(base_mean),
                fmt_time(curr_mean),
                f"{delta_pct:+.1f}%",
                f"x{ratio:.2f}",
            )
        )
        if delta_pct > args.threshold:
            regressions.append((name, delta_pct))
        elif delta_pct < -args.threshold:
            improvements.append((name, delta_pct))

    lines = [
        "# Benchmark comparison",
        "",
        f"* baseline: `{base_commit}` ({args.baseline})",
        f"* current:  `{commit}` ({args.current})",
        f"* threshold: ±{args.threshold}%",
        "",
        "| Benchmark | baseline | current | Δ | ratio |",
        "|---|---|---|---|---|",
    ]
    lines += ["| `" + " | ".join(r) + "` |" for r in rows]

    if regressions:
        lines += ["", "## ⚠️ Regressions"]
        lines += [f"- `{n}`: **{d:+.1f}%**" for n, d in regressions]
    if improvements:
        lines += ["", "## ✅ Improvements"]
        lines += [f"- `{n}`: {d:+.1f}%" for n, d in improvements]

    report = "\n".join(lines) + "\n"

    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(report, encoding="utf-8")
        print(f"Report written to {args.output}")
    print(report)

    # код возврата: 1 — есть регрессии (удобно для	fail-fast в CI)
    return 1 if regressions else 0


if __name__ == "__main__":
    sys.exit(main())
