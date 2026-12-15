# SPDX-License-Identifier: MIT
# Copyright (c) 2026 yeyunyyds.
"""Research-only IPC1 full-port stage: retain LDB Surface/ATI/retention behavior.

Run on a fresh, source-locked prepared worktree BEFORE S2 outer ABI stage.
Does not change any of the seven NVIDIA transport files or original credit policy.
No gameplay admission: the pristine IPC1 liveness negative remains in force.
"""
from pathlib import Path
import argparse
import hashlib
import json

from prepare_ipc1_nvidia_original import ROOT, assert_bytes, prepare
from stage_ipc1_s2_outer_abi import adapt

CLIENT = "bridge/src/client/d3d9_surface.cpp"
HOST = "bridge/src/server/main.cpp"
CLIENT_BEGIN = "HRESULT Direct3DSurface9_LSS::sendDataToServer("
CLIENT_END = "\nstd::tuple<size_t, size_t> Direct3DSurface9_LSS::getRectDimensions("
HOST_BEGIN = "HRESULT ReturnSurfaceDataToClient("
HOST_END = "\ntemplate<typename T>\nstatic bool dumpLeakedObjects("

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("source drift: " + old)
    return text.replace(old, new, 1)

def region(text, begin, end):
    if text.count(begin) != 1 or text.count(end) != 1:
        raise ValueError("ambiguous function boundaries: " + begin)
    a, b = text.index(begin), text.index(end)
    if a >= b:
        raise ValueError("function boundaries out of order")
    return text[a:b]

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def include_abort(text):
    if "#include <cstdlib>" not in text:
        pos = text.index("#include ")
        text = text[:pos] + "#include <cstdlib>\n" + text[pos:]
    return text

def client_legacy(body):
    # Keep LDB's real ATI block layout, hash, residency and payload order.
    body = once(body, "      const uint64_t wireWords = m_bUseSharedHeap ? 9 : 9 + (static_cast<uint64_t>(transfer.bytes) + 3) / 4;\n", "")
    body = once(body, "    const uint64_t wireWords = m_bUseSharedHeap ? 9 : 9 + (static_cast<uint64_t>(uploadBytes) + 3) / 4;\n", "")
    old = "ClientMessage c(Commands::IDirect3DSurface9_UnlockRect, getId(), dataFlag, wireWords);"
    if body.count(old) != 2:
        raise ValueError("expected two later Surface Command constructors")
    body = body.replace(old, "ClientMessage c(Commands::IDirect3DSurface9_UnlockRect, getId(), dataFlag);")
    # Original Command has no abort/rollback. A partial live Command MUST
    # NOT return/unwind and publish. Same process-terminal policy as S2 Volume.
    body = once(body, "if (!copied) { c.abort(); return D3DERR_INVALIDCALL; }",
                "if (!copied) { std::abort(); } // IPC1: never publish incomplete payload")
    old = "} else { return D3DERR_DEVICELOST; }"
    if body.count(old) != 2:
        raise ValueError("expected two Surface blob-failure branches")
    body = body.replace(old, "} else { std::abort(); } // IPC1: no partial publication")
    body = once(body, "      if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }\n    }",
                "    }\n    if (!gbBridgeRunning) { return D3DERR_DEVICELOST; }")
    body = once(body, "    if (c.finish() != Result::Success) { m_uploadHashResult = E_FAIL; return D3DERR_DEVICELOST; }\n  }",
                "  }\n  if (!gbBridgeRunning) { m_uploadHashResult = E_FAIL; return D3DERR_DEVICELOST; }")
    body = once(body, "return DeviceBridge::healthy() ? D3D_OK : D3DERR_DEVICELOST;",
                "return gbBridgeRunning ? D3D_OK : D3DERR_DEVICELOST;")
    return body

def host_legacy(body):
    # The response layout stays identical to the LDB helper; only the
    # publishing lifetime and terminal handling of an incomplete blob change.
    body = once(body, "  ServerMessage c(Commands::Bridge_Response, currentUID);",
                "  {\n  ServerMessage c(Commands::Bridge_Response, currentUID);")
    body = once(body, "if (!copied) { c.abort(); hresult = D3DERR_INVALIDCALL; }",
                "if (!copied) { std::abort(); } // IPC1: no partial response")
    body = once(body, "    c.end_data_blob();\n  }\n",
                "    c.end_data_blob();\n  } else { std::abort(); } // IPC1: no partial response\n")
    body = once(body, "  if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }\n  return hresult;",
                "  } // original Command destructor publishes before final status\n  return gbBridgeRunning ? hresult : D3DERR_DEVICELOST;")
    return body

def validate(body, required, forbidden):
    for token in required:
        if token not in body:
            raise ValueError("missing retained Surface semantic: " + token)
    for token in forbidden:
        if token in body:
            raise ValueError("later transport API remains: " + token)

def stage(source):
    source = source.resolve()
    assert_bytes(source)
    cp, hp = source / CLIENT, source / HOST
    old_client = region(cp.read_text(encoding="utf-8"), CLIENT_BEGIN, CLIENT_END)
    old_host = region(hp.read_text(encoding="utf-8"), HOST_BEGIN, HOST_END)
    # Build transformed bodies before touching the source tree.
    client = client_legacy(old_client)
    host = host_legacy(old_host)
    forbidden = ("c.abort()", "c.finish()", "wireWords", "DeviceBridge::healthy()")
    validate(client, ("l4d2_ati::copyRows", "m_residency->uploaded",
                      "hash->add", "m_uploadHashResult", "l4d2_color::upload",
                      "std::abort()", "gbBridgeRunning"), forbidden)
    validate(host, ("l4d2_ati::copyRows", "l4d2_api_wait::backend",
                    "c.end_data_blob()", "std::abort()", "gbBridgeRunning"), forbidden)
    result = adapt(source)
    ctext, htext = cp.read_text(encoding="utf-8"), hp.read_text(encoding="utf-8")
    ctext = include_abort(once(ctext, region(ctext, CLIENT_BEGIN, CLIENT_END), client))
    htext = include_abort(once(htext, region(htext, HOST_BEGIN, HOST_END), host))
    cp.write_text(ctext, encoding="utf-8", newline="\n")
    hp.write_text(htext, encoding="utf-8", newline="\n")
    assert_bytes(source)
    receipt = {
        "profile": "IPC1-full-port-surface-parity-research",
        "original_seven_unchanged": True,
        "original_credit_sha256": result["restored_original_host_switch_cases"]["original_post_command_reader_credit"],
        "client_pre_stage_sha256": sha(old_client),
        "host_pre_stage_sha256": sha(old_host),
        "client_transformed_sha256": sha(client),
        "host_transformed_sha256": sha(host),
        "client_final_file_sha256": sha(ctext),
        "host_final_file_sha256": sha(htext),
        "partial_command_failure_policy": "process-terminal; no destructor publication on detected partial blob",
        "s2_original_liveness_negative_still_applies": True,
        "runtime_proven": False,
        "player_ready": False,
    }
    out = ROOT / "work/ipc1-full-port-surface-parity.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("IPC1_FULL_PORT_SURFACE_SOURCE_STAGED", json.dumps(receipt, sort_keys=True))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=ROOT / ".deps/ipc1-full-port-surface")
    a = p.parse_args()
    # Refuse reused worktrees: the original LDB overlay is the input.
    if a.source.exists():
        p.error("fresh source path required; use a new worktree")
    prepare(a.source)
    stage(a.source)
