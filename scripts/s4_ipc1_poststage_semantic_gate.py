#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 checks actual S2 post-adapter source regions against original NVIDIA Git.
No inference of Client32/Host64 build, physical FIFO or FPS.
"""
import argparse,hashlib,json,re
from pathlib import Path
from s4_ipc1_upstream_source_gate import FILENAMES,verify
HOST_CASES=("IDirect3DDevice9Ex_SetStreamSource",
 "IDirect3DDevice9Ex_SetIndices",
 "IDirect3DVertexBuffer9_Destroy",
 "IDirect3DVertexBuffer9_Lock",
 "IDirect3DVertexBuffer9_Unlock",
 "IDirect3DIndexBuffer9_Destroy",
 "IDirect3DIndexBuffer9_Lock",
 "IDirect3DIndexBuffer9_Unlock")
CLIENT_REGIONS={
 "bridge/src/client/d3d9_device.cpp":(
  ("#define SetShaderConst(","\n\nextern NamedSemaphore*"),
  ("template<bool EnableSync>\nHRESULT Direct3DDevice9Ex_LSS<EnableSync>::SetStreamSource(","\ntemplate<bool EnableSync>"),
  ("template<bool EnableSync>\nHRESULT Direct3DDevice9Ex_LSS<EnableSync>::SetIndices(","\ntemplate<bool EnableSync>"),
  ("template<bool EnableSync>\nHRESULT Direct3DDevice9Ex_LSS<EnableSync>::EndStateBlock(","\ntemplate<bool EnableSync>")),
 "bridge/src/client/d3d9_query.cpp":(
  ("HRESULT Direct3DQuery9_LSS::Issue(","\nHRESULT Direct3DQuery9_LSS::GetData("),
  ("HRESULT Direct3DQuery9_LSS::GetData(",None))}
def digest(x):return hashlib.sha256(x.encode("utf8")).hexdigest()
def host_case(txt,name):
 anchor="      case "+name+":"
 if txt.count(anchor)!=1:raise ValueError("ambiguous case "+name)
 a=txt.index(anchor)
 next_case=re.search(r"^      (?:case |default:)",txt[a+len(anchor):],re.M)
 if not next_case:raise ValueError("no next case "+name)
 e=a+len(anchor)+next_case.start()
 return txt[a:e]
def region(txt,start,ending):
 if txt.count(start)!=1:raise ValueError("ambiguous original region "+start)
 a=txt.index(start)
 e=len(txt) if ending is None else txt.find(ending,a+len(start))
 if e<0:raise ValueError("missing region terminal")
 return txt[a:e]
def audit(upstream,final):
 up=upstream/"bridge/src"
 dst=final/"bridge/src"
 source_result=verify(upstream,dst/"util")
 old_host=(up/"server/main.cpp").read_text(encoding="utf8")
 new_host=(dst/"server/main.cpp").read_text(encoding="utf8")
 cases={}
 for name in HOST_CASES:
  old=host_case(old_host,name);now=host_case(new_host,name)
  cases[name]={"original_sha256":digest(old),"compiled_sha256":digest(now),
               "exact_original":old==now}
 clients={}
 for path,parts in CLIENT_REGIONS.items():
  old=(up/path.replace("bridge/src/","")).read_text(encoding="utf8")
  now=(dst/path.replace("bridge/src/","")).read_text(encoding="utf8")
  for start,end in parts:
   label=path+"::"+start.split("(")[0]
   original=region(old,start,end);candidate=region(now,start,end)
   clients[label]={"original_sha256":digest(original),
                   "compiled_sha256":digest(candidate),
                   "exact_original":original==candidate}
 # The Unlock serializer deliberately keeps the later LDB public HRESULT
 # and shadow lifetime. It is not byte-identical to original NVIDIA.
 lock=(dst/"client/lockable_buffer.h").read_text(encoding="utf8")
 unlock_start="        ClientMessage c(UnlockCmd, getId(), cmdFlags);"
 unlock_order=all(k in lock for k in (
  unlock_start,
  "c.send_many(offset, size, lockInfo.flags);",
  "c.send_data(lockInfo.bufferId);",
  "c.send_data(dataOffset);",
  "c.send_data(size, ptr);"))
 source_has_c19=[]
 for p in (dst/"client").rglob("*"):
  if p.is_file() and p.suffix in (".cpp",".h"):
   txt=p.read_text(encoding="utf8",errors="replace")
   if "bridge_data::fields(" in txt or "bridge_data::payload(" in txt:
    source_has_c19.append(str(p.relative_to(dst)))
 all_case=all(v["exact_original"] for v in cases.values())
 all_client=all(v["exact_original"] for v in clients.values())
 all_7=source_result["all_compiled_blobs_exact"]
 return {"schema":"ldb.s4.ipc1.final-poststage-semantic-source.v1",
   "nvidia_upstream_commit":"9aa74f8dfad2188efbd0f717c64d9f8fa909787e",
   "upstream_transport_7_compiled_byte_exact":all_7,
   "eight_host_handler_regions_exact":all_case,
   "original_client_regions_exact":all_client,
   "host_cases":cases,"client_regions":clients,
   "ldb_outer_unlock_order_present":unlock_order,
   "unresolved_later_c19_client_ctors":source_has_c19,
   "s2_final_source_stage_consistent":all((all_7,all_case,all_client,unlock_order,
                                        not source_has_c19)),
   "outer_non_transport_optimizations_restored_or_lost":True,
   "native_path_hit_proven":False,"matched_native_client_host_build_proven":False,
   "physical_client32_host64_proven":False,"fps_p99_improvement_proven":False,
   "status":"STAGED_SOURCE_REVIEW_ONLY" if all((all_7,all_case,all_client,unlock_order,
                                        not source_has_c19)) else "STAGED_SOURCE_DRIFT_REFUSE"}
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--upstream-root",type=Path,required=True)
 p.add_argument("--final-root",type=Path,required=True)
 p.add_argument("--out",type=Path,required=True)
 a=p.parse_args()
 try:result=audit(a.upstream_root,a.final_root);rc=0 if result["s2_final_source_stage_consistent"] else 2
 except (ValueError,OSError) as e:
  result={"schema":"ldb.s4.ipc1.final-poststage-semantic-source.v1",
   "status":"STAGED_SOURCE_FAIL_CLOSED","error":str(e),
   "fps_p99_improvement_proven":False};rc=2
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf8")
 print(result["status"])
 return rc
if __name__=="__main__":raise SystemExit(main())
