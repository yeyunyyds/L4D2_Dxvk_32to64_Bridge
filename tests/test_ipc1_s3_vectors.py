# SPDX-License-Identifier: MIT
"""Pure oracle self-tests ONLY. Fake trace is not real NVIDIA IPC evidence."""
import copy
import importlib.util
import pathlib
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("ipc1_s3_vectors",ROOT/"scripts/ipc1_s3_vectors.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def mock_trace(c):
    """Explicitly simulated events to test fail-closed validator only."""
    name=c["name"]
    run=lambda event,role,**k:dict(event=event,role=role,run=name,**k)
    events=[
      run("begin","client32",pid=1151,source_revision=mod.NVIDIA_REV,
          source_sha_match=True),
      run("begin","host64",pid=2248,source_revision=mod.NVIDIA_REV,
          source_sha_match=True),
    ]
    if c["terminal"]=="expected_timeout":
        return events+[run("timeout","client32",reason="full_command_queue",
                           elapsed_ms=c["limit_ms"])]
    if c["pressure"]=="withhold_cmd_reader_then_release":
        events.append(run("blocked","client32",queue="command"))
        events.append(run("unblocked","client32",queue="command"))
    elif c["pressure"]=="withhold_data_reader_then_release":
        events.append(run("blocked","client32",queue="data"))
        events.append(run("unblocked","client32",queue="data"))
    # Strict FIFO by construction; native S2 adapter must publish real cursors.
    cmd=0
    data=0
    prior_epoch=1
    for t in c["transfers"]:
        if c["pressure"]=="release_all_then_new_epoch" and t["epoch"]!=prior_epoch:
            events.append(run("resource_release","host64",
                              all_old_references_returned=True))
        prior_epoch=t["epoch"]
        phase=("submitted","received","replied","acknowledged")
        for i,p in enumerate(phase):
            events.append(run(p,"client32" if i in (0,3) else "host64",
                              **t))
        # Synthetic cursors test the ORACLE only; NOT native IPC.
        events.append(run("cursor","client32",queue="command",cmd_pos=cmd))
        events.append(run("cursor","client32",queue="data",data_pos=data))
        cmd=(cmd+1)%c["cmd_slots"]
        data=(data+max(1,(t["size"]+3)//4)+1)%c["data_words"]
    events.extend([run("complete","client32",status="success",exit_code=0),
                   run("complete","host64",status="success",exit_code=0)])
    return events

class S3VectorOracle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=mod.build()
        cls.standard=next(x for x in cls.cases if x["name"]=="vb_lock_unlock_partial")
    def test_all_expected_scenarios_covered(self):
        self.assertEqual(len(self.cases),11)
        self.assertEqual({x["name"] for x in self.cases},{
           "vb_lock_unlock_partial","ib_lock_unlock_unaligned",
           "texture_pitch_row_upload","alternating_tiny_and_large",
           "command_queue_wrap_only","data_queue_wrap_only",
           "command_and_data_wrap_independent",
           "command_queue_full_reader_stalled",
           "data_queue_overwrite_reader_stalled",
           "scene_change_release_then_recreate",
           "nonconsumer_full_queue_watchdog_negative"})
    def test_mock_trace_only_tests_oracle(self):
        for c in self.cases:
            with self.subTest(c=c["name"]):
                msg=mod.validate(c,mock_trace(c))
                if c["terminal"]=="expected_timeout":
                    self.assertTrue(msg.startswith("EXPECTED_TIMEOUT"))
                else:self.assertTrue(msg.startswith("TRACE_REPLAY"))
    def rejected(self,case,trace,phrase):
        with self.assertRaisesRegex(ValueError,phrase):
            mod.validate(case,trace)
    def test_missing_real_trace_cannot_pass(self):
        self.rejected(self.standard,[],"EMPTY_TRACE")
    def test_forged_same_process(self):
        t=mock_trace(self.standard);t[1]["pid"]=t[0]["pid"]
        self.rejected(self.standard,t,"SAME_PID")
    def test_wrong_upstream_revision(self):
        t=mock_trace(self.standard);t[1]["source_revision"]="patched PR6"
        self.rejected(self.standard,t,"UPSTREAM_REVISION")
    def test_bogus_source_blob_attestation(self):
        t=mock_trace(self.standard);t[0]["source_sha_match"]=False
        self.rejected(self.standard,t,"UPSTREAM_BLOBS")
    def test_corrupt_bytes_detected(self):
        t=mock_trace(self.standard)
        next(x for x in t if x["event"]=="received")["sha256"]="0"*64
        self.rejected(self.standard,t,"PAYLOAD_OR_METADATA")
    def test_duplicate_host_receive(self):
        t=mock_trace(self.standard);idx=next(i for i,x in enumerate(t) if x["event"]=="received")
        t.insert(idx+1,copy.deepcopy(t[idx]))
        self.rejected(self.standard,t,"DUPLICATE_RECEIVED")
    def test_lost_command_and_ack(self):
        t=mock_trace(self.standard)
        t=[x for x in t if x.get("seq")!=self.standard["transfers"][2]["seq"]]
        self.rejected(self.standard,t,"LOST_OR_FOREIGN")
    def test_ack_before_host_receive(self):
        t=mock_trace(self.standard)
        a=next(i for i,e in enumerate(t) if e["event"]=="acknowledged")
        r=next(i for i,e in enumerate(t) if e["event"]=="received")
        t[a],t[r]=t[r],t[a]
        self.rejected(self.standard,t,"ACK_BEFORE")
    def test_queue_wrap_cannot_be_faked_without_cursors(self):
        c=next(x for x in self.cases if x["name"]=="command_queue_wrap_only")
        t=[x for x in mock_trace(c) if x["event"]!="cursor"]
        self.rejected(c,t,"MISSING_GENUINE_COMMAND_CURSORS")
    def test_data_wrap_required(self):
        c=next(x for x in self.cases if x["name"]=="data_queue_wrap_only")
        t=mock_trace(c)
        for e in t:
            if e["event"]=="cursor" and e["queue"]=="data":e["data_pos"]=4
        self.rejected(c,t,"DATA_RING_WRAP_NOT_OBSERVED")
    def test_missing_backpressure_negative(self):
        c=next(x for x in self.cases if x["name"]=="command_queue_full_reader_stalled")
        t=[x for x in mock_trace(c) if x["event"] not in ("blocked","unblocked")]
        self.rejected(c,t,"FULL_QUEUE_BACKPRESSURE_NOT_PROVEN")
    def test_timeout_is_not_success(self):
        c=self.cases[-1];t=mock_trace(c)
        t.append(dict(run=c["name"],event="complete",role="host64",
                      status="success",exit_code=0))
        self.rejected(c,t,"TIMEOUT_FAKED_AS_SUCCESS")
    def test_no_expected_timeout_unbounded(self):
        c=self.cases[-1];t=mock_trace(c)
        t[-1]["elapsed_ms"]=c["limit_ms"]+1700
        self.rejected(c,t,"TIMEOUT_NOT_BOUNDED")
    def test_unexpected_timeout_rejected(self):
        t=mock_trace(self.standard)
        t.insert(-2,dict(run=self.standard["name"],event="timeout",
                         role="client32",reason="queue_full",elapsed_ms=123))
        self.rejected(self.standard,t,"UNEXPECTED_TIMEOUT")
    def test_scene_change_requires_release_proof(self):
        c=next(x for x in self.cases if x["name"]=="scene_change_release_then_recreate")
        t=[x for x in mock_trace(c) if x["event"]!="resource_release"]
        self.rejected(c,t,"SCENE_CHANGE_OLD_RESOURCES_NOT_RELEASED")
    def test_normal_exit_must_be_both_zero(self):
        t=mock_trace(self.standard)
        t[-1]["exit_code"]=0xc0000005
        self.rejected(self.standard,t,"NONZERO_PROCESS_EXIT")
    def test_blob_hash_pinned_by_read_only_source_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in mod.ORIGINAL:
                (pathlib.Path(tmp)/name).write_text("dummy",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"UPSTREAM_SOURCE_DRIFT"):
                mod.source_lock(tmp)
    def test_deterministic_vector_generation(self):
        self.assertEqual(mod.build(),mod.build())
        self.assertEqual(len(mod.ORIGINAL),7)
        self.assertEqual(len({x["sha256"] for c in self.cases
                              for x in c["transfers"]}),
                         sum(len(c["transfers"]) for c in self.cases))
if __name__=="__main__":
    unittest.main()
