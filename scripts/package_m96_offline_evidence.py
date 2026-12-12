#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M96 source-locked unified OFFLINE measurement kit; ZERO game binaries.

Consumes independently accepted S2/S4 module ZIPs and already-accepted
S3/M91 source-only audit scripts. Does NOT request another L4D2 install.
"""
from __future__ import annotations
import argparse,hashlib,json,re,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
S2_SHA="f55bd1faf17cfd04b1b03f888905c92bb4bedf9a13b9b13db6955343f4562e30"
S4_SHA="37fd534f16f47a844eaf0dcaeb931996cc154fd85da1aa05b09126844a1aedb1"
DXVK_SHA="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
M90_SOURCE="19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d"
M90_ARTIFACT_CI=48964711709
M96_SCHEMA="ldb.m96.offline-measurement-unifier.v1"
MANIFEST="M96-MEASUREMENT-ONLY-MANIFEST.json"
S2_MANIFEST="S2-M90-MODULE-MANIFEST.json"
S4_MANIFEST="S4-M90-MEASUREMENT-MODULE.json"
class Reject(ValueError):pass
def need(x,why):
    if not x:raise Reject("M96 FAIL CLOSED: "+why)
def sha(x):return hashlib.sha256(x).hexdigest()
def contents(path,expected_sha):
    need(path.is_file(),"independent accepted module ZIP missing")
    raw=path.read_bytes()
    need(sha(raw)==expected_sha,"original S2/S4 CI module ZIP SHA drift "+path.name)
    need(len(raw)<50_000_000,"unbounded ZIP compressed size")
    with zipfile.ZipFile(path) as z:
        items=z.infolist()
        need(len(items)<100 and sum(x.file_size for x in items)<32_000_000,
             "unbounded module ZIP entries")
        names=[i.filename for i in items if not i.is_dir()]
        need(len(names)==len(set(names)),"duplicate ZIP paths")
        for name in names:
            need(name and not name.startswith(("/","\\")) and
                 "\\" not in name and ".." not in name.split("/"),
                 "unsafe original module archive member "+name)
        return {x:z.read(x) for x in names}
def accepted_modules(s2,s4):
    need(S2_MANIFEST in s2 and S4_MANIFEST in s4,
         "missing original independent source-module manifest")
    m2=json.loads(s2[S2_MANIFEST])
    m4=json.loads(s4[S4_MANIFEST])
    need(m2.get("schema")=="ldb.s2.m90.offline-source-module.v1" and
         m2.get("m90_field_binary_replacement") is False and
         m2.get("additional_safe_elision_proven") is False and
         m2.get("in_game_fps_proven") is False,
         "S2 imported module falsely reports game/source optimization")
    need(m4.get("schema")=="ldb.s4.m90.ready-measurement-overlay.v1" and
         m4.get("target_exact_real_M90_source_sha")==M90_SOURCE and
         m4.get("original_official_DXVK_261_sha256")==DXVK_SHA and
         m4.get("timed_A_C_configuration_unchanged") is True and
         m4.get("no_runtime_binaries_changed") is True and
         m4.get("real_game_performance_proven") is False,
         "S4 source/renderer/M90 payload identity mismatch")
    original_m2=m2.get("all_module_payload_sha256",{})
    original_m4=m4.get("module_files_sha256",{})
    need(isinstance(original_m2,dict) and
         set(original_m2)==set(s2)-{S2_MANIFEST} and
         set(original_m2)=={
           "measurement/s2_source/s2_m90_source_reduction.py",
           "measurement/s2_source/analyze_s2_fr3_client_log.py",
           "measurement/s2_source/README.md"},
         "S2 strict original source package members incomplete")
    need(isinstance(original_m4,dict) and
         set(original_m4)==set(s4)-{S4_MANIFEST} and
         "measurement/s4_m90.py" in s4,
         "S4 strict original measurement package members incomplete")
    for data,expected in ((s2,original_m2),(s4,original_m4)):
        for name,claimed in expected.items():
            need(sha(data[name])==claimed,"original S2/S4 module file changed "+name)
    need(not (set(s2)&set(s4)),"S2/S4 module filename collision")
    return m2,m4
def source_files():
    src={
      "measurement/s3_paths/s3_review_m90_paths.py":
        ROOT/"scripts/s3_review_m90_paths.py",
      "measurement/m91/m91_audit_original_game_sessions.py":
        ROOT/"scripts/m91_audit_original_game_sessions.py",
      "measurement/m91/m91-frozen-field-index.json":
        ROOT/"docs/field-tests/2026-12-12-m91/m91-frozen-field-index.json",
      "measurement/m91/README.md":
        ROOT/"docs/field-tests/2026-12-12-m91/README.md",
    }
    need(all(p.is_file() for p in src.values()),
         "M96 independent S3/M91 original reviewer missing")
    data={k:p.read_bytes() for k,p in src.items()}
    frozen=json.loads(data["measurement/m91/m91-frozen-field-index.json"])
    need(frozen.get("schema")=="ldb.ipc3.m91.field-evidence.v1" and
         len(frozen.get("sessions",[]))==6 and
         frozen.get("metrics",{}).get("presentmon_displayed_p99_ms") is None,
         "M91 original mixed-build evidence omitted or fabricated P99")
    return data
def manual():
    return ("""M96 READ-ONLY MEASUREMENT KIT — NO GAME EXES OR DLLs.
Already installed frozen M90 experiment remains unchanged.
S4: measurement/s4_m90.py check-host or one-run with ORIGINAL Host,
    PresentMon CSV and scene boundaries. No CSV -> displayed P99 UNKNOWN.
S3: measurement/s3_paths/s3_review_m90_paths.py --host-log ...
    --expected-profile C --expect-quiet --out S3-C.json.
