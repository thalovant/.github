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
SCRIPT = next(step["run"] for step in JOBS["gate"]["steps"] if step.get("id") == "left")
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

    def test_a_list_that_is_not_json_fails_rather_than_skips(self):
        with self.assertRaises(subprocess.CalledProcessError):
            left("true", "3.14")

    def test_the_job_is_skipped_only_when_nothing_is_left(self):
        self.assertEqual(JOBS["test"]["if"], "${{ !cancelled() && needs.gate.outputs.versions != '[]' }}")


if __name__ == "__main__":
    unittest.main()
