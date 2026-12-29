"""skill-ci.yml's choice of Python versions, run as it is written."""

import json
import os
import pathlib
import subprocess
import tempfile
import unittest

import yaml

WORKFLOW = pathlib.Path(__file__).resolve().parents[1] / ".github/workflows/skill-ci.yml"
JOBS = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
STEPS = {step["id"]: step for step in JOBS["gate"]["steps"] if "id" in step}
SCRIPT = STEPS["left"]["run"]
ALL = ["3.11", "3.12", "3.14"]


def left(tested, pull_request, every=None):
    """What a push still has to test."""
    with tempfile.NamedTemporaryFile("r") as output:
        subprocess.run(["bash", "-c", SCRIPT], check=True, capture_output=True, env={
            "PATH": os.environ["PATH"], "GITHUB_OUTPUT": output.name, "TESTED": tested,
            "ALL": json.dumps(every or ALL), "PULL_REQUEST": pull_request})
        name, value = output.read().strip().split("=", 1)
    assert name == "versions"
    return value


def owed(runs, answers=True):
    """Whether a push owes the tests of the merge before it, given that merge's successful runs."""
    # GitHub's answer, through the real filter of the step.
    gh = 'gh() { jq "${@: -1}" <<< "${ANSWER}"; }\n' if answers else "gh() { return 1; }\n"
    with tempfile.NamedTemporaryFile("r") as output:
        subprocess.run(["bash", "-c", gh + STEPS["owed"]["run"]], check=True, capture_output=True, env={
            "PATH": os.environ["PATH"], "GITHUB_OUTPUT": output.name, "BEFORE": "a" * 40,
            "GITHUB_REPOSITORY": "thalovant/a-skill",
            "GITHUB_WORKFLOW_REF": "thalovant/a-skill/.github/workflows/ci.yml@refs/heads/main",
            "ANSWER": json.dumps({"workflow_runs": [{"path": path} for path in runs]})})
        return output.read().strip()


class WhatAPushTests(unittest.TestCase):
    def test_everything_when_these_files_were_not_tested(self):
        for tested in ("false", ""):
            for pull_request in ("", '["3.14"]'):
                self.assertEqual(json.loads(left(tested, pull_request)), ALL)

    def test_nothing_when_the_pull_request_ran_them_all(self):
        self.assertEqual(left("true", ""), "[]")
        self.assertEqual(left("true", json.dumps(ALL)), "[]")

    def test_the_others_when_the_pull_request_ran_one(self):
        self.assertEqual(json.loads(left("true", '["3.14"]')), ["3.11", "3.12"])

    def test_an_empty_list_is_no_choice(self):
        """The pull request then ran them all, and the merge has nothing left."""
        self.assertEqual(left("true", "[]"), "[]")
        self.assertIn("inputs.pull-request-python-versions != '[]' &&",
                      JOBS["test"]["strategy"]["matrix"]["python-version"])

    def test_a_prose_merge_runs_what_the_merge_before_it_did_not_finish(self):
        self.assertEqual(owed([".github/workflows/ci.yml"]), "owed=false")
        self.assertEqual(owed([]), "owed=true")
        self.assertEqual(owed([".github/workflows/release.yml"]), "owed=true")
        self.assertEqual(owed([], answers=False), "owed=true")
        guarded = [step for step in JOBS["test"]["steps"] if "run_tests" in step.get("if", "")]
        self.assertEqual(len(guarded), 4)
        for step in guarded:
            self.assertEqual(step["if"], "steps.scope.outputs.run_tests == 'true' || needs.gate.outputs.owed == 'true'")

    def test_a_list_that_is_not_json_fails_rather_than_skips(self):
        with self.assertRaises(subprocess.CalledProcessError):
            left("true", "3.14")

    def test_the_job_is_skipped_only_when_nothing_is_left(self):
        self.assertEqual(JOBS["test"]["if"], "${{ !cancelled() && needs.gate.outputs.versions != '[]' }}")


if __name__ == "__main__":
    unittest.main()
