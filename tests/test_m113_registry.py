# SPDX-License-Identifier: MIT
"""Exercise staged Host Pin storage with the existing retire/Reset/ABA fixture."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_m106_protocol import ROOT, BASE, m
import m113_stage

COLLISION = r"""
  int64_t stats[12]{};
  ldb_m100::direct113=true;
  ldb_m100::probe113=stats;
  M::PinnedResource pins[65]{};
  for(auto& pin:pins)
    need(oldApi.resolveAndPin(oldApi.context,Old,oldToken,&pin),"resolve");
  need(old.used113==64 && old.inFlight.size()==1 && stats[10]==64 &&
       stats[11]==64 && !old.quiescent(),"bounded cells plus fallback");
  oldApi.releasePin(oldApi.context,Old,&pins[64]);
  need(!old.quiescent() && old.inFlight.empty(),"fixed cells block teardown");
  for(unsigned i=0;i<64;++i)oldApi.releasePin(oldApi.context,Old,&pins[i]);
  need(old.quiescent(),"all references returned");
"""


class TestRegistry113(unittest.TestCase):
    def test_collision_and_reset(self):
        fixture = ROOT/'tests/ipc-3.0/direct-span/s3_m105_real_registry_ledger_epoch_aba.cpp'
        anchor = '  M::PinnedResource borrowed{};'
        source = fixture.read_text()
        self.assertEqual(source.count(anchor), 1)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for h in BASE.glob('*.h'):
                shutil.copyfile(h, p/h.name)
            for name, stage in [('m100_contract.h', m.wire),
                                ('m102_registry.cpp', m113_stage.registry),
                                ('m102_m105_verified_adapter.h', m113_stage.binding)]:
                (p/name).write_text(stage((BASE/name).read_text()))
            (p/'check.cpp').write_text(source.replace(anchor, COLLISION + anchor))
            subprocess.run(['g++', '-std=c++17', '-pthread', '-O1', '-no-pie',
                            '-fsanitize=address,undefined', 'check.cpp',
                            'm102_registry.cpp', '-o', 'check'], cwd=p, check=True)
            subprocess.run(['./check'], cwd=p, check=True)
