#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M88 game C-mode perf regression: remove M74 per-DRAW synchronous Host log.

Run *after* M85 typed receiver instrumentation, *before* native freeze.
The 2026-12-12 actual game C Host log had 1,115,489 identical M74 lines
(89,254,631 bytes total), while the bounded M85 post-execution counters
already provide independently attributable v3/v4/v5 totals. No renderer
or IPC logic is modified; fail closed on source drift.
"""
import hashlib,json,re
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT,UTIL
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
OUT=ROOT/"work/m88-v4-hotlog-removal"
HOST=UTIL.parent/"server/main.cpp"
BEFORE=re.compile(r"""
(?P<indent>[ \t]*)if\(m74BoundTexture\s*&&\s*!m80V5Done\s*&&\s*
\s*\(command==Commands::IDirect3DDevice9Ex_DrawPrimitive\s*\|\|\s*
\s*command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive\)\)\s*
\s*Logger::info\(gC55RealHostResetSeen\.load\(std::memory_order_acquire\)\s*
\s*\?\s*"M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"\s*
\s*:\s*"M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"\);
""",re.VERBOSE)
M74_TEXT=(
    "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",
    "M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",
)
def patch(source:str)->str:
    if any(source.count(marker)!=1 for marker in M74_TEXT):
        raise ValueError("M88 unique per-Draw M74 logging markers absent/drift")
    if ("gM85NativeVersion.accepted(" not in source or
        "M85_NATIVE_RECEIVER_ROUTE_SESSION" not in source or
        "gM75Routes.draw(ldb_m75::Route::Direct" not in source):
        raise ValueError("M88 refusing to remove proof without M85/M75 bounded count")
    result,number=BEFORE.subn(
       "          // M88: NO per-Draw M74 Logger I/O. Actual successful\n"
       "          // v3/v4/v5 Draws are counted once in M85 bounded Host\n"
       "          // post-execution provenance and emitted at quiescence.",
       source)
    if number!=1 or any(m in result for m in M74_TEXT):
        raise ValueError("M88 exact v4 hot-path logger removal did not match once")
    if result.count("gM85NativeVersion.accepted(")!=source.count(
                                      "gM85NativeVersion.accepted("):
        raise ValueError("M88 altered real M85 receiver counts")
    return result
def main():
    man=json.loads(MANIFEST.read_text(encoding="utf-8"))
    key=HOST.relative_to(ROOT).as_posix()
    original=HOST.read_text(encoding="utf-8")
    old_hash=hashlib.sha256(original.encode("utf-8")).hexdigest()
    if man.get(key,{}).get("after")!=old_hash:
        raise RuntimeError("M88 Host was not source-locked by M85")
    final=patch(original)
    HOST.write_text(final,encoding="utf-8",newline="\n")
    new_hash=hashlib.sha256(final.encode("utf-8")).hexdigest()
    man[key]["after"]=new_hash
    MANIFEST.write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
        json.dumps({key:{"before":old_hash,"after":new_hash},
                    "removed_hot_draw_logger_count":1,
                    "bounded_m85_native_receiver_retained":True,
                    "gameplay_validated":False,
                    "measured_game_fps_impact":None},indent=2)+"\n",
        encoding="utf-8")
    print("M88_SOURCE_LOCK_M74_PER_DRAW_IO_REMOVED_M85_TYPED_COUNTS_RETAINED_PASS",
          key,new_hash,flush=True)
if __name__=="__main__":main()
