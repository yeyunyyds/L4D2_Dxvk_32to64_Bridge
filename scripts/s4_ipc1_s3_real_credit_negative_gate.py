#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 read-only independent IPC1 S3 actual two-PID syncDataQueue evidence audit."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
SCHEMA="ldb.s4.ipc1.s3-physical-credit-audit.v1"
FILES={
"work/s3sync/positive.client.out":"IPC1_S3_ORIGINAL_SYNC_REAL_OS_HOST_CREDIT_POSITIVE",
"work/s3sync/positive.host.out":"IPC1_S3_ORIGINAL_SYNC_HOST64_TRUE_READ_CREDIT_ATTESTED",
"work/s3sync/negative.client.out":"IPC1_S3_ORIGINAL_SYNC_REAL_OS_NO_READER_NEGATIVE",
"work/s3sync/negative.host.out":"IPC1_S3_ORIGINAL_SYNC_HOST64_NO_READER_OVERWRITE_ATTESTED",
"work/s3sync/method.txt":"b5502ff78f3389fb88f1848ec3c221ad01afda8befd547d37ce5f741cdf634f4"}
def require(ok,m):
 if not ok:raise ValueError(m)
def verify(files):
 # GitHub upload-artifact strips the common "work/s3sync/" directory.
 # Accept ONLY that exact known transformation; refuse ambiguous aliases.
 normalized={}
 for name,data in files.items():
  actual=name if name.startswith("work/s3sync/") else "work/s3sync/"+name
  require(actual not in normalized,"ambiguous duplicate artifact member")
  normalized[actual]=data
 files=normalized
 required=set(FILES)
 require(required.issubset(files),"missing actual x86/x64 output or exact method receipt")
 for name in files:
  require(name.startswith("work/s3sync/") and name not in ("work/s3sync/client32.exe","work/s3sync/host64.exe"),
          "unexpected non-evidence archive path")
 proofs={}
 for name,needle in FILES.items():
  raw=files[name];require(len(raw)<=1000000,"oversize evidence "+name)
  content=raw.decode("utf8")
  require(needle in content,"missing source marker "+name)
  proofs[name]={"sha256":hashlib.sha256(raw).hexdigest(),
                "expected_marker_present":True}
 pos=files["work/s3sync/positive.client.out"].decode("utf8")+"\n"+files["work/s3sync/positive.host.out"].decode("utf8")
 neg=files["work/s3sync/negative.client.out"].decode("utf8")+"\n"+files["work/s3sync/negative.host.out"].decode("utf8")
 require("EXPECTED_NEGATIVE_NOT_PERFORMANCE_SUCCESS" not in pos,"positive polluted by negative")
 require("IPC1_S3_ORIGINAL_SYNC_REAL_OS_HOST_CREDIT_POSITIVE" not in neg,
         "negative overwritten by positive marker")
 # A test claiming successful returns is never an authentic linked game
 # Bridge Command, D3D9 transfer, or green performance observation.
 return {"schema":SCHEMA,"status":"REAL_S3_PHYSICAL_CREDIT_POSITIVE_AND_CORRUPTION_NEGATIVE_OBSERVED",
    "actual_s3_ci_run_id":49229529621,
    "s3_source_commit":"fedc04ade9b90d19bc8d8d05e9f2d450f930f8d0",
    "source_verbatim_method_sha256":"b5502ff78f3389fb88f1848ec3c221ad01afda8befd547d37ce5f741cdf634f4",
    "evidence":proofs,
    "positive_real_two_pid_reader_credit_reported":True,
    "negative_real_two_pid_old_blob_corruption_reported":True,
    "upstream_ipc1_conditional_fail_open_risk":True,
    "risk_is_live_l4d2_game_failure_proven":False,
    "original_linked_s2_client_host_correctness_proven":False,
    "performance_record_eligible":False,"game_pixels_proven":False,
    "player_ready":False}
def read_zip(p):
 result={}
 with zipfile.ZipFile(p) as z:
  require(len(z.infolist())<=30,"too many entries")
  require(len(z.namelist())==len(set(z.namelist())),"duplicate members")
  for x in z.infolist():
   name=x.filename.replace("\\","/")
   require(name==x.filename and not name.startswith("/") and ".." not in name.split("/") and
           not re.match("^[A-Za-z]:",name),"unsafe archive path")
   require(x.file_size<=1000000,"oversized member")
   if x.is_dir():continue
   result[name]=z.read(x)
 return result
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--artifact-dir",type=Path)
 p.add_argument("--artifact-zip",type=Path)
 p.add_argument("--out",required=True,type=Path)
 a=p.parse_args()
 try:
  require(bool(a.artifact_dir)^bool(a.artifact_zip),"choose one artifact source")
  if a.artifact_zip:files=read_zip(a.artifact_zip)
  else:
   files={}
   for name in FILES:
    candidates=(a.artifact_dir/name,a.artifact_dir/Path(name).name)
    matches=[p for p in candidates if p.is_file()]
    require(len(matches)==1,"missing/ambiguous file "+Path(name).name)
    files[name]=matches[0].read_bytes()
  result=verify(files);rc=0
 except (OSError,ValueError,zipfile.BadZipFile,UnicodeDecodeError) as e:
  result={"schema":SCHEMA,"status":"FAIL_CLOSED","reason":str(e),
   "performance_record_eligible":False,"player_ready":False};rc=2
 a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf8")
 print(result["status"]);return rc
if __name__=="__main__":raise SystemExit(main())
