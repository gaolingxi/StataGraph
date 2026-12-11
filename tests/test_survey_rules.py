from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import unittest

from statagraph.cli import build_parser
from statagraph.survey_rules import lookup_rules, validate_rules


DATA = Path(__file__).resolve().parents[1] / "src/statagraph/survey_rule_data/chfs-2017-official-archive-2020.json"


class SurveyRuleTests(unittest.TestCase):
    def test_same_skip_different_meaning(self):
        doc = json.loads(DATA.read_text(encoding="utf-8"))
        expected = {"没有": ("D2109", "structural_zero", 0),
                    "拒答": ("D2109", "missing", None),
                    "不知道": ("D2109", "missing", None),
                    "有": ("D2104", "read_amount", None)}
        for answer, want in expected.items():
            report = lookup_rules(doc, "定期存款", "D2101", answer)
            edge = report["selected_rule"]
            assert (edge["to"], edge["state"], edge["value"]) == want
            assert edge["page"] == 92
        edge = lookup_rules(doc, "定期存款", "D2104", "不知道或拒答金额")["selected_rule"]
        assert (edge["to"], edge["state"]) == ("D2104it", "read_interval")
        edge = lookup_rules(doc, "定期存款", "D2104it", "仅区间")["selected_rule"]
        assert edge["state"] == "missing" and edge["value"] is None
        assert lookup_rules(doc, "定期存款", "D2101", "2")["selected_rule"]["state"] == "unverified"


    def test_bad_rules_fail_closed(self):
        doc = json.loads(DATA.read_text(encoding="utf-8"))
        bad = deepcopy(doc)
        bad["routes"].append(deepcopy(bad["routes"][0]))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            validate_rules(bad)
        bad = deepcopy(doc)
        bad["routes"][0]["to"] = "not_in_questionnaire"
        with self.assertRaises(ValueError):
            validate_rules(bad)


    def test_cli_version_isolation_and_bundled_rules(self):
        parser = build_parser()
        common = ["survey-rules", "定期存款", "--dataset-id", "chfs",
                  "--version", "official-archive-2020"]
        args = parser.parse_args([*common, "--wave", "2017"])
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(args.func(args), 0)
        self.assertEqual(len(json.loads(out.getvalue())["routes"]), 7)
        args = parser.parse_args([*common, "--wave", "2015"])
        err = StringIO()
        with redirect_stderr(err):
            self.assertEqual(args.func(args), 2)
        self.assertIn("no cross-wave fallback", err.getvalue())
