#!/usr/bin/env python3
"""Validate a Gauntlet Loop contract without executing its checks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


GATES = {"deterministic", "comparative", "human"}
EVIDENCE_TYPES = {"command", "artifact", "observation", "approval"}


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and all(_nonempty_string(item) for item in value)


def validate_contract(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["contract must be a JSON object"]

    version = data.get("version")
    if type(version) is not int or version not in (1, 2):
        errors.append("version must be integer 1 (legacy) or 2")
    if not _nonempty_string(data.get("mission")):
        errors.append("mission must be a non-empty string")

    mode = data.get("mode", "run")
    if mode not in ("run", "advisory"):
        errors.append("mode must be run or advisory")
    if not isinstance(data.get("require_independent_review", None if version == 2 else False), bool):
        errors.append("require_independent_review must be a boolean")

    scope = data.get("scope")
    if not isinstance(scope, dict):
        errors.append("scope must be an object")
    else:
        if not _string_list(scope.get("in")) or not scope.get("in"):
            errors.append("scope.in must be a non-empty string array")
        if not _string_list(scope.get("out")):
            errors.append("scope.out must be a string array")

    baseline = data.get("baseline")
    if not isinstance(baseline, dict):
        errors.append("baseline must be an object")
    else:
        if not _nonempty_string(baseline.get("description")):
            errors.append("baseline.description must be a non-empty string")
        if not _string_list(baseline.get("evidence")) or not baseline.get("evidence"):
            errors.append("baseline.evidence must be a non-empty string array")

    authority = data.get("authority")
    if not isinstance(authority, dict):
        errors.append("authority must be an object")
    else:
        if not _string_list(authority.get("may")):
            errors.append("authority.may must be a string array")
        if not _string_list(authority.get("must_stop_before")):
            errors.append("authority.must_stop_before must be a string array")
        may, stops = authority.get("may"), authority.get("must_stop_before")
        if _string_list(may) and _string_list(stops):
            conflicts = {s.strip().casefold() for s in may} & {s.strip().casefold() for s in stops}
            if conflicts:
                errors.append("authority.may conflicts with authority.must_stop_before")

    if not _string_list(data.get("protected_paths")):
        errors.append("protected_paths must be a string array")

    candidate_paths = data.get("candidate_paths")
    if ("candidate_paths" in data or version == 2) and (
        not _string_list(candidate_paths) or not candidate_paths
        or len(set(candidate_paths)) != len(candidate_paths)
        or any(
            path in ("", ".") or not Path(path).parts or Path(path).is_absolute()
            or ".." in Path(path).parts or Path(path).as_posix() != path
            for path in candidate_paths
        )
    ):
        errors.append("candidate_paths must be unique normalized workspace-relative file names")

    criteria = data.get("criteria")
    comparative = False
    blocking = False
    if not isinstance(criteria, list) or not criteria:
        errors.append("criteria must be a non-empty array")
    else:
        seen: set[str] = set()
        for index, criterion in enumerate(criteria):
            prefix = f"criteria[{index}]"
            if not isinstance(criterion, dict):
                errors.append(f"{prefix} must be an object")
                continue
            criterion_id = criterion.get("id")
            if not _nonempty_string(criterion_id):
                errors.append(f"{prefix}.id must be a non-empty string")
            elif criterion_id in seen:
                errors.append(f"{prefix}.id is duplicated: {criterion_id}")
            else:
                seen.add(criterion_id)
            if not _nonempty_string(criterion.get("requirement")):
                errors.append(f"{prefix}.requirement must be a non-empty string")
            gate = criterion.get("gate")
            if not isinstance(gate, str) or gate not in GATES:
                errors.append(f"{prefix}.gate must be one of {sorted(GATES)}")
            comparative = comparative or gate == "comparative"
            evidence = criterion.get("evidence")
            if not isinstance(evidence, str) or evidence not in EVIDENCE_TYPES:
                errors.append(
                    f"{prefix}.evidence must be one of {sorted(EVIDENCE_TYPES)}"
                )
            if version == 2 and gate == "human" and evidence != "approval":
                errors.append(f"{prefix}: human gate requires approval evidence")
            if not _nonempty_string(criterion.get("check")):
                errors.append(f"{prefix}.check must be a non-empty string")
            if not isinstance(criterion.get("blocking"), bool):
                errors.append(f"{prefix}.blocking must be a boolean")
            blocking = blocking or criterion.get("blocking") is True
        if not blocking and mode != "advisory":
            errors.append("run requires at least one blocking criterion; use advisory mode for non-gating reports")

    reference = data.get("reference")
    if comparative:
        if not isinstance(reference, dict):
            errors.append("reference is required for comparative criteria")
        else:
            if not _nonempty_string(reference.get("label")):
                errors.append("reference.label must be a non-empty string")
            if not _nonempty_string(reference.get("source")):
                errors.append("reference.source must be a non-empty string")
            if not _string_list(reference.get("dimensions")) or not reference.get("dimensions"):
                errors.append("reference.dimensions must be a non-empty string array")

    budget = data.get("budget")
    budget_fields = ("max_cycles", "max_parallel_agents", "max_minutes", "max_retries")
    if not isinstance(budget, dict):
        errors.append("budget must be an object")
    else:
        for field in budget_fields:
            value = budget.get(field)
            minimum = 0 if field == "max_retries" else 1
            if type(value) is not int or value < minimum:
                errors.append(f"budget.{field} must be an integer >= {minimum}")

    stop = data.get("stop")
    if not isinstance(stop, dict):
        errors.append("stop must be an object")
    else:
        plateau = stop.get("plateau_cycles")
        if not isinstance(plateau, int) or isinstance(plateau, bool) or plateau < 1:
            errors.append("stop.plateau_cycles must be a positive integer")
        max_cycles = budget.get("max_cycles") if isinstance(budget, dict) else None
        if (
            isinstance(plateau, int)
            and not isinstance(plateau, bool)
            and isinstance(max_cycles, int)
            and not isinstance(max_cycles, bool)
            and plateau > max_cycles
        ):
            errors.append("stop.plateau_cycles cannot exceed budget.max_cycles")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    args = parser.parse_args()

    try:
        data = json.loads(args.contract.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"INVALID: cannot read {args.contract}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"INVALID: malformed JSON at line {exc.lineno}, column {exc.colno}", file=sys.stderr)
        return 2

    errors = validate_contract(data)
    if errors:
        print("INVALID")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"VALID: {args.contract}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
