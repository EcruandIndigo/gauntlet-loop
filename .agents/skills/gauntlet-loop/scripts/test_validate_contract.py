#!/usr/bin/env python3

import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from validate_contract import validate_contract


VALID = {
    "version": 2,
    "candidate_paths": ["output.txt"],
    "require_independent_review": False,
    "mission": "Ship a verified behavior.",
    "scope": {"in": ["Behavior"], "out": ["Deployment"]},
    "baseline": {"description": "Current state", "evidence": ["git SHA"]},
    "authority": {
        "may": ["Edit workspace files"],
        "must_stop_before": ["Deploy"],
    },
    "protected_paths": ["tests/accepted"],
    "criteria": [
        {
            "id": "AC-01",
            "requirement": "Behavior works",
            "gate": "deterministic",
            "evidence": "command",
            "check": "pytest",
            "blocking": True,
        }
    ],
    "budget": {
        "max_cycles": 3,
        "max_parallel_agents": 2,
        "max_minutes": 60,
        "max_retries": 2,
    },
    "stop": {"plateau_cycles": 2},
}


class ContractValidationTests(unittest.TestCase):
    def test_accepts_valid_contract(self):
        self.assertEqual(validate_contract(VALID), [])

    def test_rejects_duplicate_criterion_ids(self):
        data = copy.deepcopy(VALID)
        data["criteria"].append(copy.deepcopy(data["criteria"][0]))
        self.assertTrue(any("duplicated" in error for error in validate_contract(data)))

    def test_requires_reference_for_comparative_gate(self):
        data = copy.deepcopy(VALID)
        data["criteria"][0]["gate"] = "comparative"
        data["criteria"][0]["evidence"] = "artifact"
        self.assertIn("reference is required for comparative criteria", validate_contract(data))

    def test_legacy_human_observation_remains_auditable(self):
        data = copy.deepcopy(VALID)
        data["version"] = 1
        del data["candidate_paths"]
        data["criteria"][0].update(gate="human", evidence="observation")
        self.assertEqual(validate_contract(data), [])

    def test_v2_requires_candidate_path_list(self):
        data = copy.deepcopy(VALID)
        del data["candidate_paths"]
        self.assertTrue(any("candidate_paths" in error for error in validate_contract(data)))

    def test_accepts_comparative_reference(self):
        data = copy.deepcopy(VALID)
        data["criteria"][0]["gate"] = "comparative"
        data["criteria"][0]["evidence"] = "artifact"
        data["reference"] = {
            "label": "Reference",
            "source": "/tmp/reference.png",
            "dimensions": ["clarity"],
        }
        self.assertEqual(validate_contract(data), [])

    def test_accepts_requested_parallel_ceiling_without_a_host_constant(self):
        data = copy.deepcopy(VALID)
        data["budget"]["max_parallel_agents"] = 4
        self.assertEqual(validate_contract(data), [])

    def test_rejects_plateau_window_larger_than_cycle_budget(self):
        data = copy.deepcopy(VALID)
        data["stop"]["plateau_cycles"] = 4
        self.assertTrue(any("cannot exceed" in error for error in validate_contract(data)))

    def test_rejects_boolean_budget_value(self):
        data = copy.deepcopy(VALID)
        data["budget"]["max_cycles"] = True
        self.assertTrue(any("max_cycles" in error for error in validate_contract(data)))

    def test_rejects_empty_scope(self):
        data = copy.deepcopy(VALID)
        data["scope"]["in"] = []
        self.assertTrue(any("scope.in" in error for error in validate_contract(data)))

    def test_rejects_boolean_version(self):
        data = copy.deepcopy(VALID)
        data["version"] = True
        self.assertTrue(any("version" in error for error in validate_contract(data)))

    def test_malformed_discriminators_do_not_crash(self):
        for key, value in (("gate", []), ("evidence", {})):
            with self.subTest(key=key):
                data = copy.deepcopy(VALID)
                data["criteria"][0][key] = value
                self.assertTrue(any(key in error for error in validate_contract(data)))

    def test_requires_approval_evidence_for_human_gate(self):
        data = copy.deepcopy(VALID)
        data["criteria"][0]["gate"] = "human"
        self.assertTrue(any("approval" in error for error in validate_contract(data)))
        data["criteria"][0]["evidence"] = "approval"
        self.assertEqual(validate_contract(data), [])

    def test_rejects_conflicting_direct_authority(self):
        data = copy.deepcopy(VALID)
        data["authority"]["may"].append(" deploy ")
        self.assertTrue(any("authority" in error for error in validate_contract(data)))

    def test_allows_zero_retries(self):
        data = copy.deepcopy(VALID)
        data["budget"]["max_retries"] = 0
        self.assertEqual(validate_contract(data), [])

    def test_rejects_nonblocking_only_contract_by_default(self):
        data = copy.deepcopy(VALID)
        data["criteria"][0]["blocking"] = False
        self.assertTrue(any("blocking" in error for error in validate_contract(data)))
        data["mode"] = "advisory"
        self.assertEqual(validate_contract(data), [])

    def test_v2_requires_explicit_independence_decision(self):
        data = copy.deepcopy(VALID)
        del data["require_independent_review"]
        self.assertTrue(any("require_independent_review" in error for error in validate_contract(data)))

    def test_independence_flag_is_boolean(self):
        data = copy.deepcopy(VALID)
        data["require_independent_review"] = "false"
        self.assertTrue(any("require_independent_review" in error for error in validate_contract(data)))

    def test_cli_accepts_valid_contract(self):
        script = Path(__file__).with_name("validate_contract.py")
        with tempfile.TemporaryDirectory() as directory:
            contract = Path(directory) / "contract.json"
            contract.write_text(json.dumps(VALID), encoding="utf-8")
            result = subprocess.run(
                ["python3", "-B", str(script), str(contract)],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("VALID:", result.stdout)


if __name__ == "__main__":
    unittest.main()
