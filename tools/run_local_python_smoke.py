#!/usr/bin/env python3

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from python.thumbnail_classifier import ThumbnailFeatures, classify_features


def main() -> int:
    demo = ThumbnailFeatures(
        area=320,
        elongation=205,
        width_ratio=290,
        solidity=710,
        fragment_count=1,
        liquid_fraction=150,
        roughness=120,
        sharpness=190,
    )
    result = classify_features(demo)
    print(
        f"class={result.bristol_class} confidence={result.confidence} "
        f"valid={int(result.valid)} features={result.features}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
