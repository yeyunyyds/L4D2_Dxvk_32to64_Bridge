#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Optional bounded diagnostic accessor on exact post-#168 owned map.
Does not change the root acceptance verifier, COM ownership or Host command path."""
import argparse
from pathlib import Path
import s1_m105_stage_current_implicit_owned_map_proof as owned
import s1_m105_audit_owned_root_scope as scope

VISITOR=(
    "  // Rejection-only diagnostics: bounded read-only single-FIFO inventory.\n"
    "  template<class Visitor> bool m105VisitOwnedForRejection(Visitor visit) const {\n"
    "    if(m_entries.size()>256u)return false;\n"
    "    for(const auto& item:m_entries)\n"
    "      visit(item.first,item.second.object,item.second.owner);\n"
    "    return true;\n"
    "  }\n"
)
def original_and_staged():
    scope.audit()
    _, prior=owned.original_and_staged()
    anchor=owned.ACCESSOR
    if prior.count(anchor)!=1 or "m105VisitOwnedForRejection" in prior:
        raise RuntimeError("not exact post-#168 owned inventory")
    return prior,prior.replace(anchor,anchor+VISITOR,1)

def main():
    p=argparse.ArgumentParser()
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--stage-map",type=Path)
    m.add_argument("--native-fixture",type=Path)
    a=p.parse_args()
    prior,after=original_and_staged()
    if a.stage_map:
        if a.stage_map.read_bytes().replace(b"\r\n",b"\n")!=prior.encode("utf-8"):
            raise RuntimeError("wrong owned-map preimage")
        a.stage_map.write_bytes(after.encode("utf-8"))
    else:
        start=after.index("class SwapchainReferences {")
        end=after.index("\n};",start)+len("\n};")
        a.native_fixture.write_text(
            "#pragma once\n#include <cstdint>\n#include <unordered_map>\n"+
            after[start:end]+"\n",encoding="utf-8")
if __name__=="__main__":
    main()
