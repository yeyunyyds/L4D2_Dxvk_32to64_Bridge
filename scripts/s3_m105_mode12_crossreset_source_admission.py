#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3: no-new-runtime-work original M105 Mode1/2 Reset resource/ordering audit.
This is static source provenance, NOT a running game/Mode2 native test.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
BLOBS = {
    "experiments/ipc-3.0/direct-span/m105_original_client_resource_callsites.h":
        "ef2104d24513115d2bd374eddf8333c497d21edb",
    "experiments/ipc-3.0/direct-span/m105_original_create_device_client.h":
        "51c08569c4288dc832bfcf830c61ff179c773a75",
    "experiments/ipc-3.0/direct-span/m105_original_create_device_host.h":
        "66ebc030f48f375610c2d2e33a403c40b9174b40",
    "scripts/prepare_m105_original_create_device_runtime.py":
        "207911aaa3b10fc3d2241b992b3e725f7b553839",
    "experiments/ipc-3.0/direct-span/m102_registry.cpp":
        "b28e6c0443dbd2af2f6ebf3da824535336d51cff",
    "experiments/ipc-3.0/direct-span/m101_m105_client_seam.h":
        "6a5c7358209b702eb1a27473a7c83cc06571f045",
    "experiments/ipc-3.0/direct-span/m105_host_ordered_v2_runtime.h":
        "cc9d9e477477a2a308955477cc37555b25be3669",
}

def gitblob(raw):
    raw = raw.replace(b"\r\n", b"\n")
    return hashlib.sha1(
        b"blob " + str(len(raw)).encode() + b"\0" + raw
    ).hexdigest()

def require(condition, detail):
    if not condition:
        raise ValueError("S3 MODE12 FAIL CLOSED: " + detail)

def section(text, before, after):
    require(text.count(before) == 1, "source anchor changed " + before)
    tail = text.split(before, 1)[1]
    require(after in tail, "source section end changed " + after)
    return tail.split(after, 1)[0]

def validate(x):
    calls = x["experiments/ipc-3.0/direct-span/m105_original_client_resource_callsites.h"]
    client = x["experiments/ipc-3.0/direct-span/m105_original_create_device_client.h"]
    host = x["experiments/ipc-3.0/direct-span/m105_original_create_device_host.h"]
    stage = x["scripts/prepare_m105_original_create_device_runtime.py"]
    registry = x["experiments/ipc-3.0/direct-span/m102_registry.cpp"]
    ingress = x["experiments/ipc-3.0/direct-span/m101_m105_client_seam.h"]
    hostroute = x["experiments/ipc-3.0/direct-span/m105_host_ordered_v2_runtime.h"]

    arm = section(calls, "inline bool arm(", "inline void poison()")
    disarm = section(calls, "inline bool disarmAfterQuiescence()", "inline bool originalResetHostEpochRevokedAfterAck()")
    after_ack = section(calls, "inline bool originalResetHostEpochRevokedAfterAck()", "inline bool originalBackendResetFinishSource()")
    after_backend = section(calls, "inline bool originalBackendResetFinishSource()", "template<class OriginalBridge>\nHRESULT originalCreateResponse")
    draw = section(calls, "IndexedDrawRoute originalIndexedDraw(", "inline bool originalResetMustStop(")
    require('s.drawMode.store(0,std::memory_order_release);' in arm and
            's.oneShotDrawClaimed.store(0,std::memory_order_release);' in arm,
            "new authenticated client arm does not reset draw mode/claim")
    require('s.enabled=false;s.receipts.reset();s.identity={};' in disarm and
            's.drawMode.store(0,std::memory_order_release);' in disarm and
            's.oneShotDrawClaimed.store(0,std::memory_order_release);' in disarm,
            "empty-old-epoch Reset ACK disarm must zero the old route")
    require('if(s.receipts.quiescent())return disarmAfterQuiescence();' in after_ack and
            's.receipts.acknowledgeHostEpochRevocation(s.identity,true,true)' in after_ack,
            "old session must disarm or quarantine old receipts")
    require('s.receipts.finishAfterBackendReset(' in after_backend and
            's.enabled=false;s.identity={};s.authenticatedHostDeviceId=0;' in after_backend and
            's.drawMode.store(0,std::memory_order_release);' in after_backend and
            's.oneShotDrawClaimed.store(0,std::memory_order_release);' in after_backend,
            "successful backend Reset must not preserve Mode1/2 or token authority")
    require('if(s.enabled && s.faulted && originalDeviceSourceId!=0' in draw and
            'return IndexedDrawRoute::StopNoReplay;' in draw and
            'if(!ready() || ordinaryResponseRequired ||' in draw and
            'return IndexedDrawRoute::LegacyBeforePublish;' in draw and
            'if(mode==0)return IndexedDrawRoute::LegacyBeforePublish;' in draw and
            's.oneShotDrawClaimed.exchange(1,std::memory_order_acq_rel)' in draw and
            'if(mode!=1 && mode!=2)return IndexedDrawRoute::StopNoReplay;' in draw and
            'OriginalBridge::m105SubmitOriginalTyped(' in draw and
            'if(sourceProvedNoPublish && OriginalBridge::healthy())' in draw,
            "Mode1/2 Draw retry/one-shot/early-retire policy changed")

    require('externallyAuthorizedForOneCreate().exchange(' in client and
            'originalResetHostEpochRevokedAfterAck();' in client,
            "source arm/ACK reset no longer requires authenticated old control")
    require(stage.count('requestOnOriginalQueue<DeviceBridge>') == 1 and
            'originalGameCreateAttempted().exchange(' in stage and
            'configureOriginalDrawMode(m105Mode)' in stage and
            stage.count('requestResetDrainOnOriginalQueue<DeviceBridge>') == 2 and
            stage.count('originalBackendResetFinishSource();') == 1,
            "production staging no longer creates only once or misses Reset/ResetEx")
    require('session_.reset();s3_.reset();installedKey_={};' in host and
            'loanFence_->closeToNewBorrows();' in host and
            'tryOneFinalDrainClassified(' in host,
            "Host S3/verified endpoint does not retire old session once")
    require('else if(t.deviceEpoch!=s->epoch)status=Status::WrongEpoch;' in registry and
            'if(t.deviceEpoch!=s->epoch)return fail(Status::WrongEpoch);' in registry,
            "Host S3 registration/resolve must refuse old epoch")
    require('!currentHead.isHeadOfOrderedQueue || currentHead.resetPending ||' in ingress and
            'currentHead.previousControlCompleted' in ingress and
            'originalGrant.firstSequence!=currentHead.nextSequence' in ingress and
            'originalGrant.blockSequence!=currentHead.nextBlockSequence' in ingress and
            'writer_.recordCount()!=original_->recordCount' in ingress and
            'cb_.wakeOriginalReader(cb_.context,*original_);' in ingress,
            "source original-head/record/order/publish credit contract changed")
    require('if(!DeviceBridge::m105OriginalHeadReady())return false;' in hostroute and
            'result!=ldb_m100::Delivery::Accepted' in hostroute and
            'return state==bridge_util::Result::Success;' in hostroute,
            "Host original ordered head and nonreplay admission contract changed")

