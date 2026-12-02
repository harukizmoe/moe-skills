#!/usr/bin/env python3
"""Measure a portrait retouch against the original.

The gate checks invariants that hold in any editor: skin texture was not
erased locally or globally, high-frequency structure was not replaced, clipping
did not get worse in luminance or in the worst channel, hue did not invert,
the low layer did not flatten, global luminance stayed inside the retouch
budget, and the file shows some measurable edit. It is a guardrail, not a taste
judge. A pass means the edit is plausible and non-destructive, not that it
looks good.

Usage:
    measure.py analyze IMAGE [--region X,Y,W,H] [--json]
    measure.py compare ORIGINAL EDITED [--region X,Y,W,H] [--orig-crop X,Y,W,H]
                           [--json] [options]

The region should be a skin patch (cheek, forehead, neck) when the question is
skin-specific. Without a region the whole frame is measured, which is the right
choice for a global grade or a full-image sanity check.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Optional

try:
    import numpy as np
except ImportError:  # pragma: no cover - exercised only on a broken install
    print("measure.py needs NumPy: python3 -m pip install numpy", file=sys.stderr)
    raise SystemExit(2)

try:
    from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError
except ImportError:  # pragma: no cover - exercised only on a broken install
    print("measure.py needs Pillow: python3 -m pip install Pillow", file=sys.stderr)
    raise SystemExit(2)

try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:  # Pillow < 9
    RESAMPLE = Image.LANCZOS

MAX_SIDE = 1024
CORR_SIDE = 256
TEXTURE_RADIUS = 1.0
BLOTCH_RADIUS = 6.0
BLOTCH_BASE_RADIUS = 18.0
LOW_DIFF_RADIUS = 8.0
MIN_REGION_SIDE = 8
TILE_SIDE = 64
TILE_TEXTURE_FLOOR = 0.5
TILE_MIN_TEXTURE = 2.0
HUE_MIN_SATURATION = 38
HUE_MIN_PIXEL_FRACTION = 0.02

DEFAULTS = {
    "texture_floor": 0.75,
    "structure_floor": 0.50,
    "max_luma_shift": 0.12,
    "max_highlight_increase": 0.005,
    "max_shadow_increase": 0.01,
    "min_low_diff": 3.0,
    "min_blotch_reduction": 0.01,
    "min_warmth_shift": 0.003,
    "max_blotch_increase": 0.15,
    "max_blotch_reduction": 0.65,
    "max_channel_highlight_increase": 0.01,
    "max_channel_shadow_increase": 0.01,
    "max_hue_shift": 20.0,
    "max_bad_tile_fraction": 0.05,
    "min_hue_shift": 1.0,
}


class MeasureError(Exception):
    """A problem with the inputs, reported without a traceback."""


def load_rgb(path: Path) -> Image.Image:
    try:
        with Image.open(path) as source:
            source.load()
            image = ImageOps.exif_transpose(source)
            if image.mode in ("I;16", "I;16B", "I;16L", "I;16N"):
                array = np.asarray(image, dtype=np.float64) / 257.0
                image = Image.fromarray(np.uint8(np.clip(array, 0, 255))).convert("RGB")
            elif image.mode == "I":
                array = np.asarray(image, dtype=np.float64)
                if array.size and array.max() > 255:
                    array = array / 257.0
                image = Image.fromarray(np.uint8(np.clip(array, 0, 255))).convert("RGB")
            elif image.mode == "F":
                array = np.asarray(image, dtype=np.float64)
                if array.size and array.max() <= 1.5:
                    array = array * 255.0
                image = Image.fromarray(np.uint8(np.clip(array, 0, 255))).convert("RGB")
            else:
                image = image.convert("RGB")
    except FileNotFoundError as exc:
        raise MeasureError(f"file not found: {path}") from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise MeasureError(f"cannot read image {path}: {exc}") from exc
    if image.width < 8 or image.height < 8:
        raise MeasureError(f"image is too small to measure: {image.size}")
    return image


def parse_region(value: Optional[str], size: tuple[int, int]) -> Optional[tuple[int, int, int, int]]:
    if value is None:
        return None
    parts = value.replace(" ", "").split(",")
    if len(parts) != 4:
        raise MeasureError("--region must be X,Y,W,H")
    try:
        x, y, w, h = (int(part) for part in parts)
    except ValueError as exc:
        raise MeasureError("--region must contain four integers") from exc
    if w <= 0 or h <= 0:
        raise MeasureError("--region width and height must be positive")
    if w < MIN_REGION_SIDE or h < MIN_REGION_SIDE:
        raise MeasureError(
            f"--region must be at least {MIN_REGION_SIDE}x{MIN_REGION_SIDE} pixels to measure"
        )
    if x < 0 or y < 0 or x + w > size[0] or y + h > size[1]:
        raise MeasureError(f"--region {x},{y},{w},{h} is outside the image {size[0]}x{size[1]}")
    return x, y, w, h


def crop_region(image: Image.Image, region: Optional[tuple[int, int, int, int]]) -> Image.Image:
    if region is None:
        return image
    x, y, w, h = region
    return image.crop((x, y, x + w, y + h))


def shrink(image: Image.Image, longest: int) -> Image.Image:
    if max(image.size) <= longest:
        return image.copy()
    copy = image.copy()
    copy.thumbnail((longest, longest), RESAMPLE)
    return copy


def percentile(histogram: list[int], fraction: float) -> int:
    total = sum(histogram)
    if total == 0:
        return 0
    target = total * fraction
    running = 0
    for value, count in enumerate(histogram):
        running += count
        if running >= target:
            return value
    return len(histogram) - 1


def histogram_stats(histogram: list[int]) -> dict[str, float]:
    total = sum(histogram)
    if total == 0:
        return {"mean": 0.0, "p99": 0.0, "max": 0.0}
    mean = sum(value * count for value, count in enumerate(histogram)) / total
    return {
        "mean": mean,
        "p99": float(percentile(histogram, 0.99)),
        "max": float(max(value for value, count in enumerate(histogram) if count)),
    }


def texture_energy(image: Image.Image) -> float:
    gray = image.convert("L")
    high = ImageChops.difference(gray, gray.filter(ImageFilter.GaussianBlur(TEXTURE_RADIUS)))
    histogram = high.histogram()
    total = sum(histogram)
    if total == 0:
        return 0.0
    return math.sqrt(sum(value * value * count for value, count in enumerate(histogram)) / total)


def blotch_energy(image: Image.Image) -> float:
    """Mid-scale tone variation, the thing frequency separation is meant to calm."""
    gray = image.convert("L")
    low = gray.filter(ImageFilter.GaussianBlur(BLOTCH_RADIUS))
    base = gray.filter(ImageFilter.GaussianBlur(BLOTCH_BASE_RADIUS))
    difference = ImageChops.difference(low, base).histogram()
    total = sum(difference)
    if total == 0:
        return 0.0
    return math.sqrt(sum(value * value * count for value, count in enumerate(difference)) / total)


def channel_clipping(image: Image.Image) -> tuple[float, float]:
    """Worst-channel highlight and shadow clipping, not just luminance."""
    rgb = image.convert("RGB")
    total = rgb.width * rgb.height
    if total == 0:
        return 0.0, 0.0
    highlight = 0.0
    shadow = 0.0
    for channel in rgb.split():
        histogram = channel.histogram()
        highlight = max(highlight, sum(histogram[250:]) / total)
        shadow = max(shadow, sum(histogram[:6]) / total)
    return highlight, shadow


def hue_angle(image: Image.Image) -> Optional[float]:
    """Circular mean hue of the saturated pixels, or None when there are too few."""
    hsv = np.asarray(image.convert("HSV"), dtype=np.float64)
    if hsv.size == 0:
        return None
    mask = hsv[..., 1] >= HUE_MIN_SATURATION
    if int(mask.sum()) < HUE_MIN_PIXEL_FRACTION * mask.size:
        return None
    angle = hsv[..., 0][mask] * (2.0 * math.pi / 255.0)
    return math.degrees(math.atan2(float(np.sin(angle).mean()), float(np.cos(angle).mean())))


def hue_shift_degrees(original: Image.Image, edited: Image.Image) -> Optional[float]:
    before = hue_angle(original)
    after = hue_angle(edited)
    if before is None or after is None:
        return None
    delta = abs(after - before) % 360.0
    return min(delta, 360.0 - delta)


def tile_texture_fraction(original: Image.Image, edited: Image.Image) -> tuple[float, int]:
    """Fraction of textured tiles whose local texture fell below the floor."""
    if original.size != edited.size:
        return 0.0, 0
    bad = 0
    total = 0
    for top in range(0, original.height, TILE_SIDE):
        for left in range(0, original.width, TILE_SIDE):
            box = (
                left,
                top,
                min(left + TILE_SIDE, original.width),
                min(top + TILE_SIDE, original.height),
            )
            before = texture_energy(original.crop(box))
            if before < TILE_MIN_TEXTURE:
                continue
            total += 1
            after = texture_energy(edited.crop(box))
            if after / before < TILE_TEXTURE_FLOOR:
                bad += 1
    return (bad / total if total else 0.0), total


def metrics(image: Image.Image) -> dict[str, float]:
    rgb = image.convert("RGB")
    gray = rgb.convert("L")
    histogram = gray.histogram()
    total = sum(histogram)
    channel_means = ImageStat.Stat(rgb).mean
    saturation = ImageStat.Stat(rgb.convert("HSV").getchannel("S")).mean[0] / 255.0
    channel_highlight, channel_shadow = channel_clipping(rgb)
    return {
        "width": float(image.width),
        "height": float(image.height),
        "mean_luminance": round(sum(value * count for value, count in enumerate(histogram)) / max(1, total), 3),
        "p05": float(percentile(histogram, 0.05)),
        "median": float(percentile(histogram, 0.50)),
        "p95": float(percentile(histogram, 0.95)),
        "tonal_range": float(percentile(histogram, 0.95) - percentile(histogram, 0.05)),
        "highlight_fraction": round(sum(histogram[250:]) / max(1, total), 6),
        "shadow_fraction": round(sum(histogram[:6]) / max(1, total), 6),
        "channel_highlight_fraction": round(channel_highlight, 6),
        "channel_shadow_fraction": round(channel_shadow, 6),
        "texture_energy": round(texture_energy(rgb), 4),
        "blotch_energy": round(blotch_energy(rgb), 4),
        "mean_saturation": round(saturation, 6),
        "warmth": round((channel_means[0] - channel_means[2]) / 255.0, 6),
    }


def texture_correlation(original: Image.Image, edited: Image.Image) -> Optional[float]:
    left = shrink(original, CORR_SIDE).convert("L")
    right = shrink(edited, CORR_SIDE).convert("L")
    left_high = ImageChops.difference(left, left.filter(ImageFilter.GaussianBlur(TEXTURE_RADIUS)))
    right_high = ImageChops.difference(right, right.filter(ImageFilter.GaussianBlur(TEXTURE_RADIUS)))
    a = left_high.tobytes()
    b = right_high.tobytes()
    count = min(len(a), len(b))
    if count == 0:
        return None
    mean_a = sum(a[:count]) / count
    mean_b = sum(b[:count]) / count
    numerator = 0.0
    var_a = 0.0
    var_b = 0.0
    for index in range(count):
        da = a[index] - mean_a
        db = b[index] - mean_b
        numerator += da * db
        var_a += da * da
        var_b += db * db
    if var_a <= 1e-9 and var_b <= 1e-9:
        return None
    denominator = math.sqrt(var_a * var_b)
    return numerator / denominator if denominator > 1e-9 else 0.0


def low_frequency_diff(original: Image.Image, edited: Image.Image) -> dict[str, float]:
    """Compare blurred copies per channel, so a chroma-only edit still counts."""
    left = original.filter(ImageFilter.GaussianBlur(LOW_DIFF_RADIUS))
    right = edited.filter(ImageFilter.GaussianBlur(LOW_DIFF_RADIUS))
    difference = ImageChops.difference(left, right)
    stats = [histogram_stats(channel.histogram()) for channel in difference.split()]
    return {
        "mean": round(max(item["mean"] for item in stats), 4),
        "p99": round(max(item["p99"] for item in stats), 4),
        "max": round(max(item["max"] for item in stats), 4),
    }


def analyze(path: Path, region_value: Optional[str]) -> dict:
    image = load_rgb(path)
    region = parse_region(region_value, image.size)
    target = crop_region(image, region)
    measured = shrink(target, MAX_SIDE)
    return {
        "path": str(path),
        "size": [image.width, image.height],
        "region": list(region) if region else None,
        "measurement_size": [measured.width, measured.height],
        "metrics": metrics(measured),
    }


def compare(path_a: Path, path_b: Path, region_value: Optional[str], args: argparse.Namespace) -> dict:
    original = load_rgb(path_a)
    edited = load_rgb(path_b)
    original_crop = (
        parse_region(args.orig_crop, original.size)
        if getattr(args, "orig_crop", None)
        else None
    )
    if original_crop:
        original = crop_region(original, original_crop)
    if original.size != edited.size:
        return {
            "original": {
                "path": str(path_a),
                "size": list(original.size),
                "crop": list(original_crop) if original_crop else None,
            },
            "edited": {"path": str(path_b), "size": list(edited.size)},
            "comparison": {},
            "gate": {
                "pass": False,
                "reasons": [
                    f"size mismatch: original {original.width}x{original.height}, "
                    f"edited {edited.width}x{edited.height}; compare before cropping, or pass "
                    "--orig-crop X,Y,W,H to align the original to the edited crop"
                ],
            },
        }

    region = parse_region(region_value, original.size)
    left = crop_region(original, region)
    right = crop_region(edited, region)
    left_small = shrink(left, MAX_SIDE)
    right_small = shrink(right, MAX_SIDE)

    before = metrics(left_small)
    after = metrics(right_small)
    texture_ratio = (
        after["texture_energy"] / before["texture_energy"] if before["texture_energy"] > 1e-9 else 1.0
    )
    blotch_reduction = (
        1.0 - after["blotch_energy"] / before["blotch_energy"] if before["blotch_energy"] > 1e-9 else 0.0
    )
    correlation = texture_correlation(left_small, right_small)
    low_diff = low_frequency_diff(left_small, right_small)
    luminance_shift = abs(after["median"] - before["median"]) / 255.0
    warmth_shift = abs(after["warmth"] - before["warmth"])
    highlight_increase = after["highlight_fraction"] - before["highlight_fraction"]
    shadow_increase = after["shadow_fraction"] - before["shadow_fraction"]
    channel_highlight_increase = (
        after["channel_highlight_fraction"] - before["channel_highlight_fraction"]
    )
    channel_shadow_increase = after["channel_shadow_fraction"] - before["channel_shadow_fraction"]
    hue_shift = hue_shift_degrees(left_small, right_small)
    bad_tile_fraction, tile_count = tile_texture_fraction(left_small, right_small)

    evidence = []
    if texture_ratio < 0.90:
        evidence.append(f"texture softened ({texture_ratio:.3f}x)")
    if correlation is not None and 0.60 <= correlation < 0.95:
        evidence.append(f"structure changed (correlation {correlation:.3f})")
    if blotch_reduction > args.min_blotch_reduction:
        evidence.append(f"blotchiness reduced ({blotch_reduction:.1%})")
    if low_diff["max"] > args.min_low_diff:
        evidence.append(f"local tone changed (max {low_diff['max']:.1f}/255)")
    if luminance_shift > 0.003:
        evidence.append(f"median luminance moved ({luminance_shift:.3f})")
    if warmth_shift > args.min_warmth_shift:
        evidence.append(f"warmth moved ({warmth_shift:.3f})")
    if hue_shift is not None and hue_shift > args.min_hue_shift:
        evidence.append(f"hue moved ({hue_shift:.1f} deg)")

    reasons = []
    if texture_ratio < args.texture_floor:
        reasons.append(
            f"skin texture was smoothed away: ratio {texture_ratio:.3f} is below {args.texture_floor:.2f}"
        )
    if correlation is not None and correlation < args.structure_floor:
        reasons.append(
            f"high-frequency structure changed: correlation {correlation:.3f} is below "
            f"{args.structure_floor:.2f}"
        )
    if channel_highlight_increase > args.max_channel_highlight_increase:
        reasons.append(
            f"channel highlight clipping increased by {channel_highlight_increase:.2%}, "
            f"limit {args.max_channel_highlight_increase:.2%}"
        )
    if channel_shadow_increase > args.max_channel_shadow_increase:
        reasons.append(
            f"channel shadow clipping increased by {channel_shadow_increase:.2%}, "
            f"limit {args.max_channel_shadow_increase:.2%}"
        )
    if hue_shift is not None and hue_shift > args.max_hue_shift:
        reasons.append(
            f"hue shifted {hue_shift:.1f} degrees, limit {args.max_hue_shift:.1f}"
        )
    if bad_tile_fraction > args.max_bad_tile_fraction:
        reasons.append(
            f"local texture loss in {bad_tile_fraction:.1%} of textured tiles, "
            f"limit {args.max_bad_tile_fraction:.1%}"
        )
    if highlight_increase > args.max_highlight_increase:
        reasons.append(
            f"highlight clipping increased by {highlight_increase:.2%}, "
            f"limit {args.max_highlight_increase:.2%}"
        )
    if shadow_increase > args.max_shadow_increase:
        reasons.append(
            f"shadow clipping increased by {shadow_increase:.2%}, limit {args.max_shadow_increase:.2%}"
        )
    if luminance_shift > args.max_luma_shift:
        reasons.append(
            f"median luminance moved {luminance_shift:.3f}, limit {args.max_luma_shift:.2f}"
        )
    if blotch_reduction < -args.max_blotch_increase:
        reasons.append(
            f"low-frequency blotchiness increased by {-blotch_reduction:.1%}, "
            f"limit {args.max_blotch_increase:.0%}"
        )
    if blotch_reduction > args.max_blotch_reduction:
        reasons.append(
            f"low-frequency blotchiness reduced by {blotch_reduction:.1%}, "
            f"limit {args.max_blotch_reduction:.0%}: the low layer is too flat"
        )
    if not evidence and not args.allow_no_evidence:
        reasons.append(
            "no measurable edit: the file is indistinguishable from the original; "
            "use --allow-no-evidence only for an intentional sharpening step, "
            "and pass --orig-crop for a final crop"
        )

    return {
        "original": {
            "path": str(path_a),
            "size": list(original.size),
            "crop": list(original_crop) if original_crop else None,
            "metrics": before,
        },
        "edited": {"path": str(path_b), "size": list(edited.size), "metrics": after},
        "region": list(region) if region else None,
        "comparison": {
            "texture_ratio": round(texture_ratio, 4),
            "texture_correlation": round(correlation, 4) if correlation is not None else None,
            "blotch_reduction": round(blotch_reduction, 4),
            "luminance_shift": round(luminance_shift, 6),
            "warmth_shift": round(warmth_shift, 6),
            "highlight_clip_increase": round(highlight_increase, 6),
            "shadow_clip_increase": round(shadow_increase, 6),
            "channel_highlight_clip_increase": round(channel_highlight_increase, 6),
            "channel_shadow_clip_increase": round(channel_shadow_increase, 6),
            "hue_shift_degrees": round(hue_shift, 3) if hue_shift is not None else None,
            "bad_tile_fraction": round(bad_tile_fraction, 4),
            "tile_count": tile_count,
            "low_frequency_diff": low_diff,
            "edit_evidence": evidence,
        },
        "gate": {
            "pass": not reasons,
            "reasons": reasons,
            "thresholds": {
                "texture_floor": args.texture_floor,
                "structure_floor": args.structure_floor,
                "max_luma_shift": args.max_luma_shift,
                "max_highlight_increase": args.max_highlight_increase,
                "max_shadow_increase": args.max_shadow_increase,
                "max_channel_highlight_increase": args.max_channel_highlight_increase,
                "max_channel_shadow_increase": args.max_channel_shadow_increase,
                "max_hue_shift": args.max_hue_shift,
                "max_bad_tile_fraction": args.max_bad_tile_fraction,
                "max_blotch_reduction": args.max_blotch_reduction,
                "min_low_diff": args.min_low_diff,
                "min_blotch_reduction": args.min_blotch_reduction,
                "min_warmth_shift": args.min_warmth_shift,
                "min_hue_shift": args.min_hue_shift,
                "max_blotch_increase": args.max_blotch_increase,
            },
        },
    }


def human(result: dict, action: str) -> str:
    lines = []
    if action == "analyze":
        m = result["metrics"]
        lines.append(f"{result['path']}  {result['size'][0]}x{result['size'][1]}")
        lines.append(
            f"  luminance mean {m['mean_luminance']:.1f}  p05 {m['p05']:.0f}  "
            f"median {m['median']:.0f}  p95 {m['p95']:.0f}  range {m['tonal_range']:.0f}"
        )
        lines.append(
            f"  clipping  highlight {m['highlight_fraction']:.2%}  shadow {m['shadow_fraction']:.2%}"
        )
        lines.append(
            f"  channel clipping  highlight {m['channel_highlight_fraction']:.2%}  "
            f"shadow {m['channel_shadow_fraction']:.2%}"
        )
        lines.append(
            f"  texture {m['texture_energy']:.2f}  blotch {m['blotch_energy']:.2f}  "
            f"saturation {m['mean_saturation']:.3f}  warmth {m['warmth']:+.4f}"
        )
        return "\n".join(lines)

    c = result["comparison"]
    if not c:
        lines.append("gate FAIL")
        lines.extend(f"  {reason}" for reason in result["gate"]["reasons"])
        return "\n".join(lines)

    lines.append(
        f"original {result['original']['size'][0]}x{result['original']['size'][1]}  "
        f"edited {result['edited']['size'][0]}x{result['edited']['size'][1]}"
    )
    structure = "n/a" if c["texture_correlation"] is None else f"{c['texture_correlation']:.3f}"
    lines.append(
        f"  texture ratio {c['texture_ratio']:.3f}  structure {structure}  "
        f"blotch reduction {c['blotch_reduction']:.2%}  bad tiles {c['bad_tile_fraction']:.1%}"
    )
    lines.append(
        f"  luminance shift {c['luminance_shift']:.4f}  warmth shift {c['warmth_shift']:.4f}  "
        f"clipping +{c['highlight_clip_increase']:.2%} hi / +{c['shadow_clip_increase']:.2%} lo"
    )
    hue = "n/a" if c["hue_shift_degrees"] is None else f"{c['hue_shift_degrees']:.1f} deg"
    lines.append(
        f"  channel clipping +{c['channel_highlight_clip_increase']:.2%} hi / "
        f"+{c['channel_shadow_clip_increase']:.2%} lo  hue {hue}"
    )
    lines.append(
        f"  local tone diff max {c['low_frequency_diff']['max']:.1f}/255  "
        f"p99 {c['low_frequency_diff']['p99']:.1f}"
    )
    if c["edit_evidence"]:
        lines.append("  evidence: " + "; ".join(c["edit_evidence"]))
    else:
        lines.append("  evidence: none")
    lines.append("gate PASS" if result["gate"]["pass"] else "gate FAIL")
    lines.extend(f"  {reason}" for reason in result["gate"]["reasons"])
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Measure a portrait retouch against the original.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze_parser = subparsers.add_parser("analyze", help="report metrics for one image")
    analyze_parser.add_argument("image", type=Path)
    analyze_parser.add_argument("--region", help="X,Y,W,H in original pixels")
    analyze_parser.add_argument("--json", action="store_true", help="print JSON")

    compare_parser = subparsers.add_parser("compare", help="compare an edit and gate it")
    compare_parser.add_argument("original", type=Path)
    compare_parser.add_argument("edited", type=Path)
    compare_parser.add_argument("--region", help="X,Y,W,H in original pixels")
    compare_parser.add_argument(
        "--orig-crop",
        help="X,Y,W,H crop of the original to align with the edited crop before comparing",
    )
    compare_parser.add_argument("--json", action="store_true", help="print JSON")
    compare_parser.add_argument("--texture-floor", type=float, default=DEFAULTS["texture_floor"])
    compare_parser.add_argument("--structure-floor", type=float, default=DEFAULTS["structure_floor"])
    compare_parser.add_argument("--max-luma-shift", type=float, default=DEFAULTS["max_luma_shift"])
    compare_parser.add_argument(
        "--max-highlight-increase", type=float, default=DEFAULTS["max_highlight_increase"]
    )
    compare_parser.add_argument(
        "--max-shadow-increase", type=float, default=DEFAULTS["max_shadow_increase"]
    )
    compare_parser.add_argument(
        "--max-channel-highlight-increase",
        type=float,
        default=DEFAULTS["max_channel_highlight_increase"],
    )
    compare_parser.add_argument(
        "--max-channel-shadow-increase",
        type=float,
        default=DEFAULTS["max_channel_shadow_increase"],
    )
    compare_parser.add_argument("--max-hue-shift", type=float, default=DEFAULTS["max_hue_shift"])
    compare_parser.add_argument(
        "--max-bad-tile-fraction", type=float, default=DEFAULTS["max_bad_tile_fraction"]
    )
    compare_parser.add_argument(
        "--max-blotch-reduction", type=float, default=DEFAULTS["max_blotch_reduction"]
    )
    compare_parser.add_argument("--min-low-diff", type=float, default=DEFAULTS["min_low_diff"])
    compare_parser.add_argument(
        "--min-blotch-reduction", type=float, default=DEFAULTS["min_blotch_reduction"]
    )
    compare_parser.add_argument(
        "--min-warmth-shift", type=float, default=DEFAULTS["min_warmth_shift"]
    )
    compare_parser.add_argument("--min-hue-shift", type=float, default=DEFAULTS["min_hue_shift"])
    compare_parser.add_argument(
        "--max-blotch-increase", type=float, default=DEFAULTS["max_blotch_increase"]
    )
    compare_parser.add_argument(
        "--allow-no-evidence",
        action="store_true",
        help="allow an edit with no measurable change (sharpening; use --orig-crop for a final crop)",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "analyze":
            result = analyze(args.image, args.region)
            print(json.dumps(result, indent=2) if args.json else human(result, "analyze"))
            return 0
        result = compare(args.original, args.edited, args.region, args)
        print(json.dumps(result, indent=2) if args.json else human(result, "compare"))
        return 0 if result["gate"]["pass"] else 1
    except MeasureError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
