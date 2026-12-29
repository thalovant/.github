"""The own-runner action, run as it is written, with a stand-in for GitHub."""

import os
import pathlib
import subprocess
import tempfile
import unittest

import yaml

ACTION = pathlib.Path(__file__).resolve().parents[1] / "actions/own-runner/action.yml"
SCRIPT = yaml.safe_load(ACTION.read_text(encoding="utf-8"))["runs"]["steps"][0]["run"]
# Logs each call; answers a start with success or not, and a look with $STATE for the run that was asked for.
GH = """
gh() {
  echo "$*" >> "${LOG}"
  case "$*" in
    */dispatches*) [ "${STARTS}" = yes ] ;;
    *per_page*)
      asked=$(sed -nE 's/.*inputs\\[asked\\]=([^ ]+).*/\\1/p' "${LOG}")
      jq -r "${@: -1}" <<< "{\\"workflow_runs\\": [
        {\\"id\\": 1, \\"display_title\\": \\"Own runner 9-9-9\\", \\"status\\": \\"completed\\", \\"conclusion\\": \\"success\\"},
        {\\"id\\": 7, \\"display_title\\": \\"Own runner ${asked}\\", ${STATE}}]}" ;;
  esac
}
"""
FREE = '"status": "completed", "conclusion": "success"'
WAITING = '"status": "queued", "conclusion": null'


def ask(private="true", starts="yes", state=FREE):
    """The runner it chose, and what it asked GitHub."""
    with tempfile.NamedTemporaryFile("r") as output, tempfile.NamedTemporaryFile("r") as log:
        subprocess.run(["bash", "-c", GH + SCRIPT], check=True, capture_output=True, timeout=30, env={
            "PATH": os.environ["PATH"], "GITHUB_OUTPUT": output.name, "LOG": log.name, "STARTS": starts,
            "STATE": state, "PRIVATE": private, "BRANCH": "main", "SECONDS_TO_ANSWER": "2",
            "GITHUB_REPOSITORY": "thalovant/a-repository", "GITHUB_RUN_ID": "5", "GITHUB_RUN_ATTEMPT": "1"})
        return output.read().strip(), log.read()


class WhichRunner(unittest.TestCase):
    def test_ours_when_it_answers(self):
        chosen, calls = ask()
        self.assertEqual(chosen, "runs-on=thalovant-tests")
        self.assertNotIn("/cancel", calls)

    def test_githubs_when_ours_is_off_or_busy_and_nothing_is_left_waiting(self):
        chosen, calls = ask(state=WAITING)
        self.assertEqual(chosen, "runs-on=ubuntu-latest")
        self.assertIn("/runs/7/cancel", calls)
        self.assertNotIn("/runs/1/cancel", calls)

    def test_githubs_when_the_question_cannot_be_asked(self):
        self.assertEqual(ask(starts="no")[0], "runs-on=ubuntu-latest")

    def test_never_ours_for_a_repository_that_is_not_private(self):
        for private in ("false", ""):
            chosen, calls = ask(private=private)
            self.assertEqual(chosen, "runs-on=ubuntu-latest")
            self.assertEqual(calls, "")


if __name__ == "__main__":
    unittest.main()
