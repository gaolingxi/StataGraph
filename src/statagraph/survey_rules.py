"""Look up source-reviewed survey rules; never read respondent data."""
from __future__ import annotations

import argparse
import json
import re
import sys
from importlib.resources import files
from pathlib import Path
from typing import Any


def _normalize(value: str) -> str:
    return re.sub(r"[\W_]+", "", value.casefold())


QR_STATUSES = {
    "structural_zero", "missing", "read_amount", "read_interval", "exact_amount"
}


def validate_rules(doc: dict[str, Any]) -> None:
    """Reject dangling or ambiguous routes rather than choose a first match."""
    if doc["schema"] != 1:
        raise ValueError("unsupported questionnaire rules schema")
    if not all(doc[key] for key in ("dataset", "wave", "version", "source")):
        raise ValueError("dataset, wave, version and source are required")
    if not all(doc["source"][key] for key in ("title", "url", "edition")):
        raise ValueError("incomplete source evidence")
    questions = doc["questions"]
    for qid, evidence in questions.items():
        if not qid or not evidence["label"] or type(evidence["page"]) is not int or evidence["page"] < 1:
            raise ValueError("invalid question evidence")
    branches = set()
    for edge in doc["routes"]:
        start, end = edge["from"], edge["to"]
        key = (start, _normalize(edge["condition"]))
        if (
            start not in questions or (end is not None and end not in questions)
            or not key[1] or key in branches or edge["state"] not in QR_STATUSES
            or not edge["rule"]
        ):
            raise ValueError(f"invalid or ambiguous rule at {start}: {edge['condition']}")
        branches.add(key)
    aliases = set()
    for indicator in doc["indicators"]:
        keys = {_normalize(name) for name in [indicator["name"], *indicator["aliases"]]}
        if (
            "" in keys or keys & aliases or not indicator["start"]
            or not set(indicator["start"]) <= questions.keys()
        ):
            raise ValueError(f"invalid or ambiguous indicator: {indicator['name']}")
        aliases.update(keys)


def lookup_rules(
    doc: dict[str, Any], concept: str, question: str | None = None,
    answer: str | None = None,
) -> dict[str, Any]:
    validate_rules(doc)
    if (question is None) != (answer is None):
        raise ValueError("--question and --answer must be supplied together")
    target = _normalize(concept)
    indicator = next(
        (item for item in doc["indicators"]
         if target in {_normalize(x) for x in [item["name"], *item["aliases"]]}),
        None,
    )
    if indicator is None:
        raise ValueError(f"indicator not indexed for this wave/version: {concept}")

    # Follow each documented route as a separate edge, including parallel edges.
    visited = set()
    frontier = list(indicator["start"])
    while frontier:
        source = frontier.pop()
        if source in visited:
            continue
        visited.add(source)
        frontier.extend(
            edge["to"] for edge in doc["routes"]
            if edge["from"] == source and edge["to"] is not None
        )

    questions = {k: v for k, v in doc["questions"].items() if k in visited}
    routes = [
        {**edge, "page": questions[edge["from"]]["page"],
         "value": 0 if edge["state"] == "structural_zero" else None}
        for edge in doc["routes"] if edge["from"] in visited
    ]
    result = {
        "dataset": doc["dataset"], "wave": doc["wave"], "version": doc["version"],
        "source": doc["source"], "indicator": indicator, "questions": questions,
        "routes": routes,
        "scope": "Documented questionnaire rules, not release-field mappings or respondent results.",
    }
    if question is not None and answer is not None:
        match = next(
            (edge for edge in routes if edge["from"].casefold() == question.casefold()
             and _normalize(edge["condition"]) == _normalize(answer)),
            None,
        )
        result["selected_rule"] = match or {
            "state": "unverified", "value": None,
            "rule": "No documented match; do not infer a zero or a data-code mapping.",
        }
    return result


def _command(args: argparse.Namespace) -> int:
    try:
        candidates = (
            [Path(args.rule_file)] if args.rule_file else
            sorted(files("statagraph").joinpath("survey_rule_data").iterdir(), key=lambda p: p.name)
        )
        matched = []
        for path in candidates:
            if not path.name.endswith(".json"):
                continue
            doc = json.loads(path.read_text(encoding="utf-8"))
            if (doc["dataset"], doc["wave"], doc["version"]) == (args.dataset_id, args.wave, args.version):
                matched.append(doc)
        if len(matched) != 1:
            raise ValueError("expected one exact dataset/wave/version match; no cross-wave fallback")
        report = lookup_rules(matched[0], args.concept, args.question, args.answer)
    except (OSError, TypeError, KeyError, ValueError) as exc:
        print(f"survey-rules: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def add_survey_rules_parser(sub: Any) -> None:
    p = sub.add_parser("survey-rules", help="Trace an indicator through source-reviewed questionnaire rules")
    p.add_argument("concept", help="Documented indicator name or alias")
    p.add_argument("--dataset-id", required=True)
    p.add_argument("--wave", required=True, type=int)
    p.add_argument("--version", required=True, help="Exact questionnaire snapshot ID, not a data-release guess")
    p.add_argument("--rule-file", help="Optional local curated JSON to use instead of bundled rules")
    p.add_argument("--question", help="Question ID for a single rule lookup")
    p.add_argument("--answer", help="Documented condition label, not a numeric microdata response code")
    p.set_defaults(func=_command)
