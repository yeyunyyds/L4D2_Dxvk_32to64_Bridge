# SPDX-License-Identifier: MIT
# Copyright (c) 2026 yeyunyyds.
"""F04: restore LDB query and state-management semantics over IPC1.

Original transport stays byte-identical. State dedup deliberately disabled:
the original data writes may log failure without propagating a success bit.
A successful destructor/header submission alone is not payload admission.
"""
from pathlib import Path
import argparse
import json

from prepare_ipc1_nvidia_original import ROOT, prepare, assert_bytes
from prepare_ipc1_full_port_surface import stage as stage_surface, once, sha, include_abort
from prepare_ipc1_full_port_buffer import stage as stage_buffer, case_region

QUERY = "bridge/src/client/d3d9_query.cpp"
DEVICE = "bridge/src/client/d3d9_device.cpp"
HOST = "bridge/src/server/main.cpp"

def span(text, start, end=None):
    if text.count(start) != 1:
        raise ValueError("ambiguous start: " + start)
    a = text.index(start)
    b = len(text) if end is None else text.index(end, a + len(start))
    return text[a:b]

def original_health(text):
    return text.replace("gbBridgeRunning.load(std::memory_order_acquire)", "gbBridgeRunning").replace("DeviceBridge::healthy()", "gbBridgeRunning")

def query_legacy(body):
    issue = "ClientMessage c(Commands::IDirect3DQuery9_Issue, getId(), 0, bridge_data::fields(dwIssueFlags));"
    get = "ClientMessage c(Commands::IDirect3DQuery9_GetData, getId(), 0, bridge_data::fields(dwSize, dwGetDataFlags));"
    body = once(body, issue, "ClientMessage c(Commands::IDirect3DQuery9_Issue, getId());")
    body = once(body, get, "ClientMessage c(Commands::IDirect3DQuery9_GetData, getId());")
    anchor = "    currentUID = c.get_uid();\n    if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }\n  }"
    if body.count(anchor) != 2:
        raise ValueError("query submission drift")
    for fields in ("    c.send_data(dwIssueFlags);", "    c.send_data(dwSize);\n    c.send_data(dwGetDataFlags);"):
        body = body.replace(anchor, "    currentUID = c.get_uid();\n" + fields + "\n  }\n  if (!gbBridgeRunning) { return D3DERR_DEVICELOST; }", 1)
    for token in ("hresult == S_OK", "returnedSize != dwSize", "dwSize != GetDataSize()"):
        if token not in body:
            raise ValueError("missing retained query rule: " + token)
    return original_health(body)

def binding_legacy(body, name, fields, send, known):
    old = "ClientMessage c(Commands::IDirect3DDevice9Ex_" + name + ", getId(), 0,"
    import re
    pat = re.escape(old) + r"\s*bridge_data::fields\(" + re.escape(fields) + r"\)\);"
    body, n = re.subn(pat, "{\n        ClientMessage c(Commands::IDirect3DDevice9Ex_" + name + ", getId());", body)
    if n != 1:
        raise ValueError("binding constructor drift: " + name)
    old = ("      currentUID = c.get_uid();\n      if (dedup) {\n"
           "        if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }\n"
           "        " + known + " = true;\n      }")
    new = ("        currentUID = c.get_uid();\n        " + send + "\n"
           "      } // original destructor publishes while device lock remains held\n"
           "      if (!gbBridgeRunning) { return D3DERR_DEVICELOST; }")
    return original_health(once(body, old, new))

def end_state_legacy(body):
    return original_health(once(body,
        "    if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }\n  }",
        "  }\n  if (!gbBridgeRunning) { return D3DERR_DEVICELOST; }"))

