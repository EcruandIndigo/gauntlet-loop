import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_validate_contract import VALID
from validate_completion import validate_completion


def digest(value):
    return hashlib.sha256(value).hexdigest()


class CompletionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.workspace = self.root / "workspace"
        self.state = self.root / "state"
        self.workspace.mkdir()
        (self.state / "evidence").mkdir(parents=True)
        self.artifact = self.workspace / "result.txt"
        self.artifact.write_text("final output")
        self.contract_file = self.state / "contract.json"
        self.contract = copy.deepcopy(VALID)
        self.contract["require_independent_review"] = True
        self.contract["candidate_paths"] = ["result.txt"]
        self.candidate = {"result.txt": digest(self.artifact.read_bytes())}
        self.candidate_id = digest(json.dumps(self.candidate, sort_keys=True, separators=(",", ":")).encode())
        self.set_contract()
        self.terminal = {
            "record": "terminal", "version": 1, "cycle": 1, "status": "PASSED",
            "contract_sha256": digest(self.contract_file.read_bytes()),
            "candidate": self.candidate,
            "checks": {"AC-01": self.observation("AC-01", "command", "check")},
            "integration": self.observation("integration", "observation", "readback"),
            "review": {
                **self.observation("review", "artifact", "review"),
                "mode": "independent", "task_id": "review-123", "no_inherited_history": True,
            },
        }

    def set_contract(self):
        self.contract_file.write_text(json.dumps(self.contract))

    def observation(self, name, kind, basis):
        f = self.state / "evidence" / name
        f.write_text(f"{name}: independently observed expected output")
        return {"status": "pass", "candidate_id": self.candidate_id,
                "contract_sha256": digest(self.contract_file.read_bytes()), "kind": kind,
                "basis": basis, "evidence": "evidence/" + name, "sha256": digest(f.read_bytes())}

    def validate(self, rows=None):
        return validate_completion(self.contract_file, self.workspace, [self.terminal] if rows is None else rows)

    def test_first_complete_cycle_passes_without_using_budget(self):
        self.assertEqual(self.validate(), [])

    def test_pass_requires_the_full_frozen_candidate_manifest(self):
        self.contract["candidate_paths"].append("pending.txt")
        self.set_contract()
        self.terminal["contract_sha256"] = digest(self.contract_file.read_bytes())
        self.assertTrue(any("candidate_paths" in e for e in self.validate()))

    def test_advisory_only_run_cannot_be_marked_passed(self):
        self.contract["mode"] = "advisory"
        self.contract["criteria"][0]["blocking"] = False
        self.set_contract()
        self.terminal["contract_sha256"] = digest(self.contract_file.read_bytes())
        self.assertTrue(any("advisory" in e for e in self.validate()))
        self.terminal.update(status="ADVISORY_COMPLETE", reason="Advisory observations returned.")
        self.assertEqual(self.validate(), [])

    def test_observation_gate_needs_direct_readback(self):
        self.contract["criteria"][0]["evidence"] = "observation"
        self.set_contract()
        self.terminal["contract_sha256"] = digest(self.contract_file.read_bytes())
        self.terminal["checks"]["AC-01"] = self.observation("AC-01", "observation", "tool_ack")
        self.assertTrue(any("AC-01" in e and "readback" in e for e in self.validate()))

    def test_legacy_contract_cannot_make_a_new_pass(self):
        self.contract["version"] = 1
        self.set_contract()
        self.terminal["contract_sha256"] = digest(self.contract_file.read_bytes())
        self.assertTrue(any("legacy" in e for e in self.validate()))

    def test_dirty_candidate_change_invalidates_evidence(self):
        self.artifact.write_text("changed after the review")
        self.assertTrue(any("candidate" in e for e in self.validate()))

    def test_new_candidate_rejects_old_critic_and_checks(self):
        self.artifact.write_text("new output")
        self.terminal["candidate"]["result.txt"] = digest(self.artifact.read_bytes())
        self.assertTrue(any("review" in e and "candidate" in e for e in self.validate()))
        self.assertTrue(any("AC-01" in e and "candidate" in e for e in self.validate()))

    def test_amended_contract_requires_new_evidence(self):
        self.contract["mission"] += " Changed."
        self.set_contract()
        self.terminal["contract_sha256"] = digest(self.contract_file.read_bytes())
        self.assertTrue(any("AC-01" in e and "contract" in e for e in self.validate()))

    def test_degraded_critic_cannot_pass_blocking_independence(self):
        self.terminal["review"].update(mode="degraded", no_inherited_history=False)
        self.assertTrue(any("independent" in e for e in self.validate()))

    def test_forked_or_unidentified_critic_cannot_claim_independent(self):
        for change in ({"no_inherited_history": False}, {"task_id": ""}):
            with self.subTest(change=change):
                original = self.terminal["review"].copy()
                self.terminal["review"].update(change)
                self.assertTrue(any("independent" in e for e in self.validate()))
                self.terminal["review"] = original

    def test_missing_or_tampered_evidence_is_rejected(self):
        f = self.state / "evidence" / "integration"
        f.write_text("changed")
        self.assertTrue(any("integration" in e and "sha256" in e for e in self.validate()))
        f.unlink()
        self.assertTrue(any("integration" in e and "file" in e for e in self.validate()))

    def test_integration_requires_outcome_readback_not_tool_acknowledgment(self):
        self.terminal["integration"]["basis"] = "tool_ack"
        self.assertTrue(any("readback" in e for e in self.validate()))

    def test_missing_failing_or_unknown_blocking_check_is_rejected(self):
        for status in ("fail", "unproven", "missing"):
            with self.subTest(status=status):
                original = copy.deepcopy(self.terminal["checks"])
                if status == "missing":
                    del self.terminal["checks"]["AC-01"]
                else:
                    self.terminal["checks"]["AC-01"]["status"] = status
                self.assertTrue(any("AC-01" in e for e in self.validate()))
                self.terminal["checks"] = original

    def test_human_gate_does_not_accept_a_generic_command(self):
        self.contract["criteria"][0].update(gate="human", evidence="approval")
        self.set_contract()
        self.terminal["contract_sha256"] = digest(self.contract_file.read_bytes())
        self.terminal["checks"]["AC-01"] = self.observation("AC-01", "command", "check")
        self.assertTrue(any("approval" in e for e in self.validate()))

    def test_stopped_preserves_honest_nonpass_without_success_evidence(self):
        stop = self.terminal.copy()
        stop.update(status="STOPPED", cycle=0, reason="User canceled before work began.")
        for name in ("review", "checks", "integration", "candidate"):
            stop.pop(name)
        self.assertEqual(self.validate([stop]), [])
        self.assertTrue(self.validate([stop, self.terminal]))

    def test_blocked_with_degraded_review_and_reason_is_valid_nonpass(self):
        stop = self.terminal.copy()
        stop.update(status="BLOCKED", reason="Required independent review unavailable.")
        stop["review"] = {"mode": "degraded"}
        self.assertEqual(self.validate([stop]), [])

    def test_cycle_ceiling_is_honored(self):
        self.terminal["cycle"] = 4
        self.assertTrue(any("cycle" in e for e in self.validate()))

    def test_malformed_ledger_enum_fails_without_exception(self):
        self.terminal["status"] = []
        self.assertTrue(self.validate())

    def test_escape_from_workspace_or_state_is_rejected(self):
        (self.root / "outside").write_text("outside")
        self.terminal["candidate"]["../outside"] = digest(b"outside")
        self.terminal["integration"]["evidence"] = "../outside"
        errors = self.validate()
        self.assertTrue(any("candidate" in e and "path" in e for e in errors))
        self.assertTrue(any("integration" in e and "path" in e for e in errors))

    def test_cli_reads_actual_files_and_refuses_an_edit_after_pass(self):
        script = Path(__file__).with_name("validate_completion.py")
        ledger = self.state / "ledger.jsonl"
        ledger.write_text(json.dumps(self.terminal) + "\n")
        cmd = ["python3", "-B", str(script), str(self.contract_file), str(ledger), "--workspace", str(self.workspace)]
        result = subprocess.run(cmd, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"PASSED", result.stdout)
        self.artifact.write_text("an edit after review")
        result = subprocess.run(cmd, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"candidate", result.stderr)


if __name__ == "__main__":
    unittest.main()
