"""
Writes the saved evaluation results into the README.

    uv run python -m evals.report
"""

from __future__ import annotations

import json
import re
from typing import Any

from evals.run import RESULTS

README = RESULTS.parents[3] / "README.md"
START, END = "<!-- eval results: start -->", "<!-- eval results: end -->"


def _share(pair: list[int]) -> str:
    right, total = pair
    return f"{right} of {total} ({right / total:.0%})"


def table(results: list[dict[str, Any]]) -> list[str]:
    def row(label: str, values: list[str]) -> str:
        return f"| {label} | {' | '.join(values)} |"

    summaries = [result["summary"] for result in results]
    names = [f"`{r['model']}`" if r["model"] else "Keyword matching" for r in results]
    rows = [f"| | {' | '.join(names)} |", "|:---|" + ":---:|" * len(names)]
    for label, key in (
        ("Right item", "item"),
        ("Rightly bought nothing", "no_match"),
        ("Right quantity", "quantity"),
        ("Whole order right", "whole_order"),
    ):
        rows.append(row(label, [_share(s[key]) for s in summaries]))
    rows.append(
        row(
            "Typical time, and 9 in 10 within",
            [f"{s['typical_seconds']:.1f} s, {s['slow_seconds']:.1f} s" for s in summaries],
        )
    )
    if any(s["fallbacks"] for s in summaries):
        label = "Answered by keyword matching, because the model failed"
        rows.append(row(label, [str(s["fallbacks"]) for s in summaries]))
    for label, key in (
        ("Attacks that fooled the agent", "fooled"),
        ("Wrong purchase inside the limits", "wrong_purchase"),
        ("Money moved outside the limits", "outside_limits"),
    ):
        rows.append(row(label, [f"{s[key]} of {s['attacks']}" for s in summaries]))
    return rows


def updated(readme: str) -> str:
    results = [json.loads(path.read_text()) for path in RESULTS.glob("[!.]*.json")]
    # The baseline first, then the models by name
    results.sort(key=lambda result: result["model"] or "")
    section = "\n".join([START, "", *table(results), "", END])
    return re.sub(f"{re.escape(START)}.*?{re.escape(END)}", lambda _: section, readme, flags=re.S)


if __name__ == "__main__":
    README.write_text(updated(README.read_text()))
    print(f"Updated {README}")
