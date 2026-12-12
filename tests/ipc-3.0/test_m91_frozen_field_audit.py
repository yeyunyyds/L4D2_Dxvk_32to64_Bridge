#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M91 offline format/provenance controls; fictional files, NO game assets."""
import copy,hashlib,io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from m91_audit_original_game_sessions import audit,Invalid

INDEX=Path(__file__).resolve().parents[2]/"docs/field-tests/2026-12-12-m91/m91-frozen-field-index.json"
def make_fixture(root,change=None):
    idx=copy.deepcopy(json.loads(INDEX.read_text(encoding="utf-8")))
    groups={}
    for case in idx["sessions"]:
        case["hotlog_m74_count"]=min(2,case["hotlog_m74_count"])
        groups.setdefault(case["archive"],[]).append(case)
    for archive,cases in groups.items():
        path=root/archive
        with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
            for c in cases:
                prefix=c["id"]+"/" if len(cases)>1 else ""
                m75={
                    "schema":"ldb.m75.host-route.v1","session_id":c["id"],
                    "host_pid":c["host_pid"],
                    "direct":c["direct_draws"],
                    "native_scalar":c["native_scalar_draws"],
                    "generic_scalar":c["generic_scalar_draws"],
                    "executed_draws":sum(c[x] for x in
                       ("direct_draws","native_scalar_draws","generic_scalar_draws")),
                    "duplicate_uid_count":c["duplicate_uid_count"],
                    "reset_count":c["reset_count"],"reset_epochs":[0,1]}
                m78={"schema":"ldb.m78.conf-profile.v1","session_id":c["id"],
                     "host_pid":c["host_pid"],"config_profile":c["profile"],
                     "requested_from_bridge_conf":True}
                host=(f'M75_ROUTE_SESSION {json.dumps(m75)}\n'
                      f'M78_PROFILE_SESSION {json.dumps(m78)}\n'
                      f'M81_SHADER_CONFIG_SESSION source=bridge.conf enabled={int(c["shader_v5"])} invalid=0\n')
                if c.get("m80_v5_direct_draws") is not None:
                    host+=("M80_V5_SESSION batches=8 "+
                          "constant_records="+str(c["m80_v5_constant_records"])+
                          " direct_draws="+str(c["m80_v5_direct_draws"])+"\n")
                if c["create_texture_dxt1_invalidcall_count"]:
                    host+=("L4D2 CreateTexture failed: hresult=0x8876086c "+
                           "width=1 height=1 levels=1 format=0x31545844 pool=1\n")
                host+=("M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED\n"*
                       c["hotlog_m74_count"])
                if change and change[0]==c["id"]:
                    host=host.replace(change[1],change[2])
                z.writestr(prefix+"bridge-host-x64.log",host)
                s=(f"role=client pid={c['client_pid']} bits=32 build={c['build_id']}\n"
                   f"role=host-x64 pid={c['host_pid']} bits=64 build={c['build_id']}\n")
                z.writestr(prefix+"session-info.txt",s)
                if c["client_av_dump_present"]:
                    ex=("exception_code=0xc0000005\naccess_type=execute\n"
                        "target_address=0x104b0\n"
                        "frame1 module=necola.dll module_offset=0x1512d1\n"
                        "frame2 module=necola.dll module_offset=0x1513b3\n")
                    z.writestr(prefix+"exception-client.txt",ex)
        h=hashlib.sha256(path.read_bytes()).hexdigest()
        for c in cases:c["archive_sha256"]=h
    return idx
class Contract(unittest.TestCase):
    def test_full_six_fictional_sessions_pass(self):
        with tempfile.TemporaryDirectory() as d:
            idx=make_fixture(Path(d))
            result=audit(idx,Path(d))
            self.assertEqual(result["original_game_sessions"],6)
            self.assertEqual(result["archived_zip_count"],5)
            self.assertIs(result["A_C_v5_true_matched_user_fps"],False)
            self.assertIsNone(result["presentmon_displayed_p99_ms"])
    def test_archive_tamper_sha_fails(self):
        with tempfile.TemporaryDirectory() as d:
            idx=make_fixture(Path(d))
            (Path(d)/"5bc02b8e-5c84-4f88-a0ca-02ddab0f0a4a.zip").write_bytes(b"not-zip")
            with self.assertRaisesRegex(Invalid,"SHA256"):audit(idx,Path(d))
    def test_fake_m90_a_baseline_fails(self):
        with tempfile.TemporaryDirectory() as d:
            idx=make_fixture(Path(d))
            idx["sessions"][0]["series"]="M90"
            with self.assertRaisesRegex(Invalid,"M90 A"):audit(idx,Path(d))
    def test_fake_same_version_fails(self):
        with tempfile.TemporaryDirectory() as d:
            idx=make_fixture(Path(d))
            for x in idx["sessions"]:
                if x["series"]=="M86":x["series"]="M90"
            with self.assertRaises(Invalid):audit(idx,Path(d))
    def test_wrong_real_session_id_fails(self):
        with tempfile.TemporaryDirectory() as d:
            idx=make_fixture(Path(d),
                 ("cf32e3d5-340a-4afe-bd14-86947f485246",
                  "session_id", "session_BAD"))
            with self.assertRaises(Invalid):audit(idx,Path(d))
    def test_dxt1_missing_fails(self):
        with tempfile.TemporaryDirectory() as d:
            idx=make_fixture(Path(d),
                 ("cf32e3d5-340a-4afe-bd14-86947f485246",
                  "hresult=0x8876086c", "hresult=0x00000000"))
            with self.assertRaisesRegex(Invalid,"texture"):audit(idx,Path(d))
    def test_real_v5_receiver_absent_fails(self):
        with tempfile.TemporaryDirectory() as d:
            idx=make_fixture(Path(d),
                 ("cf32e3d5-340a-4afe-bd14-86947f485246",
                  "M80_V5_SESSION", "NO_RECEIVER"))
            with self.assertRaisesRegex(Invalid,"v5 receiver"):audit(idx,Path(d))
    def test_fps_not_presentmon(self):
        with tempfile.TemporaryDirectory() as d:
            r=audit(make_fixture(Path(d)),Path(d))
            self.assertFalse(r["flashlight_performance_gain_proven"])
            self.assertIsNone(r["presentmon_displayed_p99_ms"])
if __name__=="__main__":unittest.main()