def stage(source):
    source = source.resolve()
    assert_bytes(source)
    qp, dp, hp = (source / x for x in (QUERY, DEVICE, HOST))
    qstart = "HRESULT Direct3DQuery9_LSS::Issue("
    query = query_legacy(span(qp.read_text(encoding="utf-8"), qstart))
    original_device = dp.read_text(encoding="utf-8")
    marker = "template<bool EnableSync>\nHRESULT Direct3DDevice9Ex_LSS<EnableSync>::"
    stages = {
        "SetStreamSource": binding_legacy(span(original_device, marker + "SetStreamSource(", "\ntemplate<bool EnableSync>"),
          "SetStreamSource", "StreamNumber, id, OffsetInBytes, Stride",
          "c.send_many(StreamNumber, id, OffsetInBytes, Stride);", "m_stateDedup.streams[StreamNumber]"),
        "SetIndices": binding_legacy(span(original_device, marker + "SetIndices(", "\ntemplate<bool EnableSync>"),
          "SetIndices", "id", "c.send_data(id);", "m_stateDedup.indices"),
        "EndStateBlock": end_state_legacy(span(original_device, marker + "EndStateBlock(", "\ntemplate<bool EnableSync>")),
    }
    stage_surface(source)
    stage_buffer(source)
    qtext = qp.read_text(encoding="utf-8")
    qtext = once(qtext, span(qtext, qstart), query)
    shim = '#include "ipc1_s2_original_outer_compat.h"'
    if shim not in qtext:
        qtext = shim + "\n" + qtext
    qp.write_text(qtext, encoding="utf-8", newline="\n")
    dtext = dp.read_text(encoding="utf-8")
    for name, body in stages.items():
        dtext = once(dtext, span(dtext, marker + name + "(", "\ntemplate<bool EnableSync>"), body)
    # Shader macro is already original scalar/blob serialization. Preserve
    # the post-publication running check but do not claim payload success.
    macro_end = "    c.send_data(size, (void*)pConstantData); \\" + "\n  }"
    dtext = once(dtext, macro_end, macro_end + " \\" + "\n  if (!gbBridgeRunning) { return D3DERR_DEVICELOST; }")
    # Disable all three R3 dedup choices in this pristine transport profile.
    for name, cfg in (("indices", "Indices"), ("streams", "StreamSource"), ("constants", "VertexConstants")):
        dtext = once(dtext, f'm_stateDedup.{name}Enabled = eligible && Config::getOption<bool>("client.dedup{cfg}", true);',
                    f'm_stateDedup.{name}Enabled = false; // IPC1 payload acceptance not observable')
    dp.write_text(dtext, encoding="utf-8", newline="\n")
    # The existing LDB Host returns a blob on S_OK only. A failed original
    # begin_data_blob must not unwind/publish an incomplete positive reply.
    host = hp.read_text(encoding="utf-8")
    case = case_region(host, "IDirect3DQuery9_GetData")
    for token in ("hresult == S_OK && dwSize > 0", "dwSize == pQuery->GetDataSize()", "sizeof(QueryResult)"):
        if token not in case:
            raise ValueError("host query contract drift: " + token)
    fixed = once(case, "            c.end_data_blob();\n          }",
                     "            c.end_data_blob();\n          } else { std::abort(); } // no incomplete positive reply")
    host = include_abort(once(host, case, fixed))
    hp.write_text(host, encoding="utf-8", newline="\n")
    for name, body in {"query": query, **stages}.items():
        if any(x in body for x in ("bridge_data::fields", "c.finish()", "DeviceBridge::healthy()")):
            raise ValueError("later transport API in " + name)
    assert_bytes(source)
    receipt = {"profile": "IPC1-full-port-F04-query-state", "original_seven_unchanged": True,
               "query_client_sha256": sha(qtext), "device_sha256": sha(dtext),
               "host_sha256": sha(host), "state_regions": {k:sha(v) for k,v in stages.items()},
               "query_s_false_no_blob": True, "r3_dedup_enabled": False,
               "payload_admission_proven": False, "runtime_proven": False,
               "original_liveness_negative_still_applies": True, "player_ready": False}
    out = ROOT / "work/ipc1-full-port-query-state.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("IPC1_FULL_PORT_QUERY_STATE_STAGED", json.dumps(receipt, sort_keys=True))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=ROOT / ".deps/ipc1-full-port-surface")
    a = p.parse_args()
    if a.source.exists():
        p.error("fresh source path required")
    prepare(a.source)
    stage(a.source)
