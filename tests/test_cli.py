import json
from pathlib import Path
import tempfile
import unittest

from bundle_localizer.cli import main


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.input_dir = self.root / "input"
        self.output_dir = self.root / "output"
        self.input_dir.mkdir()
        (self.input_dir / "main.js").write_text('const label = "Hello";\n', encoding="utf-8")
        self.dictionary = self.root / "dictionary.json"
        self.dictionary.write_text(json.dumps({"schema_version": 1, "rules": [{
            "source": "Hello", "replacement": "你好", "file": "main.js", "group": "fixture"
        }]}), encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_default_mode_is_preview_and_does_not_write_output(self) -> None:
        status = main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                       "--output", str(self.output_dir)])
        self.assertEqual(status, 0)
        self.assertFalse(self.output_dir.exists())

    def test_write_requires_separate_output_and_does_not_overwrite_by_default(self) -> None:
        args = ["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                "--output", str(self.output_dir), "--write"]
        self.assertEqual(main(args), 0)
        result = self.output_dir / "main.js"
        self.assertIn("你好", result.read_text(encoding="utf-8"))
        self.assertEqual(main(args), 2)

    def test_report_cannot_overwrite_an_input_bundle_or_dictionary(self) -> None:
        original_bundle = (self.input_dir / "main.js").read_bytes()
        original_dictionary = self.dictionary.read_bytes()

        self.assertEqual(main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                               "--report", str(self.input_dir / "main.js")]), 2)
        self.assertEqual(main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                               "--report", str(self.dictionary)]), 2)

        self.assertEqual((self.input_dir / "main.js").read_bytes(), original_bundle)
        self.assertEqual(self.dictionary.read_bytes(), original_dictionary)

    def test_report_cannot_collide_with_output_file_before_writing(self) -> None:
        original_bundle = (self.input_dir / "main.js").read_bytes()
        report_target = self.output_dir / "main.js"
        status = main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                       "--output", str(self.output_dir), "--write", "--report", str(report_target)])

        self.assertEqual(status, 2)
        self.assertFalse(self.output_dir.exists())
        self.assertEqual((self.input_dir / "main.js").read_bytes(), original_bundle)

    def test_report_symlink_is_rejected(self) -> None:
        report_link = self.root / "report.json"
        try:
            report_link.symlink_to(self.input_dir / "main.js")
        except OSError as exc:
            self.skipTest(f"creating a symbolic link is not available: {exc}")

        original_bundle = (self.input_dir / "main.js").read_bytes()
        status = main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                       "--report", str(report_link)])
        self.assertEqual(status, 2)
        self.assertEqual((self.input_dir / "main.js").read_bytes(), original_bundle)

    def test_output_directory_symlink_is_rejected(self) -> None:
        actual_output = self.root / "actual-output"
        output_link = self.root / "output-link"
        actual_output.mkdir()
        try:
            output_link.symlink_to(actual_output, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"creating a symbolic link is not available: {exc}")

        status = main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                       "--output", str(output_link), "--write"])
        self.assertEqual(status, 2)
        self.assertFalse((actual_output / "main.js").exists())

    def test_output_file_symlink_is_rejected(self) -> None:
        self.output_dir.mkdir()
        output_link = self.output_dir / "main.js"
        try:
            output_link.symlink_to(self.input_dir / "main.js")
        except OSError as exc:
            self.skipTest(f"creating a symbolic link is not available: {exc}")

        original_bundle = (self.input_dir / "main.js").read_bytes()
        status = main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                       "--output", str(self.output_dir), "--write", "--force"])
        self.assertEqual(status, 2)
        self.assertEqual((self.input_dir / "main.js").read_bytes(), original_bundle)

    def test_hard_link_to_input_cannot_be_overwritten_with_force(self) -> None:
        self.output_dir.mkdir()
        output_alias = self.output_dir / "main.js"
        try:
            output_alias.hardlink_to(self.input_dir / "main.js")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"creating a hard link is not available: {exc}")

        original_bundle = (self.input_dir / "main.js").read_bytes()
        status = main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                       "--output", str(self.output_dir), "--write", "--force"])
        self.assertEqual(status, 2)
        self.assertEqual((self.input_dir / "main.js").read_bytes(), original_bundle)

    def test_report_creates_missing_parent_directories(self) -> None:
        report_path = self.root / "reports" / "nested" / "preview.json"
        status = main(["--input", str(self.input_dir), "--dictionary", str(self.dictionary),
                       "--report", str(report_path)])

        self.assertEqual(status, 0)
        self.assertEqual(json.loads(report_path.read_text(encoding="utf-8"))["mode"], "preview")


if __name__ == "__main__":
    unittest.main()
