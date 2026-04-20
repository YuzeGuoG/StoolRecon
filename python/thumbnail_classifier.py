from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


@dataclass
class ThumbnailFeatures:
    area: int
    elongation: int
    width_ratio: int
    solidity: int
    fragment_count: int
    liquid_fraction: int
    roughness: int
    sharpness: int


@dataclass
class ClassificationResult:
    bristol_class: int
    confidence: int
    valid: bool
    features: ThumbnailFeatures
    recognition: str = "unknown"


class StoolRecognition(str, Enum):
    UNKNOWN = "unknown"
    HARD_FRAGMENTED = "hard_fragmented"
    HARD_LUMPY = "hard_lumpy"
    FORMED = "formed"
    SOFT = "soft"
    LOOSE = "loose"
    WATERY = "watery"


@dataclass(frozen=True)
class FeatureThresholds:
    min_area: int = 25
    max_area: int = 850
    min_sharpness: int = 60
    watery_liquid: int = 620
    loose_liquid: int = 430
    fragmented_count: int = 5
    pellet_count: int = 4
    long_elongation: int = 250
    medium_elongation: int = 185
    high_solidity: int = 680
    low_solidity: int = 420
    high_roughness: int = 260
    low_roughness: int = 150
    wide_width: int = 260
    narrow_width: int = 130


DEFAULT_THRESHOLDS = FeatureThresholds()


def _bounded_confidence(value: int) -> int:
    return max(0, min(99, value))


def _safe_div(numerator: int, denominator: int) -> int:
    return numerator // max(1, denominator)


