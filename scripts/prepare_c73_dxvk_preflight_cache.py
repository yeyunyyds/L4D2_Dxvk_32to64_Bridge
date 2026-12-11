#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 C73: exact-source, opt-in real DXVK v5 per-batch buffer preflight cache.

Must run AFTER C62 source-locked receiver overlay on a disposable public DXVK
checkout. Original v5 ABI and legacy preflight stay intact, default OFF.
No game-source material, x86 pointer forwarding, or persistent resource cache.
"""
from pathlib import Path
import argparse
import hashlib
import json

from prepare_c48_dxvk_single_lock import PIN

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "experiments/ipc-3.0/dxvk-direct/c62_dxvk_buffer_upload_receiver.cpp"
TARGET = Path("src/d3d9/c62_dxvk_buffer_upload_receiver.cpp")

CACHE_BODY = r"""
// C73: only a synchronous, single-v5-submit cache. Owner references are held
// until the current call returns. Never reuse COM pointers across submissions,
// Reset, destroy or resource-ID epochs.
struct C73CacheEntry {
  uint32_t id=0,kind=0,bufferSize=0;
  IUnknown* original=nullptr;
  IUnknown* typed=nullptr;
};
std::atomic<uint64_t> c73AcceptedBatches{0};
std::atomic<uint64_t> c73UniqueChecks{0};
std::atomic<uint64_t> c73CacheHits{0};

bool c73Enabled() {
  static const bool selected=[] {
    char flag[4]{};
    return GetEnvironmentVariableA("LDB_C73_DXVK_PREFLIGHT_CACHE",
                                   flag,sizeof(flag))==1 && flag[0]=='1';
  }();
  return selected;
}

