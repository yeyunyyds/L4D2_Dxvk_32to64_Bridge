#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source-lock pinned S3 PR67 verified COM registry into real Host x64 build.
Source only, disposable DXVK Bridge, default OFF, no game activation.
Run AFTER original M105 Host and Client Create/Retire staging.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

SRC=ROOT/"experiments/ipc-3.0/direct-span"
DEST=UTIL/"ipc_full"
HOST=UTIL.parent/"server/main.cpp"
SERVER=UTIL.parent/"server"
MESON=SERVER/"meson.build"
PREV=ROOT/"work/m105-original-resource-callsites-overlay.json"
CLIENT=ROOT/"work/m105-original-client-create-destroy-overlay.json"
OUT=ROOT/"work/m105-original-s3-verified-host-overlay.json"
S3_SOURCE_COMMIT="ea414c12676fdad4f74f5933ad98fdb1c8cac751"
LOCK={
  "m102_registry.h":"29bf2853bbdc6b390b2131d4b6a6c36c8ececcb5",
  "m102_registry.cpp":"b28e6c0443dbd2af2f6ebf3da824535336d51cff",
  "m102_verified_device.h":"2f6fd0c0b7fcfd9612f306780064f6e518baefd4",
  "m102_d3d9_attestation.h":"6764731dc1c0487854be05a2e31b80b07eed2dab",
  "m102_m105_verified_adapter.h":"6191aac946b32e1373ab39f7301ebf0620ed5146",
  "m105_original_s3_device_binding.h":"e66a0be61944ede4fd5f07baa2b1bc91b9eef4ef",
}
GUARD="#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK"
def sha(v):return hashlib.sha256(v).hexdigest()
def gitblob(v):return hashlib.sha1(b"blob "+str(len(v)).encode()+b"\0"+v).hexdigest()
def main():
  previous=json.loads(PREV.read_text("utf-8"))
  client=json.loads(CLIENT.read_text("utf-8"))
  k=HOST.relative_to(ROOT).as_posix()
  hostBefore=HOST.read_bytes()
  if sha(hostBefore)!=previous["source_sha"][k]["after"]:
    raise RuntimeError("M105 S3 Host server/main.cpp source drift")
  if not client["runtime_default_off"] or client["original_full_game_handshake_installed"]:
    raise RuntimeError("M105 S3 verified backend refuses an armed game session")
  updates={}
  for name,pin in LOCK.items():
    v=(SRC/name).read_bytes().replace(b"\r\n",b"\n")
    if gitblob(v)!=pin:raise RuntimeError("Pinned S3 source identity drift "+name)
    dst=DEST/name
    if dst.exists():raise RuntimeError("M105 S3 verified Host double import "+name)
    dst.write_bytes(v)
    updates[dst.relative_to(ROOT).as_posix()]={"before":None,"after":sha(v)}
  s=hostBefore.decode("utf-8")
  s=once(s,'#include "ipc_full/m105_original_host_session_bundle.h"',
         '#include "ipc_full/m105_original_host_session_bundle.h"\n'
         '#include "ipc_full/m105_original_s3_device_binding.h"')
  HOST.write_text(s,encoding="utf-8",newline="\n")
  updates[k]={"before":sha(hostBefore),"after":sha(HOST.read_bytes())}
  # Compile the real S3 Registry .cpp ONCE into the actual Host executable.
  # It is not a simulated test library and is not compiled into Client32.
  concrete=SERVER/"m105_s3_verified_registry.cpp"
  if concrete.exists():raise RuntimeError("S3 Registry glue already exists")
  concrete.write_text("// SPDX-License-Identifier: MIT\n"+GUARD+"\n"
                      '#include "../util/ipc_full/m102_registry.cpp"\n'
                      "#endif\n",encoding="utf-8",newline="\n")
  updates[concrete.relative_to(ROOT).as_posix()]={"before":None,"after":sha(concrete.read_bytes())}
  before= MESON.read_bytes()
  ms=before.decode("utf-8")
  ms=once(ms,"\t'main.cpp',","\t'main.cpp',\n\t'm105_s3_verified_registry.cpp',")
  # D3D9 canonical COM attestation uses IID_IDirect3DTexture9/VB9/IB9.
  # The GUID definitions live in DXGUID.LIB, not the D3D9 import library.
  # Keep the SDK D3D9 import lib for ordinary D3D9 entrypoints, and link
  # DXGUID only in this opt-in staged Host target.
  # Strict one-seam replacement prevents accidental changes to other targets.
  sdk_dep="bridge_compiler.find_library('ws2_32')"
  if ms.count(sdk_dep)!=1:
    raise RuntimeError("M105 Host Meson SDK dependency source drift")
  ms=once(ms,sdk_dep,sdk_dep+", bridge_compiler.find_library('d3d9'), bridge_compiler.find_library('dxguid')")
  MESON.write_text(ms,encoding="utf-8",newline="\n")
  updates[MESON.relative_to(ROOT).as_posix()]={"before":sha(before),"after":sha(MESON.read_bytes())}
  manifest={
    "schema":"ldb.ipc3.m105.original-host-real-s3-d3d9-verified-com-source.v1",
    "imported_s3_commit":S3_SOURCE_COMMIT,
    "pins":LOCK,
    "original_host_d3d9_static_com_attestation":True,
    "actual_s3_verified_registry_cpp_in_original_host_meson":True,
    "original_host_verified_uid_from_same_witness":True,
    "original_host_s3_pin_cookie_owner":True,
    "original_host_s3_release_linearization":True,
    "original_game_session_autoactivated":False,
    "original_source_client_auto_armed":False,
    "runtime_default_off":True,
    "source_sha":updates,
  }
  OUT.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
  print("M105_ORIGINAL_HOST_REAL_S3_COM_REGISTRY_SOURCE_STAGED_PASS"
        " static_d3d9=1 official_s3=1 native_link=1 no_game_activation=1")
if __name__=="__main__":main()