def _estimate_fragments(pixels: bytes, width: int, height: int, threshold: int) -> int:
    grid_w = 8
    grid_h = 8
    cell_w = max(1, width // grid_w)
    cell_h = max(1, height // grid_h)

    occupied = [[False for _ in range(grid_w)] for _ in range(grid_h)]
    visited = [[False for _ in range(grid_w)] for _ in range(grid_h)]

    for gy in range(grid_h):
        for gx in range(grid_w):
            dark_pixels = 0
            start_y = gy * cell_h
            end_y = min(height, start_y + cell_h)
            start_x = gx * cell_w
            end_x = min(width, start_x + cell_w)
            for y in range(start_y, end_y):
                row_start = y * width
                for x in range(start_x, end_x):
                    if pixels[row_start + x] < threshold:
                        dark_pixels += 1
            cell_area = max(1, (end_x - start_x) * (end_y - start_y))
            occupied[gy][gx] = dark_pixels >= max(1, cell_area // 6)

    components = 0
    offsets = ((1, 0), (-1, 0), (0, 1), (0, -1))
    for gy in range(grid_h):
        for gx in range(grid_w):
            if visited[gy][gx] or not occupied[gy][gx]:
                continue
            components += 1
            queue = [(gx, gy)]
            visited[gy][gx] = True
            while queue:
                current_x, current_y = queue.pop(0)
                for dx, dy in offsets:
                    next_x = current_x + dx
                    next_y = current_y + dy
                    if next_x < 0 or next_y < 0 or next_x >= grid_w or next_y >= grid_h:
                        continue
                    if visited[next_y][next_x] or not occupied[next_y][next_x]:
                        continue
                    visited[next_y][next_x] = True
                    queue.append((next_x, next_y))

    return min(9, components)


def extract_features(pixels: bytes, width: int, height: int) -> ThumbnailFeatures | None:
    if width <= 1 or height <= 1 or len(pixels) != width * height:
        return None

    pixel_count = width * height
    intensity_sum = sum(pixels)
    mean_intensity = intensity_sum // pixel_count
    threshold = mean_intensity - 18 if mean_intensity > 24 else mean_intensity

    gradient = 0
    dark_pixels = 0
    edge_pixels = 0
    pooled_pixels = 0
    min_x = width
    min_y = height
    max_x = -1
    max_y = -1

    for y in range(height - 1):
        row_start = y * width
        next_row = (y + 1) * width
        for x in range(width - 1):
            pixel = pixels[row_start + x]
            right = pixels[row_start + x + 1]
            down = pixels[next_row + x]
            local_gradient = abs(pixel - right) + abs(pixel - down)
            gradient += local_gradient

            if pixel >= threshold:
                continue

            dark_pixels += 1
            min_x = min(min_x, x)
            max_x = max(max_x, x)
            min_y = min(min_y, y)
            max_y = max(max_y, y)
            if local_gradient > 30:
                edge_pixels += 1
            if y > (height * 2) // 3 and local_gradient < 18:
                pooled_pixels += 1

    if dark_pixels < 20 or max_x <= min_x or max_y <= min_y:
        return None

    bbox_width = max_x - min_x + 1
    bbox_height = max_y - min_y + 1
    bbox_area = bbox_width * bbox_height
    long_axis = max(bbox_width, bbox_height)
    short_axis = max(1, min(bbox_width, bbox_height))
    fragment_count = _estimate_fragments(pixels, width, height, threshold)

    return ThumbnailFeatures(
        area=_safe_div(dark_pixels * 1000, pixel_count),
        elongation=_safe_div(long_axis * 100, short_axis),
        width_ratio=_safe_div(bbox_width * 1000, width),
        solidity=_safe_div(dark_pixels * 1000, bbox_area),
        fragment_count=fragment_count,
        liquid_fraction=_safe_div(pooled_pixels * 1000, dark_pixels),
        roughness=_safe_div(edge_pixels * 1000, dark_pixels),
        sharpness=_safe_div(gradient, max(1, pixel_count // 12)),
    )


def classify_features(
    features: ThumbnailFeatures,
    thresholds: FeatureThresholds = DEFAULT_THRESHOLDS,
) -> ClassificationResult:
    if (
        features.area < thresholds.min_area
        or features.area > thresholds.max_area
        or features.sharpness < thresholds.min_sharpness
    ):
        return ClassificationResult(0, 30, False, features, StoolRecognition.UNKNOWN.value)

    if features.liquid_fraction >= thresholds.watery_liquid:
        return ClassificationResult(
            7,
            _bounded_confidence(75 + (features.liquid_fraction - thresholds.watery_liquid) // 8),
            True,
            features,
            StoolRecognition.WATERY.value,
        )

    if features.liquid_fraction >= thresholds.loose_liquid:
        return ClassificationResult(
            6,
            _bounded_confidence(70 + features.fragment_count * 2),
            True,
            features,
            StoolRecognition.LOOSE.value,
        )

    if features.fragment_count >= thresholds.fragmented_count and features.solidity >= thresholds.low_solidity:
        return ClassificationResult(
            5,
            _bounded_confidence(68 + features.fragment_count * 3),
            True,
            features,
            StoolRecognition.SOFT.value,
        )

    if (
        features.fragment_count >= thresholds.pellet_count
        and features.solidity < thresholds.low_solidity
        and features.elongation < thresholds.medium_elongation
    ):
        return ClassificationResult(
            1,
            _bounded_confidence(72 + (thresholds.low_solidity - features.solidity) // 10),
            True,
            features,
            StoolRecognition.HARD_FRAGMENTED.value,
        )

    if features.elongation >= thresholds.long_elongation and features.roughness >= thresholds.high_roughness:
        return ClassificationResult(
            2,
            _bounded_confidence(67 + (features.elongation - thresholds.long_elongation) // 6),
            True,
            features,
            StoolRecognition.HARD_LUMPY.value,
        )

    if (
        features.solidity >= thresholds.high_solidity
        and features.roughness <= thresholds.low_roughness
        and features.width_ratio >= thresholds.wide_width
    ):
        return ClassificationResult(
            4,
            _bounded_confidence(74 + (features.solidity - thresholds.high_solidity) // 10),
            True,
            features,
            StoolRecognition.FORMED.value,
        )

    if (
        features.solidity >= thresholds.low_solidity
        and features.elongation >= thresholds.medium_elongation
        and features.roughness >= thresholds.low_roughness
    ):
        return ClassificationResult(
            3,
            _bounded_confidence(63 + (features.solidity - thresholds.low_solidity) // 12),
            True,
            features,
            StoolRecognition.FORMED.value,
        )

    if features.fragment_count >= 3 or features.width_ratio <= thresholds.narrow_width:
        return ClassificationResult(5, 58, True, features, StoolRecognition.SOFT.value)

    return ClassificationResult(0, 40, False, features, StoolRecognition.UNKNOWN.value)


def classify_thumbnail(pixels: bytes, width: int, height: int) -> ClassificationResult:
    features = extract_features(pixels, width, height)
    if features is None:
        return ClassificationResult(
            bristol_class=0,
            confidence=20,
            valid=False,
            features=ThumbnailFeatures(0, 0, 0, 0, 0, 0, 0, 0),
            recognition=StoolRecognition.UNKNOWN.value,
        )

    return classify_features(features)
