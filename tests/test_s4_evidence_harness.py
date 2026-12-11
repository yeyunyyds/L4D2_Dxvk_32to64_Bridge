#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline S4 fixture: contract tests, NOT fabricated DXVK performance."""
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 's4_evidence_harness.py'
spec = importlib.util.spec_from_file_location('s4_evidence_harness', SCRIPT)
s4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s4)

def make_round(folder, order, costs, count=8):
    hashes = {str(i): {'colored': 4753, 'uploads': 19, 'hash': '10b4dc659320d365'}
              for i in range(8)}
    rows = []
    compare = {}
    merge = {}
    for mode in s4.MODES:
        enabled = mode != 'ordinary-host'
        merged = mode in ('merged-v5', 'inplace-v5')
        inplace = mode == 'inplace-v5'
        row = {'mode': mode, 'success': True, 'exit': 0,
               'host_log_paths': ['game/L4D2BridgeLogs/bridge-host-x64.log'],
               'host_session_paths': ['game/L4D2BridgeLogs/session-info.txt'],
               'direct_pre_reset': enabled, 'direct_post_reset': enabled,
               'c66_pre': merged, 'c66_post': merged,
               'c68_pre': inplace, 'c68_post': inplace,
               'frames': copy.deepcopy(hashes)}
        if enabled:
            row['host_batch_total_ms'] = costs[mode]
            row['c63_summary'] = [count, 152, 736, count, 0, 19]
            compare[mode] = {'host_flush_total_ms': costs[mode],
                             'original_unlocks': 152, 'host_batches': count}
        if merged:
            m = {'original_writes': 152, 'actual_writes': 16,
                 'merged_batches': 8, 'fallback_batches': 0,
                 'original_bytes': 736, 'actual_bytes': 528,
                 'merge_cpu_ms': .005, 'dxvk_submit_ms': .04,
                 'total_measured_ms': .045}
            row['c66_summary'] = [152, 16, 8, 0]
            row['c67_host_performance'] = m
            merge['host_c68' if inplace else 'host'] = m
        if inplace:
            row['c68_summary'] = [8, 0]
        rows.append(row)
    perf = {'execution_order': list(order), 'fps_claim': False,
            'valid_full_frame_parity': True, 'scheduling_diagnostic': True,
            'complete_host_flush_comparison': compare, **merge}
    folder.mkdir(parents=True)
    (folder / 'c66-results.json').write_text(json.dumps(rows), encoding='utf-8')
    (folder / 'c67-performance.json').write_text(json.dumps(perf), encoding='utf-8')

class S4EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.paths = [root / ('round%d' % i) for i in range(3)]
        for i, folder in enumerate(self.paths):
            make_round(folder, s4.ORDERS[i], {'upload-v5': [.2, .21, .19][i],
                     'merged-v5': [.17, .18, .16][i],
                     'inplace-v5': [.12, .125, .115][i]})

    def change(self, idx, file, cb):
        path = self.paths[idx] / file
        data = json.loads(path.read_text(encoding='utf-8'))
        cb(data)
        path.write_text(json.dumps(data), encoding='utf-8')

    def test_fully_grounded_signal_never_game_fps(self):
        x = s4.analyze(self.paths)
        self.assertEqual('pass', x['correctness'])
        self.assertEqual('candidate_signal', x['performance'])
        self.assertFalse(x['fps_claim'])
        self.assertEqual([1, 2, 3], x['matched_batch_rounds'])
        self.assertEqual('ldb.ipc3.s4-evidence.v1', x['schema'])
        self.assertTrue(all(len(r['sha256']['performance']) == 64 for r in x['rounds']))

    def test_missing_reset_evidence_fails_closed(self):
        self.change(1, 'c66-results.json',
                    lambda rows: rows[3].update(direct_post_reset=False))
        with self.assertRaisesRegex(s4.InvalidEvidence, 'Reset'):
            s4.analyze(self.paths)

    def test_mismatched_pixels_fails_even_if_runner_says_pass(self):
        self.change(2, 'c66-results.json',
                    lambda rows: rows[2]['frames']['7'].update(hash='0000000000000000'))
        with self.assertRaisesRegex(s4.InvalidEvidence, 'different full-frame'):
            s4.analyze(self.paths)

    def test_mismatched_batch_counts_are_inconclusive(self):
        def skew(rows):
            rows[2]['c63_summary'] = [9, 152, 736, 9, 0, 19]
        self.change(1, 'c66-results.json', skew)
        self.change(1, 'c67-performance.json',
                    lambda perf: perf['complete_host_flush_comparison']['merged-v5'].update(host_batches=9))
        x = s4.analyze(self.paths)
        self.assertEqual('inconclusive', x['performance'])
        self.assertEqual([1, 3], x['matched_batch_rounds'])

    def test_reverse_order_bias_refuses_speedup(self):
        self.change(1, 'c66-results.json',
                    lambda rows: rows[3].update(host_batch_total_ms=1.2))
        self.change(1, 'c67-performance.json',
                    lambda perf: perf['complete_host_flush_comparison']['inplace-v5'].update(host_flush_total_ms=1.2))
        x = s4.analyze(self.paths)
        self.assertEqual('inconclusive', x['performance'])
        self.assertTrue(any('reversed order' in reason for reason in x['reasons']))

    def test_invalid_nan_timing_rejected(self):
        self.change(0, 'c66-results.json',
                    lambda rows: rows[1].update(host_batch_total_ms=float('nan')))
        self.change(0, 'c67-performance.json',
                    lambda perf: perf['complete_host_flush_comparison']['upload-v5'].update(host_flush_total_ms=float('nan')))
        with self.assertRaises(s4.InvalidEvidence):
            s4.analyze(self.paths)

    def test_wrong_order_and_partial_success_rejected(self):
        self.change(1, 'c67-performance.json',
                    lambda perf: perf.update(execution_order=list(s4.MODES)))
        with self.assertRaisesRegex(s4.InvalidEvidence, 'mode order'):
            s4.analyze(self.paths)
        self.change(1, 'c67-performance.json',
                    lambda perf: perf.update(execution_order=list(reversed(s4.MODES))))
        self.change(1, 'c66-results.json', lambda rows: rows[0].update(success=False))
        with self.assertRaisesRegex(s4.InvalidEvidence, 'failed'):
            s4.analyze(self.paths)

    def test_cross_round_fragmentation_refuses_gain(self):
        for mode_idx, mode in ((1, 'upload-v5'), (2, 'merged-v5'), (3, 'inplace-v5')):
            self.change(1, 'c66-results.json', lambda rows, n=mode_idx:
                        rows[n].update(c63_summary=[9, 152, 736, 9, 0, 19]))
            self.change(1, 'c67-performance.json', lambda perf, key=mode:
                        perf['complete_host_flush_comparison'][key].update(host_batches=9))
        result = s4.analyze(self.paths)
        self.assertEqual('inconclusive', result['performance'])
        self.assertFalse(result['equal_batch_counts_across_rounds'])

    def test_no_gain_remains_inconclusive(self):
        for i in range(3):
            self.change(i, 'c66-results.json',
                        lambda rows: rows[3].update(host_batch_total_ms=rows[1]['host_batch_total_ms']))
            self.change(i, 'c67-performance.json',
                        lambda perf: perf['complete_host_flush_comparison']['inplace-v5'].update(
                            host_flush_total_ms=perf['complete_host_flush_comparison']['upload-v5']['host_flush_total_ms']))
        x = s4.analyze(self.paths)
        self.assertEqual('inconclusive', x['performance'])

if __name__ == '__main__':
    unittest.main()
