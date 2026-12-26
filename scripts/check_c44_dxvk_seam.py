#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C44 source seam: never confuse generic IPC with PSCS Native or DXVK CS."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
core = (ROOT / "experiments/ipc-3.0/core/stream.h").read_text(encoding="utf-8")
overlay = (ROOT / "scripts/prepare_pscs_native_hotpath.py").read_text(encoding="utf-8")
header = (ROOT / "experiments/ipc-3.0/dxvk-direct/pscs_dxvk_batch_probe.h").read_text(encoding="utf-8")
checks = {
    "PSCS header exact four-field C++ layout": "struct Header {\n  uint16_t opcode;\n  Lane lane;\n  uint32_t uid;\n  uint32_t object;\n  uint32_t bytes;\n};" in core,
    "PSCS header size 16": 'static_assert(sizeof(Header)==16 && alignof(Header)==4' in core,
    "PSCS Native lane exactly four": '"Generic=3, Native=4 };"' in overlay and "constexpr uint16_t NativeLane = 4;" in header,
    "Native writer uses unchanged byte header and body": "m_writer->append({op,pscs_core::Lane::Native,uid,object,n*4},fields);" in overlay,
    "existing direct Host drain still processes each command": "device->SetRenderState(State,Value);" in overlay,
    "the ABI has no actual DXVK implementation yet": "This symbol does not exist in stock DXVK." in header,
}
for name, passed in checks.items():
    if not passed:
        raise SystemExit("C44_SOURCE_SEAM_FAILED: " + name)
print("C44_SOURCE_SEAM_PASS",len(checks))
