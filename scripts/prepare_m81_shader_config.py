#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M81: actual paired Client/Host shader v5 opt-in via game bridge.conf.

Run strictly after M80 real native writer AND Host overlays and before
M78 FR4/S3 and native build freeze. Source drift => immediate failure.
No modification to stable release or to DXVK binary exports.
"""
import hashlib,json,re,shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
SRC=ROOT/"experiments/ipc-3.0/core"
OUT=ROOT/"work/m81-shader-config"
def once(s,old,new):
    n=s.count(old)
    if n!=1:raise RuntimeError("M81 source-lock drift "+str(n)+" "+old[:100])
    return s.replace(old,new,1)
def main():
    man=json.loads(MANIFEST.read_text(encoding="utf-8"))
    changed={}
    def edit(path,transform):
        before=path.read_text(encoding="utf-8")
        key=path.relative_to(ROOT).as_posix()
        if man.get(key,{}).get("after")!=hashlib.sha256(before.encode()).hexdigest():
            raise RuntimeError("M81 mismatched M80 Host/Client source: "+key)
        after=transform(before)
        if after==before:raise RuntimeError("M81 no-op "+key)
        path.write_text(after,encoding="utf-8",newline="\n")
        man[key]["after"]=hashlib.sha256(after.encode()).hexdigest()
        changed[key]={"before":hashlib.sha256(before.encode()).hexdigest(),
                      "after":man[key]["after"]}
    queue=UTIL/"ipc_full/message_queue.h"
    def queued(s):
        s=once(s,'#include "m80_native_shader_wire.h"',
               '#include "m80_native_shader_wire.h"\n'
               '#include "m81_shader_runtime_config.h"')
        original="""  static bool m80NativeEnabled() {
    static const bool on=[] {
      char flag[4]{};
      return GetEnvironmentVariableA("LDB_M80_SHADER_V5",flag,sizeof(flag))==1
        && flag[0]=='1';
    }();
    return on;
  }"""
        return once(s,original,
          "  static bool m80NativeEnabled() {return ldb_m81::enabled();}")
    edit(queue,queued)
    client=UTIL.parent/"client/d3d9_device.cpp"
    def client_edit(s):
        s=once(s,'#include "../util/ipc_full/m80_native_shader_wire.h"',
               '#include "../util/ipc_full/m80_native_shader_wire.h"\n'
               '#include "../util/ipc_full/m81_shader_runtime_config.h"')
        pattern=re.compile(
          r'(?m)^([ \t]*)static const bool m80ShaderEnabled=\[\] \{\s*'
          r'char flag\[4\]\{\};\s*'
          r'return GetEnvironmentVariableA\("LDB_M80_SHADER_V5",flag,sizeof\(flag\)\)==1\s*'
          r"&& flag\[0\]=='1';\s*\}\(\);")
        s,n=pattern.subn(lambda m:m.group(1)+
                "const bool m80ShaderEnabled=ldb_m81::enabled();",s)
        if n!=2:raise RuntimeError("M81 expected exactly two real Float setters, got "+str(n))
        return s
    edit(client,client_edit)
    server=UTIL.parent/"server/main.cpp"
    def server_edit(s):
        s=once(s,'#include "ipc_full/m80_host_shader_snapshot.h"',
               '#include "ipc_full/m80_host_shader_snapshot.h"\n'
               '#include "ipc_full/m81_shader_runtime_config.h"')
        old="""        static const bool m80Requested=[] {
          char flag[4]{};
          return GetEnvironmentVariableA("LDB_M80_SHADER_V5",flag,sizeof(flag))==1
            && flag[0]=='1';
        }();"""
        s=once(s,old,
            "        const bool m80Requested=ldb_m81::enabled();")
        s=once(s,'  Logger::info(std::string("M75_ROUTE_SESSION ") +',
            """  const auto m81=ldb_m81::selected();
  Logger::info(format_string("M81_SHADER_CONFIG_SESSION source=%s enabled=%u invalid=%u",
    ldb_m81::label(m81.source),unsigned(m81.enabled),
    unsigned(m81.source==ldb_m81::Source::InvalidConfig)));
  Logger::info(std::string("M75_ROUTE_SESSION ") +""")
        return s
    edit(server,server_edit)
    for name in ("m81_config_policy.h","m81_shader_runtime_config.h"):
        dest=UTIL/"ipc_full"/name
        if dest.exists():raise RuntimeError("M81 duplicate runtime helper "+name)
        shutil.copyfile(SRC/name,dest)
        key=dest.relative_to(ROOT).as_posix()
        man[key]={"before":hashlib.sha256(b"").hexdigest(),
                  "after":hashlib.sha256(dest.read_bytes()).hexdigest()}
        changed[key]=man[key]
    MANIFEST.write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
      json.dumps(changed,indent=2)+"\n",encoding="utf-8")
    print("M81_REAL_X86_CLIENT_X64_HOST_CONF_SHADER_V5_OPT_IN_PASS",len(changed))
if __name__=="__main__":main()
