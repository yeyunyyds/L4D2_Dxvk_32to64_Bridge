#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import io
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location(
    "s2_m105_evidence", ROOT / "scripts/s2_m105_one_run_evidence.py")
assert spec and spec.loader
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def zipped(files: dict[str, bytes]) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return b.getvalue()


class M105OneRunEvidenceTests(unittest.TestCase):
    def test_full_chain_never_proves_pixels_or_fps(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            p = folder / "evidence.zip"
            p.write_bytes(zipped({
                "client/steam-user-private-path.log":
                    b"2026-12-13 M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED\n",
                "server/host64.log":
                    (b"M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
                     b"M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED\n"),
            }))
            entries = list(m._iter_input([p]))
            report = m.classify(entries)
            self.assertEqual(report["evidence_tier"],
                             "three_markers_across_capture_session_unlinked")
            self.assertEqual(report["missing_for_basic_marker_chain"], [])
            for x in ["gameplay_proof", "pixel_equivalence_proof",
                      "fps_or_p99_proof", "reset_recovery_proof"]:
                self.assertFalse(report[x], x)
            self.assertNotIn("steam-user-private-path",
                             json.dumps(report))
            self.assertEqual(report["log_entries_examined"], 2)

    def test_early_host_accept_is_not_client_arm(self):
        r = m.classify([("s", b"M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n")])
        self.assertEqual(r["evidence_tier"], "partial_marker_trace")
        self.assertIn("client_session_armed",
                      r["missing_for_basic_marker_chain"])
        self.assertIn("host_first_v2_accepted",
                      r["missing_for_basic_marker_chain"])

    def test_authenticated_decline_does_not_imply_game_success(self):
        r = m.classify([("s", b"M105_GAME_CLIENT_ORIGINAL_SESSION_DECLINED_LEGACY\n")])
        self.assertEqual(r["evidence_tier"], "client_reported_legacy_decline")
        self.assertFalse(r["gameplay_proof"])
        self.assertEqual(r["counts"]["client_session_armed"], 0)

    def test_disagreeing_markers_warn_not_merge_sessions(self):
        r = m.classify([("s", b"\n".join([
            b"M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED",
            b"M105_GAME_HOST_ORIGINAL_SESSION_DECLINED",
            b"M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED",
            b"M105_GAME_CLIENT_ORIGINAL_SESSION_DECLINED_LEGACY",
            b"M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED",
            b"M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED",
        ]))])
        self.assertIn("possibly_multiple_sessions_or_mixed_capture",
                      r["review_flags"])
        self.assertIn("repeated_positive_markers_needs_session_correlation",
                      r["review_flags"])

    def test_substrings_and_unrelated_fixtures_not_false_positive(self):
        r = m.classify([("log", b"BADM105_GAME_CLIENT_ORIGINAL_SESSION_ARMEDX\n")])
        self.assertEqual(r["evidence_tier"], "no_m105_markers")
        self.assertEqual(r["log_entries_with_m105_markers"], 0)

    def test_utf16_and_nested_zip_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "outer.zip"
            inner = zipped({
                "game/server.log":
                    "M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED\n".encode(
                        "utf-16")
            })
            archive.write_bytes(zipped({"inner.zip": inner}))
            r = m.classify(list(m._iter_input([archive])))
            self.assertEqual(r["counts"]["host_first_v2_accepted"], 1)
            self.assertIn("host_v2_without_captured_client_arm",
                          r["review_flags"])

    def test_archive_size_limits_reject_giant_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = Path(tmp) / "oversized.zip"
            z.write_bytes(zipped({"large.log": b"a" * (m.MAX_SINGLE_BYTES + 1)}))
            with self.assertRaisesRegex(m.EvidenceError, "size budget"):
                list(m._iter_input([z]))

    def test_cli_output_is_report_not_successful_game_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d/"game.log").write_text(
                "M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED\n")
            report = d/"result.json"
            self.assertEqual(m.main(["--input", str(d/"game.log"),
                                     "--output", str(report)]), 0)
            j = json.loads(report.read_text())
            self.assertFalse(j["gameplay_proof"])
            self.assertTrue("client_session_armed" in j["counts"])
            self.assertEqual(m.main(["--input", str(d/"game.log"),
                                     "--output", str(d/"game.log")]), 2)

    def test_source_constants_strict_exact_names(self):
        self.assertEqual(m.EVENTS["host_offer_accepted"],
                         "M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED")
        self.assertEqual(m.EVENTS["client_session_armed"],
                         "M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED")
        self.assertEqual(m.EVENTS["host_first_v2_accepted"],
                         "M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
