# SPDX-License-Identifier: MIT
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from analyze_m117 import analyze


def log(side):
    result=[]
    for n in (1,120,240,360):
        elapsed=(0 if n==1 else 119 if n==120 else 120)*20000000
        stamp=n*20000000+(500000 if side=='host' else 0)
        result.append(f'info: M117_WINDOW side={side} frame={n} uid={n+100} stamp_ns={stamp} '
                      f'elapsed_ns={elapsed} flush=3 pending=2 query_wait=50,12000000,500000 draw=5,120000,50000')
    return '\n'.join(result)


class Audit(unittest.TestCase):
    def test_normalize(self):
        out=analyze(log('client'),log('host'))
        self.assertEqual(len(out['windows']),3)
        w=out['windows'][1]
        self.assertEqual(w['present_handoff_sample_ms'],0.5)
        self.assertEqual(w['client_present_rate'],50)
        self.assertEqual(w['client']['draw']['wall_ms_per_present_est'],0.512)
        self.assertEqual(w['client']['query_wait']['wall_ms_per_present'],0.1)

    def test_mismatch(self):
        out=analyze(log('client'),log('host').replace('uid=220','uid=221'))
        self.assertEqual(len(out['rejected']),2)
        self.assertEqual(out['windows'][0]['end_frame'],360)
        with self.assertRaises(ValueError):
            analyze(log('client'),'')
