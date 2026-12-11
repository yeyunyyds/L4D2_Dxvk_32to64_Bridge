#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Candidate 32: measure previously unwrapped Host D3D9 state calls.

Apply after Candidate30 overlay in an isolated prepared experimental tree.
Only wraps original COM invocations with existing default-off API-wait backend()
scope; no D3D9 arguments, return handling, IPC data or GPU work change.
"""
import hashlib
import json
from pathlib import Path

from prepare_pscs_bridge_adapter import ROOT

SERVER = ROOT / ".deps/dxvk-remix/bridge/src/server/main.cpp"
OVERLAY = ROOT / "work/pscs-native-hotpath/overlay-manifest.json"
C30 = ROOT / "work/pscs-host-buffer-probe/manifest.json"
OUT = ROOT / "work/pscs-host-state-backend-probe"

# All nine methods have exactly one Host main.cpp callsite each.
# Together they cover the existing RenderTargetBinding / TextureBinding /
# ShaderConstant categories in api_wait_commands.h.
METHODS = {
    "SetRenderTarget": ("RenderTargetBinding", "IN RenderTargetIndex, IN pRenderTarget"),
    "SetDepthStencilSurface": ("RenderTargetBinding", "IN pDepthStencil"),
    "SetTexture": ("TextureBinding", "IN Stage, IN pTexture"),
    "SetVertexShaderConstantF": ("ShaderConstant", "IN StartRegister, IN pConstantData, IN Count"),
    "SetVertexShaderConstantI": ("ShaderConstant", "IN StartRegister, IN pConstantData, IN Count"),
    "SetVertexShaderConstantB": ("ShaderConstant", "IN StartRegister, IN pConstantData, IN Count"),
    "SetPixelShaderConstantF": ("ShaderConstant", "IN StartRegister, IN pConstantData, IN Count"),
    "SetPixelShaderConstantI": ("ShaderConstant", "IN StartRegister, IN pConstantData, IN Count"),
    "SetPixelShaderConstantB": ("ShaderConstant", "IN StartRegister, IN pConstantData, IN Count"),
}


def instrument(source):
    updated = source
    for method, (_, args) in METHODS.items():
        # The complete call expression is deliberately exact, single-line,
        # and unique. We never alter the guard, error check or response.
        old = f"pD3DDevice->{method}({args});"
        new = f"l4d2_api_wait::backend([&]() {{ return pD3DDevice->{method}({args}); }});"
        count = updated.count(old)
        if count != 1 or new in updated:
            raise RuntimeError(f"Expected exactly one unwrapped Host {method} call, found {count}; already instrumented={new in updated}")
        updated = updated.replace(old, new, 1)
    for method in METHODS:
        marker = "return pD3DDevice->" + method + "("
        if updated.count(marker) != 1:
            raise RuntimeError("Host state probe coverage changed: " + method)
    return updated


def install():
    if not OVERLAY.exists() or not C30.exists():
        raise RuntimeError("C32 requires prepared Native overlay + C30 Host buffer probe")
    receipt = json.loads(C30.read_text(encoding="utf-8"))
    if not receipt.get("default_off") or receipt.get("metrics") != [
        "host_buffer_prepare", "host_buffer_copy", "backend_call"
    ]:
        raise RuntimeError("Candidate30 prerequisite schema or disabled path changed")
    edits = json.loads(OVERLAY.read_text(encoding="utf-8"))
    prior = SERVER.read_text(encoding="utf-8")
    updated = instrument(prior)
    key = SERVER.relative_to(ROOT).as_posix()
    previous_digest = hashlib.sha256(prior.encode("utf-8")).hexdigest()
    if edits.get(key, {}).get("after") != previous_digest:
        raise RuntimeError("Native source manifest does not match Candidate30 Host source")
    output_digest = hashlib.sha256(updated.encode("utf-8")).hexdigest()
    SERVER.write_text(updated, encoding="utf-8", newline="\n")
    edits[key]["after"] = output_digest
    OVERLAY.write_text(json.dumps(edits, indent=2)+"\n", encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": "pscs-host-state-backend-probe-1",
        "default_off": True,
        "prior_host_sha256": previous_digest,
        "host_sha256": output_digest,
        "instrumented_methods": {name: category for name, (category, _) in METHODS.items()},
        "method_count": len(METHODS),
        "semantics": "same COM calls and HRESULTs; existing backend Span only",
        "native_opcodes": "unchanged",
        "new_ipc_fields": 0,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
    print("PSCS_HOST_STATE_BACKEND_PROBE_PREPARED", json.dumps(manifest), flush=True)


if __name__ == "__main__":
    install()