bool preflightCached(IDirect3DDevice9* dev,const Update* updates,
                     uint32_t count,ScopedOwners& kept,
                     std::array<Update,MaxUpdates>& typed) {
  std::array<C73CacheEntry,MaxUpdates> cache{};
  uint32_t used=0;
  uint64_t total=0;
  uint64_t localHits=0;
  for(uint32_t i=0;i<count;++i) {
    const auto& u=updates[i];
    // Keep every C62 scalar validation, including resource-ID and per-range
    // bounds, even on a cache hit. Never assume arbitrary adjacent records
    // are the same resource.
    if(!u.id||!u.hostLocal||!u.data||!u.length||
       u.length>MaxSingleBytes||u.kind<1||u.kind>2||
       (u.flags&~(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))||
       (u.flags&(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))==
         (D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))
      return false;
    total+=u.length;
    if(total>MaxTotalBytes)return false;

    const C73CacheEntry* match=nullptr;
    for(uint32_t j=0;j<used;++j) {
      // Includes original x64 COM identity and exact original 32-bit ID.
      // A recycled ID or alternate COM interface is never guessed equal.
      const auto& candidate=cache[j];
      if(candidate.id==u.id && candidate.kind==u.kind &&
         candidate.original==u.hostLocal) {
        match=&candidate;
        break;
      }
    }
    if(match) {
      if(u.offset>match->bufferSize ||
         u.length>match->bufferSize-u.offset)
        return false;
      typed[i]=u;
      typed[i].hostLocal=match->typed; // first QI strong ref still held
      ++localHits;
      continue;
    }

    auto& owner=kept.entries[i]; // unique resource QI owner held until return
    UINT bufferSize=0;
    DWORD usage=0;
    D3DPOOL pool=D3DPOOL_DEFAULT;
    if(u.kind==VertexBuffer) {
      IDirect3DVertexBuffer9* vb=nullptr;
      if(FAILED(u.hostLocal->QueryInterface(__uuidof(IDirect3DVertexBuffer9),
                 reinterpret_cast<void**>(&vb)))||!vb)return false;
      owner.typed=vb;
      D3DVERTEXBUFFER_DESC d{};
      if(FAILED(vb->GetDevice(&owner.device))||FAILED(vb->GetDesc(&d)))
        return false;
      bufferSize=d.Size;usage=d.Usage;pool=d.Pool;
    } else {
      IDirect3DIndexBuffer9* ib=nullptr;
      if(FAILED(u.hostLocal->QueryInterface(__uuidof(IDirect3DIndexBuffer9),
                 reinterpret_cast<void**>(&ib)))||!ib)return false;
      owner.typed=ib;
      D3DINDEXBUFFER_DESC d{};
      if(FAILED(ib->GetDevice(&owner.device))||FAILED(ib->GetDesc(&d)))
        return false;
      bufferSize=d.Size;usage=d.Usage;pool=d.Pool;
    }
    if(pool!=D3DPOOL_DEFAULT || !(usage&D3DUSAGE_DYNAMIC) ||
       u.offset>bufferSize || u.length>bufferSize-u.offset ||
       !sameIdentity(dev,owner.device))
      return false;

    cache[used++]={u.id,u.kind,bufferSize,u.hostLocal,owner.typed};
    typed[i]=u;
    typed[i].hostLocal=owner.typed;
  }
  // Only report completed whole-batch preflight. Invalid batches never
  // partially commit cache statistics, and cannot apply DXVK writes.
  c73AcceptedBatches.fetch_add(1,std::memory_order_relaxed);
  c73UniqueChecks.fetch_add(used,std::memory_order_relaxed);
  c73CacheHits.fetch_add(localHits,std::memory_order_relaxed);
  return true;
}
"""
STATS_EXPORT = r"""
// Independent read-only diagnostics, not a change to the existing v5 ABI.
// Returned counters are process-local and include only wholly valid cached
// preflights; a test must prove real v5 submission/pixels separately.
extern "C" __declspec(dllexport)
uint32_t __cdecl LdbDxvkC73GetPreflightStats(uint64_t* batches,
                                             uint64_t* fullChecks,
                                             uint64_t* cacheHits) {
  if(!batches||!fullChecks||!cacheHits)return 0;
  *batches=c73AcceptedBatches.load(std::memory_order_relaxed);
  *fullChecks=c73UniqueChecks.load(std::memory_order_relaxed);
  *cacheHits=c73CacheHits.load(std::memory_order_relaxed);
  return 1;
}
"""


def once(source, before, after):
    if source.count(before) != 1:
        raise RuntimeError("C73 exact DXVK receiver anchor drift: " + before[:85])
    return source.replace(before, after, 1)


def apply(dxvk: Path):
    import subprocess
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=dxvk, text=True
    ).strip()
    if actual != PIN:
        raise RuntimeError("C73 refuses unpinned public DXVK revision")
    target = dxvk / TARGET
    old = target.read_text(encoding="utf-8")
    original = SOURCE.read_text(encoding="utf-8")
    if old != original:
        raise RuntimeError("C73 refuses modified C62 original receiver body")
    s = once(old, '#include <array>', '#include <array>\n#include <atomic>')
    s = once(s, 'Status __cdecl submit(IDirect3DDevice9* device,uint32_t object,',
             CACHE_BODY + '\nStatus __cdecl submit(IDirect3DDevice9* device,uint32_t object,')
    s = once(s,
        '  if(!preflight(device,updates,count,owners,typed)) {',
        '  if(!(c73Enabled() ? preflightCached(device,updates,count,owners,typed)\n'
        '                      : preflight(device,updates,count,owners,typed))) {')
    s += '\n' + STATS_EXPORT
    target.write_text(s, encoding="utf-8", newline="\n")
    receipt = {
        "candidate": "C73-S2",
        "public_dxvk": PIN,
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "target": TARGET.as_posix(),
        "original_sha256": hashlib.sha256(old.encode()).hexdigest(),
        "patched_sha256": hashlib.sha256(s.encode()).hexdigest(),
        "flag": "LDB_C73_DXVK_PREFLIGHT_CACHE=1",
        "default": "off",
        "v5_abi_unchanged": True,
        "scope": "single-synchronous-submit-only",
    }
    print("C73_S2_DXVK_SOURCE_LOCKED_BATCH_COM_CACHE_OVERLAY_PASS")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dxvk", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    data = apply(args.dxvk.resolve())
    args.manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
