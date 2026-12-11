#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Candidate 38: fail-closed static gate for production PSCS submission seams.

This checks the repository-owned build overlay recipe, not proprietary engine
sources or a rendered game. It is a regression fence, NOT a correctness proof.
"""
from __future__ import annotations
import argparse
from pathlib import Path


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(f"C38 production submission seam drift: {reason}")


def audit(recipe: str, model: str, runtime_patch: str) -> None:
    anchor = "static Result submitNativeScalar("
    require(recipe.count(anchor) == 1, "native Client submit entry changed")
    start = recipe.index(anchor)
    end = recipe.find("#endif\"\"\")", start)
    require(end > start, "cannot isolate native Client submit code")
    client = recipe[start:end]
    must_be_ordered = (
        "std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex",
        "lock.lock();",
        "pbCmdInProgress->exchange(true",
        "s_commandOwned=true;",
        "const auto uid=static_cast<uint32_t>(s_cmdUID);",
        "q->submitNative(",
        "pbCmdInProgress->store(false",
        "++s_cmdUID;++s_cmdCounter;s_commandOwned=false;",
    )
    positions = [client.find(k) for k in must_be_ordered]
    require(all(p >= 0 for p in positions), "shared mutex/owner/UID lifecycle missing")
    require(positions == sorted(positions), "shared mutex/owner/UID lifecycle reordered")
    require("q->pending()&&q->due(" in client and "&&!q->flush()" in client,
            "existing pending command flush guard removed")
    require("bridge_exception::recordCommand(true" in client,
            "native command accounting removed")
    require(client.count("++s_cmdUID") == 1 and client.count("uidOut=uid") == 1,
            "native UID ownership ambiguous")
    require(recipe.count("DeviceBridge::submitNativeScalar(") == 8,
            "exact eight native Client call sites changed")
    require(recipe.count("SEND_OPTIONAL_SERVER_RESPONSE(hr,h.uid);") == 1,
            "optional Host HRESULT/reply contract changed")
    require("native_reply_router=False" not in client, "unexpected reply router in Client")
    require("PreUidOrderedPublisher" in model and "response_required = true" in model,
            "default-deny C37 model absent")
    require("DrawStateCompactor" not in recipe and "PreUidOrderedPublisher" not in recipe,
            "prototype introduced into actual native overlay")
    require("DrawStateCompactor" not in runtime_patch and "PreUidOrderedPublisher" not in runtime_patch,
            "prototype introduced into runtime patch")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root
    recipe = (root / "scripts/prepare_pscs_native_hotpath.py").read_text(encoding="utf-8")
    model = (root / "experiments/ipc-3.0/core/draw_state_compactor.h").read_text(encoding="utf-8")
    runtime_patch = (root / "patches/l4d2-bridge.patch").read_text(encoding="utf-8")
    audit(recipe, model, runtime_patch)
    print("C38_SUBMISSION_SOURCE_AUDIT_PASS native=8 ordered_uid=1 optional_reply=1 runtime_unchanged=1")


if __name__ == "__main__":
    main()
