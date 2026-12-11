#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Deterministic S4 corruption and launch-order stress; never a DXVK benchmark."""
import json
import random
import tempfile
import unittest
from pathlib import Path
from test_s4_evidence_harness import make_round, s4

class StressEvidenceTest(unittest.TestCase):
    def test_64_fault_injections_never_grant_false_speedup(self):
        prng = random.Random(20261211)
        for case in range(64):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                dirs = [Path(temp) / ('run%d' % n) for n in range(3)]
                for i, d in enumerate(dirs):
                    baseline = .3 * prng.uniform(.98, 1.02)
                    make_round(d, s4.ORDERS[i], {'upload-v5': baseline,
                        'merged-v5': baseline * .85,
                        'inplace-v5': baseline * .65})
                if case % 4 == 0:
                    p = dirs[1] / 'c67-performance.json'
                    r = dirs[1] / 'c66-results.json'
                    perf, rows = json.loads(p.read_text()), json.loads(r.read_text())
                    perf['complete_host_flush_comparison']['inplace-v5']['host_flush_total_ms'] *= 6
                    rows[3]['host_batch_total_ms'] *= 6
                    p.write_text(json.dumps(perf)); r.write_text(json.dumps(rows))
                    self.assertEqual('inconclusive', s4.analyze(dirs)['performance'])
                elif case % 4 == 1:
                    p = dirs[1] / 'c67-performance.json'
                    r = dirs[1] / 'c66-results.json'
                    perf, rows = json.loads(p.read_text()), json.loads(r.read_text())
                    perf['complete_host_flush_comparison']['inplace-v5']['host_batches'] = 9
                    rows[3]['c63_summary'] = [9, 152, 736, 9, 0, 19]
                    p.write_text(json.dumps(perf)); r.write_text(json.dumps(rows))
                    self.assertEqual('inconclusive', s4.analyze(dirs)['performance'])
                elif case % 4 == 2:
                    p = dirs[2] / 'c66-results.json'
                    rows = json.loads(p.read_text())
                    rows[1]['frames']['2']['hash'] = 'ffffffffffffffff'
                    p.write_text(json.dumps(rows))
                    with self.assertRaises(s4.InvalidEvidence):
                        s4.analyze(dirs)
                else:
                    p = dirs[0] / 'c67-performance.json'
                    perf = json.loads(p.read_text())
                    perf['host']['actual_bytes'] = 737
                    p.write_text(json.dumps(perf))
                    with self.assertRaises(s4.InvalidEvidence):
                        s4.analyze(dirs)

    def test_unmodified_three_rounds_never_called_game_fps(self):
        with tempfile.TemporaryDirectory() as temp:
            dirs = [Path(temp) / ('run%d' % n) for n in range(3)]
            for i, d in enumerate(dirs):
                make_round(d, s4.ORDERS[i], {'upload-v5': .3,
                    'merged-v5': .22, 'inplace-v5': .17})
            report = s4.analyze(dirs)
            self.assertEqual('candidate_signal', report['performance'])
            self.assertIs(report['not_a_game_fps_measurement'], True)
            self.assertIs(report['fps_claim'], False)

if __name__ == '__main__':
    unittest.main()
