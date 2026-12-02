#!/usr/bin/env python3
"""Audit reshape landmarks against the per-side budget.

The measured gate compares pixels and cannot see an internal warp.  This script
closes that gap: measure the landmarks in the editor on the same crop, write
them to JSON, and let it check every move against the per-side ceiling.

Usage:
    geometry.py audit LANDMARKS.json [--json]

JSON shape:

    {
      "frame_width": 1279,
      "face_width": 220,
      "nose_width": 48,
      "landmarks": {
        "face_left":    {"original": 528, "edited": 534, "budget": "face_per_side"},
        "face_right":   {"original": 748, "edited": 742, "budget": "face_per_side"},
        "waist_left":   {"original": 300, "edited": 310, "budget": "body_per_side"},
        "nose_left":    {"original": 700, "edited": 701, "budget": "nose_per_side"},
        "eye_left_width":  {"original": 42, "edited": 42, "budget": "zero"},
        "nose_length":     {"original": 78, "edited": 78, "budget": "zero"},
        "arm_length":      {"original": 410, "edited": 410, "budget": "zero"},
        "hand_width":      {"original": 80, "edited": 80, "budget": "zero"}
      }
    }

Budgets:
    face_per_side  2 percent of face_width, per side
    body_per_side  3 percent of frame_width, per side
    nose_per_side  2 percent of nose_width, per side
    zero           no movement at all (identity landmarks)

A move is the absolute difference between the original and edited measurement.
The total silhouette change is the sum of both sides; compare each side to the
per-side limit, never the total to the per-side limit.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

BUDGETS = {
    "face_per_side": ("face_width", 0.02),
    "body_per_side": ("frame_width", 0.03),
    "nose_per_side": ("nose_width", 0.02),
    "zero": (None, 0.0),
}
WIDTH_KEYS = ("frame_width", "face_width", "nose_width")


class GeometryError(Exception):
    """A problem with the landmark file, reported without a traceback."""


def load_landmarks(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as exc:
        raise GeometryError(f"file not found: {path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise GeometryError(f"cannot read landmarks {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise GeometryError("landmark file must be a JSON object")
    widths: dict[str, float] = {}
    for key in WIDTH_KEYS:
        value = data.get(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
            raise GeometryError(f"{key} must be a positive number")
        widths[key] = float(value)
    landmarks = data.get("landmarks")
    if not isinstance(landmarks, dict) or not landmarks:
        raise GeometryError("landmarks must be a non-empty object")
    checked = []
    violations = []
    for name, item in landmarks.items():
        if not isinstance(item, dict):
            raise GeometryError(f"landmark {name} must be an object")
        try:
            original = float(item["original"])
            edited = float(item["edited"])
            budget = item["budget"]
        except KeyError as exc:
            raise GeometryError(f"landmark {name} is missing {exc.args[0]}") from exc
        except (TypeError, ValueError) as exc:
            raise GeometryError(f"landmark {name} needs numeric original and edited") from exc
        if budget not in BUDGETS:
            raise GeometryError(
                f"landmark {name} has unknown budget {budget!r}; "
                f"use one of {', '.join(sorted(BUDGETS))}"
            )
        width_key, percent = BUDGETS[budget]
        limit = widths[width_key] * percent if width_key else 0.0
        move = abs(edited - original)
        passed = move <= limit + 1e-6
        record = {
            "name": name,
            "original": original,
            "edited": edited,
            "move": round(move, 3),
            "limit": round(limit, 3),
            "budget": budget,
            "pass": passed,
        }
        checked.append(record)
        if not passed:
            violations.append(record)
    return {
        "pass": not violations,
        "widths": widths,
        "landmarks": checked,
        "violations": violations,
    }


def human(result: dict[str, Any]) -> str:
    lines = []
    for item in result["landmarks"]:
        mark = "ok" if item["pass"] else "FAIL"
        lines.append(
            f"{item['name']:<18} move {item['move']:7.2f}px  "
            f"limit {item['limit']:7.2f}px  {mark}"
        )
    if result["pass"]:
        lines.append("geometry audit PASS")
    else:
        names = ", ".join(item["name"] for item in result["violations"])
        lines.append(f"geometry audit FAIL: {names}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit reshape landmarks against the per-side budget."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    audit_parser = subparsers.add_parser("audit", help="check one landmark file")
    audit_parser.add_argument("landmarks", type=Path)
    audit_parser.add_argument("--json", action="store_true", help="print JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = load_landmarks(args.landmarks)
    except GeometryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if args.json else human(result))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
