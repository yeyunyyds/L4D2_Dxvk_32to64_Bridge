#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 source-locked audit of S2's ORIGINAL 96MiB *unpaced* watchdog boundary.

A 105-second external watchdog is *not* the upstream ~300-second nominal
finite retry budget, and a timeout does not prove permanent deadlock, actual
retry exhaustion, original fail-open or safe successful throughput.

Read-only code/provenance audit. No production modifications, no game FPS.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path

UPSTREAM_REV="9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
S2_SNAPSHOT="be685765e8181b00bb528f24f165ca21948c7bbd"
AUTHORITY={
 "global_options.h":"9433265557a6ccad87d9ea31a7ead27756cda9c2",
 "util_semaphore.cpp":"bf0ea563d90d4e6f1d016905a339fd2817f54364",
 "util_bridgecommand.cpp":"a3bed63a88cbff78b5db8b7213b4373ea50bc8ec",
}
S2_SCRIPT="49e9d131162d5a0537ec0bb92972ebe1676cae0c"
S2_WORKFLOW="75a3e564b8179464942df9867e96f75d6ad82b33"

def blob(raw: bytes) -> str:
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def load(path: Path, want: str) -> str:
    raw=path.read_bytes().replace(b"\r\n",b"\n")
    found=blob(raw)
    if found!=want:
        raise ValueError("S3_SOURCE_SNAPSHOT_DRIFT "+str(path)+
                         " expected="+want+" actual="+found)
    return raw.decode("utf-8")

def require(src: str, patterns: list[str], context: str) -> None:
    for pat in patterns:
        if not re.search(pat,src,re.MULTILINE):
            raise ValueError("S3_DEFAULT_UNPACED_SOURCE_BEHAVIOR_DRIFT "+
                             context+" regex="+pat)

def analyze(h: str, semaphore: str, cpp: str, script: str,
            workflow: str) -> dict:
    require(h,[
        r"kDefaultClientChannelMemSize\s*=\s*96\s*<<\s*20",
        r"kDefaultClientCmdQueueSize\s*=\s*3\s*<<\s*10",
        r'commandTimeout\s*=\s*bridge_util::Config::getOption<uint32_t>\("commandTimeout",\s*1[\x27_]000\)',
        r'commandRetries\s*=\s*bridge_util::Config::getOption<uint32_t>\("commandRetries",\s*300\)',
        r'disableTimeouts\s*=\s*bridge_util::Config::getOption<bool>\("disableTimeouts",\s*true\)',
        r'infiniteRetries\s*=\s*bridge_util::Config::getOption<bool>\("infiniteRetries",\s*false\)',
        r"getSemaphoreTimeout\(\)[\s\S]{0,110}return get\(\)\.commandTimeout;",
        r"getCommandRetries\(\)[\s\S]{0,140}get\(\)\.infiniteRetries\s*\?\s*INFINITE\s*:\s*get\(\)\.commandRetries",
    ],"upstream GlobalOptions")
    require(semaphore,[
        r"Result NamedSemaphore::wait\(\)\s*\{\s*return wait\(GlobalOptions::getSemaphoreTimeout\(\)\)",
        r"dwWaitResult\s*=\s*WaitForSingleObject\(ghSemaphore,\s*timeoutMS\)",
        r"WAIT_TIMEOUT",
    ],"upstream original NamedSemaphore")
    require(cpp,[
        r"DECL_BRIDGE_FUNC\(void,\s*syncDataQueue,\s*size_t expectedMemUsage",
        r"const auto maxRetries\s*=\s*GlobalOptions::getCommandRetries\(\)",
        r"while\s*\(\s*RESULT_FAILURE\(s_pWriterChannel->dataSemaphore->wait\(\)\)\s*&&\s*numRetries\+\+\s*<\s*maxRetries\)",
        r"if\s*\(numRetries\s*>=\s*maxRetries\)",
        r"Max retries reached waiting on the server",
        r"\*s_pWriterChannel->clientDataExpectedPos\s*=\s*-1;",
        r"\*s_pWriterChannel->serverResetPosRequired\s*=\s*false;",
        r'DataQueue overwrite condition resolved',
    ],"upstream original syncDataQueue")
    require(script,[
        r'ap.add_argument\("--timeout",\s*type=int,\s*default=105\)',
        r'30\s*<=\s*args.timeout\s*<=\s*120',
        r'proc\.communicate\(timeout=args.timeout\)',
        r'except subprocess\.TimeoutExpired:',
        r'receipt\["external_watchdog_killed"\]\s*=\s*True',
        r'"unpaced_full_NVIDIA_96MiB_pass":False',
        r'receipt\["observed_original_retry_exhaustion"\]\s*=\s*FAIL_OPEN in cl',
        r'"unpaced_failure_class"\]\s*=\s*"BOUNDED_LIVENESS_WATCHDOG"',
        r'def verify_client_stdout\(',
        r'verify_default_ring\(hl\)',
    ],"S2 real linked native default unpaced runner")
    require(workflow,[
        r"python scripts/ipc1_s2_default_unpaced\.py --timeout 105",
        r"original DEFAULT 96MiB unpaced 27x8MiB",
        r'if\s*:\s*always\(\)',
        r"work/ipc1-native/real-resource-\*/\*\*/\*\.log",
        r"work/ipc1-native/real-original-default-96MiB-unpaced-receipt.json",
    ],"S2 source-compiled actual Windows CI gate")
    # This is nominal default-config time, NOT a measured runtime outcome.
    cfg_timeout_ms=1000
    cfg_retries=300
    s2_watchdog_s=105
    budget_ms=cfg_timeout_ms*cfg_retries
    assert 1000*s2_watchdog_s<budget_ms
    return {
      "classification":"SOURCE_LOCKED_WATCHDOG_INTERPRETATION_ONLY",
      "original_NVIDIA_commit":UPSTREAM_REV,
      "S2_full_DLL_Host_snapshot":S2_SNAPSHOT,
      "NVIDIA_original_96MiB_channel_bytes":96<<20,
      "NVIDIA_original_client_command_slots":3072,
      "NVIDIA_original_default_raw_semaphore_wait_ms":cfg_timeout_ms,
      "NVIDIA_original_default_command_retries":cfg_retries,
      "NVIDIA_original_default_disableTimeouts":True,
      "NVIDIA_original_getSemaphoreTimeout_ignores_disableTimeouts":True,
      "NVIDIA_nominal_retry_budget_ms":budget_ms,
      "S2_actual_CI_external_watchdog_ms":s2_watchdog_s*1000,
      "external_watchdog_shorter_than_nominal_source_budget":True,
      "nominal_budget_divided_by_watchdog":round(budget_ms/(s2_watchdog_s*1000),5),
      "S2_27_uploads_8MiB_without_per_upload_ACK":True,
      "run_failure_can_only_prove_bounded_no_progress_if_watchdog_killed":True,
      "actual_96MiB_unpaced_result_known_from_this_static_audit":False,
      "same_GUID_readable_raw_logs_and_actual_client_process_mandatory_for_result":True,
      "original_timeout_log_can_only_be_claimed_when_present_in_actual_client_log":True,
      "deadlock_causality_from_static_guard":False,
      "release_approved":False,
      "game_pixels":False,
      "fps":False,
    }

