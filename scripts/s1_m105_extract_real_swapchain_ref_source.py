#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Extract EXACT production LDB SwapchainReferences header from pinned patch.

CI-only, to test the genuine tracked COM ownership class, not a second mock
implementation. No original-game source is modified.
"""
import argparse
from pathlib import Path
import s1_m105_audit_implicit_reset_lifetime as audit

def extract(out):
    audit.analyze()  # Strict original patch SHA + real Client Reset provenance.
    source=audit.PATCH.read_text("utf-8")
    header=audit.added_file(source,"bridge/src/server/swapchain_references.h")+"\n"
    for item in (
        "namespace l4d2_reset {",
        "class SwapchainReferences",
        "m_entries.emplace(handle, Entry { object, owner });",
        "object->Release();",
        "releaseChildren(uint32_t owner, Erase erase)",
    ):
        audit.must(item in header,"native real COM header missing "+item)
    audit.must(not out.exists(),"never replace prepared source header")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(header,encoding="utf-8",newline="\n")
    print("S1_M105_ACTUAL_LDB_SWAPCHAIN_COM_HEADER_EXTRACTED "
          "real_git_patch=1 source_locked=1 no_game_source_modified=1")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    extract(a.out)
