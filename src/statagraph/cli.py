from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .database_indexer import (
    build_database_index,
    database_profile,
    load_database_index,
    save_database_index,
    search_database_files,
    search_database_variables,
    search_databases,
)
from .concept_audit import audit_concept, load_questionnaire_rows, note_hits
from .survey_rules import add_survey_rules_parser
from .indexer import (
    build_index,
    dataset_lineage,
    find_log_results,
    find_regressions,
    find_variable,
    get_log_errors,
    load_or_build,
    save_index,
    search_history,
    search_logs,
)


def _print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def cmd_index(args: argparse.Namespace) -> int:
    index = build_index(args.project)
    target = save_index(index, args.project)
    _print_json({"status": "ok", "index": target.as_posix(), "summary": index["summary"]})
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    _print_json(index["summary"])
    return 0


def cmd_find_variable(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    result = find_variable(index, args.name)
    if result is None:
        _print_json({"found": False, "variable": args.name})
        return 1
    _print_json({"found": True, "variable": args.name, **result})
    return 0


def cmd_find_regressions(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    result = find_regressions(index, x=args.x, y=args.y)
    _print_json({"count": len(result), "regressions": result})
    return 0


def cmd_dataset_lineage(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    result = dataset_lineage(index, args.dataset)
    _print_json(result)
    return 0 if result.get("found") else 1


def cmd_table_sources(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    _print_json({"count": len(index.get("outputs", [])), "outputs": index.get("outputs", [])})
    return 0


def cmd_calls(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    rows = index.get("calls", [])
    if args.target:
        target_name = Path(args.target).name
        rows = [row for row in rows if Path(row.get("target", "")).name == target_name]
    _print_json({"count": len(rows), "calls": rows})
    return 0


def cmd_search_logs(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    rows = search_logs(index, args.query, limit=args.limit)
    _print_json({"query": args.query, "count": len(rows), "matches": rows})
    return 0 if rows else 1


def cmd_log_results(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    rows = find_log_results(index, x=args.x, y=args.y, task=args.task, p_lt=args.p_lt)
    _print_json({"count": len(rows), "results": rows})
    return 0 if rows else 1


def cmd_log_errors(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    rows = get_log_errors(index)
    _print_json({"count": len(rows), "errors": rows})
    return 0 if rows else 1


def cmd_search_history(args: argparse.Namespace) -> int:
    index = load_or_build(args.project, rebuild=args.rebuild)
    rows = search_history(
        index,
        query=args.query,
        branch=args.branch,
        task=args.task,
        status=args.status,
        limit=args.limit,
    )
    _print_json({
        "query": args.query,
        "branch": args.branch,
        "task": args.task,
        "status": args.status,
        "count": len(rows),
        "records": rows,
    })
    return 0 if rows else 1



def cmd_index_databases(args: argparse.Namespace) -> int:
    index = build_database_index(args.control_root)
    target = save_database_index(index, args.control_root, output=args.output)
    _print_json({"status": "ok", "index": target.as_posix(), "summary": index["summary"]})
    return 0


def cmd_search_databases(args: argparse.Namespace) -> int:
    index = load_database_index(args.control_root, rebuild=args.rebuild)
    rows = search_databases(index, query=args.query or "", limit=args.limit)
    _print_json({"query": args.query, "count": len(rows), "datasets": rows})
    return 0 if rows else 1


def cmd_search_database_files(args: argparse.Namespace) -> int:
    index = load_database_index(args.control_root, rebuild=args.rebuild)
    rows = search_database_files(
        index, query=args.query or "", dataset_id=args.dataset_id, limit=args.limit
    )
    _print_json({"query": args.query, "dataset_id": args.dataset_id, "count": len(rows), "files": rows})
    return 0 if rows else 1


def cmd_search_database_variables(args: argparse.Namespace) -> int:
    index = load_database_index(args.control_root, rebuild=args.rebuild)
    rows = search_database_variables(
        index,
        query=args.query,
        dataset_id=args.dataset_id,
        file_query=args.file,
        limit=args.limit,
    )
    _print_json({
        "query": args.query,
        "dataset_id": args.dataset_id,
        "file": args.file,
        "count": len(rows),
        "variables": rows,
    })
    return 0 if rows else 1


def cmd_database_profile(args: argparse.Namespace) -> int:
    index = load_database_index(args.control_root, rebuild=args.rebuild)
    result = database_profile(index, args.dataset_id)
    _print_json(result)
    return 0 if result.get("found") else 1


def cmd_audit_concept(args: argparse.Namespace) -> int:
    """Read-only construct evidence triage; does not approve variable definitions."""
    project = Path(args.project).resolve()
    mapping = (project / (args.questionnaire_map or "research_graph/questionnaire_items.csv")).resolve()
    if not mapping.is_relative_to(project):
        raise ValueError("questionnaire map must be inside project")
    if args.questionnaire_map and not mapping.is_file():
        raise FileNotFoundError(mapping)
    rows = load_questionnaire_rows(mapping, args.concept, args.dataset_id) if mapping.is_file() else []
    notes = note_hits(project, args.notes, [args.concept, *args.term, args.target or ""])
    project_index = load_or_build(project, rebuild=args.rebuild)
    database_index = load_database_index(args.control_root, rebuild=args.rebuild) if args.control_root else None
    report = audit_concept(
        project_index, database_index, args.concept, args.dataset_id,
        target=args.target, terms=args.term, questionnaire_rows=rows,
        notes=notes, candidate_limit=args.limit,
    )
    report["questionnaire_map"] = mapping.relative_to(project).as_posix() if mapping.is_file() else None
    if args.output:
        output = (project / args.output).resolve()
        if not output.is_relative_to(project):
            raise ValueError("output must be inside project")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _print_json(report)
    return 0


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project", help="Path to the Stata project")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild the index before querying")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="statagraph", description="Research-aware lineage for Stata projects")
    sub = parser.add_subparsers(dest="command", required=True)
    add_survey_rules_parser(sub)

    p = sub.add_parser("index", help="Build .statagraph/index.json")
    p.add_argument("project")
    p.set_defaults(func=cmd_index)

    p = sub.add_parser("summary", help="Show project index summary")
    _add_common(p)
    p.set_defaults(func=cmd_summary)

    p = sub.add_parser("find-variable", help="Show where a variable is created and used")
    _add_common(p)
    p.add_argument("name")
    p.set_defaults(func=cmd_find_variable)

    p = sub.add_parser("find-regressions", help="Find regressions by X and/or Y")
    _add_common(p)
    p.add_argument("--x")
    p.add_argument("--y")
    p.set_defaults(func=cmd_find_regressions)

    p = sub.add_parser("dataset-lineage", help="Trace upstream/downstream datasets")
    _add_common(p)
    p.add_argument("dataset")
    p.set_defaults(func=cmd_dataset_lineage)

    p = sub.add_parser("table-sources", help="List estimate/table output commands")
    _add_common(p)
    p.set_defaults(func=cmd_table_sources)

    p = sub.add_parser("calls", help="List do/run/include relationships")
    _add_common(p)
    p.add_argument("--target")
    p.set_defaults(func=cmd_calls)

    p = sub.add_parser("search-logs", help="Search raw Stata logs plus structured log metadata/results")
    _add_common(p)
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_search_logs)

    p = sub.add_parser("log-results", help="Find structured regression results recovered from Stata logs")
    _add_common(p)
    p.add_argument("--x", help="Coefficient/variable name")
    p.add_argument("--y", help="Outcome variable")
    p.add_argument("--task", help="TASK_ID or substring")
    p.add_argument("--p-lt", type=float, help="Keep matched coefficients with p below this threshold")
    p.set_defaults(func=cmd_log_results)

    p = sub.add_parser("log-errors", help="List Stata runtime r(#) errors found in logs")
    _add_common(p)
    p.set_defaults(func=cmd_log_errors)

    p = sub.add_parser(
        "search-history",
        help="Search unified experiment history across Stata logs, research_logs/*.md, and BRANCH_REGISTRY.md",
    )
    _add_common(p)
    p.add_argument("query", nargs="?", help="Free-text query across structured history and source text")
    p.add_argument("--branch", help="Filter by BRANCH_ID")
    p.add_argument("--task", help="Filter by TASK_ID")
    p.add_argument("--status", help="Filter by status/decision such as KEEP, CLOSED_NULL, DONE")
    p.add_argument("--limit", type=int, default=30)
    p.set_defaults(func=cmd_search_history)


    p = sub.add_parser("index-databases", help="Build a metadata-only microdata database graph")
    p.add_argument("control_root", help="Path to the local gaolingxi/data control clone")
    p.add_argument("--output", help="Optional output path; default is <control_root>/.statagraph/database_index.json")
    p.set_defaults(func=cmd_index_databases)

    p = sub.add_parser("search-databases", help="Search the central database catalog")
    p.add_argument("control_root", help="Path to the local gaolingxi/data control clone")
    p.add_argument("query", nargs="?", help="Dataset name, ID, or category")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--rebuild", action="store_true")
    p.set_defaults(func=cmd_search_databases)

    p = sub.add_parser("search-database-files", help="Search files within registered datasets")
    p.add_argument("control_root", help="Path to the local gaolingxi/data control clone")
    p.add_argument("query", nargs="?", help="File name, path, or extension")
    p.add_argument("--dataset-id")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--rebuild", action="store_true")
    p.set_defaults(func=cmd_search_database_files)

    p = sub.add_parser("search-database-variables", help="Search variable names and labels across microdata")
    p.add_argument("control_root", help="Path to the local gaolingxi/data control clone")
    p.add_argument("query", help="Variable name or label, in Chinese or English")
    p.add_argument("--dataset-id", help="Restrict to one dataset, e.g. cfps or chfs")
    p.add_argument("--file", help="Restrict to a file path/name substring")
    p.add_argument("--limit", type=int, default=50)
    p.add_argument("--rebuild", action="store_true")
    p.set_defaults(func=cmd_search_database_variables)

    p = sub.add_parser("database-profile", help="Show one database's files, waves, and variable metadata")
    p.add_argument("control_root", help="Path to the local gaolingxi/data control clone")
    p.add_argument("dataset_id", help="Stable dataset ID, e.g. cfps, chfs, csmar")
    p.add_argument("--rebuild", action="store_true")
    p.set_defaults(func=cmd_database_profile)


    p = sub.add_parser("audit-concept", help="Cross-check survey concept, metadata, Stata lineage, and optional questionnaire evidence")
    p.add_argument("project", help="Path to the research project")
    p.add_argument("concept", help="Economic concept, e.g. 家庭消费")
    p.add_argument("--dataset-id", required=True, help="Central registered dataset ID, e.g. chfs")
    p.add_argument("--control-root", help="Central gaolingxi/data control clone (metadata only)")
    p.add_argument("--target", help="Constructed Stata variable to trace")
    p.add_argument("--term", action="append", default=[], help="Additional raw-field/label search term (repeatable)")
    p.add_argument("--questionnaire-map", help="Project-local question evidence CSV; defaults to research_graph/questionnaire_items.csv if it exists")
    p.add_argument("--notes", action="append", default=[], help="Explicit project-local Markdown/text source to search (repeatable)")
    p.add_argument("--output", help="Optional project-local JSON report path")
    p.add_argument("--limit", type=int, default=60, help="Maximum metadata candidates to show")
    p.add_argument("--rebuild", action="store_true", help="Rebuild both indexes")
    p.set_defaults(func=cmd_audit_concept)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    raise SystemExit(args.func(args))


if __name__ == "__main__":
    main()
