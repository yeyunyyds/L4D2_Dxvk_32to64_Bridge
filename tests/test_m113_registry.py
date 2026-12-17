# SPDX-License-Identifier: MIT
"""Exercise staged Host Pin storage with the existing retire/Reset/ABA fixture."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_m106_protocol import ROOT, BASE, m
import m113_stage, m114_stage

COLLISION = r"""
  int64_t stats[13]{};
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
  {
    S3::Batch114 block(true);
    for(auto& pin:pins)
      need(oldApi.resolveAndPin(oldApi.context,Old,oldToken,&pin),"batch acquire");
    need(stats[12]==64 && old.used113==1,"65th pin uses direct fallback");
    {
      S3::Batch114 nested(true);
      M::PinnedResource temp{};
      need(oldApi.resolveAndPin(oldApi.context,Old,oldToken,&temp),"nested");
      need(temp.referenceCookie!=pins[0].referenceCookie,"distinct cookie");
      oldApi.releasePin(oldApi.context,Old,&temp);
    }
    auto duplicate114=pins[5];
    for(auto& pin:pins)oldApi.releasePin(oldApi.context,Old,&pin);
    need(block.returned==UINT64_MAX && !old.quiescent(),"deferred drain");
    oldApi.releasePin(oldApi.context,Old,&duplicate114);
    need(old.releaseRefusals==1,"duplicate refused");
    old.releaseRefusals=0;
  }
  need(old.quiescent() && !S3::Batch114::current,"batch released");
  {
    S3::Batch114 rejected(true);
    need(oldApi.resolveAndPin(oldApi.context,Old,oldToken,&pins[0]),"first valid");
    auto bad=oldToken;
    ++bad.generation;
    need(!oldApi.resolveAndPin(oldApi.context,Old,bad,&pins[1]),"reject stale");
  }
  need(old.quiescent(),"failed preflight released");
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
                                ('m102_m105_verified_adapter.h', m114_stage.binding)]:
                (p/name).write_text(stage((BASE/name).read_text()))
            (p/'check.cpp').write_text(source.replace(anchor, COLLISION + anchor))
            subprocess.run(['g++', '-std=c++17', '-pthread', '-O1', '-no-pie',
                            '-fsanitize=address,undefined', 'check.cpp',
                            'm102_registry.cpp', '-o', 'check'], cwd=p, check=True)
            subprocess.run(['./check'], cwd=p, check=True)
