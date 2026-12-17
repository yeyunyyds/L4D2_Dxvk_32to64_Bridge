# SPDX-License-Identifier: MIT
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "scripts"))
import unittest
from analyze_m119 import analyze, summarize


class Analysis(unittest.TestCase):
    def test_windows(self):
        run = ('[12:00:00.001] info: M119_RUN frames=120 gates=550 handoffs=3 calls=420 '
               'records=430 switches=2 others=2 breaks=1 runs=70 shortCalls=80 '
               'longCalls=200 longest=33 eligible=400 reuse=330 rollover=50 '
               'external=10 uploads=10 commands=120 resets=0\n')
        delta = '[12:00:00.001] info: M116_DELTA frames=120 mode=0 draws=240 records=430\n'
        rows, bad = analyze(delta + run + run + delta + run + delta.replace('430','431')
                            + run.replace('330','300') + delta + run)
        self.assertEqual(len(rows),1)
        self.assertEqual(bad, dict(missing_run=1, missing_delta=2,
                                   unmatched_records=1, invalid_counts=1))
        self.assertEqual(summarize(rows)['pct_of_submits']['reuse'],78.571)
        self.assertEqual(summarize(rows)['per_frame']['draws'],2)
