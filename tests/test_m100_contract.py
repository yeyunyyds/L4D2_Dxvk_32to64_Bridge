# SPDX-License-Identifier: MIT
"""Independent byte-level decoder for M100 C++ source-locked x86/x64 vectors."""
import hashlib
import json
import os
from pathlib import Path
import struct
import unittest

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'experiments/ipc-3.0/direct-span'
GOLDEN=SRC/'m100-golden.hex'
MANIFEST=SRC/'M100-ABI-CONTRACT.json'


def canonical_sha(path):
    # Git stores canonical LF. Windows checkout may translate working tree to CRLF.
    return hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()


class M100Golden(unittest.TestCase):
    def setUp(self):
        self.raw=bytes.fromhex(GOLDEN.read_text(encoding='ascii').strip())
        self.proof=json.loads(MANIFEST.read_text(encoding='utf-8'))

    def test_exact_source_locked_golden(self):
        self.assertEqual(self.proof['schema'],'ldb.ipc3.m100.shared-contract.v1')
        self.assertEqual(self.proof['abi_version'],1)
        self.assertEqual(self.proof['official_dxvk261_source_sha'],
                         '2b1a284f8453baa2bd193709b67e5183074c74ba')
        self.assertEqual(self.proof['header_sha256'],
                         canonical_sha(SRC/'m100_contract.h'))
        self.assertEqual(self.proof['host_handoff_sha256'],
                         canonical_sha(SRC/'m100_host_handoff.h'))
        self.assertEqual(len(self.raw),304)
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(),self.proof['golden_sha256'])
        if os.environ.get('M100_NATIVE_FIXTURE_FILE'):
            self.assertEqual(Path(os.environ['M100_NATIVE_FIXTURE_FILE']).read_bytes(),self.raw)

    def test_header_fields_exact_le(self):
        b=self.raw
        self.assertEqual(struct.unpack_from('<IHHII',b,0),
                         (0x3030314d,1,80,1,7))
        self.assertEqual(struct.unpack_from('<QIIQQIIIIQII',b,16),
                         (0xa1a2a3a4a5a6a7a8,1,2,1000,42,6,224,4096,0,
                          0x1122334455667788,0x7df5bf34,0))
        self.assertEqual(len(b[80:]),224)

    def test_six_records_real_resources_float_and_draw(self):
        b=self.raw
        pos=80
        expected=[(1,500,28),(2,501,16),(3,502,20),
                  (4,503,20),(5,504,20),(6,505,24)]
        results=[]
        for opcode,uid,length in expected:
            self.assertEqual(struct.unpack_from('<HHIII',b,pos),
                             (opcode,6,uid,length,0))
            pos+=16
            results.append(b[pos:pos+length])
            pos+=length
        self.assertEqual(pos,len(b))
        for data,slot,generation,kind in zip(results[:3],(7,8,9),(3,2,5),(1,2,3)):
            self.assertEqual(struct.unpack_from('<IIIHH',data,0),
                             (slot,generation,2,kind,0))
        self.assertEqual(struct.unpack_from('<III',results[0],16),(0,0,32))
        self.assertEqual(struct.unpack_from('<I',results[2],16),(0,))
        self.assertEqual(struct.unpack_from('<HH4f',results[3]),(3,1,1.,2.,3.,4.))
        self.assertEqual(struct.unpack_from('<HH4f',results[4]),(5,1,.5,.25,0.,1.))
        self.assertEqual(struct.unpack_from('<IiIIII',results[5]),(4,0,0,3,0,1))
        h=2166136261
        for v in b[80:]:
            h=((h^v)*16777619)&0xffffffff
        self.assertEqual(h,0x7df5bf34)

    def test_explicit_no_runtime_promotion(self):
        self.assertFalse(self.proof['native_game_integration_completed'])
        self.assertFalse(self.proof['real_dxvk_pixels_measured'])
        self.assertFalse(self.proof['performance_gain_claimed'])
        self.assertEqual(self.proof['fast_reply_count'],0)
        self.assertEqual(self.proof['first_batch_draws'],1)


if __name__=='__main__': unittest.main()
