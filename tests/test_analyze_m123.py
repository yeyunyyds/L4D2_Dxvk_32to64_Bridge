# SPDX-License-Identifier: MIT
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from analyze_m123 import analyze


def fixture(side):
    lines=[]
    prev=0
    for i in (1,120,240,360):
        stamp=i*20000000+(10 if side=='host' else 0)
        prefix=f'side={side} frame={i} uid={i}'
        lines.append(f'M117_WINDOW {prefix} stamp_ns={stamp} elapsed_ns={stamp-prev} flush=0 pending=0 draw=1,500,500')
        prev=stamp
        fields='dx_execute=2,3000,2000' if side=='host' else (
            'hits=300000 slow=20000 draws=240000 records=320000 vb_bytes=12000 ib_bytes=480 '
            'lease_in=4,500,200 vb_unlock=8,8000,1100')
        lines.append(f'M123_DETAIL {prefix} invalid=0 {fields} complete=1')
    return '\n'.join(lines)


class Parse(unittest.TestCase):
    def test_weights(self):
        c=fixture('client')
        h=fixture('host')
        a=analyze(c,h,[1900,2100])
        self.assertEqual(a['summary']['presents'],240)
        self.assertEqual(a['summary']['client_present_rate'],50)
        self.assertEqual(a['summary']['work_per_present']['vb_bytes'],100)
        self.assertAlmostEqual(a['summary']['host']['dx_execute']['wall_ms_per_present_est'],.0064)
        self.assertEqual(a['windows'][0]['client']['lease_in']['scale'],512)
        self.assertEqual(a['windows'][0]['client']['vb_unlock']['scale'],16)
        self.assertFalse(analyze(c,h,[3000,5000])['windows'])

    def test_pairs(self):
        c=fixture('client')
        h=fixture('host')
        for bad in [h.replace('uid=240 invalid','uid=999 invalid'),
                    h.replace('uid=240 invalid=0','uid=240 invalid=1'),
                    h.replace('complete=1','complete=0',3)]:
            self.assertEqual([w['end_frame'] for w in analyze(c,bad)['windows']],[360])
        self.assertFalse(analyze(c,h.replace('uid=240','uid=666'))['windows'])
