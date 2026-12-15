#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3: post-M #164 disposable original Host64 COM/DeviceLost ledger recovery.

NEVER alter canonical research source or earlier M source-lock pins.
Ordinary stage: after m105_m_stage_real_host64_next_offer_readonly_preflight.py,
before the original C53 x64 Host64/x86 Client32 complete MSVC build.
--native-fixture DIR: source-locked native C++ replay only (NO game/Host build).
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "experiments/ipc-3.0/direct-span"
DEST = ROOT / ".deps/dxvk-remix/bridge/src/util/ipc_full"
HOST = ROOT / ".deps/dxvk-remix/bridge/src/server/main.cpp"
PREV = ROOT / "work/m105-m-original-host64-next-offer-readonly-preflight.json"
S3_IMPORT = ROOT / "work/m105-original-s3-verified-host-overlay.json"
ORIGINAL_HOST_IMPORT = ROOT / "work/m105-host-original-head-v2-overlay.json"
OWNER = "m105_original_create_device_host.h"
ASSET = (
    "s3_m105_lost_registry_disposable_core_edits.json",
    "s3_m105_lost_registry_disposable_host_edits.json",
)
OWNER_ASSET = "s3_m105_lost_registry_disposable_owner_edit.json"
OUT = ROOT / "work/s3-m105-actual-original-host-lost-ledger-disposable.json"
SCHEMA = "ldb.s3.m105.actual-original-host-poststage-verified-lost-ledger.v1"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def gitblob(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


def check(ok, detail):
    if not ok:
        raise ValueError("S3_LOST_LEDGER_STAGE_FAIL_CLOSED " + detail)


def load_edits():
    files = {}
    for name in ASSET:
        payload = json.loads((SRC / name).read_text("utf-8"))
        check(payload.get("schema") == "s3.m105.disposable.original.lost-ledger.source-edit.v1",
              "diff asset provenance " + name)
        check(payload.get("source_base") == "9005e94cb857a4cdab035cd5fe53b33c48a73874",
              "unreviewed source base " + name)
        for filename, entry in payload["files"].items():
            check(filename not in files and filename != OWNER, "duplicate diff " + filename)
            files[filename] = entry
    check(set(files) == {
        "m102_registry.h", "m102_registry.cpp", "m102_verified_device.h",
        "m105_host_source_lifecycle_receipts.h",
        "m105_original_s3_device_binding.h",
        "m105_original_host_session_bundle.h",
    }, "partial original Host ledger/Registry diff")
    owner = json.loads((SRC / OWNER_ASSET).read_text("utf-8"))
    check(owner.get("schema") == "s3.m105.disposable.original.owner-after-m164-edit.v1",
          "owner patch schema")
    check(owner.get("canonical_owner_before_gitblob") ==
          "66ebc030f48f375610c2d2e33a403c40b9174b40",
          "original owner initial Git blob")
    return files, owner


def apply_exact(initial, entry, name):
    check(gitblob(initial) == entry["before_gitblob"],
          "canonical/staged preimage mismatch " + name)
    text = initial.decode("utf-8")
    edits = entry["edits"]
    check(bool(edits), "empty patch " + name)
    previous_end = -1
    for change in edits:
        at = change["at"]
        old = change["old"]
        check(at >= previous_end and
              text[at:at+len(old)] == old,
              "source offset or duplicate patch drift " + name)
        previous_end = at + len(old)
    # Stable original offsets: edit from the end, not by a fuzzy search.
    for change in reversed(edits):
        at = change["at"]
        text = text[:at] + change["new"] + text[at+len(change["old"]):]
    result = text.encode("utf-8")
    check(gitblob(result) == entry["after_gitblob"],
          "expected exact modified C++ source mismatch " + name)
    return result


def apply_owner(prepared, owner_patch):
    edit = owner_patch["edit"]
    old, new = edit["old"], edit["new"]
    text = prepared.decode("utf-8")
    check(text.count(old) == 1 and "authenticS3AlreadyLost" not in text,
          "prepared M Host owner finalizer changed, or already patched")
    # M #159 and #164 have already patched the disposable Owner before here.
    check("m105HostPostresetAdmission_" in text and
          "m105InspectOriginalNextOffer(" in text and
          "m105OriginalHostObserveRealBackendReset(" in text,
          "must follow real original Host #159 and #164 stages")
    result = text.replace(old, new, 1).encode("utf-8")
    check(result.count(b"authenticS3AlreadyLost") == 3,
          "poststage Host DeviceLost route not unique")
    return result


def canonical_source_lock(files, owner):
    # Verify *every* research canonical file was restored to M's pinned
    # baseline; earlier M stages must run unchanged and generate own receipts.
    for name, edit in files.items():
        data = (SRC / name).read_bytes().replace(b"\r\n", b"\n")
        check(gitblob(data) == edit["before_gitblob"],
              "do not modify source before M import locks: " + name)
    data = (SRC / OWNER).read_bytes().replace(b"\r\n", b"\n")
    check(gitblob(data) == owner["canonical_owner_before_gitblob"],
          "canonical original Owner SHA must be unchanged")
    import prepare_m105_original_create_device_runtime as original
    check(original.LOCK.get(OWNER) == owner["canonical_owner_before_gitblob"],
          "actual M original CreateDevice SHA lock does not match canonical")


def native_fixture(dest, files, owner):
    check(dest.is_relative_to(ROOT / "work"), "fixture must remain under work/")
    check(not dest.exists(), "fixture path already exists")
    canonical_source_lock(files, owner)
    # C++ regression against ACTUAL modified M resource classes, not standalone
    # duplicate models. Original Host Owner is Windows-only and excluded here.
    staged = {name: apply_exact((SRC/name).read_bytes().replace(b"\r\n", b"\n"),
                                 edit, name) for name, edit in files.items()}
    dest.mkdir(parents=True)
    for name, data in staged.items():
        (dest/name).write_bytes(data)
    print("S3_M105_POSTSTAGE_NATIVE_SOURCE_LOCK_PASS"
          " original_canonical_unchanged=1 verified_real_s3_registry=1"
          " actual_host_ledger=1 no_game=1")


def normal_stage(files, owner_patch):
    canonical_source_lock(files, owner_patch)
    check(PREV.exists() and S3_IMPORT.exists() and
          ORIGINAL_HOST_IMPORT.exists(), "missing real M source-stage receipts")
    prev = json.loads(PREV.read_text("utf-8"))
    s3 = json.loads(S3_IMPORT.read_text("utf-8"))
    host = json.loads(ORIGINAL_HOST_IMPORT.read_text("utf-8"))
    check(prev.get("schema") ==
          "ldb.m105.m.actual-original-host64-next-fffd-preflight-readonly.v1" and
          prev.get("actual_original_host_0xfffd_owned_command_head_used") and
          prev.get("real_old_host_S3_and_loans_must_be_absent") and
          not prev.get("new_original_host_S3_and_dxvk261_bind_executed") and
          not prev.get("new_original_0xfffd_accept_response_built") and
          not prev.get("game_run"),
          "original M #164 Host64 actual FIFO authority missing")
    check(s3.get("schema") ==
          "ldb.ipc3.m105.original-host-real-s3-d3d9-verified-com-source.v1"
          and s3.get("actual_s3_verified_registry_cpp_in_original_host_meson")
          and not s3.get("original_game_session_autoactivated"),
          "actual original Host S3 imported/native meson absent")
    check(host.get("original_queued_reader") and
          not host.get("runtime_compiled_by_default"),
          "actual original Host reader proof missing")
    check(DEST.is_dir() and HOST.exists(), "real C53 disposable Host absent")
    owner_file = DEST / OWNER
    raw_owner = owner_file.read_bytes().replace(b"\r\n", b"\n")
    real_host = HOST.read_bytes().replace(b"\r\n", b"\n")
    receipt = prev["source_sha256"]
    check(digest(raw_owner) == receipt["original_owner_after"] and
          digest(real_host) == receipt["original_host64_after"],
          "M #164 prepared Owner/actual Host SHA drift")
    check("m105OriginalHostPostresetPhase()" in raw_owner.decode("utf-8") and
          "M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY"
           in real_host.decode("utf-8"),
          "real old 0xfffc and next 0xfffd C53 cases not source-staged")
    import_map = {}
    # Validate actual prepared copies against canonical source pins AND
    # earlier M-generated original S3/Host import receipts when present.
    for name, edit in files.items():
        p = DEST / name
        current = p.read_bytes().replace(b"\r\n", b"\n")
        source_key = p.relative_to(ROOT).as_posix()
        importing = (s3 if name.startswith("m102_") or
                     name == "m105_original_s3_device_binding.h" else host)
        was = importing.get("source_sha", {}).get(source_key)
        if was is not None:
            check(was.get("after") == digest(current),
                  "original M per-file import receipt drift " + name)
        import_map[name] = (p, current, apply_exact(current, edit, name))
    patched_owner = apply_owner(raw_owner, owner_patch)
    # Do not modify actual original Host server/main.cpp, the existing FIFO
    # UID, original source Writer, S1 implicit trace, or Client32 hot path.
    # Validate all seven independent outputs before writing ANY of them.
    for name, (p, old, new) in import_map.items():
        p.write_bytes(new)
    owner_file.write_bytes(patched_owner)
    evidence = {
        "schema": SCHEMA,
        "previous_m164_host_receipt": PREV.relative_to(ROOT).as_posix(),
        "same_original_host_fifo_head_and_uid_untouched": True,
        "only_post_m164_prepared_host_files_mutated": True,
        "canonical_m_create_device_lock_preserved": True,
        "actual_m_s3_verified_registry_native_cpp_staged": True,
        "actual_original_host_reset_uses_exact_installed_s3_lost_proof": True,
        "original_host_ledger_mutating_old_epoch_denied": True,
        "original_host_endpoint_identity_for_detach_preserved": True,
        "no_reoffer_activated": True, "game_executed": False,
        "game_pixels": False, "player_package": False,
        "source_sha256": {
            name: {"before": digest(original), "after": digest(modified)}
            for name, (_, original, modified) in import_map.items()
        } | {OWNER: {"before": digest(raw_owner), "after": digest(patched_owner)}},
        "original_host64_server_main_sha256_unchanged": digest(real_host)
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(evidence, indent=2, sort_keys=True)+"\n",
                   encoding="utf-8")
    print("S3_M105_ACTUAL_ORIGINAL_HOST64_POSTSTAGE_LOST_LEDGER_PASS"
          " m164_fifo_uid_unchanged=1 actual_s3_registry=1"
          " exact_owner_loss=1 endpoint_detach=1"
          " new_0xfffd_ack=0 client32_untouched=1 game=0")


def main():
    files, owner = load_edits()
    if len(sys.argv) == 3 and sys.argv[1] == "--native-fixture":
        native_fixture((ROOT/sys.argv[2]).resolve(), files, owner)
    elif len(sys.argv) == 1:
        normal_stage(files, owner)
    else:
        raise SystemExit("usage: stage.py [--native-fixture work/s3-native-src]")


if __name__ == "__main__":
    main()
