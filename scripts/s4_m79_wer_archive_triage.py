#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 offline M79 Windows AppHang / real Bridge evidence integrity triage.

Read-only: original Report.wer (UTF-16/UTF-8), optional original M79 field
archive, optional original event export XML. It NEVER starts L4D2, creates
a hang dump, instruments a client, or assigns a culprit from timestamps.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import zipfile
import xml.etree.ElementTree as ET

FILETIME_EPOCH=datetime(1601,1,1,tzinfo=timezone.utc)
RECEIPTS={
    "m75":re.compile(rb"\bM75_ROUTE_SESSION[ \t]+({[^\r\n]+})"),
    "profile":re.compile(rb"\bM78_PROFILE_SESSION[ \t]+({[^\r\n]+})"),
    "s3":re.compile(rb"\bM78_S3_DXVK_SESSION[ \t]+({[^\r\n]+})"),
}
LOCAL_TIME=re.compile(r"\[(\d\d):(\d\d):(\d\d)\.(\d{1,6})\]")
ISO_TIME=re.compile(r"\b(20\d\d-\d\d-\d\d)[T ](\d\d:\d\d:\d\d(?:\.\d+)?)(Z|[+-]\d\d:\d\d)?")
LOG_CLASSES={
    "client_peer_exit":re.compile(r"(?:client.{0,65}peer.{0,40}exit|peer.{0,45}exit.{0,35}client)",re.I),
    "create_texture_invalidcall":re.compile(r"(?:CreateTexture.{0,150}INVALIDCALL|INVALIDCALL.{0,150}CreateTexture)",re.I),
    "lock_rect_fail":re.compile(r"(?:LockRect.{0,130}(?:fail|INVALIDCALL)|(?:fail|INVALIDCALL).{0,130}LockRect)",re.I),
    "host_access_violation":re.compile(r"(?:EXCEPTION_ACCESS_VIOLATION|exception.?code.{0,35}(?:0xc0000005|c0000005))",re.I),
    "device_created":re.compile(r"(?:D3D9 interface object creation succeeded|CreateDevice.{0,80}(?:success|0x00000000))",re.I),
}
MAX_ZIP=300_000_000
MAX_UNCOMPRESSED=340_000_000
MAX_ENTRIES=300

class InvalidHangEvidence(ValueError):
    pass