M91: measurement/m91/m91_audit_original_game_sessions.py --index
    measurement/m91/m91-frozen-field-index.json --archive-dir ORIGINAL_ZIPS.
S2: measurement/s2_source/s2_m90_source_reduction.py requires a *real*
    source FR6 Client log from M87. M90 only has FR3; missing FR6 is
    UNKNOWN, never ZERO. Additional source commands proven removable: 0.
The DXT1 1x1 CreateTexture invalidcall, x86 Client execute AV,
and M86 first A map entry crash remain independent stability issues.
This kit does not install games, modify original bin/bridge.conf,
improve FPS or establish whole Host CPU/P99. M89 is deliberately NOT merged.
""").encode("utf-8")
def ensure_readonly(files):
    paths=list(files)
    need(len(paths)==len(set(paths)),"M96 payload path overlap")
    allowed={".py",".json",".md",".txt",".conf"}
    need(all(name.startswith(("measurement/","provenance/")) and
             Path(name).suffix.lower() in allowed and
             not name.startswith(("measurement/bin/","measurement/.l4d2bridge/"))
             for name in paths),"M96 must not ship even one game binary")
    need(not any(name.lower().endswith((".dll",".exe",".sys",".pdb",".zip"))
                 for name in paths),
         "M96 does not ship compiled executables or nested opaque ZIPs")
def build(s2_path,s4_path,out):
    need(not out.exists(),"do not overwrite previous source-locked M96 module")
    s2=contents(s2_path,S2_SHA);s4=contents(s4_path,S4_SHA)
    m2,m4=accepted_modules(s2,s4)
    mapping={**{k:v for k,v in s2.items() if k!=S2_MANIFEST},
             **{k:v for k,v in s4.items() if k!=S4_MANIFEST}}
    own=source_files()
    need(not(set(mapping)&set(own)),"S3/M91 clashes with accepted module")
    mapping.update(own)
    mapping["provenance/"+S2_MANIFEST]=s2[S2_MANIFEST]
    mapping["provenance/"+S4_MANIFEST]=s4[S4_MANIFEST]
    mapping["measurement/README-M96.txt"]=manual()
    ensure_readonly(mapping)
    index={"schema":M96_SCHEMA,"original_S2_CI_run":48966300856,
       "original_S2_zip_sha256":S2_SHA,"original_S4_CI_run":48965954610,
       "original_S4_zip_sha256":S4_SHA,
       "original_M90_game_CI_run":M90_ARTIFACT_CI,
       "original_M90_SourceSHA":M90_SOURCE,
       "official_dxvk261_dll_sha256":DXVK_SHA,
       "no_game_executables":True,"original_game_bin_config_modified":False,
       "source_FR6_M90_available":False,
       "source_additional_safe_elision_proven":False,
       "m89_performance_fix_merged":False,
       "measured_presentmon_p99_ms":None,"whole_host_cpu_gain":None,
       "files_sha256":{k:sha(v) for k,v in sorted(mapping.items())}}
    mapping[MANIFEST]=(json.dumps(index,indent=2)+"\n").encode("utf-8")
    with zipfile.ZipFile(out,"x",zipfile.ZIP_DEFLATED,compresslevel=8) as z:
        for name,value in sorted(mapping.items()):
            z.writestr(name,value)
    verify(out)
    digest=sha(out.read_bytes())
    out.with_name(out.name+".sha256").write_text(
        digest+"  "+out.name+"\n",encoding="utf-8")
    print("M96_S2_S3_S4_M91_FOUR_SOURCE_MODULES_MATCHED_NO_GAME_BINARY_PASS",
          len(mapping),digest)
def verify(path):
    with zipfile.ZipFile(path) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        need(len(names)==len(set(names)) and MANIFEST in names,
             "M96 duplicate/missing full content manifest")
        raw={n:z.read(n) for n in names}
    idx=json.loads(raw[MANIFEST])
    need(idx.get("schema")==M96_SCHEMA and
         idx.get("original_S2_zip_sha256")==S2_SHA and
         idx.get("original_S4_zip_sha256")==S4_SHA and
         idx.get("official_dxvk261_dll_sha256")==DXVK_SHA and
         idx.get("original_game_bin_config_modified") is False and
         idx.get("measured_presentmon_p99_ms") is None and
         idx.get("whole_host_cpu_gain") is None,
         "invalid M96 claim or source")
    expected=idx.get("files_sha256",{})
    need(set(expected)==set(raw)-{MANIFEST},
         "M96 missing/unlisted measurement payload")
    ensure_readonly({k:v for k,v in raw.items() if k!=MANIFEST})
    for name,digest in expected.items():
        need(sha(raw[name])==digest,"M96 edited source module "+name)
    need("measurement/s4_m90.py" in raw and
         "measurement/s2_source/s2_m90_source_reduction.py" in raw and
         "measurement/s3_paths/s3_review_m90_paths.py" in raw and
         "measurement/m91/m91-frozen-field-index.json" in raw,
         "missing one of four complete independent analysis providers")
    print("M96_FULL_MEASUREMENT_ONLY_SHA_AND_NO_RUNTIME_MUTATION_VERIFIED",
          len(expected))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--verify",type=Path)
    p.add_argument("--s2",type=Path)
    p.add_argument("--s4",type=Path)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    try:
        if a.verify:verify(a.verify)
        else:
            need(all((a.s2,a.s4,a.out)),"supply both original source ZIPs and output")
            build(a.s2,a.s4,a.out)
    except (Reject,OSError,ValueError,zipfile.BadZipFile,KeyError) as exc:
        print(str(exc),file=sys.stderr);raise SystemExit(1)
if __name__=="__main__":main()
