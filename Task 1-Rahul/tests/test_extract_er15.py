import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extract_er15 import Extraction, extract

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = json.loads((Path(__file__).parent / "fixtures/er15_validation.json").read_text())


class ER15ExtractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pdf = ROOT / FIXTURE["source"]
        cls.digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        cls.layout = subprocess.check_output(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], text=True
        )
        cls.diameter_row = next(line for line in cls.layout.splitlines() if line.startswith("Durchmesser "))

    def extract(self, layout):
        return extract(layout, Path(FIXTURE["source"]).name, self.digest)

    def test_pdf_against_independent_fixture(self):
        result = self.extract(self.layout)
        self.assertEqual(result.counts, {"accepted": 33, "flagged": 0, "missing": 0})
        self.assertEqual(Extraction.model_validate_json(result.model_dump_json()), result)
        for expected in FIXTURE["accepted"] + FIXTURE["mapping_review"]:
            with self.subTest(key=expected["key"]):
                actual = result.fields[expected["key"]]
                self.assertEqual(actual.value, expected["value"])
                self.assertEqual(actual.unit, expected.get("unit"))
                self.assertEqual(actual.evidence.page, expected["page"])
                self.assertEqual(actual.evidence.section, expected["section"])
                self.assertEqual(actual.evidence.label, expected["label"])
                raw = " ".join(" ".join(actual.evidence.rows).split())
                self.assertIn(expected["raw"], raw)
                if "modifier" in expected:
                    self.assertEqual(actual.modifier, expected["modifier"])

    def test_would_not_take_rotating_diameter_from_wrong_section(self):
        result = self.extract(self.layout.replace(self.diameter_row, ""))
        self.assertEqual(result.fields["table_top.diameter"].status, "missing")
        self.assertEqual(result.fields["allowed_loading.rotating_diameter"].value, "2000")

    def test_wrong_unit_and_duplicate_remain_withheld(self):
        for replacement, reason in [
            (self.diameter_row.replace("mm", "kg"), "unexpected_unit"),
            (self.diameter_row + "\n" + self.diameter_row.replace("410", "420"), "ambiguous"),
        ]:
            with self.subTest(reason=reason):
                actual = self.extract(self.layout.replace(self.diameter_row, replacement))
                record = actual.fields["table_top.diameter"]
                self.assertEqual(record.status, "flagged")
                self.assertEqual(record.reason, reason)
                self.assertNotIn("value", record.model_dump())

    def test_schema_rejects_an_accepted_value_on_a_flag(self):
        result = self.extract(self.layout).model_dump()
        result["fields"]["table_top.diameter"] = {
            "status": "flagged", "reason": "value_mismatch", "evidence": [], "value": "2000"
        }
        with self.assertRaises(ValidationError):
            Extraction.model_validate(result)

    def test_wrong_article_fails(self):
        with self.assertRaisesRegex(ValueError, "Expected article"):
            self.extract(self.layout.replace(FIXTURE["article_number"], "4-815-911-0156"))
