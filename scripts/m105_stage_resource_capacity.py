# SPDX-License-Identifier: MIT
"""Apply the matched resource index to the prepared C53 Client and Host only."""
from pathlib import Path
import hashlib

CAPACITY = 65536
INDEX = Path(__file__).with_name("m105_resource_index.h")


def swap(s, old, new, count=1):
    if s.count(old) != count:
        raise ValueError("M105 capacity source drift: " + old[:64])
    return s.replace(old, new)


def indexed(s):
    return swap(s, '#include <array>', '#include <array>\n#include "m105_resource_index.h"')


def client(s):
    s = swap(indexed(s), '  TrustedIdentity identity_{};', '''  ldb_m105_index::Index<N> ids_{};
  TrustedIdentity identity_{};''')
    s = swap(s, 'entries_={};', 'entries_.fill(Entry{});ids_.clear();', 3)
    first = s.index('    for(const auto& e:entries_)if((e.active')
    last = s.index('  // Called at the ORIGINAL', first)
    s = s[:first] + '''    if(token.slot>N || ids_.find(sourceId,entries_))return false;
    auto& e=entries_[token.slot-1];
    if(e.active || e.retiring)return false;
    e={sourceId,id.sourceDeviceIdentity,id.sessionNonce,id.streamId,token,true,false};
    ids_.insert(sourceId,token.slot);
    return true;
  }
''' + s[last:]
    for state in ('active', 'retiring'):
        s = swap(s, 'for(auto& e:entries_)if(e.'+state+'&&e.sourceId==sourceId &&',
                 '''if(!token.slot || token.slot>N)return false;
    auto& e=entries_[token.slot-1];
    if(e.''' + state + '&&e.sourceId==sourceId &&')
    s = swap(s, 'e={};return true;', '''if(!ids_.erase(sourceId,token.slot))return false;
      e={};return true;''')
    return swap(s, 'for(const auto& e:entries_)if(e.active&&e.sourceId==sourceId &&',
                '''const auto pos=ids_.find(sourceId,entries_);
    if(!pos)return false;
    const auto& e=entries_[pos-1];
    if(e.active&&e.sourceId==sourceId &&''')


def host(s):
    s = indexed(s)
    first = s.index('  Slot* slotFor(')
    last = s.index('  bool uid(', first)
    s = s[:first] + '''  ldb_m105_index::Index<N> ids_{};
  std::array<uint32_t,N> free_{};
  uint32_t freeCount_=0,used_=0;
  Slot* slotFor(uint32_t id) noexcept {
    const auto pos=ids_.find(id,slots_);
    if(pos)return slots_[pos-1].active ? &slots_[pos-1] : nullptr;
    if(freeCount_)return &slots_[free_[freeCount_-1]-1];
    return used_<N ? &slots_[used_] : nullptr;
  }
''' + s[last:]
    s = swap(s, 's->sourceId=sourceId;s->highGeneration=generation;',
             '''if(freeCount_)--freeCount_;else ++used_;
    ids_.insert(sourceId,hostSlot);
    s->sourceId=sourceId;s->highGeneration=generation;''')
    s = swap(s, 's->poisoned=false;return true;\n  }\n  bool current',
             '''const auto retiredSlot=s->token.slot;
    if(!ids_.erase(sourceId,retiredSlot)){faulted_=true;return false;}
    if(s->highGeneration<UINT32_MAX-1)free_[freeCount_++]=retiredSlot;
    s->poisoned=false;return true;
  }
  bool current''')
    s = swap(s, 'for(const auto& s:slots_)if(s.sourceId==sourceId && s.active &&',
             '''const auto pos=ids_.find(sourceId,slots_);
    if(!pos)return false;
    const auto& s=slots_[pos-1];
    if(s.sourceId==sourceId && s.active &&''')
    return swap(s, 'slots_={};', 'slots_.fill(Slot{});ids_.clear();freeCount_=used_=0;')


def stage(folder):
    changes = {'m105_resource_index.h': INDEX.read_text('utf8')}
    for name, transform in [('m105_source_resource_receipts.h', client),
                            ('m105_host_source_lifecycle_receipts.h', host)]:
        changes[name] = transform((folder/name).read_text('utf8'))
    for name, key, count in [
        ('m105_original_client_resource_callsites.h','Receipts<4096>',2),
        ('../util_bridgecommand.h','Receipts<4096>',2),
        ('m105_original_host_session_bundle.h','Ledger<4096>',3),
        ('m105_host_ordered_v2_runtime.h','Ledger<4096>',2),
        ('m105_original_s3_device_binding.h','&comRelease},4096)',1)]:
        changes[name] = swap((folder/name).read_text('utf8'), key,
                             key.replace('4096',str(CAPACITY)), count)
    for name, data in changes.items():
        (folder/name).write_bytes(data.encode('utf8'))
    return {name:hashlib.sha256(data.encode('utf8')).hexdigest() for name,data in changes.items()}