def negative_tests(h,sem,cpp,script,workflow):
    analyze(h,sem,cpp,script,workflow)
    mutations=[
       (0,"return get().commandTimeout;","return getCommandTimeout();"),
       (0,'"commandRetries", 300','"commandRetries", 30'),
       (0,'"disableTimeouts", true','"disableTimeouts", false'),
       (1,"return wait(GlobalOptions::getSemaphoreTimeout());",
          "return wait(GlobalOptions::getCommandTimeout());"),
       (2,"numRetries++ < maxRetries","numRetries-- < maxRetries"),
       (2,"*s_pWriterChannel->serverResetPosRequired = false;",
          "*s_pWriterChannel->serverResetPosRequired = true;"),
       (3,'default=105','default=350'),
       (3,'proc.communicate(timeout=args.timeout)','proc.communicate()'),
       (3,'receipt["external_watchdog_killed"]=True',
          'receipt["external_watchdog_killed"]=False'),
       (4,'python scripts/ipc1_s2_default_unpaced.py --timeout 105',
          'python scripts/ipc1_s2_default_unpaced.py --timeout 360'),
    ]
    originals=[h,sem,cpp,script,workflow]
    for idx,a,b in mutations:
        if a not in originals[idx]:
            raise ValueError("S3_TEST_MUTANT_ANCHOR_NOT_FOUND "+a)
        moved=originals[:]
        moved[idx]=moved[idx].replace(a,b,1)
        try:analyze(*moved)
        except ValueError:pass
        else:raise AssertionError("S3 accepted forged watchdog/source classification "+a)
    print("IPC1_S3_DEFAULT_UNPACED_WATCHDOG_ORACLE_NEGATIVE_TESTS_PASS"
          " source_mutants_rejected="+str(len(mutations))+
          " real_game_proof=0",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nvidia",type=Path,required=True)
    p.add_argument("--s2",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    base=args.nvidia
    parts=[
      load(base/"bridge/src/util/config/global_options.h",AUTHORITY["global_options.h"]),
      load(base/"bridge/src/util/util_semaphore.cpp",AUTHORITY["util_semaphore.cpp"]),
      load(base/"bridge/src/util/util_bridgecommand.cpp",AUTHORITY["util_bridgecommand.cpp"]),
      load(args.s2/"scripts/ipc1_s2_default_unpaced.py",S2_SCRIPT),
      load(args.s2/".github/workflows/ipc1-s2-nvidia-original.yml",S2_WORKFLOW),
    ]
    result=analyze(*parts)
    negative_tests(*parts)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("IPC1_S3_ORIGINAL_96MIB_UNPACED_WATCHDOG_BOUNDARY_SOURCE_LOCKED_PASS"
          " same_original_NVIDIA_source=1 same_S2_workflow_snapshot=1"
          " original_nominal_timeout_ms=300000 S2_external_watchdog_ms=105000"
          " 105sec_watchdog_not_original_source_retry_exhaustion=1"
          " real_unpaced_native_outcome_not_inferred=1"
          " player_ready=0 game=0 fps=0")
if __name__=="__main__":
    main()