def require(ok, reason):
    if not ok:
        raise InvalidHangEvidence(reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def decode_text(data):
    if data.startswith((b"\xff\xfe",b"\xfe\xff")):
        return data.decode("utf-16")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig")
    require(b"\x00" not in data[:512],
            "UTF-16 raw WER without BOM is ambiguous; provide original file")
    return data.decode("utf-8")

def parse_wer(original):
    require(len(original)>20 and len(original)<3_000_000,
            "missing/oversized original WER report")
    text=decode_text(original)
    values={}
    modules=[]
    for line in text.splitlines():
        if "=" not in line:continue
        key,value=line.split("=",1)
        key=key.strip()
        if key.startswith("LoadedModule["):
            modules.append(value.strip())
        elif key:
            require(key not in values,"ambiguous duplicate original WER key "+key)
            values[key]=value.strip()
    event=values.get("EventType")
    require(isinstance(event,str) and event,"original WER missing EventType")
    appl=(values.get("NsAppName") or values.get("AppName") or
          values.get("Sig[0].Value") or "").lower()
    require("left4dead2.exe" in appl or "left for neko" in appl,
            "WER does not identify the intended L4D2 game Client")
    tick=values.get("EventTime")
    require(tick is not None and re.fullmatch(r"\d{16,20}",tick),
            "original WER FILETIME EventTime missing")
    ticks=int(tick)
    require(ticks>=116444736000000000,
            "WER EventTime predates Windows/Unix trace era")
    try:
        event_utc=FILETIME_EPOCH+timedelta(microseconds=ticks//10)
    except OverflowError as exc:
        raise InvalidHangEvidence("WER invalid EventTime range") from exc
    require(datetime(2020,1,1,tzinfo=timezone.utc)<=event_utc<=
            datetime(2100,1,1,tzinfo=timezone.utc),
            "WER EventTime outside plausibly archived game")
    upload_tick=values.get("UploadTime")
    upload_utc=None
    if upload_tick is not None:
        require(re.fullmatch(r"\d{16,20}",upload_tick),
                "malformed WER UploadTime FILETIME")
        upload_utc=FILETIME_EPOCH+timedelta(microseconds=int(upload_tick)//10)
        require(upload_utc>=event_utc,"WER UploadTime predates EventTime")
    classification=("windows_reported_hang" if event.lower().startswith("apphang")
                    else ("windows_reported_crash" if event.lower() in
                          ("appcrash","bex","bex64") else "unclassified_wer_event"))
    return {
        "source":"unmodified_windows_error_reporting_file",
        "sha256":sha(original),
        "event_type":event,
        "windows_classification":classification,
        "game_process":values.get("NsAppName") or values.get("AppName"),
        "app_version":values.get("AppVersion"),
        "event_time_utc":event_utc.isoformat(),
        "upload_time_utc":upload_utc.isoformat() if upload_utc else None,
        "reported_hang_signature":values.get("Sig[3].Value") if
            classification=="windows_reported_hang" else None,
        "windows_report_id":values.get("ReportIdentifier") or
                            values.get("ReportId"),
        "loaded_module_count":len(modules),
        "known_bridge_modules_present":{
            name:any(name.lower() in v.lower() for v in modules)
            for name in ("L4D2BridgePlugin.dll","left4neko.dll",
                         "L4D2DangoMusic.dll","L4D2Visual.dll",
                         "L4D2CheckAndFix.dll","RTSSHooks.dll")},
        "faulting_module_attributed":None,
        "thread_stack_available":False,
        "wait_chain_available":False,
        "stack_absence_reason":"Report.wer metadata/module inventory is not a dump",
        "_event_datetime":event_utc,
    }

def parse_windows_event_xml(data):
    # Original Windows Event Viewer export is advisory: ID 1001 is WER
    # classification. P4/P5 are NOT exception codes for AppHangB1.
    require(0<len(data)<5_000_000,"oversized/missing Event Viewer export")
    try:root=ET.fromstring(decode_text(data))
    except ET.ParseError as exc:
        raise InvalidHangEvidence("malformed original Event XML") from exc
    ns={"e":"http://schemas.microsoft.com/win/2004/08/events/event"}
    out=[]
    for event in ([root] if root.tag.endswith("Event") else list(root)):
        id_el=event.find("./e:System/e:EventID",ns)
        if id_el is None:id_el=event.find("./System/EventID")
        if id_el is None:continue
        event_id=int(id_el.text)
        provider=event.find("./e:System/e:Provider",ns)
        data=[x.text or "" for x in event.findall(".//e:EventData/e:Data",ns)]
        out.append({"event_id":event_id,
                    "provider":provider.get("Name") if provider is not None else None,
                    "event_values_sha256":sha("\0".join(data).encode()),
                    "AppHangB1_mentioned":any("AppHangB1" in x for x in data)})
    return out

def original_receipts(raw):
    result={}
    for name,pattern in RECEIPTS.items():
        vals=pattern.findall(raw)
        receipts=[]
        for v in vals:
            try:item=json.loads(v)
            except (UnicodeError,ValueError) as exc:
                raise InvalidHangEvidence("invalid original "+name+" Host JSON") from exc
            require(isinstance(item,dict),
                    "original Host receipt not a JSON object")
            receipts.append(item)
        result[name]=receipts
    return result

def parse_original_m79_archive(original):
    require(0<len(original)<MAX_ZIP,"missing/oversized original M79 field ZIP")
    with zipfile.ZipFile(Path("_never_exists_"),"r") if False else zipfile.ZipFile(
            __import__("io").BytesIO(original)) as z:
        infos=z.infolist()
        names=[x.filename for x in infos if not x.is_dir()]
        require(len(infos)<=MAX_ENTRIES and len(names)==len(set(names)),
                "duplicate/unbounded source paths")
        require(sum(x.file_size for x in infos)<MAX_UNCOMPRESSED,
                "excessively large expanded archive")
        require(all(not x.startswith("/") and
                    not re.search(r"(^|/)\.\.(?:/|$)",x) and "\\" not in x
                    for x in names),
                "unsafe M79 field ZIP archive entry")
        manifest_name="measurement/M79-SOURCE-MANIFEST.json"
        require(manifest_name in names,"missing original M79 source manifest")
        manifest=json.loads(z.read(manifest_name))
        require(manifest.get("schema")=="ldb.m79.single-game-field.v1",
                "unrecognized M79 collector schema")
        files=manifest.get("files")
        require(isinstance(files,list) and len(files)>0 and len(files)<=120,
                "invalid original source file list")
        expected={r.get("path"):r for r in files}
        require(len(expected)==len(files) and all(isinstance(k,str)
                and k.startswith(("game/","measurement/")) for k in expected),
                "duplicate/non-game original manifest paths")
        require(set(names)==set(expected)|{manifest_name},
                "unlisted or missing original M79 artifact files")
        raw_receipts={}
        host_files=[]
        client_files=[]
        for key,row in expected.items():
            raw=z.read(key)
            require(row.get("sha256")==sha(raw) and
                    row.get("size")==len(raw),
                    "M79 raw archive SHA/size mismatch: "+key)
            if key.lower().endswith(".log"):
                results=original_receipts(raw)
                if any(results.values()):raw_receipts[key]=results
                if "host" in key.lower():host_files.append((key,raw))
                if "client" in key.lower():client_files.append((key,raw))
        summary=manifest.get("host_receipts_from_raw_logs",[])
        require(isinstance(summary,list),"M79 manifest lacks collector receipt list")
        listed={x.get("source"):x for x in summary}
        require(len(listed)==len(summary) and
                set(listed)==set(raw_receipts),
                "collector one-line Host receipt list not authentic to source logs")
        sessions=[]
        for path,rec in raw_receipts.items():
            declared=listed[path].get("receipts",{})
            for n in RECEIPTS:
                need=len(rec[n])
                require(declared.get(n+"_receipt_count")==need and
                        declared.get(n)==rec[n][-1:],
                        "collector Host "+n+" receipt contradicts original logfile")
            for obj in rec["m75"]:
                require(obj.get("schema")=="ldb.m75.host-route.v1" and
                        obj.get("source")=="bounded_session_summary",
                        "Host M75 receipt schema unknown")
                if all(type(obj.get(n)) is int for n in
                       ("direct","native_scalar","generic_scalar","executed_draws")):
                    require(sum(obj[n] for n in
                            ("direct","native_scalar","generic_scalar"))==
                            obj["executed_draws"],
                            "Host M75 route execution counts don't reconcile")
                sessions.append({
                    "source":path,
                    "session":obj.get("session_id"),
                    "host_pid":obj.get("host_pid"),
                    "direct":obj.get("direct"),
                    "native_scalar":obj.get("native_scalar"),
                    "generic_scalar":obj.get("generic_scalar"),
                    "executed_draws":obj.get("executed_draws"),
                    "reset_epochs":obj.get("reset_epochs"),
                    "duplicate_uid_count":obj.get("duplicate_uid_count"),
                    "sha256":sha(next(x[1] for x in host_files if x[0]==path))
                        if any(p==path for p,_ in host_files) else None
                })
        guids={x["session"] for x in sessions if x["session"] is not None}
        unique_summary=len(guids)==1 and len(sessions)==1
        # No inference from OPERATOR profile A/B/C. Authentic M78 Host
        # receipt is independently available only if present in log.
        declared_profile=manifest.get("mode_declared_by_operator")
        recognized_host_profiles=[
            {"source":k,"sha256":sha(next(x[1] for x in host_files if x[0]==k)),
             "receipts":v["profile"]}
            for k,v in raw_receipts.items() if v["profile"] and
               any(p==k for p,_ in host_files)]
        return {
            "schema":"ldb.s4.m79-raw-archive-audit.v1",
            "original_zip_sha256":sha(original),
            "source_manifest_sha256":sha(z.read(manifest_name)),
            "source_files":len(expected),
            "collector_declared_mode_not_execution_proof":declared_profile,
            "original_host_receipts":sessions,
            "real_host_profile_receipts":recognized_host_profiles,
            "distinct_original_host_sessions":len(guids),
            "single_unambiguous_host_session":unique_summary,
            "has_original_host_log":bool(host_files),
            "has_original_client_bridge_log":bool(client_files),
            "original_WER_included":any(k.lower().endswith(".wer") for k in names),
            "raw_logs":[{"path":k,"sha256":sha(raw),"size":len(raw)}
                        for k,raw in host_files+client_files],
            "_logs":host_files+client_files,
        }

def event_time(line,date,offset_min):
    # Accept absolute dates only when explicitly present. The ordinary
    # Bridge logs have local HH:MM:SS; date and offset must be supplied
    # by operator / independent file metadata, never assumed from WER.
    iso=ISO_TIME.search(line)
    if iso:
        raw=iso.group()
        try:
            if raw.endswith("Z"):return datetime.fromisoformat(raw[:-1]+"+00:00")
            x=datetime.fromisoformat(raw)
            if x.tzinfo is None:
                if offset_min is None:return None
                x=x.replace(tzinfo=timezone(timedelta(minutes=offset_min)))
            return x.astimezone(timezone.utc)
        except ValueError:return None
    match=LOCAL_TIME.search(line)
    if match is None or not date or offset_min is None:return None
    try:
        dt=datetime.fromisoformat(date+"T"+":".join(match.group(i)
                                                   for i in (1,2,3)))
        micros=int(match.group(4).ljust(6,"0"))
        return dt.replace(microsecond=micros,
                          tzinfo=timezone(timedelta(minutes=offset_min))
                          ).astimezone(timezone.utc)
    except ValueError:return None

def timeline(archive,wer_time,local_date=None,offset_min=None):
    output=[]
    for path,raw in archive.get("_logs",[]):
        # Mixed sessions => chronological grouping and identity are
        # unresolved; never attribute arbitrary log event to one Host.
        for line in raw.decode("utf-8","replace").splitlines():
            types=[name for name,regex in LOG_CLASSES.items() if regex.search(line)]
            if not types:continue
            t=event_time(line,local_date,offset_min)
            output.append({
                "source":path,
                "event_kinds":types,
                "utc":t.isoformat() if t else None,
                "relative_to_WER_seconds":round((t-wer_time).total_seconds(),3)
                    if t and wer_time else None,
                "log_evidence_sha256":sha(line.encode("utf-8","replace")),
                "text_excerpt":line[:240],
            })
            require(len(output)<=20000,"too many potentially attributable log events")
    return sorted(output,key=lambda x:(x["utc"] is None,x["utc"] or ""))

def triage(wer_data,field_data=None,event_xml=None,
           local_log_date=None,log_utc_offset_minutes=None):
    if local_log_date:
        require(re.fullmatch(r"20\d\d-\d\d-\d\d",local_log_date),
                "original log local date must be YYYY-MM-DD")
    if log_utc_offset_minutes is not None:
        require(type(log_utc_offset_minutes) is int and
                -840<=log_utc_offset_minutes<=840,
                "invalid explicit original log UTC offset")
    wer=parse_wer(wer_data)
    dt=wer.pop("_event_datetime")
    archive=parse_original_m79_archive(field_data) if field_data else None
    if archive:
        events=timeline(archive,dt,local_log_date,log_utc_offset_minutes)
        archive.pop("_logs")
    else:events=[]
    win_events=parse_windows_event_xml(event_xml) if event_xml else []
    if win_events:
        require(any(e["event_id"] in (1000,1001) for e in win_events),
                "Event Viewer export has no Windows application crash/hang event")
    findings=["Windows WER event classification is metadata, NOT a thread stack",
              "Loaded DLL/module presence is NOT evidence of faulting ownership",
              "CreateTexture/LockRect INVALIDCALL and later AppHang temporal ordering "
              "DOES NOT establish causal mechanism",
              "Client peer exit code logged by x64 Host is NOT a Windows "
              "client-side exception code"]
    if archive and archive["distinct_original_host_sessions"]!=1:
        findings.append("Original M79 source archive is ambiguous across "
                        "Host session(s); do NOT attribute one WER to a guessed Host")
    if not local_log_date or log_utc_offset_minutes is None:
        findings.append("Ordinary Bridge log HH:MM:SS cannot be aligned in UTC "
                        "without independently known original local date and offset")
    if archive and not archive["has_original_client_bridge_log"]:
        findings.append("No original game Client Bridge log in field package")
    output={
       "schema":"ldb.s4.m79-windows-hang-offline-triage.v1",
       "WER":wer,
       "windows_event_export":win_events,
       "field_archive":archive,
       "candidate_timeline":events,
       "timeline_clock_source":("operator_supplied_game_local_date_and_UTC_offset"
                                if local_log_date and
                                log_utc_offset_minutes is not None
                                else "absolute_iso_timestamps_only"),
       "causality_not_established":True,
       "client_hang_stack_status":"unknown_no_dump",
       "diagnostic_value":"classification_and_temporal_association_only",
       "performance_claim_admissible":False,
       "findings":findings,
       "next_evidence_dependency":"original game Client full thread/wait-chain "
            "stack at hang time, or equivalent WER dump; no new gameplay "
            "run is required to analyze existing evidence",
    }
    return output

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wer",type=Path,required=True,
                   help="Exact unedited Windows Report.wer (UTF-16/UTF-8)")
    p.add_argument("--m79-field-zip",type=Path,
                   help="Optional original M79 collector ZIP")
    p.add_argument("--event-xml",type=Path,
                   help="Optional Windows Event ID 1000/1001 export")
    p.add_argument("--local-log-date",
                   help="Verified original Bridge log LOCAL YYYY-MM-DD")
    p.add_argument("--log-utc-offset-minutes",type=int,
                   help="Verified original log offset e.g. -480 for PST")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    require(a.wer.is_file() and a.wer.stat().st_size<3_000_000,
            "original WER missing/too large")
    r=triage(a.wer.read_bytes(),
             a.m79_field_zip.read_bytes() if a.m79_field_zip else None,
             a.event_xml.read_bytes() if a.event_xml else None,
             a.local_log_date,a.log_utc_offset_minutes)
    require(not a.out.exists(),"refuse overwrite existing diagnosis report")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+"\n",
                     encoding="utf-8")
    print("S4_M79_ORIGINAL_WER_CLASSIFIED",
          "event="+r["WER"]["event_type"],
          "real_client_stack=absent",
          "causal_claim=not_supported")

if __name__=="__main__":main()
