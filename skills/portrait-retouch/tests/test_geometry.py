from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "geometry.py"


def sample(**overrides: object) -> dict:
    data = {
        "frame_width": 1000,
        "face_width": 200,
        "nose_width": 50,
        "landmarks": {
            "face_left": {"original": 500, "edited": 503, "budget": "face_per_side"},
            "face_right": {"original": 700, "edited": 697, "budget": "face_per_side"},
            "waist_left": {"original": 300, "edited": 320, "budget": "body_per_side"},
            "nose_left": {"original": 720, "edited": 720.5, "budget": "nose_per_side"},
            "eye_left_width": {"original": 42, "edited": 42, "budget": "zero"},
            "nose_length": {"original": 78, "edited": 78, "budget": "zero"},
            "arm_length": {"original": 410, "edited": 410, "budget": "zero"},
            "hand_width": {"original": 80, "edited": 80, "budget": "zero"},
        },
    }
    data.update(overrides)
    return data


class GeometryTest(unittest.TestCase):
    def run_audit(self, data: dict, *extra: str) -> tuple[int, dict]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "landmarks.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(path), "--json", *extra],
                capture_output=True,
                text=True,
                check=False,
            )
            payload = json.loads(completed.stdout) if completed.stdout.strip() else {}
            return completed.returncode, payload

    def test_within_budget_passes(self) -> None:
        code, payload = self.run_audit(sample())
        self.assertEqual(code, 0, json.dumps(payload, indent=2))
        self.assertTrue(payload["pass"])
        self.assertEqual(payload["violations"], [])

    def test_face_over_budget_fails(self) -> None:
        data = sample()
        data["landmarks"]["face_left"]["edited"] = 510
        code, payload = self.run_audit(data)
        self.assertEqual(code, 1)
        self.assertEqual([item["name"] for item in payload["violations"]], ["face_left"])

    def test_zero_tolerance_landmark_fails(self) -> None:
        data = sample()
        data["landmarks"]["eye_left_width"]["edited"] = 43
        code, payload = self.run_audit(data)
        self.assertEqual(code, 1)
        self.assertEqual(payload["violations"][0]["name"], "eye_left_width")

    def test_per_side_not_total(self) -> None:
        # A symmetric 2%-of-face-width move is 4% total; both sides are within
        # the 2%-per-side limit.
        data = sample()
        data["landmarks"]["face_left"]["edited"] = 504
        data["landmarks"]["face_right"]["edited"] = 696
        code, payload = self.run_audit(data)
        self.assertEqual(code, 0, json.dumps(payload, indent=2))

    def test_missing_width_is_an_input_error(self) -> None:
        data = sample()
        del data["face_width"]
        code, payload = self.run_audit(data)
        self.assertEqual(code, 2)
        self.assertEqual(payload, {})


if __name__ == "__main__":
    unittest.main()
