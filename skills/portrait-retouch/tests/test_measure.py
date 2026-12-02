from __future__ import annotations

import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageFilter, ImageStat

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "measure.py"


def make_skin(size: int = 320, seed: int = 7) -> Image.Image:
    """Synthetic skin: mid-scale blotches, a few blemishes, and pore noise."""
    rng = random.Random(seed)
    image = Image.new("RGB", (size, size))
    pixels = []
    blemishes = ((80, 90, 9, -35), (212, 150, 7, -30), (150, 242, 10, -25))
    for y in range(size):
        for x in range(size):
            blotch = 14 * math.sin(x / 38) + 10 * math.cos(y / 52) + 8 * math.sin((x + y) / 70)
            for bx, by, radius, amplitude in blemishes:
                distance = math.hypot(x - bx, y - by)
                blotch += amplitude * math.exp(-(distance * distance) / (2 * radius * radius))
            noise = rng.randint(-7, 7)
            red = 198 + blotch + noise
            green = 150 + blotch * 0.8 + noise
            blue = 124 + blotch * 0.6 + noise
            pixels.append(tuple(max(0, min(255, int(value))) for value in (red, green, blue)))
    image.putdata(pixels)
    return image


def frequency_split(image: Image.Image, blur_high: bool) -> Image.Image:
    """GIMP/Photoshop-equivalent two-layer split, then recombine."""
    low = image.filter(ImageFilter.GaussianBlur(3))
    high = ImageChops.add(
        ImageChops.subtract(image, low, scale=1.0, offset=128),
        Image.new("RGB", image.size, (0, 0, 0)),
    )
    low = low.filter(ImageFilter.MedianFilter(9))
    if blur_high:
        high = high.filter(ImageFilter.GaussianBlur(1.5))
    return ImageChops.add(high, low, scale=1.0, offset=-128)


def shifted_high(image: Image.Image, dx: int = 3) -> Image.Image:
    """A texture layer with the same energy but shifted: structure loss, not texture loss."""
    low = image.filter(ImageFilter.GaussianBlur(3))
    high = ImageChops.subtract(image, low, scale=1.0, offset=128)
    high = ImageChops.offset(high, dx, 0)
    return ImageChops.add(high, low, scale=1.0, offset=-128)


def flat_low(image: Image.Image) -> Image.Image:
    """Frequency separation with the low layer flattened: orange-peel skin."""
    low = image.filter(ImageFilter.GaussianBlur(3))
    mean = tuple(int(value) for value in ImageStat.Stat(low).mean)
    flat = Image.new("RGB", low.size, mean)
    high = ImageChops.subtract(image, low, scale=1.0, offset=128)
    return ImageChops.add(high, flat, scale=1.0, offset=-128)


def flat_band(image: Image.Image, width: int = 136) -> Image.Image:
    mean = tuple(int(value) for value in ImageStat.Stat(image).mean)
    banded = image.copy()
    banded.paste(Image.new("RGB", (width, image.height), mean), (0, 0))
    return banded


class MeasureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.temp.name)
        cls.original = make_skin()
        cls.original.save(cls.dir / "original.png")
        cls.original.save(cls.dir / "untouched.png")
        cls.original.save(cls.dir / "untouched.jpg", quality=90)
        frequency_split(cls.original, blur_high=False).save(cls.dir / "retouched.png")
        frequency_split(cls.original, blur_high=True).save(cls.dir / "over-smoothed.png")
        clipped = cls.original.point(lambda value: min(255, int(value * 1.5)))
        clipped.save(cls.dir / "clipped.png")
        shadow = cls.original.copy()
        shadow.paste((0, 0, 0), (0, 0, 320, 80))
        shadow.save(cls.dir / "shadow.png")
        red, green, blue = cls.original.split()
        blue = blue.point(lambda value: 0 if value < 190 else int(value * 0.9))
        Image.merge("RGB", (red, green, blue)).save(cls.dir / "channel-shadow.png")
        cls.original.point(lambda value: min(255, int(value + 40))).save(cls.dir / "luma.png")
        pattern = Image.new("L", cls.original.size)
        pattern.putdata(
            [
                int(128 + 24 * math.sin(x / 38) + 18 * math.cos(y / 52))
                for y in range(cls.original.height)
                for x in range(cls.original.width)
            ]
        )
        pattern_rgb = Image.merge("RGB", (pattern, pattern, pattern))
        ImageChops.add(cls.original, pattern_rgb, scale=1.0, offset=-128).save(
            cls.dir / "blotchy.png"
        )
        shifted_high(cls.original).save(cls.dir / "shifted.png")
        flat_low(cls.original).save(cls.dir / "flat-low.png")
        flat_band(cls.original).save(cls.dir / "flat-band.png")
        red, green, blue = cls.original.split()
        red = red.point(lambda value: min(255, int(value * 1.12 + 10)))
        blue = blue.point(lambda value: int(value * 0.95))
        Image.merge("RGB", (red, green, blue)).save(cls.dir / "redclip.png")
        Image.merge("RGB", (blue, green, red)).save(cls.dir / "swapped.png")
        blurred = cls.original.filter(ImageFilter.GaussianBlur(5))
        local = cls.original.copy()
        local.paste(blurred.crop((80, 80, 240, 240)), (80, 80))
        local.save(cls.dir / "local.png")
        Image.new("RGB", (320, 320), (128, 128, 128)).save(cls.dir / "flat.png")
        Image.new("RGB", (320, 320), (133, 133, 133)).save(cls.dir / "flat-bright.png")
        gray = cls.original.convert("L")
        Image.fromarray(np.array(gray, dtype=np.uint16) * 257).save(cls.dir / "gray16.png")
        Image.fromarray(
            (np.clip(np.array(gray, dtype=np.int32) + 6, 0, 255).astype(np.uint16) * 257)
        ).save(cls.dir / "gray16-grade.png")
        float_source = np.asarray(gray, dtype=np.float32) / 255.0
        Image.fromarray(float_source, mode="F").save(cls.dir / "gray-float.tif")
        Image.fromarray(
            np.clip(float_source + 6.0 / 255.0, 0.0, 1.0), mode="F"
        ).save(cls.dir / "gray-float-grade.tif")
        cls.original.crop((0, 0, 200, 200)).save(cls.dir / "cropped.png")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def run_compare(self, original: str, edited: str, *extra: str) -> tuple[int, dict]:
        command = [
            sys.executable,
            str(SCRIPT),
            "compare",
            str(self.dir / original),
            str(self.dir / edited),
            "--json",
            *extra,
        ]
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        payload = json.loads(completed.stdout) if completed.stdout.strip() else {}
        return completed.returncode, payload

    def test_analyze_reports_metrics(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "analyze", str(self.dir / "original.png"), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["size"], [320, 320])
        self.assertGreater(payload["metrics"]["texture_energy"], 1.0)
        self.assertGreater(payload["metrics"]["blotch_energy"], 1.0)

    def test_untouched_fails_with_no_evidence(self) -> None:
        code, payload = self.run_compare("original.png", "untouched.png")
        self.assertEqual(code, 1)
        self.assertFalse(payload["gate"]["pass"])
        self.assertTrue(any("no measurable edit" in reason for reason in payload["gate"]["reasons"]))

    def test_jpeg_reencode_is_not_evidence(self) -> None:
        code, payload = self.run_compare("original.png", "untouched.jpg")
        self.assertEqual(code, 1)
        self.assertFalse(payload["gate"]["pass"])
        self.assertTrue(any("no measurable edit" in reason for reason in payload["gate"]["reasons"]))

    def test_over_smoothing_fails(self) -> None:
        code, payload = self.run_compare("original.png", "over-smoothed.png")
        self.assertEqual(code, 1)
        self.assertFalse(payload["gate"]["pass"])
        self.assertTrue(any("texture" in reason for reason in payload["gate"]["reasons"]))

    def test_retouched_passes(self) -> None:
        code, payload = self.run_compare("original.png", "retouched.png")
        self.assertEqual(code, 0, json.dumps(payload.get("gate", {}), indent=2))
        self.assertTrue(payload["gate"]["pass"])

    def test_clipped_edit_fails(self) -> None:
        code, payload = self.run_compare("original.png", "clipped.png")
        self.assertEqual(code, 1)
        self.assertTrue(any("highlight" in reason for reason in payload["gate"]["reasons"]))

    def test_region_is_applied(self) -> None:
        code, payload = self.run_compare("original.png", "retouched.png", "--region", "40,40,240,240")
        self.assertEqual(code, 0, json.dumps(payload.get("gate", {}), indent=2))
        self.assertEqual(payload["region"], [40, 40, 240, 240])

    def test_out_of_bounds_region_is_an_input_error(self) -> None:
        code, payload = self.run_compare("original.png", "retouched.png", "--region", "300,300,100,100")
        self.assertEqual(code, 2)
        self.assertEqual(payload, {})

    def test_size_mismatch_fails(self) -> None:
        code, payload = self.run_compare("original.png", "cropped.png")
        self.assertEqual(code, 1)
        self.assertTrue(any("size mismatch" in reason for reason in payload["gate"]["reasons"]))

    def test_zero_variance_is_inconclusive(self) -> None:
        code, payload = self.run_compare("flat.png", "flat.png", "--allow-no-evidence")
        self.assertEqual(code, 0, json.dumps(payload.get("gate", {}), indent=2))
        self.assertIsNone(payload["comparison"]["texture_correlation"])
        code, payload = self.run_compare("flat.png", "flat-bright.png")
        self.assertEqual(code, 0, json.dumps(payload.get("gate", {}), indent=2))
        self.assertIsNone(payload["comparison"]["texture_correlation"])

    def test_tiny_region_is_an_input_error(self) -> None:
        code, payload = self.run_compare("original.png", "original.png", "--region", "0,0,4,4")
        self.assertEqual(code, 2)
        self.assertEqual(payload, {})

    def test_shadow_clipping_fails(self) -> None:
        code, payload = self.run_compare("original.png", "shadow.png")
        self.assertEqual(code, 1)
        self.assertTrue(
            any(
                reason.startswith("shadow clipping increased")
                for reason in payload["gate"]["reasons"]
            )
        )

    def test_channel_shadow_clipping_fails(self) -> None:
        code, payload = self.run_compare("original.png", "channel-shadow.png")
        self.assertEqual(code, 1)
        self.assertTrue(
            any(
                reason.startswith("channel shadow clipping increased")
                for reason in payload["gate"]["reasons"]
            )
        )

    def test_luma_shift_fails(self) -> None:
        code, payload = self.run_compare("original.png", "luma.png")
        self.assertEqual(code, 1)
        self.assertTrue(any("luminance" in reason for reason in payload["gate"]["reasons"]))

    def test_blotch_increase_fails(self) -> None:
        code, payload = self.run_compare("original.png", "blotchy.png")
        self.assertEqual(code, 1)
        self.assertTrue(
            any("blotchiness increased" in reason for reason in payload["gate"]["reasons"])
        )

    def test_structure_loss_fails(self) -> None:
        code, payload = self.run_compare("original.png", "shifted.png")
        self.assertEqual(code, 1)
        self.assertTrue(any("structure" in reason for reason in payload["gate"]["reasons"]))

    def test_channel_clipping_fails(self) -> None:
        code, payload = self.run_compare("original.png", "redclip.png")
        self.assertEqual(code, 1)
        self.assertTrue(
            any("channel highlight" in reason for reason in payload["gate"]["reasons"])
        )

    def test_hue_swap_fails(self) -> None:
        code, payload = self.run_compare("original.png", "swapped.png")
        self.assertEqual(code, 1)
        self.assertTrue(any("hue" in reason for reason in payload["gate"]["reasons"]))

    def test_flat_band_fails(self) -> None:
        code, payload = self.run_compare("original.png", "flat-band.png")
        self.assertEqual(code, 1)
        self.assertTrue(
            any("local texture" in reason for reason in payload["gate"]["reasons"])
        )

    def test_flat_low_layer_fails(self) -> None:
        code, payload = self.run_compare("original.png", "flat-low.png")
        self.assertEqual(code, 1)
        self.assertTrue(any("too flat" in reason for reason in payload["gate"]["reasons"]))

    def test_default_thresholds_are_pinned(self) -> None:
        _, payload = self.run_compare("original.png", "retouched.png")
        self.assertEqual(
            payload["gate"]["thresholds"],
            {
                "texture_floor": 0.75,
                "structure_floor": 0.50,
                "max_luma_shift": 0.12,
                "max_highlight_increase": 0.005,
                "max_shadow_increase": 0.01,
                "max_channel_highlight_increase": 0.01,
                "max_channel_shadow_increase": 0.01,
                "max_hue_shift": 20.0,
                "max_bad_tile_fraction": 0.05,
                "max_blotch_reduction": 0.65,
                "min_low_diff": 3.0,
                "min_blotch_reduction": 0.01,
                "min_warmth_shift": 0.003,
                "min_hue_shift": 1.0,
                "max_blotch_increase": 0.15,
            },
        )

    def test_region_changes_metrics(self) -> None:
        _, whole = self.run_compare("original.png", "local.png")
        code, region = self.run_compare(
            "original.png", "local.png", "--region", "80,80,160,160"
        )
        self.assertEqual(code, 1)
        self.assertEqual(region["region"], [80, 80, 160, 160])
        self.assertLess(
            region["comparison"]["texture_ratio"],
            whole["comparison"]["texture_ratio"],
        )

    def test_crop_alignment_passes(self) -> None:
        code, payload = self.run_compare(
            "original.png",
            "cropped.png",
            "--orig-crop",
            "0,0,200,200",
            "--allow-no-evidence",
        )
        self.assertEqual(code, 0, json.dumps(payload.get("gate", {}), indent=2))
        self.assertEqual(payload["original"]["crop"], [0, 0, 200, 200])

    def test_16bit_grayscale_is_measured(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "analyze", str(self.dir / "gray16.png"), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertGreater(payload["metrics"]["mean_luminance"], 100.0)
        self.assertLess(payload["metrics"]["mean_luminance"], 220.0)
        self.assertLess(payload["metrics"]["highlight_fraction"], 0.1)
        code, compared = self.run_compare("gray16.png", "gray16-grade.png")
        self.assertEqual(code, 0, json.dumps(compared.get("gate", {}), indent=2))

    def test_float_tiff_is_measured(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "analyze", str(self.dir / "gray-float.tif"), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertGreater(payload["metrics"]["mean_luminance"], 100.0)
        self.assertLess(payload["metrics"]["mean_luminance"], 220.0)
        code, compared = self.run_compare("gray-float.tif", "gray-float-grade.tif")
        self.assertEqual(code, 0, json.dumps(compared.get("gate", {}), indent=2))


if __name__ == "__main__":
    unittest.main()
