#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M90 independent original-artifact/real-game A/C execution+measurement gate.

Read-only. No game launcher, no Host/Client/DXVK mutation. The genuine
source/CI fixture proves the receiver works, NOT game P99 or its route.
"""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import statistics
import shutil
import sys
import tempfile
import zipfile

M88_SOURCE="19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d"
M88_RUN="48964009832"
DXVK_261="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
OFFICIAL_261="2b1a284f8453baa2bd193709b67e5183074c74ba"
SRC_NAMES=("a-native-scalar-261","c-texture-v4-261","c-shader-v5-261")
CONFIG_NAMES=("A","C","C-Shader-v5","C-Shader-v5-evidence")
M90_NESTED="M90-ONE-MATCHED-DXVK261-RESEARCH-ONLY.zip"
BINARIES=("bin/dxvk_d3d9.dll","bin/.l4d2bridge/L4D2Bridge32.exe",
          "bin/.l4d2bridge/L4D2Bridge64.exe",
          "bin/.l4d2bridge/d3d9vk_x64.dll")
TEXT_RECEIPTS=("M75_ROUTE_SESSION","M85_NATIVE_RECEIVER_ROUTE_SESSION",
               "M78_PROFILE_SESSION")
M74_RE=re.compile(rb"\bM74_REAL_HOST_(?:PRE|POST)_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED\b")
M73_RE=re.compile(rb"\bM73_(?:SCALAR|DIRECT)_ROUTE_(?:PRE|POST)_RESET_[A-Z_]+\b")
CONFIG_RE=re.compile(r"^\s*([A-Za-z][A-Za-z0-9_.]*)\s*=\s*(\S+)",re.M)
LOSS_TAGS=re.compile(rb"\b(?:M74_REAL_HOST_|M73_(?:DIRECT|SCALAR)_ROUTE_|"
                     rb"LOG_ALL_COMMAND|apiWaitDiagnostics\s*=\s*True)")
MAX_ARTIFACT=100_000_000
MAX_EXPANDED=200_000_000

class InvalidM90(ValueError):pass

def demand(ok,reason):
    if not ok:raise InvalidM90(reason)

def sha(b):return hashlib.sha256(b).hexdigest()
def jb(data):return (json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()

def checked_zip(blob):
    demand(0<len(blob)<MAX_ARTIFACT,"missing/oversized original M90/M88 Actions ZIP")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        items=z.infolist()
        paths=[i.filename for i in items if not i.is_dir()]
        demand(len(items)<500 and len(paths)==len(set(paths)) and
               sum(i.file_size for i in items)<MAX_EXPANDED,
               "duplicate/unbounded original source archive")
        demand(all(p and not p.startswith(("/","\\")) and
                   "\\" not in p and ".." not in p.split("/")
                   for p in paths),"unsafe original archive entry")
        return {p:z.read(p) for p in paths}

def get(data,path):
    demand(path in data,"original evidence file missing: "+path)
    return data[path]

def obj(data,path):
    try:out=json.loads(get(data,path))
    except (UnicodeError,ValueError) as exc:
        raise InvalidM90("malformed genuine receipt "+path) from exc
    demand(isinstance(out,dict),"original receipt not a JSON object: "+path)
    return out

def original_receipt(log,prefix):
    text=log.decode("utf-8","replace")
    rows=[m.group(1) for m in re.finditer(r"\b"+re.escape(prefix)+r"\s+(\{[^\r\n]+\})",text)]
    demand(len(rows)==1,"missing/ambiguous genuine Host "+prefix+" receipt")
    try:return json.loads(rows[0])
    except ValueError as exc:
        raise InvalidM90("invalid actual Host "+prefix+" JSON") from exc

def conf_data(text):
    pairs=collections.defaultdict(list)
    for key,value in CONFIG_RE.findall(text):
        pairs[key].append(value)
    demand(all(len(v)==1 for v in pairs.values()),
           "ambiguous duplicate game config settings")
    return {k:v[0] for k,v in pairs.items()}

def audit_configs(data):
    controls={}
    for mode in CONFIG_NAMES:
        name="measurement/configs/"+mode+".conf"
        original=get(data,name)
        try:settings=conf_data(original.decode("utf-8"))
        except UnicodeDecodeError as exc:raise InvalidM90("invalid original config UTF-8") from exc
        for key in ("client.apiWaitDiagnostics","server.apiWaitDiagnostics",
                    "logApiCalls","logServerCommands","logAllCalls","logAllCommands",
                    "client.memoryMonitoring","server.memoryMonitoring",
                    "client.crashDiagnostics","server.crashDiagnostics",
                    "client.colorDiagnostics","server.colorDiagnostics"):
            demand(settings.get(key)=="False",
                   "timed M90 config activates game/Host diagnostic "+key)
        for key in ("experimental.m84S3Telemetry","experimental.m85RouteAudit"):
            want="True" if mode=="C-Shader-v5-evidence" else "False"
            demand(settings.get(key)==want,
                   "S3/M85 diagnostic toggle conflicts with intended M90 profile")
        demand(settings.get("experimental.m78Profile")==("A" if mode=="A" else "C"),
               "original A/C matched game switch invalid")
        demand(settings.get("experimental.m80ShaderV5")==(
            "True" if mode.startswith("C-Shader") else "False"),
            "Shader v5 confounds timed A/C texture test")
        controls[mode]=settings
    a=controls["A"]
    c=controls["C"]
    demand({k for k in a if a.get(k)!=c.get(k)}=={"experimental.m78Profile"},
           "A/C changes more than one controlled rendering profile")
    demand(get(data,"bin/.l4d2bridge/bridge.conf")==
           get(data,"measurement/configs/A.conf"),
           "default experiment binary config is not verified scalar A")
    return {
      "A_C_single_setting_difference":True,
      "M85_typed_actual_receiver_sampling_default_off":True,
      "M84_S3_snapshot_default_off":True,
      "M75_minimal_always_on_counting_cannot_be_disabled_by_config":True,
      "M73_per_draw_optin_is_HOST_ENV_not_proven_off_by_bridge_conf":True,
      "C_timed_profile_can_verify_direct_not_v4_from_M75_alone":True,
      "only_shipped_v4_typed_diagnostic_profile_changes_shader_v5_too":True,
      "dedicated_C_v4_evidence_profile_in_original_package":False,
      "unsupported_host_hotpath_counting_overhead":"unknown_no_same_binary_OFF_gate",
      "configuration_identity":{
         mode:{"sha256":sha(get(data,"measurement/configs/"+mode+".conf")),
               "profile":settings["experimental.m78Profile"],
               "shader_v5":settings["experimental.m80ShaderV5"],
               "s3":settings["experimental.m84S3Telemetry"],
               "m85":settings["experimental.m85RouteAudit"]}
         for mode,settings in controls.items()}
    }

def audit_m88_genuine(m88,fixture):
    doc=obj(m88,"m84-real-evidence/m83-paired-receipt.json")
    demand(doc==fixture,"raw original M88 executable evidence != game candidate")
    modes=doc.get("modes")
    demand(isinstance(modes,list) and tuple(m.get("mode") for m in modes)==SRC_NAMES,
           "source M88 lacks actual A/C/C-v5 triple paired processes")
    original_rows=[]
    all_host_bytes=0
    for index,row in enumerate(modes):
        mode=row["mode"]
        prefix="m84-real-evidence/"+mode+"/game/bin/L4D2BridgeLogs/"
        hosts=[p for p in m88 if p.startswith(prefix) and p.endswith("/bridge-host-x64.log")]
        clients=[p for p in m88 if p.startswith(prefix) and p.endswith("/bridge-client.log")]
        sessions=[p for p in m88 if p.startswith(prefix) and p.endswith("/session-info.txt")]
        demand(len(hosts)==len(clients)==len(sessions)==1,
               "missing one genuine x86-Client/x64-Host mode "+mode)
        host=m88[hosts[0]]
        client=m88[clients[0]]
        raw=original_receipt(host,"M75_ROUTE_SESSION")
        typed=original_receipt(host,"M85_NATIVE_RECEIVER_ROUTE_SESSION")
        profile=original_receipt(host,"M78_PROFILE_SESSION")
        demand(raw==row.get("m75") and typed==row.get("m85_typed"),
               "claimed real route differs from actual Host log")
        expected_direct=0 if index==0 else 8
        demand([raw.get(x) for x in ("direct","native_scalar","generic_scalar",
                   "executed_draws","duplicate_uid_count","different_device_draws",
                   "reset_count")]==[expected_direct,8-expected_direct,0,8,0,0,1]
               and raw.get("reset_epochs")==[0,1]
               and raw.get("reset_overflow") is False,
               "bounded actual executed Host/Reset/UID proof malformed "+mode)
        demand(typed.get("session_id")==raw.get("session_id") and
               typed.get("host_pid")==raw.get("host_pid") and
               profile.get("session_id")==raw.get("session_id") and
               profile.get("host_pid")==raw.get("host_pid") and
               profile.get("config_profile")==("A" if index==0 else "C") and
               profile.get("requested_from_bridge_conf") is True,
               "actual Host source route/provenance identities not matching")
        subtype=None if index==0 else ("v4" if index==1 else "v5")
        for kind in ("v3","v4","v5"):
            count=4 if kind==subtype else 0
            demand(typed.get(kind+"_pre")==count and
                   typed.get(kind+"_post")==count,
                   "true executed DXVK subreceiver version mismatched: "+mode)
        demand(row.get("frame_hashes") and
               len(set(row.get("frame_hashes",[])))==8 and
               len(row["frame_hashes"])==8,"original actual full-pixel Reset incomplete")
        demand(M74_RE.search(host) is None,
               "M88 STILL emits catastrophic synchronous M74 per-Draw text")
        # CI intentionally enables M73 per-Draw text to prove actual route.
        # Do not hide this or call fixture timing representative of gameplay.
        m73_count=len(M73_RE.findall(host))
        all_host_bytes+=len(host)
        original_rows.append({
           "mode":mode,"original_host_log_sha256":sha(host),
           "original_client_log_sha256":sha(client),
           "executed_direct":raw["direct"],
           "executed_native_scalar":raw["native_scalar"],
           "M85_actual_subreceiver":subtype or "scalar",
           "M74_hot_path_text_lines":0,
           "M73_per_Draw_debug_lines_in_SYNTHETIC_CI":m73_count,
           "host_log_bytes_in_synthetic_CI":len(host),
           "actual_game_performance":None,
        })
    demand(len(set(tuple(r["frame_hashes"]) for r in modes))==1,
           "genuine paired-process pixel hash mismatch across A/C/Cv5")
    return original_rows,all_host_bytes

def audit_ci(m90_outer,m88_outer):
    m90=checked_zip(m90_outer)
    m88=checked_zip(m88_outer)
    actual_candidate=get(m90,M90_NESTED)
    need_hash=get(m90,M90_NESTED+".sha256").decode("utf-8","replace").split()[0]
    demand(need_hash==sha(actual_candidate),
           "outer M90 source artifact ZIP checksum mismatch")
    data=checked_zip(actual_candidate)
    meta=obj(data,"M90-FULL-PAYLOAD.json")
    demand(get(m90,M90_NESTED.replace(".zip","")+"/M90-FULL-PAYLOAD.json")==
           get(data,"M90-FULL-PAYLOAD.json"),
           "M90 external vs internal source manifest differs")
    demand(meta.get("schema")=="ldb.m90.research.field.payload.v1" and
           meta.get("ci_run")==M88_RUN and
           meta.get("accepted_source_commit")==M88_SOURCE and
           meta.get("dxvk_261_sha256")==DXVK_261 and
           meta.get("gameplay_validated") is False and
           meta.get("performance_gain_confirmed") is False,
           "M90 falsely promotes old CI into actual user-game performance")
    contents=meta.get("files")
    demand(isinstance(contents,dict) and
           set(data)==set(contents)|{"M90-FULL-PAYLOAD.json"},
           "M90 full original package inventory mismatch")
    for key,value in contents.items():
        demand(re.fullmatch(r"[0-9a-f]{64}",value or "") and
               sha(data[key])==value,"M90 original payload SHA mismatch "+key)
    original_prefix="ldb/dist/pscs-native-c53-dxvk-shared-host/"
    for p in BINARIES:
        original=("s3-bin/d3d9.dll" if p.endswith("d3d9vk_x64.dll")
                  else original_prefix+p)
        demand(get(data,p)==get(m88,original),
               "original M90 native x86/x64 binary NOT same M88 proof: "+p)
    demand(sha(get(data,"bin/.l4d2bridge/d3d9vk_x64.dll"))==DXVK_261,
           "actual M90 DXVK official 261 SHA changed")
    fixture=obj(data,"measurement/M85-REAL-THREE-MODE-RECEIPT.json")
    source=obj(data,"measurement/M85-BUILD-INFO.json")
    demand(source==obj(m88,original_prefix+"BUILD-INFO.json") and
           source.get("source_commit")==M88_SOURCE and
           source.get("build_id")==meta.get("source_m85_build_id") and
           source.get("m85_exact_native_route_audit_default_enabled") is False,
           "M90 source SHA/default-timing-observer differs from exact M88")
    info=obj(data,"measurement/S1-S3-DXVK261-IDENTITY.json")
    demand(info==obj(m88,"s3-bin/s3-integrated-identity.json")
           and info.get("upstream")==OFFICIAL_261 and
           info==fixture.get("s3_identity"),
           "official DXVK upstream and Host compiled source identity mismatch")
    profiles=audit_configs(data)
    rows,bytes_total=audit_m88_genuine(m88,fixture)
    return {
       "schema":"ldb.s4.m90.verified-original-ci-and-field-profile.v1",
       "original_M90_artifact_sha256":sha(m90_outer),
       "original_M88_artifact_sha256":sha(m88_outer),
       "original_nested_M90_game_candidate_sha256":sha(actual_candidate),
       "original_M88_source_sha":M88_SOURCE,
       "genuine_M88_source_run":M88_RUN,
       "M90_binary_equivalent_to_original_paired_M88":True,
       "M90_game_DXVK_official_261_SHA":DXVK_261,
       "M90_all_payload_members_sha_verified":len(contents),
       "original_M88_actual_process_log_bytes":bytes_total,
       "original_M88_actual_modes":rows,
       "M74_high_frequency_log_removed_in_genuine_3_mode_CI":True,
       "M73_optin_test_per_draw_debug_must_NOT_be_on_for_timing":True,
       "M85_typed_C_receipt_default_off_in_timed_game":True,
       "M75_always_on_real_executed_Draw_counter_unisolated_CPU_cost":None,
       "M85_default_off_counter_overhead_CPU_us":None,
       "runtime_log_level_info_other_per_Draw_message_cost":None,
       "field_config_controls":profiles,
       "actual_user_game_A_C_presented_frame_p99":None,
       "original_game_real_C_v4_route_observed":False,
       "actual_game_performance_restored":None,
       "decision":"correctness_pass; cannot adjudicate game performance or C-v4 execution from off-mode Host M75 Direct class",
    }

def inspect_game_host(host_bytes,actual_profile):
    demand(actual_profile in ("A","C","C-v4-evidence","C-Shader-v5"),
           "unsupported original game comparison mode")
    demand(0<len(host_bytes)<150_000_000,"original game Host log missing/oversized")
    text=host_bytes.decode("utf-8","replace")
    m75=original_receipt(host_bytes,"M75_ROUTE_SESSION")
    profile=original_receipt(host_bytes,"M78_PROFILE_SESSION")
    demand(m75.get("schema")=="ldb.m75.host-route.v1" and
           profile.get("schema")=="ldb.m78.conf-profile.v1" and
           m75.get("session_id")==profile.get("session_id") and
           m75.get("host_pid")==profile.get("host_pid") and
           m75.get("device_id")==profile.get("device_id"),
           "original real-game Host device/session/PID/route cannot be paired")
    demand(m75.get("executed_draws",0)>0 and
           m75.get("direct",0)+m75.get("native_scalar",0)+
           m75.get("generic_scalar",0)==m75.get("executed_draws") and
           m75.get("duplicate_uid_count")==0 and
           m75.get("different_device_draws")==0,
           "original Host route counts/UID device do not reconcile")
    intended="A" if actual_profile=="A" else "C"
    demand(profile.get("config_profile")==intended and
           profile.get("invalid_config") is False and
           profile.get("requested_from_bridge_conf") is True and
           profile.get("c51_direct")== (intended=="C") and
           profile.get("m74_texture_v4")== (intended=="C"),
           "real game config intent contradicted by actual Host")
    shader_rows=re.findall(
       r"\bM81_SHADER_CONFIG_SESSION\s+source=(\S+)\s+enabled=([01])\s+invalid=([01])",
       text)
    demand(len(shader_rows)==1 and shader_rows[0][0]=="bridge.conf" and
           shader_rows[0][2]=="0" and
           (shader_rows[0][1]=="1")==(actual_profile=="C-Shader-v5"),
           "original game Shader v5 config contradicts isolated A/C-v4 experiment")
    direct=m75["direct"]
    scalar=m75["native_scalar"]+m75["generic_scalar"]
    demand((direct==0 if intended=="A" else direct>0),
           "real game Host route differs from chosen M90 A/C")
    hot_m74=len(M74_RE.findall(host_bytes))
    debug_m73=len(M73_RE.findall(host_bytes))
    # Unknown/high-frequency other log lines are a separate risk;
    # a sole M74 marker or M73 proof invalidates clean timing.
    noise=collections.Counter()
    for line in text.splitlines():
        if "M74_REAL_HOST_" in line or "M73_" in line:continue
        found=re.search(r"\b(M\d\d_[A-Za-z0-9_]+|C\d\d_[A-Za-z0-9_]+)\b",line)
        if found:noise[found.group(1)]+=1
    hot_candidates={k:v for k,v in noise.items() if v>100}
    typed_seen=bool(re.search(r"\bM85_NATIVE_RECEIVER_ROUTE_SESSION\b",text))
    s3_seen=bool(re.search(r"\bM84_S3_\w+",text))
    typed_verified=False
    v4_count=None
    if actual_profile=="C-v4-evidence":
        typed=original_receipt(host_bytes,"M85_NATIVE_RECEIVER_ROUTE_SESSION")
        fields=[v+"_"+phase for v in ("v3","v4","v5") for phase in ("pre","post")]
        demand(isinstance(typed,dict) and
               typed.get("schema")=="ldb.m85.native-version.v1" and
               typed.get("session_id")==m75.get("session_id") and
               typed.get("host_pid")==m75.get("host_pid") and
               all(type(typed.get(k)) is int and typed[k]>=0 for k in fields),
               "invalid M85 v4 evidence identity or counters")
        v4_count=typed["v4_pre"]+typed["v4_post"]
        demand(typed["v3_pre"]+typed["v3_post"]==0 and
               typed["v5_pre"]+typed["v5_post"]==0 and
               0<v4_count<=direct,
               "v4 route proof unavailable even with explicit C-v4 evidence option")
        typed_verified=True
    noisy=hot_m74>0 or debug_m73>0 or bool(hot_candidates)
    # A quiet log can still be from an instrumented diagnostic session.
    diagnostic=typed_seen or s3_seen or actual_profile=="C-v4-evidence"
    return {
       "schema":"ldb.s4.m90.real-game-Host-executed-route.v1",
       "original_host_log_sha256":sha(host_bytes),
       "observed_mode":actual_profile,
       "session_id":m75["session_id"],
       "host_pid":m75["host_pid"],
       "device_id":m75["device_id"],
       "executed_draws":m75["executed_draws"],
       "executed_direct":direct,"executed_scalar":scalar,
       "M74_per_Draw_log_count":hot_m74,
       "M73_per_Draw_log_count":debug_m73,
       "other_repeated_tag_over_100":hot_candidates,
       "M85_typed_actual_v4_in_this_game_run":typed_verified,
       "M85_unavailable_or_not_attributable_to_timed_C":
           not typed_verified,
       "M85_verified_v4_draws":v4_count,
       "M85_direct_draws_not_attributed_to_v4":direct-v4_count if typed_verified else None,
       "M85_route_record_seen":typed_seen,
       "M84_S3_diagnostics_seen":s3_seen,
       "original_game_log_clean_for_time_comparison":not noisy and not diagnostic,
       "sample_observer_cpu_overhead_measured":False,
       "clock_to_display_trace_verified":False,
       "C_v4_receiver_proof_status":("true_executed_v4_typed_in_optin_diagnostic"
           if typed_verified else ("unavailable_direct_coarse_only" if intended=="C"
                                    else "scalar_route_verified")),
       "game_performance_fps_p99":None,
    }

def metrics_from_display_csv(rows,receipt):
    demand(receipt.get("schema")=="ldb.m75.presentmon-import.v1" and
           receipt.get("capture_source")=="presented_frame" and
           receipt.get("NOT_present_api_interval") is True and
           receipt.get("frame_metric") in ("DisplayedTime","MsBetweenDisplayChange"),
           "not original actual displayed-frame PresentMon provenance")
    by=collections.defaultdict(list)
    seen=set()
    for row in csv.DictReader(io.StringIO(rows.decode("utf-8-sig"))):
        sec=row.get("section")
        demand(sec in ("empty","off","on"),"unknown frame scene label")
        uid=row.get("frame_id")
        demand(uid and uid not in seen,"duplicate displayed frame ID")
        seen.add(uid)
        try:us=float(row["frame_us"])
        except (ValueError,KeyError) as exc:
            raise InvalidM90("invalid real displayed frame_us") from exc
        demand(math.isfinite(us) and 1<=us<=30_000_000,
               "invalid or unsafe displayed frame interval")
        by[sec].append(us)
    demand(set(by)=={"empty","off","on"},
           "requires same three real empty/off/on scenes")
    report={}
    for sec in ("empty","off","on"):
        frames=sorted(by[sec])
        n=len(frames)
        demand(n>=120,"too few actual shown frames for game FPS/1% Low: "+sec)
        def p(q):
            idx=max(0,min(n-1,math.ceil(q*n)-1))
            return frames[idx]
        tail=frames[-max(1,math.ceil(n*.01)):]
        dur=sum(frames)/1e6
        report[sec]={
           "source_frame_count":n,
           "displayed_time_seconds":round(dur,6),
           "average_display_fps":round(n/dur,3),
           "one_percent_low_fps_slowest_1pct_mean":round(1e6/statistics.mean(tail),3),
           "p50_ms":round(p(.5)/1000,4),
           "p95_ms":round(p(.95)/1000,4),
           "p99_ms":round(p(.99)/1000,4),
           "over_50ms_count":sum(1 for us in frames if us>50_000),
           "over_50ms_per_displayed_minute":round(
              sum(1 for us in frames if us>50_000)/dur*60,3),
        }
    return {
       "schema":"ldb.s4.m90.raw-PresentMon-scene-metrics.v1",
       "original_presentmon_sha256":receipt.get("input_original_sha256"),
       "frame_metric":receipt["frame_metric"],
       "display_metric_semantics":receipt.get("metric_semantics"),
       "source_ETW_zero_loss_proven":receipt.get("etw_overflow_proven_zero") is True,
       "sample_loss_declared":receipt.get("sample_loss_reported_for_m75"),
       "gameplay_p99_verified_for_cross_run_comparison":False,
       "reason":"requires same-original-CSV pairing, exact Host route, controlled A/C and observer A/A; single run does not establish improvement",
       "scenes":report,
    }

def one_run(host_path,mode,output,original_presentmon=None,
            scene_boundaries=None,client_pid=None,swapchain=None,
            original_client=None):
    """One verified game session -> single immutable ready-to-upload evidence dir.

    No timed game is launched and original CSV/log are never altered.
    Unlike diagnostics, M85 OFF game cannot yield an actual typed-v4 verdict.
    """
    dest=Path(output)
    demand(not dest.exists(),"refuse overwrite original observed run")
    paths=[Path(x) for x in (host_path,original_presentmon,scene_boundaries,
                              original_client) if x is not None]
    demand(all(p.is_file() and 0<p.stat().st_size<150_000_000 for p in paths),
           "original field evidence missing/oversized")
    demand((original_presentmon is None and scene_boundaries is None and client_pid is None)
           or (original_presentmon is not None and scene_boundaries is not None
               and type(client_pid) is int and client_pid>0),
           "original PresentMon PID+scene boundaries required together")
    host=Path(host_path).read_bytes()
    source=inspect_game_host(host,mode)
    proof={
       "schema":"ldb.s4.m90.single-original-game-run.v1",
       "game_receipt":source,
       "original_source_files_sha256":{"original-Host.log":sha(host)},
       "physically_displayed_frame_metrics":None,
       "gameperformance_gain_claim":False,
       "ab_comparison_validated":False,
       "measurement_observer_cost_in_real_game":None,
       "reason":"One session is only screening; a matched same-source A/C test, A/A noise and observer calibration are required for improvement.",
    }
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".s4-m90-atomic-",dir=dest.parent) as tmp:
        work=Path(tmp)/"session"
        work.mkdir()
        (work/"original-Host.log").write_bytes(host)
        if original_client:
            orig=Path(original_client).read_bytes()
            (work/"original-Client.log").write_bytes(orig)
            proof["original_source_files_sha256"]["original-Client.log"]=sha(orig)
        if original_presentmon:
            from m75_presentmon_import import convert
            original=Path(original_presentmon).read_bytes()
            markers=Path(scene_boundaries).read_bytes()
            (work/"original-PresentMon.csv").write_bytes(original)
            (work/"original-scene-boundaries.json").write_bytes(markers)
            proof["original_source_files_sha256"].update({
                "original-PresentMon.csv":sha(original),
                "original-scene-boundaries.json":sha(markers),
            })
            provenance=convert(work/"original-PresentMon.csv",
                              work/"original-scene-boundaries.json",
                              work/"displayed-frames.csv",
                              work/"display-source-receipt.json",
                              client_pid,swapchain=swapchain)
            samples=(work/"displayed-frames.csv").read_bytes()
            met=metrics_from_display_csv(samples,provenance)
            # The importer owns raw/converted CSV digests and source-loss evidence.
            proof["physically_displayed_frame_metrics"]=met
            proof["original_source_files_sha256"]["displayed-frames.csv"]=sha(samples)
            proof["original_source_files_sha256"]["display-source-receipt.json"]=sha(
                (work/"display-source-receipt.json").read_bytes())
        (work/"S4-M90-SINGLE-RUN-VERDICT.json").write_bytes(jb(proof))
        work.rename(dest)
    return proof

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    c=sub.add_parser("audit-ci")
    c.add_argument("--m90-original",type=Path,required=True)
    c.add_argument("--m88-original",type=Path,required=True)
    c.add_argument("--out",type=Path,required=True)
    q=sub.add_parser("check-host")
    q.add_argument("--host-log",type=Path,required=True)
    q.add_argument("--mode",choices=("A","C","C-v4-evidence","C-Shader-v5"),required=True)
    q.add_argument("--out",type=Path,required=True)
    g=sub.add_parser("summarize-display")
    g.add_argument("--samples",type=Path,required=True)
    g.add_argument("--original-receipt",type=Path,required=True)
    g.add_argument("--out",type=Path,required=True)
    one=sub.add_parser("one-run")
    one.add_argument("--host-log",type=Path,required=True)
    one.add_argument("--mode",choices=("A","C","C-v4-evidence","C-Shader-v5"),required=True)
    one.add_argument("--out",type=Path,required=True)
    one.add_argument("--original-presentmon",type=Path)
    one.add_argument("--scenes",type=Path)
    one.add_argument("--client-pid",type=int)
    one.add_argument("--swapchain")
    one.add_argument("--client-log",type=Path)
    a=p.parse_args()
    demand(not a.out.exists(),"S4 refuses overwrite existing source evidence")
    if a.cmd=="one-run":
        result=one_run(a.host_log,a.mode,a.out,a.original_presentmon,
                       a.scenes,a.client_pid,a.swapchain,a.client_log)
        print("S4_M90_ORIGINAL_ONE_GAME_RUN_EVIDENCE_ARCHIVED",
              "host="+result["game_receipt"]["C_v4_receiver_proof_status"],
              "display="+("present" if result["physically_displayed_frame_metrics"]
                          else "absent"),
              "game_gain=unproven")
        return
    if a.cmd=="audit-ci":
        result=audit_ci(a.m90_original.read_bytes(),a.m88_original.read_bytes())
    elif a.cmd=="check-host":
        result=inspect_game_host(a.host_log.read_bytes(),a.mode)
    else:
        result=metrics_from_display_csv(
            a.samples.read_bytes(),json.loads(a.original_receipt.read_text()))
        demand(result["original_presentmon_sha256"],
               "raw original PresentMon SHA evidence missing")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_bytes(jb(result))
    print("S4_M90_INDEPENDENT_READ_ONLY_"+a.cmd.replace("-","_").upper(),
          "source_SHA="+result.get("original_M88_source_sha","n/a"),
          "game_gain=unproven")

if __name__=="__main__":
    try:main()
    except (InvalidM90,OSError,ValueError,zipfile.BadZipFile) as exc:
        print("S4_M90_FAIL_CLOSED",exc,file=sys.stderr)
        raise SystemExit(2)
