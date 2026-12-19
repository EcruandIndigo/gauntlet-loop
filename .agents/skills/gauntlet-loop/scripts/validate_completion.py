#!/usr/bin/env python3
"""Check Gauntlet terminal ledger structure and actual candidate/evidence files.

Does not execute checks, adjudicate evidence, authenticate reviews/approvals,
or infer permission. The lead must verify these facts independently.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

from validate_contract import validate_contract

NONPASS = {
    "ADVISORY_COMPLETE", "IMPROVED_NOT_PASSED", "PLATEAUED", "INCONCLUSIVE",
    "BUDGET_EXHAUSTED", "BLOCKED", "STOPPED",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(file: Path) -> str:
    hasher = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            hasher.update(block)
    return hasher.hexdigest()


def canonical_digest(mapping: dict[str, str]) -> str:
    return digest(json.dumps(mapping, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def verify_file(root: Path, relative: Any, expected: Any, label: str, errors: list[str]) -> None:
    if not nonempty(relative) or not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        errors.append(f"{label}: requires a relative path and lowercase sha256")
        return
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts or path == Path("."):
        errors.append(f"{label}: path must remain inside {root.name}")
        return
    try:
        target = root.resolve() / path
        if target.resolve() != target or not target.is_file():
            errors.append(f"{label}: file missing or path is a symlink")
            return
        if file_digest(target) != expected:
            errors.append(f"{label}: actual file sha256 differs")
    except (OSError, ValueError, RuntimeError):
        errors.append(f"{label}: cannot read file")


def validate_completion(contract_path: Path, workspace: Path, rows: Any) -> list[str]:
    raw = contract_path.read_bytes()
    contract = json.loads(raw)
    contract_errors = validate_contract(contract)
    if contract_errors:
        return contract_errors
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
        return ["ledger must contain JSON object records"]
    terminals = [row for row in rows if row.get("record") == "terminal"]
    if len(terminals) != 1 or rows[-1] is not terminals[0]:
        return ["ledger requires exactly one terminal record, last"]

    terminal = terminals[0]
    errors: list[str] = []
    contract_sha = digest(raw)
    if type(terminal.get("version")) is not int or terminal["version"] != 1:
        errors.append("terminal.version must be 1")
    if terminal.get("contract_sha256") != contract_sha:
        errors.append("terminal does not bind the current contract")
    cycle = terminal.get("cycle")
    if type(cycle) is not int or not 0 <= cycle <= contract["budget"]["max_cycles"]:
        errors.append("terminal.cycle is outside the frozen cycle budget")
    status = terminal.get("status")
    if not isinstance(status, str) or (status != "PASSED" and status not in NONPASS):
        return errors + ["terminal has an invalid status"]
    if status != "PASSED":
        if not nonempty(terminal.get("reason")):
            errors.append("non-pass terminal record requires a reason")
        if status == "ADVISORY_COMPLETE" and contract.get("mode") != "advisory":
            errors.append("ADVISORY_COMPLETE requires advisory mode")
        return errors

    if contract.get("mode") == "advisory":
        errors.append("advisory contract cannot report PASSED")
    if contract["version"] != 2:
        errors.append("PASSED requires a version 2 contract; legacy contracts are audit-only")
    if cycle == 0:
        errors.append("PASSED requires at least one completed cycle")
    candidate = terminal.get("candidate")
    if not isinstance(candidate, dict) or not candidate:
        return errors + ["PASSED requires a non-empty candidate file manifest"]
    if set(candidate) != set(contract.get("candidate_paths", [])):
        errors.append("candidate must match all frozen contract candidate_paths")
    for path, sha in candidate.items():
        verify_file(workspace, path, sha, f"candidate {path!r}", errors)
    if any(not isinstance(sha, str) for sha in candidate.values()):
        return errors
    candidate_id = canonical_digest(candidate)
    state = contract_path.parent

    def verify_check(check: Any, label: str, kind: str, basis: str) -> None:
        if not isinstance(check, dict) or check.get("status") != "pass":
            errors.append(f"{label}: requires a passing check")
            return
        if check.get("candidate_id") != candidate_id:
            errors.append(f"{label}: evidence is not bound to the current candidate")
        if check.get("contract_sha256") != contract_sha:
            errors.append(f"{label}: evidence is not bound to the current contract")
        if check.get("kind") != kind or check.get("basis") != basis:
            errors.append(f"{label}: requires {kind} evidence with {basis} basis")
        relative = check.get("evidence")
        if not isinstance(relative, str) or not relative.startswith("evidence/"):
            errors.append(f"{label}: evidence path must be under the run's evidence directory")
        else:
            verify_file(state, relative, check.get("sha256"), label, errors)

    checks = terminal.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    for criterion in contract["criteria"]:
        if criterion["blocking"]:
            kind = criterion["evidence"]
            basis = {"approval": "approval", "observation": "readback"}.get(kind, "check")
            verify_check(checks.get(criterion["id"]), criterion["id"], kind, basis)
    verify_check(terminal.get("integration"), "integration", "observation", "readback")

    review = terminal.get("review")
    modes = ("independent", "degraded", "not_required")
    if not isinstance(review, dict) or review.get("mode") not in modes:
        errors.append("review requires an explicit mode")
    elif review["mode"] == "independent":
        if review.get("no_inherited_history") is not True or not nonempty(review.get("task_id")):
            errors.append("independent review requires identified task with no inherited history")
        verify_check(review, "review", "artifact", "review")
    elif contract.get("require_independent_review", False):
        errors.append("required independent review cannot be degraded or omitted")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    try:
        lines = args.ledger.read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line) for line in lines if line.strip()]
        errors = validate_completion(args.contract, args.workspace, rows)
    except (OSError, ValueError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2
    if errors:
        print("INVALID: " + "\n- ".join(errors), file=sys.stderr)
        return 1
    print(f"VALID TERMINAL RECORD: {rows[-1]['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
