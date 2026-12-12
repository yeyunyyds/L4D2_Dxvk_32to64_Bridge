#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Portable M82 provenance guards (not a substitute for true x86/x64 testing)."""
import importlib.util
from pathlib import Path
p=Path(__file__).resolve().parents[2]/"scripts"/"run_m82_dxvk261_paired_shader.py"
s=importlib.util.spec_from_file_location("m82",p)
assert s and s.loader
import sys
sys.path.insert(0,str(p.parent))
m=importlib.util.module_from_spec(s)
s.loader.exec_module(m)
assert m.UPSTREAM=="2b1a284f8453baa2bd193709b67e5183074c74ba"
assert len(set(m.MODES))==2
assert m.PIXEL.fullmatch("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=3 indexed=1 uploads=19 colored=4753 hash=deadbeefdeadbeef")
assert not m.PIXEL.fullmatch("C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=3 indexed=1 uploads=19 colored=4753 hash=nopixel")
assert m.EXECUTED.fullmatch("M80_V5_SESSION batches=8 constant_records=16 direct_draws=8")
print("M82_PINNED_V261_VERSION_AND_RECEIPT_PARSER_CPU_CONTROLS_PASS")
