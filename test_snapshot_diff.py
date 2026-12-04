"""Exercise the CLI and loopback UI evidence gates using the same inputs."""

import copy
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from unittest.mock import patch

import serve
from snapshot_diff import FIXTURE


class QuietHandler(serve.Handler):
    def log_message(self, *_args):
        pass


class MembershipEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.pair = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def replay_surfaces(self, pair, expected_error=None):
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory) / "pair.json"
            snapshot.write_text(json.dumps(pair), encoding="utf-8")
            cli = subprocess.run(
                [sys.executable, str(FIXTURE.with_name("snapshot_diff.py")), "replay", str(snapshot)],
                capture_output=True, text=True, timeout=10, check=False,
            )
            expected_status = 422 if expected_error else 200
            self.assertEqual(cli.returncode, bool(expected_error))
            cli_body = json.loads(cli.stderr if expected_error else cli.stdout)
            with patch.object(serve, "FIXTURE", snapshot), HTTPServer(("127.0.0.1", 0), QuietHandler) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    endpoint = f"http://127.0.0.1:{server.server_port}/example"
                    try:
                        response = urlopen(endpoint, timeout=5)
                    except HTTPError as error:
                        response = error
                    with response:
                        self.assertEqual(response.status, expected_status)
                        self.assertEqual(json.load(response), cli_body)
                finally:
                    server.shutdown()
                    thread.join()
            if expected_error:
                self.assertEqual(cli_body["code"], expected_error)
                for key in ("counts", "changes", "before", "after"):
                    self.assertNotIn(key, cli_body)
            return cli_body

    def test_actual_snapshots(self):
        result = self.replay_surfaces(self.pair)
        self.assertEqual(sum(result[side]["rows"] for side in ("before", "after")), 512)
        self.assertEqual(result["counts"]["hotkeys_added"], 55)
        self.assertEqual(result["counts"]["hotkeys_removed"], 55)
        self.assertEqual(result["counts"]["validator_permit_changes"], 0)
        self.assertTrue(all(result[side]["storage_cross_checked"] for side in ("before", "after")))
        self.assertIn((58, 153), {
            (row["before_uid"], row["after_uid"]) for row in result["changes"]["hotkey_uid_moves"]
        })

    def test_missing_uid_255(self):
        removed = self.pair["after"]["rows"].pop()
        self.assertEqual(removed["uid"], 255)
        result = self.replay_surfaces(self.pair, "incomplete_membership")
        self.assertIn("expected 256 UID rows", result["message"])

    def test_two_valid_snapshots_can_have_different_membership_counts(self):
        # Synthetic block-scoped evidence isolates the length rule. It is not a mainnet observation.
        after = self.pair["after"]
        after["hash"] = "0x" + "d" * 64
        after["membership_evidence"]["block_hash"] = after["hash"]
        after["membership_evidence"]["member_count"] = 255
        after["storage_cross_checked"] = False
        after["rows"].pop()
        result = self.replay_surfaces(self.pair)
        self.assertEqual((result["before"]["rows"], result["after"]["rows"]), (256, 255))
        self.assertEqual(result["counts"]["hotkeys_removed"], 56)
        self.assertFalse(result["after"]["storage_cross_checked"])

    def test_unknown_permit_downgrades_only_its_block(self):
        for affected, other in (("before", "after"), ("after", "before")):
            with self.subTest(affected=affected):
                pair = copy.deepcopy(self.pair)
                block = pair[affected]
                self.assertIs(block["storage_cross_checked"], True)
                row = next(row for row in block["rows"] if row["validator_permit"] is False)
                row["validator_permit"] = None
                result = self.replay_surfaces(pair)
                self.assertEqual(result["counts"]["unknown_validator_permits"], 1)
                self.assertEqual(result["counts"]["validator_permit_changes"], 0)
                self.assertEqual(result[affected]["permits_false"], 245)
                self.assertEqual(result[affected]["permits_unknown"], 1)
                self.assertEqual(result[affected]["rows"], 256)
                self.assertEqual(result[affected]["membership_evidence"], block["membership_evidence"])
                self.assertIs(result[affected]["storage_cross_checked"], False)
                self.assertIs(result[other]["storage_cross_checked"], True)

    def test_known_permits_do_not_promote_an_unchecked_block(self):
        self.pair["after"]["storage_cross_checked"] = False
        result = self.replay_surfaces(self.pair)
        self.assertIs(result["after"]["storage_cross_checked"], False)
        self.assertIs(result["before"]["storage_cross_checked"], True)

    def test_numeric_zero_is_not_a_permit(self):
        self.pair["after"]["rows"][0]["validator_permit"] = 0
        self.replay_surfaces(self.pair, "evidence_error")

    def test_legacy_fixture_requires_recapture(self):
        self.pair["schema"] = 1
        self.pair["after"].pop("membership_evidence")
        result = self.replay_surfaces(self.pair, "legacy_snapshot")
        self.assertIn("Recapture both blocks", result["message"])

    def test_evidence_cannot_be_reused_for_a_different_hash(self):
        self.pair["after"]["membership_evidence"]["block_hash"] = self.pair["before"]["hash"]
        self.replay_surfaces(self.pair, "evidence_error")


if __name__ == "__main__":
    unittest.main()
