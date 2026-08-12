from __future__ import annotations

import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

DATASETS_DIR = Path(__file__).resolve().parents[1] / "datasets"


def load_script(module_name: str, filename: str):
    spec = spec_from_file_location(module_name, DATASETS_DIR / filename)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"{filename} yüklenemedi.")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DatasetToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.create_samples = load_script(
            "esnafos_cv_create_samples_test",
            "create_samples.py",
        )
        cls.evaluate_calibration = load_script(
            "esnafos_cv_evaluate_calibration_test",
            "evaluate_calibration.py",
        )

    def test_sample_generator_does_not_overwrite_existing_scores_by_default(
        self,
    ) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            output_file = root / "synthetic-scores.csv"
            output_file.write_text("protected", encoding="utf-8")
            samples_directory = root / "samples"

            with (
                patch.object(
                    self.create_samples,
                    "SYNTHETIC_SCORES_FILE",
                    output_file,
                ),
                patch.object(
                    self.create_samples,
                    "SAMPLES_DIR",
                    samples_directory,
                ),
                self.assertRaises(FileExistsError),
            ):
                self.create_samples.create_samples()

            self.assertEqual(
                "protected",
                output_file.read_text(encoding="utf-8"),
            )
            self.assertFalse(samples_directory.exists())

    def test_calibration_image_lookup_cannot_escape_its_directory(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            image_directory = root / "images"
            image_directory.mkdir()
            (root / "outside.png").write_bytes(b"not-an-image")

            with self.assertRaises(FileNotFoundError):
                self.evaluate_calibration._find_image(
                    image_directory,
                    "../outside.png",
                )


if __name__ == "__main__":
    unittest.main()
