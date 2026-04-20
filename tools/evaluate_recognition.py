#!/usr/bin/env python3

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from python.thumbnail_classifier import ThumbnailFeatures, classify_features


FEATURE_COLUMNS = (
    "area",
    "elongation",
    "width_ratio",
    "solidity",
    "fragment_count",
    "liquid_fraction",
    "roughness",
    "sharpness",
)


def _features_from_row(row: dict[str, str]) -> ThumbnailFeatures:
    return ThumbnailFeatures(
        area=int(row["area"]),
        elongation=int(row["elongation"]),
        width_ratio=int(row["width_ratio"]),
        solidity=int(row["solidity"]),
        fragment_count=int(row["fragment_count"]),
        liquid_fraction=int(row["liquid_fraction"]),
        roughness=int(row["roughness"]),
        sharpness=int(row["sharpness"]),
    )


def evaluate(path: Path) -> int:
    total = 0
    correct = 0
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    misses: list[str] = []

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = {"label", *FEATURE_COLUMNS} - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"Missing columns in {path}: {', '.join(sorted(missing))}")

        for row in reader:
            expected = row["label"].strip()
            result = classify_features(_features_from_row(row))
            predicted = result.recognition
            total += 1
            confusion[expected][predicted] += 1
            if predicted == expected:
                correct += 1
            else:
                misses.append(
                    f"event={row.get('event_id', '?')} expected={expected} "
                    f"predicted={predicted} class={result.bristol_class} confidence={result.confidence}"
                )

    accuracy = (correct / total) if total else 0.0
    print(f"rows={total} correct={correct} accuracy={accuracy:.1%}")
    print()
    print("confusion:")
    for expected in sorted(confusion):
        cells = ", ".join(f"{predicted}:{count}" for predicted, count in sorted(confusion[expected].items()))
        print(f"  {expected}: {cells}")

    if misses:
        print()
        print("misses:")
        for miss in misses:
            print(f"  {miss}")

    return 0 if not misses else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate stool recognition rules against a labeled feature CSV.")
    parser.add_argument("labels_csv", type=Path, help="CSV with label and feature columns")
    args = parser.parse_args()
    return evaluate(args.labels_csv)


if __name__ == "__main__":
    raise SystemExit(main())
