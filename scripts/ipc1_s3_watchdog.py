#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 bounded original IPC1 fixture runner; kills the WHOLE native child tree.

A deliberately blocked/no-consumer negative case may be EXPECTED_TIMEOUT, but
it is never a throughput or renderer-correctness success. No background tasks.
"""
import argparse
import json
import os
import pathlib
import signal
import subprocess
import sys
import time

def stop_tree(proc):
    if proc.poll() is not None:return
    if os.name=="nt":
        subprocess.run(["taskkill","/PID",str(proc.pid),"/T","/F"],
                       capture_output=True,text=True,timeout=6,check=False)
        if proc.poll() is None:proc.kill()
    else:
        try:os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        if proc.poll() is None:proc.kill()
    try:proc.wait(timeout=4)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()

def run(command,limit_s,report,expected_timeout=False):
    if not command or limit_s<=0:
        raise ValueError("nonempty command and positive timeout required")
    start=time.monotonic()
    options={}
    if os.name=="nt":
        options["creationflags"]=subprocess.CREATE_NEW_PROCESS_GROUP
    else:options["start_new_session"]=True
    proc=subprocess.Popen(command,**options)
    deadline=False
    try:code=proc.wait(timeout=limit_s)
    except subprocess.TimeoutExpired:
        deadline=True
        stop_tree(proc)
        code=proc.returncode if proc.returncode is not None else -9
    elapsed_ms=round((time.monotonic()-start)*1000)
    verdict=("EXPECTED_TIMEOUT_NEGATIVE_NOT_BENCHMARK_SUCCESS"
             if deadline and expected_timeout else
             "TIMEOUT_FAILURE" if deadline else
             "UNEXPECTED_EXIT_BEFORE_TIMEOUT" if expected_timeout else
             "CLEAN_EXIT_NEEDS_TRACE_VERIFICATION" if code==0 else
             "CHILD_NONZERO_EXIT")
    result={
      "schema":1,"verdict":verdict,"elapsed_ms":elapsed_ms,
      "deadline_ms":round(limit_s*1000),"child_pid":proc.pid,
      "child_exit_code":code,"timeout_observed":deadline,
      "expected_timeout":expected_timeout,"command_argv":command,
      "tree_killed":deadline
    }
    path=pathlib.Path(report);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",
                    encoding="utf-8")
    print("IPC1_S3_WATCHDOG "+json.dumps(result,sort_keys=True))
    return 0 if verdict in ("EXPECTED_TIMEOUT_NEGATIVE_NOT_BENCHMARK_SUCCESS",
                             "CLEAN_EXIT_NEEDS_TRACE_VERIFICATION") else 124 if deadline else 1

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--timeout-seconds",type=float,required=True)
    p.add_argument("--report",required=True)
    p.add_argument("--expected-timeout",action="store_true")
    p.add_argument("command",nargs=argparse.REMAINDER)
    a=p.parse_args(argv)
    c=a.command[1:] if a.command and a.command[0]=="--" else a.command
    return run(c,a.timeout_seconds,a.report,a.expected_timeout)
if __name__=="__main__":raise SystemExit(main())
