# SPDX-License-Identifier: MIT
"""Assemble the x64-only validation kit after both raster gates have passed."""
from hashlib import sha256
from pathlib import Path
import json
import os
import struct
import zipfile

src=Path(__file__).resolve().parents[1]
out=Path("LDB-HEV2-x64-validation.zip")
base="bin/.l4d2bridge/"
files={}
def binary(name,origin,bits,*markers):
    data=Path(origin).read_bytes()
    pe=struct.unpack_from("<I",data,60)[0]
    if (data[:2]!=b'MZ' or data[pe:pe+4]!=b'PE\0\0'
        or struct.unpack_from('<H',data,pe+4)[0]!=(34404 if bits==64 else 332)
        or struct.unpack_from('<H',data,pe+24)[0]!=(523 if bits==64 else 267)
        or any(x.encode('ascii') not in data for x in markers)):
        raise ValueError(origin)
    files[name]=data

binary("bin/dxvk_d3d9.dll","bridge-client/d3d9.dll",32,"server.plugins","client.m125Raw")
binary(base+"L4D2Bridge64.exe","bridge-host/L4D2Bridge64.exe",64,
       "LDBHostExtensionGetApiV2","LdbHev2OutputSurfaceV2","LdbDxvkM105QueryDirectSpanReceiverV2")
binary(base+"d3d9vk_x64.dll","d3d9vk_x64.dll",64,"LdbHev2RegisterWsiV2","LdbHev2RegisterPassV2",
       "LdbHev2OutputSurfaceV2","LdbDxvkM105QueryDirectSpanReceiverV2")
for plugin in ("Producer","Observer"):
    name="HostPlugins/"+plugin+".dll"
    binary(base+name,name,64,"LDBHostExtensionGetApiV2")
files[base+"HostPlugins/plugins.txt"]=b"Producer.dll\r\nObserver.dll @present\r\n"
conf=(src/"config/v2/bridge.conf").read_text(encoding="utf-8-sig")
for key in ["server.plugins = False","forceX64Server = True","client.testX86Server = False","client.m125Raw = False"]:
    if conf.splitlines().count(key)!=1: raise ValueError(key)
files[base+"bridge.conf"]=conf.replace("LDB v2.0.0","LDB HEV2 x64 validation").encode("utf-8-sig")
files["README.txt"]=(src/"docs/HEV2-FIELD.txt").read_text(encoding="utf8").encode("utf-8-sig")
for name in ("LICENSE","THIRD_PARTY.md"):
    files[name]=(src/name).read_bytes()
for p in (src/"licenses").rglob("*"):
    if p.is_file(): files[p.relative_to(src).as_posix()]=p.read_bytes()
files["BUILD.json"]=json.dumps(dict(commit=os.environ['GITHUB_SHA'],run=os.environ['GITHUB_RUN_ID'],
  bridge_commit=os.environ['GITHUB_SHA'],bridge_run=int(os.environ['GITHUB_RUN_ID']),
  sha256={k:sha256(v).hexdigest() for k,v in files.items()}),indent=2).encode()
with zipfile.ZipFile(out,"x",zipfile.ZIP_DEFLATED) as z:
    for path,data in sorted(files.items()): z.writestr(path,data)
with zipfile.ZipFile(out) as z:
    if z.testzip() or any(z.read(k)!=v for k,v in files.items()): raise ValueError("zip mismatch")
print("HEV2_FINAL_ZIP",out,sha256(out.read_bytes()).hexdigest())
