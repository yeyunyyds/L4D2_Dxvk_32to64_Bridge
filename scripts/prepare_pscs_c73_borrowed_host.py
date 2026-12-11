#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C73 opt-in single borrowed-PSCS upload after C63, before build freeze.

The original read/unpin lifecycle is unchanged. Borrow only while inside
the original scalar Unlock handler and before end_read_data returns credit.
No extra publisher, wire fields, DXVK ABI, or third-party game-source code.
"""
from pathlib import Path
import hashlib
import json
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
OUT=ROOT/"work/pscs-c73-host"


def do():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    changes={}

    def edit(path,fn):
        key=path.relative_to(ROOT).as_posix()
        old=path.read_text(encoding="utf-8")
        if manifest.get(key,{}).get("after")!=hashlib.sha256(
                old.encode()).hexdigest():
            raise RuntimeError("C73 refuses untracked C63 Host source: "+key)
        new=fn(old)
        if new==old:
            raise RuntimeError("C73 source injection unchanged: "+key)
        path.write_text(new,encoding="utf-8",newline="\n")
        manifest[key]["after"]=hashlib.sha256(new.encode()).hexdigest()
        changes[key]=manifest[key]

    def queue(old):
        seam="  // C63: true only when a later record already belongs to this published\n"
        if old.count(seam)!=1 or "c73CurrentIsPublishedLast" in old:
            raise RuntimeError("C73 needs original C63 published-tail semantics")
        # m_current is true while this record is being processed. finishRead()
        # increments m_recordsRead afterwards, and can reset it to zero.
        # Never call the C63 end-of-record helper while still in the handler.
        return old.replace(seam,
          """  // C73: current record is the LAST of the currently published block.
  // This is called BEFORE finishRead(), unlike C63's after-record tail helper.
  bool c73CurrentIsPublishedLast() const {
    return m_current && m_recordsRead <
        m_channel.block(m_sequence).records &&
        m_recordsRead + 1 == m_channel.block(m_sequence).records;
  }
"""+seam,1)
    edit(UTIL/"ipc_full/message_queue.h",queue)

    def host(old):
        s=once(old,'#include "ipc_full/c63_host_upload_queue.h"',
            '#include "ipc_full/c63_host_upload_queue.h"\n'
            '#include "ipc_full/c73_borrowed_single_upload.h"')
        marker="  // Resolve DXVK's v5 capability once per backend DLL load, NOT on each"
        s=once(s,marker,
            """  // C73 is explicit opt-in *within* already opted-in C63 v5.
  const bool c73Requested=c63Requested && [] {
    char value[4]{};
    return GetEnvironmentVariableA("LDB_C73_BORROWED_LAST_UNLOCK",value,
        sizeof(value))==1 && value[0]=='1';
  }();
  const bool c73Proof=[] {
    char value[4]{};
    return GetEnvironmentVariableA("LDB_C73_HOST_PROOF",value,
        sizeof(value))==1 && value[0]=='1';
  }();
"""+marker)
        s=once(s,"  auto c63Flush=[&]()->bool {",
            """  uint64_t c73BorrowedSingles=0,c73BorrowedBytes=0;
  auto c63Flush=[&]()->bool {""")
        # Two exact C63 patterns, one for each typed buffer branch.
        # The source has already validated borrowed pointer/size/flags,
        # source bounds, resource identity and optional reserved pin.
        for kind,var in (("VertexBuffer","pVertexBuffer"),
                         ("IndexBuffer","pIndexBuffer")):
            needle=("            c63Queued=c63Pending.enqueue(currentUID,pHandle,\n"
                    "              ldb_c62::"+kind+",OffsetToLock,Flags,data,SizeToLock);")
            if s.count(needle)!=1:
                raise RuntimeError("C73 original C63 "+kind+" insert seam changed")
            code=r"""            // C73: only one already-published trailing Unlock, no earlier
            // pending writes; the original IPC source is still live here.
            // Never retain it across finishRead/end_read_data/unpinRead.
            if(c73Requested && c63Pending.empty() &&
               DeviceBridge::getReaderChannel().commands->
                   c73CurrentIsPublishedLast()) {
              IDirect3DDevice9* c73Device=nullptr;
              if(SUCCEEDED(@VAR@->GetDevice(&c73Device)) && c73Device) {
                const ldb_c62::Update c73One{
                  pHandle,ldb_c62::@KIND@,OffsetToLock,SizeToLock,Flags,
                  static_cast<IUnknown*>(@VAR@),
                  static_cast<const uint8_t*>(data)};
                const auto c73Outcome=ldb_c73::tryBorrowed(
                    true,true,true,true,c73One,
                    [&](const ldb_c62::Update* one,ldb_c62::Result* result,
                        uint32_t* executed) {
                      return c63Receiver()->submit(c73Device,1u,one,1,
                                                   result,1,executed);
                    });
                c73Device->Release();
                if(c73Outcome==ldb_c73::Outcome::Complete) {
                  ++c73BorrowedSingles;c73BorrowedBytes+=SizeToLock;
                  if(c73Proof) {
                    static bool preSeen=false,postSeen=false;
                    if(!gC55RealHostResetSeen.load(std::memory_order_acquire)
                          && !preSeen) {
                      preSeen=true;
                      Logger::info("C73_REAL_HOST_BORROWED_PRE_RESET_PASS");
                    }
                    if(gC55RealHostResetSeen.load(std::memory_order_acquire)
                          && !postSeen) {
                      postSeen=true;
                      Logger::info("C73_REAL_HOST_BORROWED_POST_RESET_PASS");
                    }
                  }
                  if(reserved)DeviceBridge::unpinRead(pHandle);
                  break; // synchronous backend has finished using source
                }
                if(c73Outcome==ldb_c73::Outcome::Fatal) {
                  Logger::err("C73 borrowed DXVK v5 partial/invalid result; no scalar retry");
                  if(reserved)DeviceBridge::unpinRead(pHandle);
                  done=true;break;
                }
                // Unsupported before ANY execution may use original C63.
              }
            }
"""
            code=code.replace("@VAR@",var).replace("@KIND@",kind)
            s=s.replace(needle,code+needle,1)
        marker="  // Check if we exited the command processing loop unexpectedly while the bridge is still enabled"
        s=once(s,marker,
            """#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  if(c73Requested) {
    Logger::info("C73_REAL_HOST_BORROWED_SINGLE_SUMMARY count="+
      std::to_string(c73BorrowedSingles)+
      " source_bytes_no_host_copy="+std::to_string(c73BorrowedBytes));
  }
#endif
"""+marker)
        return s
    edit(UTIL.parent/"server/main.cpp",host)

    dest=UTIL/"ipc_full/c73_borrowed_single_upload.h"
    if dest.exists():
        raise RuntimeError("C73 duplicate Host-only experimental header")
    shutil.copyfile(SRC/"c73_borrowed_single_upload.h",dest)
    key=dest.relative_to(ROOT).as_posix()
    digest=hashlib.sha256(dest.read_bytes()).hexdigest()
    manifest[key]={"before":None,"after":digest}
    changes[key]=manifest[key]
    MANIFEST.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",
                        encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps({
       "candidate":"C73","scope":"opt-in-original-read-scope-borrow",
       "host_only":True,"default_enabled":False,
       "no_ipc_wire_change":True,"dxvk_abi":5,
       "source_freeze":changes,
       "gameplay_validated":False},indent=2)+"\n",encoding="utf-8")
    print("C73_HOST_BORROWED_LAST_UNLOCK_OVERLAY_PASS")


if __name__=="__main__":
    do()
