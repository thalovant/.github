"""publish-skill.yml's script, run as it is written, against a stand-in for the API and for GitHub."""

import hashlib
import json
import os
import pathlib
import re
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import yaml

WORKFLOW = pathlib.Path(__file__).resolve().parents[1] / ".github/workflows/publish-skill.yml"
JOB = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["publish"]
SCRIPT = JOB["steps"][-1]["run"]
WHEEL = "thalovant_skill_example-1.2.3-py3-none-any.whl"
CONTENT = b"a wheel"
TOKEN = "header.claims.signature"
ID = "11111111-2222-3333-4444-555555555555"


class Api(BaseHTTPRequestHandler):
    """GitHub's token endpoint and the three marketplace calls, answering what a test sets."""

    def log_message(self, *args):
        pass

    def reply(self, status, body, headers=()):
        raw = json.dumps(body).encode()
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def cut_short(self, status):
        """An answer that stops half way."""
        self.send_response(status)
        self.send_header("Content-Length", "100")
        self.end_headers()
        self.wfile.write(b"{")
        self.close_connection = True

    def handle_call(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.calls.append((self.command, self.path, self.headers.get("Authorization"), body))
        if self.path.startswith("/token"):
            return self.reply(200, {"value": TOKEN})
        if self.path.startswith("/elsewhere"):
            return self.reply(200, {"data": []})
        if self.command == "GET" and self.path.startswith("/v1/marketplace/skills?"):
            return self.reply(*self.server.listing)
        if self.command == "POST":
            if self.server.cut_uploads:
                self.server.cut_uploads -= 1
                return self.cut_short(self.server.upload[0])
            return self.reply(*self.server.upload)
        if self.server.cut:
            self.server.cut -= 1
            return self.cut_short(200)
        return self.reply(200, {"items": [{"version": "1.2.3", "channel": "stable", "source_ref": "x"}]})

    do_GET = do_POST = handle_call


class PublishSkill(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Api)
        self.server.calls = []
        self.server.cut = 0
        self.server.cut_uploads = 0
        self.server.listing = (200, {"data": [{"id": ID, "skill_id": "thalovant-skill-example"}]})
        self.server.upload = (201, {"sha256": hashlib.sha256(CONTENT).hexdigest()})
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        (self.bundle / WHEEL).write_bytes(CONTENT)
        (self.bundle / "thalovant_skill_example-1.2.3.tar.gz").write_bytes(b"the source archive")

    def run_script(self, **env):
        base = f"http://127.0.0.1:{self.server.server_port}"
        values = {
            "PATH": os.environ["PATH"], "API_BASE": base, "BUNDLE_DIR": str(self.bundle),
            "PACKAGE": "thalovant-skill-example", "SLUG": "thalovant-skill-example", "VERSION": "1.2.3",
            "CHANNEL": "stable", "FILENAME": WHEEL, "WHEEL_SHA256": hashlib.sha256(CONTENT).hexdigest(),
            "CHANGELOG": "What changed.", "GITHUB_STEP_SUMMARY": str(self.root / "summary.md"),
            "ACTIONS_ID_TOKEN_REQUEST_URL": f"{base}/token?api-version=2.0",
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "the runner's own", **env,
        }
        values = {name: value for name, value in values.items() if value is not None}
        done = subprocess.run(["bash", "-e", "-c", SCRIPT], env=values, capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def uploads(self):
        return [call for call in self.server.calls if call[0] == "POST"]

    def test_the_wheel_is_uploaded_with_the_runs_identity(self):
        code, output = self.run_script()

        self.assertEqual(code, 0, output)
        (_, path, authorization, body), = self.uploads()
        self.assertEqual((path, authorization), (f"/v1/marketplace/skills/{ID}/versions", f"Bearer {TOKEN}"))
        self.assertIn(
            f'name="wheel"; filename="{WHEEL}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
            + CONTENT + b"\r\n--", body)
        self.assertIn(b"What changed.", body)
        self.assertNotIn(b"the source archive", body)
        asked = [call[1] for call in self.server.calls if call[1].startswith("/token")]
        self.assertTrue(all("audience=https%3A%2F%2Fapi.thalovant.com%2Fskill-release" in path for path in asked))
        self.assertIn("Released thalovant-skill-example 1.2.3", (self.root / "summary.md").read_text())

    def test_the_token_is_only_ever_printed_to_be_masked(self):
        _, output = self.run_script()

        self.assertNotIn(TOKEN, output.replace(f"::add-mask::{TOKEN}", ""))

    def test_nothing_is_sent_when_the_wheel_is_not_the_one_the_build_validated(self):
        for change in (
            {"WHEEL_SHA256": "0" * 64},
            {"WHEEL_SHA256": "short"},
            {"FILENAME": "../" + WHEEL},
            {"FILENAME": "another-1.2.3-py3-none-any.whl"},
            {"PACKAGE": "a package"},
            {"VERSION": "1.2.3\nX"},
        ):
            with self.subTest(change):
                code, output = self.run_script(**change)
                self.assertNotEqual(code, 0, output)
        (self.bundle / "second-1.0-py3-none-any.whl").write_bytes(b"x")
        self.assertNotEqual(self.run_script()[0], 0)
        self.assertEqual(self.server.calls, [])

    def test_a_skill_the_marketplace_does_not_know_fails(self):
        self.server.listing = (200, {"data": []})
        code, output = self.run_script()

        self.assertNotEqual(code, 0)
        self.assertIn("NOT published", output)
        self.assertEqual(self.uploads(), [])

    def test_a_redirect_is_never_followed(self):
        where = f"http://127.0.0.1:{self.server.server_port}/elsewhere"
        self.server.listing = (302, {}, [("Location", where)])
        code, output = self.run_script()

        self.assertNotEqual(code, 0, output)
        self.assertFalse([call for call in self.server.calls if call[1].startswith("/elsewhere")])

    def test_a_refusal_fails_and_only_the_same_wheel_again_passes(self):
        for status, body, passes in (
            (403, {"code": "skill_release_oidc_ref_version_mismatch", "detail": "no"}, False),
            (404, {"detail": "not found"}, False),
            (409, {"detail": "taken"}, False),
            (409, {"code": "skill_release_already_published", "idempotent": True, "detail": "same"}, True),
            (201, {"sha256": "f" * 64}, False),
        ):
            with self.subTest(status=status, body=body):
                self.server.upload = (status, body)
                code, output = self.run_script()
                self.assertEqual(code == 0, passes, output)

    def test_an_answer_cut_half_way_is_asked_for_again(self):
        self.server.cut = 1
        code, output = self.run_script()

        self.assertEqual(code, 0, output)
        self.assertEqual(len(self.uploads()), 1)

    def test_a_conflict_cut_half_way_is_not_taken_for_another_wheel(self):
        self.server.upload = (409, {"detail": "exists", "idempotent": True})
        self.server.cut_uploads = 1

        code, output = self.run_script()

        self.assertEqual(code, 0, output)
        self.assertEqual(len(self.uploads()), 2)

    def test_without_the_permission_it_says_which(self):
        code, output = self.run_script(ACTIONS_ID_TOKEN_REQUEST_URL=None, ACTIONS_ID_TOKEN_REQUEST_TOKEN=None)

        self.assertNotEqual(code, 0)
        self.assertIn("permissions: id-token: write", output)
        self.assertEqual(self.server.calls, [])

    def test_the_job_can_only_ask_for_its_identity(self):
        self.assertEqual(JOB["permissions"], {"id-token": "write"})
        self.assertEqual(yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["permissions"], {})
        self.assertFalse(any("checkout" in step.get("uses", "") for step in JOB["steps"]))
        self.assertNotIn("secrets.", WORKFLOW.read_text(encoding="utf-8"))
        self.assertNotRegex(SCRIPT, re.compile(r"\$\{\{"))


if __name__ == "__main__":
    unittest.main()
