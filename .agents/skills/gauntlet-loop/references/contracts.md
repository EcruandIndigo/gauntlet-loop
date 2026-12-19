# Contract And Verdict Formats

Use these formats to keep the bar stable and the run auditable. Replace examples with
task-specific values; do not leave placeholders in an executable contract.

## Contract

```json
{
  "version": 2,
  "mode": "run",
  "require_independent_review": true,
  "candidate_paths": ["output.txt"],
  "mission": "Implement the requested behavior and demonstrate it in the running product.",
  "scope": {
    "in": ["Requested behavior", "Focused regression coverage"],
    "out": ["Unrelated refactors", "Production deployment"]
  },
  "baseline": {
    "description": "Current behavior and repository state before changes",
    "evidence": ["git rev-parse HEAD", "existing failing reproduction"]
  },
  "authority": {
    "may": ["Edit workspace files", "Run local tests"],
    "must_stop_before": ["External writes", "Deployment", "Destructive actions"]
  },
  "protected_paths": ["tests/acceptance/"],
  "criteria": [
    {
      "id": "AC-01",
      "requirement": "The requested behavior works through the public interface",
      "gate": "deterministic",
      "evidence": "command",
      "check": "project-specific test command",
      "blocking": true
    },
    {
      "id": "AC-02",
      "requirement": "The integrated result matches the supplied reference on declared dimensions",
      "gate": "comparative",
      "evidence": "artifact",
      "check": "same-viewport blind comparison with swapped A/B order",
      "blocking": false
    }
  ],
  "reference": {
    "label": "Named reference artifact",
    "source": "URL or absolute path",
    "dimensions": ["functionality", "clarity", "craft"]
  },
  "budget": {
    "max_cycles": 3,
    "max_parallel_agents": 2,
    "max_minutes": 60,
    "max_retries": 2
  },
  "stop": {
    "plateau_cycles": 2
  }
}
```

Allowed criterion gates are `deterministic`, `comparative`, and `human`. Allowed evidence
types are `command`, `artifact`, `observation`, and `approval`. Version 2 human gates need
actual approval evidence; a script cannot provide it. Use `mode: advisory` only for an
explicitly non-gating evaluation; it cannot end in `PASSED`. Freeze every file that identifies
the candidate. If a path needs to change, record why before amending the contract. Omit
`reference` only when no criterion uses the comparative gate. Version 1 inputs remain readable
for historical audit; version 2 is required for a new validated pass.

## Critic Packet

Give a fresh critic:

1. The mission, scope, and exact criterion IDs.
2. Exact candidate manifest/ID, contract hash, base/diff, and workspace identity.
3. Raw evidence and commands it may rerun.
4. The reference and declared dimensions, when comparative.
5. Protected paths, regression gates, supported checks, and permission boundaries.

Do not include builder messages, rationale, self-assessment, prior verdicts, or a requested
outcome. Verify a clean reviewer task was actually created, record its identity, and do not
widen authority. An unverified or forked review is degraded.

## Critic Verdict

Require this shape:

```text
VERDICT: PASS | FAIL | BLOCKED | INCONCLUSIVE
CRITERIA:
- AC-01: PASS | FAIL | UNPROVEN - <direct evidence or missing evidence>
- AC-02: PASS | FAIL | UNPROVEN - <direct evidence or missing evidence>
LARGEST VERIFIED GAP: <one material gap, or none>
REPRODUCTION: <command, artifact path, screenshot, trace, or observation>
REGRESSION GATES: <checks affected by a revision>
CONFIDENCE: HIGH | MEDIUM | LOW - <brief basis>
```

PASS is invalid when a blocking criterion is absent, unproven, stale, or contradicted by a
higher-priority gate. A subjective preference without evidence remains advisory.

## Ledger Entry

Write one JSON object per cycle to `ledger.jsonl`:

```json
{"cycle":1,"artifact":"git:<sha>","checks":[{"id":"AC-01","status":"pass","evidence":"evidence/test.log"}],"critic":"fail","gap":"Empty-state path is unverified","regressions":[],"next":"Add and run an empty-state acceptance test"}
```

Never rewrite earlier entries. Append contract amendments as their own entry with the user
request or evidence that justified the change.

Use `record: "amendment"` with prior/new contract hashes and justification for amendments.
A cycle record is not a terminal outcome. Distinguish observed, measured, expected, and
unknown when reconciling claims; expected or unknown is not evidence of success.

## Terminal Record

Append exactly one final record with keys `record: "terminal"`, `version: 1` (ledger format),
`cycle`, `status`, and `contract_sha256` (SHA-256 of the exact contract file bytes).

- For `PASSED`, give `candidate` as a JSON object mapping **all** frozen `candidate_paths`
  (normalized workspace-relative paths) to lowercase SHA-256 of current regular-file bytes.
  No symlinks. The candidate ID is SHA-256 of
  `json.dumps(candidate, sort_keys=True, separators=(",", ":")).encode("utf-8")`.
- Give `checks` as an object keyed by criterion ID. Each required check object has
  `status: "pass"`, `candidate_id`, `contract_sha256`, `kind` (the frozen evidence type),
  `basis`, `evidence` (relative path under the run's `evidence/`), and `sha256` (digest
  of that evidence file). Basis is `check` for command/artifact, `readback` for direct
  observation, or `approval` for genuine human approval.
- Give `integration` the same shape with kind `observation`, basis `readback`. Use actual
  integrated output after the last change, not an acknowledgement that an action ran. For
  non-file surfaces, bind a verified export or inspectable snapshot as the candidate and
  capture the integrated readback separately.
- Give `review` a mode: `independent` (same check shape, kind `artifact`, basis `review`,
  plus real `task_id` and `no_inherited_history: true`), `degraded`, or `not_required`.
  A required independent review cannot be degraded or omitted.
- For non-pass, give a concise `reason`, along with the last verified artifact and unresolved
  criteria when they exist. Do not fabricate PASS evidence or append cycles after a terminal.

```bash
python3 <skill-dir>/scripts/validate_completion.py <state-dir>/contract.json <state-dir>/ledger.jsonl --workspace <workspace>
```

The validator checks file bindings, missing files, and stale results. It does not run commands,
authenticate reviewer identity or human approval, judge evidence contents, or infer whether
the frozen manifest captured the full result. The lead must inspect those facts independently.
A structurally valid non-pass record remains a non-pass. Do not rewrite historical ledgers.
