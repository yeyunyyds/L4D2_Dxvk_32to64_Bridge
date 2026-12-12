#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M78 source-locked bridge.conf A/B/C adoption, after M74/M75/C63/C68.

This binds the same four route-gating flags at BOTH the genuine x86 Client
and x64 Host: C51/v3, C63/v5 upload, M74/v4 texture, M75 summary.
The Host M75 global summary flag is made LAZY: Config::init happens in
WinMain before game commands, but not during static initialization.
No Client/Host wire format, COM, Draw, Reset, or DXVK library is modified.
Absent key strictly preserves all original getenv-only CI behavior.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL

MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
SOURCE=ROOT/"experiments/ipc-3.0/core"
OUT=ROOT/"work/m78-config-profiles"
FLAG_KEYS=("LDB_C51_DXVK_RESOURCES","LDB_C63_BUFFER_UPLOAD_V5",
           "LDB_M74_TEXTURE_V4","LDB_M75_SUMMARY")
EXPECTED={
  "src/util/util_bridgecommand.h":{"LDB_M74_TEXTURE_V4":1},
  "src/util/ipc_full/message_queue.h":{
    "LDB_M74_TEXTURE_V4":2,"LDB_C63_BUFFER_UPLOAD_V5":1},
  "src/client/d3d9_device.cpp":{"LDB_M74_TEXTURE_V4":1},
  "src/server/main.cpp":{
    "LDB_C51_DXVK_RESOURCES":1,
    "LDB_C63_BUFFER_UPLOAD_V5":1,
    "LDB_M74_TEXTURE_V4":1,
    "LDB_M75_SUMMARY":1},
}

def once(text,old,new):
    if text.count(old)!=1:
        raise RuntimeError("M78 frozen original overlay drift: "+old[:100])
    return text.replace(old,new,1)

def main():
    man=json.loads(MANIFEST.read_text(encoding="utf-8"))
    changes={}
    needle=re.compile(r'GetEnvironmentVariableA\("('+ '|'.join(FLAG_KEYS) + r')"')
    for relative,expected in EXPECTED.items():
        path=ROOT/".deps/dxvk-remix/bridge"/relative
        old=path.read_text(encoding="utf-8")
        key=path.relative_to(ROOT).as_posix()
        if key not in man or man[key]["after"]!=hashlib.sha256(old.encode()).hexdigest():
            raise RuntimeError("M78 refuses unpinned M77 Client/Host source "+key)
        observed={k:len(re.findall(r'GetEnvironmentVariableA\("'+k+r'"',old)) for k in FLAG_KEYS}
        if {k:n for k,n in observed.items() if n}!=expected:
            raise RuntimeError("M78 M77 source environment read count drift "+
                               relative+" expected="+str(expected)+" actual="+str(observed))
        changed=needle.sub(lambda m:'ldb_m78::flag("'+m.group(1)+'"',old)
        if relative=="src/util/ipc_full/message_queue.h":
            changed=once(changed,"#pragma once",
                         '#pragma once\n#include "m78_field_profile.h"')
        elif relative=="src/util/util_bridgecommand.h":
            changed=once(changed,"#pragma once",
                         '#pragma once\n#include "ipc_full/m78_field_profile.h"')
        elif relative=="src/client/d3d9_device.cpp":
            changed=once(changed,'#include "d3d9_device.h"',
                         '#include "d3d9_device.h"\n'
                         '#include "../util/ipc_full/m78_field_profile.h"')
        elif relative=="src/server/main.cpp":
            changed=once(changed,'#include "ipc_full/m75_host_route_counters.h"',
                         '#include "ipc_full/m75_host_route_counters.h"\n'
                         '#include "ipc_full/m78_field_profile.h"')
            changed=once(changed,
                         "static const bool gM75ExpandedSummary=[] {",
                         "static bool gM75ExpandedSummary() {")
            changed=once(changed,"}();\n#endif\n",
                         "}\n#endif\n") if False else changed
            # Restrict to the exact gM75 function, never other static lambdas.
            changed=once(changed,
              """static bool gM75ExpandedSummary() {
  char flag[4]{};
  return ldb_m78::flag("LDB_M75_SUMMARY",flag,sizeof(flag))==1
    && flag[0]=='1';
}();""",
              """static bool gM75ExpandedSummary() {
  char flag[4]{};
  return ldb_m78::flag("LDB_M75_SUMMARY",flag,sizeof(flag))==1
    && flag[0]=='1';
}""")
            changed=once(changed,"gM75ExpandedSummary));",
                         "gM75ExpandedSummary()));")
            anchor="""  Logger::info(std::string("M75_ROUTE_SESSION ") + gM75Routes.json(
    gUniqueIdentifier.toString(),GetCurrentProcessId(),gM75ExpandedSummary()));"""
            changed=once(changed,anchor,anchor+"""
  Logger::info(std::string("M78_PROFILE_SESSION ") + ldb_m78::receipt(
    gUniqueIdentifier.toString(),GetCurrentProcessId(),
    gM75Routes.snapshot().device_token));""")
        path.write_text(changed,encoding="utf-8",newline="\n")
        newhash=hashlib.sha256(changed.encode()).hexdigest()
        man[key]["after"]=newhash
        changes[key]={"before":hashlib.sha256(old.encode()).hexdigest(),
                      "after":newhash}
    for name in ("m78_profile_logic.h","m78_field_profile.h"):
        dest=UTIL/"ipc_full"/name
        if dest.exists():
            raise RuntimeError("M78 duplicate runtime profile helper "+name)
        shutil.copyfile(SOURCE/name,dest)
        k=dest.relative_to(ROOT).as_posix()
        man[k]={"before":hashlib.sha256(b"").hexdigest(),
                "after":hashlib.sha256(dest.read_bytes()).hexdigest()}
        changes[k]=man[k]
    MANIFEST.write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
      json.dumps(changes,indent=2)+"\n",encoding="utf-8")
    print("M78_SOURCE_LOCKED_X86_CLIENT_X64_HOST_CONF_PROFILE_AB_C_PASS",
          len(changes),sum(EXPECTED[k].get(f,0) for k in EXPECTED for f in FLAG_KEYS))

if __name__=="__main__":main()
