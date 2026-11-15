import csv
import tempfile
import unittest
from pathlib import Path

from statagraph.concept_audit import (
    QUESTIONNAIRE_COLUMNS, audit_concept, load_questionnaire_rows, note_hits,
)

PROJECT = {"variables": {"total_consump": {
    "depends_on": ["food", "housing", "rowtotal"],
    "created_or_modified_by": [{"file": "construct.do", "line": 3,
                                "raw": "egen total_consump = rowtotal(food housing)"}]}}}
DATA = {"variables": [
    {"dataset_id": "chfs", "variable": "food", "label": "食品消费", "relative_path": "CHFS/2019/hh.dta", "year": 2019,
     "registry_status": "VERIFIED", "source_metadata_file": "metadata/CHFS/variables.csv", "source_row": 16},
    {"dataset_id": "chfs", "variable": "housing", "label": "住房消费", "relative_path": "CHFS/2019/hh.dta", "year": 2019,
     "registry_status": "VERIFIED", "source_metadata_file": "metadata/CHFS/variables.csv", "source_row": 17},
    {"dataset_id": "cfps", "variable": "foo", "label": "家庭消费", "relative_path": "CFPS/2018/hh.dta"},
]}


class ConceptAuditTests(unittest.TestCase):
    def test_missing_map_not_automatically_approved(self):
        report = audit_concept(PROJECT, DATA, "家庭消费", "chfs", target="total_consump", terms=["消费"])
        self.assertEqual(report["status"], "REVIEW_REQUIRED")
        self.assertEqual({x["variable"] for x in report["metadata_candidates"]}, {"food", "housing"})
        self.assertIn("QUESTIONNAIRE_NOT_MAPPED", [x["code"] for x in report["review_flags"]])
        self.assertIn("ROW_AGGREGATION_REVIEW", [x["code"] for x in report["review_flags"]])

    def test_mapped_omitted_component_flags_only_static_evidence(self):
        rows = [{"concept": "家庭消费", "dataset_id": "chfs", "wave": "2019", "variable": "medical",
                 "question_id": "Q3", "question_text": "医疗消费", "universe": "all", "skip_rule": "none",
                 "component_role": "sum", "evidence_source": "questionnaire.pdf#p12", "review_status": "draft"}]
        report = audit_concept(PROJECT, DATA, "家庭消费", "chfs", target="total_consump", questionnaire_rows=rows)
        self.assertIn("NOT_STATICALLY_LINKED", [x["code"] for x in report["review_flags"]])
        self.assertEqual(report["questionnaire_items"][0]["review_status"], "draft")

    def test_questionnaire_csv_and_notes_safe(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / "notes.md").write_text("家庭消费由食品和住房构造\n", encoding="utf8")
            csvpath = p / "items.csv"
            with csvpath.open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(QUESTIONNAIRE_COLUMNS))
                w.writeheader()
                w.writerow({"concept": "家庭消费", "dataset_id": "chfs", "variable": "food", "question_id": "Q1"})
                w.writerow({"concept": "个人消费", "dataset_id": "chfs", "variable": "food", "question_id": "Q1"})
            self.assertEqual(len(load_questionnaire_rows(csvpath, "家庭消费", "chfs")), 1)
            self.assertEqual(note_hits(p, ["notes.md"], ["消费"])[0]["line"], 1)
            with self.assertRaises(ValueError):
                note_hits(p, ["../outside.txt"], ["消费"])

    def test_nonverified_path_never_invented(self):
        data = {"variables": [{"dataset_id": "chfs", "variable": "income", "label": "家庭收入",
                              "registry_status": "BLOCKED", "local_path_relative": None}]}
        report = audit_concept({"variables": {}}, data, "家庭收入", "chfs")
        self.assertIsNone(report["metadata_candidates"][0]["local_path_relative"])
        self.assertEqual(report["status"], "REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main()
