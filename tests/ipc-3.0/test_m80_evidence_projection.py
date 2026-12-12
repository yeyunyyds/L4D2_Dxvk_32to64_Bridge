#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthetic negative tests; not genuine game/Bridge evidence."""
import copy, pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/"scripts"))
from split_m80_verified_receipts import project
import test_m77_packager
def fixture():
    seven=test_m77_packager.seven_attested()
    scalar=copy.deepcopy(seven[5]);direct=copy.deepcopy(seven[6])
    scalar["mode"]="shader-scalar-upload-v5"
    direct["mode"]="shader-v5-upload-v5"
    for row in (scalar,direct):
        for i in range(8):
            row["frames"][str(i)]["hash"]=f"{0x1234567890abc000+i:016x}"
        row["direct_pre_reset"]=True
        row["direct_post_reset"]=True
    direct["m74_texture_v4"]["pre_reset_batches"]=0
    direct["m74_texture_v4"]["post_reset_batches"]=0
    direct["m80_live_v5"]={"native_batches":8,"constant_records":16,
                            "actual_dxvk_v5_draws":8}
    scalar["m80_live_v5"]=None
    return seven+[scalar,direct]
class Tests(unittest.TestCase):
    def test_original_seven_unchanged(self):
        rows=fixture();seven,att=project(rows)
        self.assertEqual(seven,rows[:7])
        self.assertEqual(att["full_mode_count"],9)
    def test_absent_shader_mode(self):
        with self.assertRaisesRegex(ValueError,"nine modes"):
            project(fixture()[:-1])
    def test_v5_not_executed(self):
        rows=fixture();rows[-1]["m80_live_v5"]["constant_records"]=15
        with self.assertRaisesRegex(ValueError,"16 constants"):
            project(rows)
    def test_post_reset_wrong_route(self):
        rows=fixture();rows[-1]["m73_route_audit"]["post_reset"]["scalar_draw_handlers"]=1
        with self.assertRaisesRegex(ValueError,"post_reset route"):
            project(rows)
    def test_shaders_differ(self):
        rows=fixture();rows[-1]["frames"]["7"]["hash"]="0000000000000001"
        with self.assertRaisesRegex(ValueError,"pixels differ"):
            project(rows)
    def test_shader_has_no_effect(self):
        rows=fixture()
        rows[-2]["frames"]=copy.deepcopy(rows[5]["frames"])
        rows[-1]["frames"]=copy.deepcopy(rows[5]["frames"])
        with self.assertRaisesRegex(ValueError,"has no effect"):
            project(rows)
    def test_original_m77_route_regression(self):
        rows=fixture();rows[6]["m75_host_summary"]["direct"]=7
        with self.assertRaisesRegex(ValueError,"miscount"):
            project(rows)
if __name__=="__main__":unittest.main()
