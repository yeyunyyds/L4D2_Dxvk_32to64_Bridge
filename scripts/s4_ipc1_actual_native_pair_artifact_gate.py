#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 independent actual S2 compile-only two-PE artifact examination.
Never loads/executes binaries. No game, measured frames or real Bridge proven.
"""
import argparse,hashlib,json,re,struct,zipfile
from pathlib import Path
from s4_ipc1_upstream_source_gate import FILENAMES,UPSTREAM_SHA
EXPECTED={
 "client32":(".deps/ipc1-nvidia-original/bridge/_ipc1_x86/src/client/d3d9.dll",0x14c,0x10b),
 "host64":(".deps/ipc1-nvidia-original/bridge/_ipc1_x64/src/server/L4D2Bridge64.exe",0x8664,0x20b)}
RECEIPTS=("work/ipc1-s2-source-receipt.json",
          "work/ipc1-s2-outer-abi.json",
          "work/ipc1-native/paired-binary-receipt.json")
SCHEMA="ldb.s4.ipc1.independent-native-pair-v1"
def require(ok,message):
 if not ok:raise ValueError(message)
def sha(data):return hashlib.sha256(data).hexdigest()
def pe(data,machine,magic):
 require(len(data)>=1024 and data[:2]==b"MZ","missing PE DOS header or size")
 off=struct.unpack_from("<I",data,0x3c)[0]
 require(off>=0x40 and off+26<len(data) and data[off:off+4]==b"PE\0\0","invalid PE offset/signature")
 found_machine=struct.unpack_from("<H",data,off+4)[0]
 found_magic=struct.unpack_from("<H",data,off+24)[0]
 require((found_machine,found_magic)==(machine,magic),"incorrect binary architecture")
 return {"sha256":sha(data),"size_bytes":len(data),
   "machine_hex":f"0x{machine:04x}","optional_magic_hex":f"0x{magic:04x}"}
def inspect(contents):
 allowed=set(RECEIPTS)|{x[0] for x in EXPECTED.values()}
 require(set(contents)==allowed,"missing or added artifact entries")
 source,outer,manifest=(json.loads(contents[p].decode("utf8")) for p in RECEIPTS)
 require(type(source)==dict and type(outer)==dict and type(manifest)==dict,"JSON roots")
 require(source.get("source_commit")==UPSTREAM_SHA and
         manifest.get("source_commit")==UPSTREAM_SHA,"upstream source commit")
 require(source.get("ldb_base")=="939bf4f102d5339fca0360f2f55a7267a64e2091",
         "wrong stable control baseline")
 require(source.get("ipc_blobs")==FILENAMES and
         manifest.get("original_ipc_blobs")==FILENAMES and
         manifest.get("original_ipc_blobs_verified")==7,"seven upstream Git object IDs")
 require(source.get("patch_sha256")==manifest.get("source_patch_sha256") and
         bool(re.fullmatch(r"[a-f0-9]{64}",source.get("patch_sha256",""))),
         "source patch identity mismatch")
 require(outer.get("transport_seven_unchanged") is True and
         outer.get("legacy_client_c19_constructor_count")==0,
         "C19 or original transport drift in stage")
 require(all(manifest.get(k) is False for k in (
  "full_bridge_two_process_test_passed","d3d9_lock_upload_test_passed",
  "game_pixels_verified","performance_claim_authorized","player_ready")),
  "misleading positive runtime/pixel/player claim")
 require(manifest.get("native_compilation_passed") is True,"pair did not build")
 r=manifest.get("native_binaries")
 require(type(r)==dict and set(r)==set(EXPECTED),"PE role records mismatch")
 results={}
 for label,(path,machine,magic) in EXPECTED.items():
  actual=pe(contents[path],machine,magic);expected=r[label]
  require(type(expected)==dict and expected.get("path")==path,
          "binary manifest filename substitution")
  for k in ("sha256","size_bytes","machine_hex","optional_magic_hex"):
   require(actual[k]==expected.get(k),"binary manifest mismatch: "+label+"."+k)
  results[label]=actual
 require(results["client32"]["sha256"]!=results["host64"]["sha256"],
         "role aliases")
 return {"schema":SCHEMA,
  "status":"ACTUAL_S2_COMPILE_ONLY_PAIR_INDEPENDENTLY_VERIFIED",
  "upstream_source_exact":True,"seven_sources_unchanged":True,
  "outer_stage_no_c19_constructors":True,
  "binary_roles":results,
  "binary_sha256_verified_against_uploaded_manifest":True,
  "actual_client32_host64_compiled_pair":True,
  "original_bridge_two_pid_handshake_proven":False,
  "original_sync_data_queue_credit_proven":False,
  "real_d3d9_lock_upload_proven":False,
  "game_pixels_proven":False,"fps_p99_authorized":False,
  "player_ready":False}
def load_archive(path):
 with zipfile.ZipFile(path) as z:
  names=z.namelist()
  require(len(names)==len(set(names)),"duplicate zip member")
  require(len(names)<=12,"too many zip members")
  out={}
  for info in z.infolist():
   name=info.filename.replace("\\","/")
   require(not info.is_dir() and not name.startswith("/") and
           ".." not in name.split("/") and not re.match(r"^[a-zA-Z]:",name),
           "unsafe archive member")
   require(info.file_size<=20*1024*1024,"member exceeds 20MiB")
   require(info.compress_size<=20*1024*1024,"compressed member too large")
   require(info.filename==name,"unnormalized archive path")
   with z.open(info) as f:data=f.read(20*1024*1024+1)
   require(len(data)==info.file_size,"corrupted/oversized member")
   out[name]=data
  return out
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument("--artifact-zip",type=Path)
 ap.add_argument("--artifact-dir",type=Path)
 ap.add_argument("--out",type=Path,required=True)
 args=ap.parse_args()
 try:
  require(bool(args.artifact_zip) ^ bool(args.artifact_dir),"choose one artifact input")
  if args.artifact_zip:contents=load_archive(args.artifact_zip)
  else:
   contents={}
   for path in list(RECEIPTS)+[x[0] for x in EXPECTED.values()]:
    p=args.artifact_dir/path
    require(p.is_file(),"missing "+path)
    contents[path]=p.read_bytes()
   # Ignore other artifact files outside exact allowlist; no execution.
  report=inspect(contents);rc=0
 except (ValueError,OSError,json.JSONDecodeError,zipfile.BadZipFile) as exc:
  report={"schema":SCHEMA,"status":"FAIL_CLOSED","error":str(exc),
          "player_ready":False,"fps_p99_authorized":False};rc=2
 args.out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf8")
 print(report["status"])
 return rc
if __name__=="__main__":raise SystemExit(main())
