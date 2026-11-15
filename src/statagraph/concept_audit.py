"""Evidence-first survey construct audit. No microdata reads or automatic repairs.

This is a triage/indexing tool, not a questionnaire interpreter. Results are
always REVIEW_REQUIRED until a researcher checks original source instruments.
"""
from __future__ import annotations

import csv
import re
from collections import deque
from pathlib import Path
from typing import Any

QUESTIONNAIRE_COLUMNS = (
    "concept", "dataset_id", "wave", "variable", "question_id",
    "question_text", "universe", "skip_rule", "component_role",
    "evidence_source", "review_status",
)
EXPR_HELPERS = {"rowtotal", "rowmean", "rownonmiss", "rowmiss", "sum", "total", "nvals", "max", "min", "mean", "cond", "missing", "_n", "_N"}


def _norm(value: Any) -> str:
    return re.sub(r"[\W_]+", "", str(value or "").casefold(), flags=re.UNICODE)


def load_questionnaire_rows(path: str | Path, concept: str, dataset_id: str) -> list[dict[str, str]]:
    """Read explicitly curated CSV evidence; never infer question logic from labels."""
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = set(QUESTIONNAIRE_COLUMNS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError("questionnaire map missing columns: " + ", ".join(sorted(missing)))
        return [
            {column: str(row.get(column) or "").strip() for column in QUESTIONNAIRE_COLUMNS}
            for row in reader
            if _norm(row.get("concept")) == _norm(concept)
            and _norm(row.get("dataset_id")) == _norm(dataset_id)
        ]


def note_hits(project: str | Path, paths: list[str], terms: list[str], limit: int = 15) -> list[dict[str, Any]]:
    """Search only explicitly selected Markdown/text references inside project."""
    root = Path(project).resolve()
    needles = [_norm(term) for term in terms if _norm(term)]
    found: list[dict[str, Any]] = []
    for entry in paths:
        path = (root / entry).resolve()
        if not path.is_relative_to(root) or path.suffix.lower() not in {".md", ".txt"}:
            raise ValueError("notes must be .md/.txt files within the project")
        if not path.is_file():
            raise FileNotFoundError(path)
        if path.stat().st_size > 2_000_000:
            raise ValueError("note file too large (2MB cap): " + str(path))
        for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if any(needle in _norm(line) for needle in needles):
                found.append({"file": path.relative_to(root).as_posix(), "line": line_no,
                              "excerpt": line.strip()[:300], "source_type": "search_hint_not_questionnaire_verification"})
                if len(found) >= limit:
                    return found
    return found


def _lineage(index: dict[str, Any], target: str, max_depth: int = 5) -> dict[str, Any]:
    variables = index.get("variables", {})
    if target not in variables:
        return {"target": target, "found": False, "nodes": [], "raw_dependency_names": []}
    nodes: list[dict[str, Any]] = []
    visited: set[str] = set()
    queue: deque[tuple[str, int]] = deque([(target, 0)])
    leaves: set[str] = set()
    while queue and len(nodes) < 150:
        name, depth = queue.popleft()
        if name in visited:
            continue
        visited.add(name)
        record = variables.get(name)
        if record is None:
            if _norm(name) not in {_norm(x) for x in EXPR_HELPERS}:
                leaves.add(name)
            continue
        deps = [x for x in record.get("depends_on", []) if x != name and x.casefold() not in EXPR_HELPERS]
        sources = record.get("created_or_modified_by", [])
        nodes.append({"variable": name, "depth": depth, "depends_on": deps,
                      "code_locations": [{"file": s.get("file"), "line": s.get("line"),
                                          "action": s.get("action"), "raw": s.get("raw")}
                                         for s in sources[:12]]})
        if depth < max_depth:
            queue.extend((dep, depth + 1) for dep in deps)
        else:
            leaves.update(deps)
    all_names = {target, *visited, *leaves}
    return {"target": target, "found": True, "nodes": nodes,
            "raw_dependency_names": sorted(all_names),
            "limits": "Static Stata parsing cannot fully expand macros, loops, aliases, or external merges."}


def _score(record: dict[str, Any], terms: list[str], dependencies: set[str]) -> int:
    name = _norm(record.get("variable"))
    label = _norm(record.get("label"))
    score = 0
    if name in dependencies:
        score = 120
    for query in terms:
        t = _norm(query)
        if not t:
            continue
        if name == t:
            score = max(score, 110)
        elif label == t:
            score = max(score, 100)
        elif t in name:
            score = max(score, 80)
        elif t in label:
            score = max(score, 70)
    return score


def audit_concept(
    project_index: dict[str, Any], database_index: dict[str, Any] | None,
    concept: str, dataset_id: str, target: str | None = None,
    terms: list[str] | None = None, questionnaire_rows: list[dict[str, str]] | None = None,
    notes: list[dict[str, Any]] | None = None, candidate_limit: int = 60,
) -> dict[str, Any]:
    """Produce a reproducible evidence queue, not an assertion of validity."""
    terms = [concept, *(terms or [])]
    lineage = _lineage(project_index, target) if target else None
    deps = {_norm(x) for x in (lineage or {}).get("raw_dependency_names", [])}
    candidates: list[dict[str, Any]] = []
    if database_index is not None:
        for variable in database_index.get("variables", []):
            if _norm(variable.get("dataset_id")) != _norm(dataset_id):
                continue
            score = _score(variable, terms, deps)
            if score:
                candidates.append({key: variable.get(key) for key in (
                    "dataset_id", "variable", "label", "relative_path", "year", "registry_status",
                    "source_metadata_file", "source_row", "local_path_relative"
                )} | {"match_score": score, "evidence_level": "metadata_candidate_not_confirmed_question"})
    candidates.sort(key=lambda x: (-x["match_score"], x.get("year") or 0,
                                   x.get("relative_path") or "", x.get("variable") or ""))
    candidate_count = len(candidates)
    candidates = candidates[: max(0, candidate_limit)]
    questionnaire_rows = questionnaire_rows or []
    flags: list[dict[str, str]] = []

    def flag(code: str, detail: str) -> None:
        flags.append({"code": code, "detail": detail})

    if database_index is None:
        flag("DATABASE_INDEX_NOT_PROVIDED", "Supply --control-root for central variable metadata candidates")
    elif candidate_count == 0:
        flag("NO_MATCHING_METADATA", "No matching names/labels; this does not prove the concept is absent")
    if not questionnaire_rows:
        flag("QUESTIONNAIRE_NOT_MAPPED", "No question-level evidence supplied; cannot infer skip logic or true missingness")
    else:
        for row in questionnaire_rows:
            if not row.get("evidence_source") or not row.get("question_id"):
                flag("QUESTION_SOURCE_INCOMPLETE", "Question row " + row.get("variable", "?") + " lacks question ID or evidence source")
            if not row.get("universe") or not row.get("skip_rule"):
                flag("UNIVERSE_OR_SKIP_UNDOCUMENTED", "Review applicable respondents/skip rule for " + row.get("variable", "?"))
            if target and lineage and lineage.get("found") and _norm(row.get("variable")) not in deps:
                flag("NOT_STATICALLY_LINKED", row.get("variable", "?") + " appears in map but not static dependencies of " + target + "; check macros/merges and whether omitted")
    if target and lineage and not lineage["found"]:
        flag("TARGET_NOT_INDEXED", target + " not found among statically created variables")
    if target and lineage and lineage.get("found"):
        for node in lineage["nodes"]:
            for location in node["code_locations"]:
                raw = str(location.get("raw") or "").lower()
                if "rowtotal(" in raw or "rowmean(" in raw:
                    flag("ROW_AGGREGATION_REVIEW", f"{location.get('file')}:{location.get('line')} uses rowtotal/rowmean; verify missing and zero handling")
                if "\`" in raw or "$" in raw:
                    flag("MACRO_EXPANSION_REVIEW", f"{location.get('file')}:{location.get('line')} contains a macro; static dependencies may be incomplete")
    return {
        "concept": concept, "dataset_id": dataset_id, "target": target,
        "status": "REVIEW_REQUIRED", "scope": "Metadata/code/questionnaire-evidence triage only; no microdata accessed",
        "searched_terms": terms, "matching_metadata_total": candidate_count,
        "metadata_candidates": candidates, "stata_lineage": lineage,
        "questionnaire_items": questionnaire_rows, "note_search_hits": notes or [],
        "review_flags": flags,
        "next_step": "Check original questionnaire/codebook and respondent routing, verify component formula and missing/zero handling before approving this construct",
    }
