import json
from pathlib import Path
import tempfile
import unittest

from bundle_localizer.core import DictionaryError, Rule, apply_rules, decode_bundle, load_dictionary


class ApplyRulesTests(unittest.TestCase):
    def test_rules_are_case_sensitive_and_run_in_dictionary_order(self) -> None:
        rules = [
            Rule("alpha", "beta", "renderer.js"),
            Rule("beta", "gamma", "renderer.js"),
            Rule("ALPHA", "ignored", "renderer.js"),
            Rule("alpha", "wrong-file", "main.js"),
        ]

        output, results = apply_rules("alpha Alpha", "renderer.js", rules)

        self.assertEqual(output, "gamma Alpha")
        self.assertEqual([result.matches for result in results], [1, 1, 0])

    def test_empty_replacement_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dictionary.json"
            path.write_text(json.dumps({"schema_version": 1, "rules": [{
                "source": "text", "replacement": "", "file": "main.js"
            }]}), encoding="utf-8")
            with self.assertRaises(DictionaryError):
                load_dictionary(path)

    def test_utf8_bom_is_preserved_separately(self) -> None:
        text, bom = decode_bundle(b"\xef\xbb\xbfhello")
        self.assertEqual(text, "hello")
        self.assertEqual(bom, b"\xef\xbb\xbf")


if __name__ == "__main__":
    unittest.main()