def selftest(texts):
    validate(texts)
    changes = [
        ("client reset draw mode", list(BLOBS)[0],
         's.faulted=false;s.drawMode.store(0,std::memory_order_release);',
         's.faulted=false;/* mode remains enabled */'),
        ("postreset stale original Host", list(BLOBS)[2],
         'session_.reset();s3_.reset();installedKey_={};',
         '/* old Host session still attached */'),
        ("one shot claim", list(BLOBS)[0],
         's.oneShotDrawClaimed.exchange(1,std::memory_order_acq_rel)',
         's.oneShotDrawClaimed.load(std::memory_order_acquire)'),
        ("no publish evidence", list(BLOBS)[0],
         'if(sourceProvedNoPublish && OriginalBridge::healthy())',
         'if(OriginalBridge::healthy())'),
        ("client initial-only arm", list(BLOBS)[3],
         'originalGameCreateAttempted().exchange(',
         'originalGameCreateAttempted().load('),
        ("S3 stale pin", list(BLOBS)[4],
         'if(t.deviceEpoch!=s->epoch)return fail(Status::WrongEpoch);',
         'if(false)return fail(Status::WrongEpoch);'),
        ("source ordered control", list(BLOBS)[5],
         'currentHead.previousControlCompleted',
         'true /* no original control completion */'),
        ("Host nonreplay", list(BLOBS)[6],
         'result!=ldb_m100::Delivery::Accepted',
         'false /* ignore partial */'),
    ]
    for name,path,needle,replacement in changes:
        require(needle in texts[path], "missing mutant anchor " + name)
        modified = dict(texts)
        modified[path] = modified[path].replace(needle,replacement,1)
        try:
            validate(modified)
        except ValueError:
            continue
        raise AssertionError("S3 mutant admitted: " + name)
    print("S3_M105_MODE12_CROSSRESET_SOURCE_MUTANTS_PASS count=8")

def main():
    texts={}
    receipts={}
    for path,expected in BLOBS.items():
        p=ROOT/path
        require(p.exists(), "missing source " + path)
        data=p.read_bytes()
        actual=gitblob(data)
        require(actual==expected, "actual M source SHA drift " + path +
                " expected " + expected + " got " + actual)
        texts[path]=data.decode("utf-8").replace("\r\n","\n")
        receipts[path]=actual
    validate(texts)
    if "--self-test" in sys.argv:
        selftest(texts)
    result={
      "schema":"ldb.s3.m105.mode12.crossreset.source-admission.v1",
      "source_m_branch":"research/ipc3-m105-s2-mapper-compat-handoff",
      "source_m_commit":"7d1bd1c31ed45804b54a6e9529e5e1e8f1e4f6fa",
      "source_git_blobs":receipts,
      "mode0_original_legacy_route":True,
      "mode1_first_attempt_only_pre_reset":True,
      "mode2_continuous_possible_only_while_authenticated_epoch_armed":True,
      "old_client_session_disarmed_on_real_host_reset":True,
      "stale_original_s3_tokens_refused":True,
      "postreset_typed_draw_enabled_without_new_handshake":False,
      "new_epoch_original_create_device_handshake_after_reset_wired":False,
      "native_DXVK_consumer_tested_by_this_audit":False,
      "game_mode1_mode2_tested_by_this_audit":False,
      "player_ready":False,
      "resetex_game_proven":False,
      "per_draw_synchronization_added":False
    }
    print("S3_M105_MODE12_CROSSRESET_SOURCE_ADMISSION_PASS"
          " old_epoch_disarmed=1 old_s3_refused=1"
          " new_typed_after_reset_requires_new_auth=1"
          " original_queue_order=1 no_scalar_replay_after_publish=1"
          " not_player_ready=1")
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":
    main()
