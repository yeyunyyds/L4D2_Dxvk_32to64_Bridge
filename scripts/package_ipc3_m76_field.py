#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M76: package *already-proven* matched real x86/x64 Bridge and custom DXVK.

No release, installation, automatic Steam configuration, or FPS claim.
Always requires the exact M73 five-mode real Bridge result (not a CPU mock).
Only the SAME binaries and SAME game bridge.conf are used in all A/B profiles.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import zipfile

BRIDGE_BINARIES = {
    "bin/dxvk_d3d9.dll": 0x014C,
    "bin/.l4d2bridge/L4D2Bridge64.exe": 0x8664,
    "bin/.l4d2bridge/L4D2Bridge32.exe": 0x014C,
}
BACKEND = "bin/.l4d2bridge/d3d9vk_x64.dll"
MODES = {
    "compat": {"LDB_C51_DXVK_RESOURCES": "0",
               "LDB_C63_BUFFER_UPLOAD_V5": "0"},
    "scalar-v5": {"LDB_C51_DXVK_RESOURCES": "0",
                  "LDB_C63_BUFFER_UPLOAD_V5": "1"},
    "direct-v3-v5": {"LDB_C51_DXVK_RESOURCES": "1",
                     "LDB_C63_BUFFER_UPLOAD_V5": "1"},
}
COMMON = {
    "LDB_C46_DXVK_DIRECT": "0",
    "LDB_C50_DXVK_DRAW": "0",
    "LDB_C66_MERGE_UPLOAD_V5": "0",
    "LDB_C68_INPLACE_UPLOAD_V5": "0",
    "LDB_M74_TEXTURE_V4": "0",
    # Per-Draw logger is prohibited in a performance run.
    "LDB_M73_ROUTE_PROOF": "0",
    "LDB_M71_HOST_PROOF": "0",
    "LDB_C54_HOST_PROOF": "0",
    "LDB_C55_HOST_RESET_PROOF": "0",
    "LDB_C63_HOST_PROOF": "0",
    "LDB_C66_HOST_PROOF": "0",
}


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def machine(data: bytes) -> int:
    require(len(data) >= 0x40 and data[:2] == b"MZ", "M76 invalid PE DOS header")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    require(pe + 24 <= len(data) and data[pe:pe + 4] == b"PE\0\0",
            "M76 invalid PE signature")
    return struct.unpack_from("<H", data, pe + 4)[0]


def validate_evidence(rows: list[dict]) -> dict:
    """Accept either proven M73 five-mode or M74 seven-mode *real* receipts.

    The seven-mode input is an extension, never a replacement for the five
    independent M73 controls; texture v4 needs its own non-null real Host
    receiver proof and separate tinted full-frame image parity.
    """
    core = ("ordinary-host", "upload-v5", "merged-v5",
            "inplace-v5", "direct-draw-upload-v5")
    textured = ("texture-scalar-upload-v5", "texture-v4-upload-v5")
    require(isinstance(rows, list) and len(rows) in (len(core), len(core)+len(textured)),
            "M76 requires exact M73 five-mode or M74 seven-mode real-process evidence")
    with_m74 = len(rows) == len(core) + len(textured)
    expected = core + textured if with_m74 else core
    by_mode = {row.get("mode"): row for row in rows if isinstance(row, dict)}
    require(len(by_mode) == len(expected) and set(by_mode) == set(expected),
            "M76 exact mode set drift")
    baseline, texture_baseline = None, None
    for name in expected:
        row = by_mode[name]
        require(row.get("success") is True and row.get("exit") == 0,
                "M76 real x86 Client/Host mode did not complete: " + name)
        routes = row.get("m73_route_audit")
        require(isinstance(routes, dict), "M76 missing actual Host Draw route audit: " + name)
        direct = name in ("direct-draw-upload-v5", "texture-v4-upload-v5")
        for half in ("pre_reset", "post_reset"):
            proof = routes.get(half, {})
            wanted = (4, 0) if direct else (0, 4)
            actual = (proof.get("direct_v3_resource_draws"),
                      proof.get("scalar_draw_handlers"))
            require(actual == wanted, f"M76 {name} {half} routing {actual} != {wanted}")
        frames = row.get("frames", {})
        require(isinstance(frames, dict) and
                set(frames) == {str(i) for i in range(8)},
                "M76 missing actual pre/post Reset full-frame pixels: " + name)
        hashes = tuple(frames[str(i)].get("hash") for i in range(8))
        require(all(re.fullmatch(r"[0-9a-f]{16}", h or "") for h in hashes) and
                len(set(hashes)) == 8,
                "M76 adversarial per-cycle pixel evidence invalid: " + name)
        require(all(frames[str(i)].get("colored") == 4753 and
                    frames[str(i)].get("uploads") == 19 for i in range(8)),
                "M76 different Draw/Unlock workload: " + name)
        if name in textured:
            if texture_baseline is None:
                texture_baseline = hashes
            else:
                require(hashes == texture_baseline,
                        "M76 real textured scalar and DXVK v4 pixels differ")
        elif baseline is None:
            baseline = hashes
        else:
            require(hashes == baseline, "M76 incompatible paired full pixels: " + name)
        if with_m74:
            v4=row.get("m74_texture_v4")
            require(isinstance(v4,dict), "M76 missing M74 real receiver proof: "+name)
            if name == "texture-v4-upload-v5":
                require(v4.get("enabled") is True and
                        v4.get("pre_reset_batches") == 4 and
                        v4.get("post_reset_batches") == 4 and
                        v4.get("native_route_excludes_host_scalar_draw") is True,
                        "M76 actual texture v4 receiver pre/post Reset proof missing")
                v3 = row.get("m71_direct_draw", {})
                require(v3.get("pre_reset_batches")==0 and
                        v3.get("post_reset_batches")==0,
                        "M76 v4 wrongly attributed to v3 receiver")
            else:
                require(v4.get("enabled") is False and
                        v4.get("pre_reset_batches")==0 and
                        v4.get("post_reset_batches")==0,
                        "M76 texture receiver unexpectedly ran in a control mode")
    if with_m74:
        require(baseline is not None and texture_baseline is not None and
                all(a != b for a,b in zip(baseline,texture_baseline)),
                "M76 M74 tinted texture did not change all eight real framebuffer hashes")
    return {
        "ci_gate": "M74_ACTUAL_X86_X64_HOST_V4_TEXTURE_DRAW_AND_V5_UPLOAD_RESET_FULL_FRAME_PIXEL_PARITY_PASS"
                   if with_m74 else "M73_ACTUAL_X86_X64_HOST_EXCLUSIVE_DRAW_ROUTING_RESET_PASS",
        "modes": list(expected), "cycles": 8, "pixels_identical": True,
        "all_cycle_hashes_distinct": True,
        "m74_texture_v4_paired_receiver_verified": with_m74,
        "untextured_frames_verified": 8,
        "textured_frames_verified": 8 if with_m74 else 0,
    }


def validate_m75_host_evidence(rows: list[dict]) -> dict:
    """Independently guard all 7 actual x64 Host shutdown summaries.

    M73 per-Draw proof is a separate *diagnostic* run validation. M75 can
    only become a candidate for *timed* game comparisons after its own
    raw shutdown Host route plus S4 observer-on/off calibration.
    """
    require(len(rows) == 7, "M77 needs all seven M74 and M75 real process modes")
    totals = {}
    for row in rows:
        mode = row["mode"]
        receipt = row.get("m75_host_summary")
        require(isinstance(receipt, dict) and
                receipt.get("schema") == "ldb.m75.host-route.v1" and
                receipt.get("source") == "bounded_session_summary" and
                receipt.get("observer_mode") == "summary",
                "M77 missing actual x64 Host session route/observer receipt: "+mode)
        require(isinstance(receipt.get("session_id"),str) and receipt["session_id"] and
                type(receipt.get("host_pid")) is int and receipt["host_pid"]>0 and
                isinstance(receipt.get("device_id"),str) and
                receipt["device_id"] not in ("","0"),
                "M77 wrong Host session/device/unique process provenance: "+mode)
        direct = mode in ("direct-draw-upload-v5", "texture-v4-upload-v5")
        counts=(receipt.get("direct"),receipt.get("native_scalar"),
                receipt.get("generic_scalar"),receipt.get("executed_draws"),
                receipt.get("duplicate_uid_count"),
                receipt.get("different_device_draws"))
        wanted=(8,0,0,8,0,0) if direct else (0,8,0,8,0,0)
        require(counts == wanted,
                f"M77 real Host executed Draw bypass miscount {mode}: {counts} != {wanted}")
        require(receipt.get("reset_epochs") == [0,1] and
                receipt.get("reset_count") == 1 and
                receipt.get("reset_overflow") is False,
                "M77 real Host Reset epochs or overflow wrong: "+mode)
        require(type(receipt.get("first_draw_uid")) is int and
                type(receipt.get("last_draw_uid")) is int and
                0 <= receipt["first_draw_uid"] < receipt["last_draw_uid"],
                "M77 real Host Draw UID continuity provenance invalid: "+mode)
        # M73 and M75 must independently agree, never derive the route from
        # the requested profile or the resulting pixels alone.
        original=row.get("m73_route_audit",{})
        for half in ("pre_reset","post_reset"):
            r=original.get(half,{})
            require((r.get("direct_v3_resource_draws"),
                     r.get("scalar_draw_handlers")) ==
                    ((4,0) if direct else (0,4)),
                    "M77 raw original Host route contradicts M75 summary: "+mode)
        totals[mode]={"direct":receipt["direct"],
                      "native_scalar":receipt["native_scalar"],
                      "generic_scalar":receipt["generic_scalar"],
                      "reset_epochs":receipt["reset_epochs"],
                      "session_id":receipt["session_id"],
                      "host_pid":receipt["host_pid"]}
    return {"source":"M75_REAL_HOST_SINGLE_SESSION_ROUTE_V1",
            "mode_count":7,"only_one_route_per_executed_draw":True,
            "unverified_gameplay_frametimes":True,
            "raw_receipts":totals}


def validate_config(text: str) -> None:
    def value(name: str) -> str | None:
        m = re.findall(r"(?mi)^\s*" + re.escape(name) + r"\s*=\s*([^\s#]+)", text)
        require(len(m) == 1, "M76 config missing/duplicate: " + name)
        return m[0].lower()
    require(value("client.targetProcess") == "left4dead2.exe",
            "M76 refuses synthetic test-executable targetProcess")
    require(value("forceX64Server") == "true" and
            value("client.testX86Server") == "false",
            "M76 needs real x64 Host")
    for key in ("client.apiWaitDiagnostics", "server.apiWaitDiagnostics",
                "logApiCalls", "logServerCommands", "logAllCalls", "logAllCommands"):
        require(value(key) == "false", "M76 timing changes execution/logging: "+key)


def build(bridge_dir: Path, dxvk: Path, config: Path, evidence: Path,
          out: Path, source_sha: str, ci_run: str,
          require_m75: bool = False) -> Path:
    require(re.fullmatch(r"[0-9a-f]{40}", source_sha) is not None,
            "M76 requires exact Git SHA, not branch name")
    require(not out.exists() and not out.with_suffix(".zip").exists(),
            "M76 refuses existing test package")
    receipt = json.loads((bridge_dir / "BUILD-INFO.json").read_text("utf-8"))
    require(receipt.get("variant") == "pscs-native-c53-dxvk-shared-host" and
            receipt.get("gameplay_validated") is False and
            receipt.get("source_commit") == source_sha,
            "M76 Bridge receipt/source SHA does not match actual experimental build")
    require(receipt.get("host_direct_compiler_verified") is True and
            receipt.get("host_shared_snapshot_compiler_verified") is True,
            "M76 Host actual release compiler evidence missing")
    build_id = receipt.get("build_id")
    require(isinstance(build_id, str) and
            build_id.startswith("ldb-pscs-c53-host+"),
            "M76 missing matched experimental Bridge build identity")
    evidence_bytes=evidence.read_bytes()
    raw_rows=json.loads(evidence_bytes.decode("utf-8"))
    modes = validate_evidence(raw_rows)
    m75_receipt=validate_m75_host_evidence(raw_rows) if require_m75 else None
    if require_m75:
        require(receipt.get("m75_host_route_summary_source_locked") is True and
                receipt.get("m75_minimal_receipt_always_on") is True,
                "M77 real Host bounded observer not included in compiler-verified build ID")
    validate_config(config.read_text("utf-8"))
    if receipt.get("s2_fr6_ready_source_locked") is True:
        require(receipt.get("s2_fr6_client_log_post_unlock") is True
                and receipt.get("s2_fr6_client_runtime_default_on") is False
                and receipt.get("s2_fr6_client_bridge_conf_key") == "client.s2Fr6Counters",
                "S2 FR6 actual source module must be post-unlock and config OFF")
        matches = re.findall(
            r"(?mi)^\\s*client\\.s2Fr6Counters\\s*=\\s*(\\w+)\\s*(?:#.*)?$",
            config.read_text("utf-8"))
        require(matches == ["False"],
                "S2 FR6 integrated game package baseline must be OFF by default")
    dxvk_bytes = dxvk.read_bytes()
    require(machine(dxvk_bytes) == 0x8664, "M76 custom DXVK not x64")
    for export in (b"LdbDxvkQueryResourceDrawBatchV3",
                   b"LdbDxvkQueryBufferUploadsV5"):
        require(export in dxvk_bytes, "M76 missing actual DXVK export: "+export.decode())
    if modes["m74_texture_v4_paired_receiver_verified"]:
        require(b"LdbDxvkQueryTextureDrawBatchV4" in dxvk_bytes,
                "M76 M74 real seven-mode proof requires genuine custom DXVK v4 export")
    inputs = {}
    for name, arch in BRIDGE_BINARIES.items():
        data = (bridge_dir / name).read_bytes()
        require(machine(data) == arch, "M76 Bridge PE architecture mismatch: "+name)
        require(build_id.encode() in data, "M76 mismatched Bridge binary ID: "+name)
        require(sha256(data) == receipt.get("files", {}).get(name),
                "M76 source receipt SHA mismatch: "+name)
        inputs[name] = data
    inputs[BACKEND] = dxvk_bytes
    inputs["bin/.l4d2bridge/bridge.conf"] = config.read_bytes()
    if require_m75:
        # The independent S4 checkers travel with the actual game candidate;
        # they run after capture, never in the game's render process.
        # No sample graphics frames, timestamps or FPS are invented.
        repo_root=Path(__file__).resolve().parents[1]
        for source, dest in (
            ("scripts/m75_review.py", "measurement/m75_review.py"),
            ("scripts/m75_host_attest.py", "measurement/m75_host_attest.py"),
            ("scripts/m75_timeline.py", "measurement/m75_timeline.py"),
            ("docs/IPC-3.0-S4-M75-MEASUREMENT.md",
             "measurement/M75-REAL-GAME-EVIDENCE-CONTRACT.md")
        ):
            original=repo_root/source
            require(original.is_file(), "M77 missing S4 independent evidence source: "+source)
            inputs[dest]=original.read_bytes()

    info = {
        "milestone": "M77" if require_m75 else "M76", "scope": "experimental single-binary on/off game candidate",
        "execution_plan": "Remote-DXVK 2.0", "source_sha": source_sha,
        "ci_run": ci_run, "build_id": build_id,
        "dxvk_sha256": sha256(dxvk_bytes), "m73_evidence": modes,
        "gameplay_validated": False, "fps_gain_claim": False,
        "m74_texture_v4_enabled": False,
        "m74_texture_v4_available_when_explicitly_selected":
            modes["m74_texture_v4_paired_receiver_verified"],
        "m75_bounded_host_route_attested_in_real_paired_fixture":bool(require_m75),
        "m75_gameplay_route_attestation_still_required":True,
        "seven_mode_evidence_sha256":sha256(evidence_bytes),
        "m75_independent_reviewers_bundled":bool(require_m75),
        "timed_runs_m73_per_draw_logging_enabled": False,
        "files_sha256": {k: sha256(v) for k, v in sorted(inputs.items())},
    }
    if receipt.get("s2_fr6_ready_source_locked") is True:
        info["s2_fr6_game_client_module"] = {
            "compiled_into_matched_x86_client": True,
            "paired_client_source_sha256": receipt["s2_fr6_client_source_sha256"],
            "runtime_default_on": False,
            "runtime_bridge_conf_key": "client.s2Fr6Counters",
            "logging_after_original_writer_unlock": True,
            "actual_gameplay_validated": False,
        }
    actual_modes = dict(MODES)
    if modes["m74_texture_v4_paired_receiver_verified"]:
        actual_modes["texture-v4-v5"] = {
            "LDB_C51_DXVK_RESOURCES": "1",
            "LDB_C63_BUFFER_UPLOAD_V5": "1",
            "LDB_M74_TEXTURE_V4": "1"}
    common=dict(COMMON)
    if require_m75:
        # Expanded summary adds only two UID fields at graceful shutdown.
        # The bounded atomic Draw/Reset counters exist in off AND summary
        # modes. S4 independently measures ON/OFF observer bias.
        common["LDB_M75_SUMMARY"]="1"
    profiles = {
        "version": 1,
        "common_environment": common,
        "same_binaries_and_config_all_modes": True,
        "profiles": {
            name: {"environment": settings,
                   "purpose": {
                     "compat": "reference: no v3 Draw receiver and no v5 uploads",
                     "scalar-v5": "matched A: v5 upload, Host scalar Draw",
                     "direct-v3-v5": "matched B: same v5 upload, native DXVK v3 Draw",
                     "texture-v4-v5": "separate v4-only research: same game and v5 "
                                      "buffers, opt-in native SetTexture + DXVK v4 Draw",
                   }[name]}
            for name, settings in actual_modes.items()
        },
    }
    out.mkdir(parents=True)
    for name, data in inputs.items():
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    (out / "BUILD-INFO.json").write_text(json.dumps(info, indent=2)+"\n", encoding="utf-8")
    (out / "M76-MODES.json").write_text(json.dumps(profiles, indent=2)+"\n", encoding="utf-8")
    if require_m75:
        (out / "M77-ROUTE-ATTESTATION.json").write_text(
            json.dumps(m75_receipt,indent=2)+"\n",encoding="utf-8")
    guide = """# M76 matched Remote-DXVK A/B candidate — NOT A RELEASE

This package is NOT game-tested. It contains one matched x86 Client / x64 Host /
modified x64 DXVK. Each experiment mode uses the SAME binary hashes and
identical bridge.conf. The source received only a synthetic two-process M73 gate.

Before any game test, close the game and both Bridge Hosts, back up the
original matched Bridge binaries, your existing custom DXVK and bridge.conf.
Do not merge this package with a different Bridge or DXVK build. It has no
installer; extract to a separate directory and copy the entire bin/ layout
only into a disposable test installation. Do NOT overwrite an ordinary game
installation automatically. Restore the full backup to roll back.

M76-MODES.json defines:
  compat       -- direct v3 OFF, upload v5 OFF
  scalar-v5    -- direct v3 OFF, upload v5 ON
  direct-v3-v5 -- direct v3 ON,  upload v5 ON

For the actual targeted comparison use scalar-v5 (A) vs direct-v3-v5 (B).
All diagnostic/proof/per-Draw text logging and API Wait instrumentation must
remain OFF while measuring frametimes. When verified by the genuine M74 seven-
mode CI, a FOURTH explicit texture-v4-v5 research mode is also available.
Compare texture-v4-v5 against direct-v3-v5 with the SAME texture-heavy
game scene and all other modes equal. This isolates only M74_TEXTURE_V4.
The existing scalar-v5 versus direct-v3-v5 comparison remains the primary
minimal experiment. NEVER infer game texture correctness from eight
synthetic texture pixels alone. Run the same map, camera, models,
resolution, drivers, flashlight, and texture settings, keeping Steam/Host
startup order consistent. Use matched AB/BA order, separate warmup, record
x86 VA and actually presented frame P50/P95/P99 and >50ms event rate.
M75 lower-overhead route identity is not in this bundle: if the process
does not inherit M76-MODES env flags from its launcher, any A/B result is
INVALID even if FPS differs. Steam may delegate launch to an existing
process, so environment inheritance MUST be verified separately.
S4 decides whether evidence is comparable. M73 CI is not game FPS evidence.

In the M77 route-attested variant only, LDB_M75_SUMMARY=1 emits the
bounded real x64 Host route/Reset/UID summary ONCE at graceful shutdown.
Never set LDB_M73_ROUTE_PROOF=1 while timing: it emits per-Draw text.
Collect the actual Host log, verify exactly one M75_ROUTE_SESSION, and let
the independent S4 m75_host_attest.py validate it against the original
run and declared profile. The "off" observer calibration uses
LDB_M75_SUMMARY=0, which retains minimal bounded counters; this measures
summary-format overhead, NOT absolute zero-instrumentation overhead.
Any absent shutdown receipt, unexpected route, mixed-session GUID,
duplicate UID, Reset-epoch error or missing displayed-frame provenance
invalidates an A/B performance interpretation. This candidate is not
game-tested or a claim of high-load FPS gain.

Do not run with VAC-protected multiplayer; anti-cheat safety is not guaranteed.
Stop on missing pixels, crash, new timing/VA regression, hung Present, bad
Reset, missing Host, wrong build IDs, or source/backend mismatch. Restore
the exact matched backup rather than mixing individual DLLs.
"""
    (out / "M76-INSTALL-AND-TEST.md").write_text(guide, encoding="utf-8")
    zipped = out.with_suffix(".zip")
    with zipfile.ZipFile(zipped, "w", zipfile.ZIP_DEFLATED, compresslevel=8) as z:
        for file in sorted(out.rglob("*")):
            if file.is_file():
                z.write(file, file.relative_to(out))
    print(("M77_M75_ATTESTED_GAME_CANDIDATE_PACKAGING_PASS" if require_m75 else
           "M76_MATCHED_SINGLE_BINARY_GAME_CANDIDATE_PACKAGING_PASS"),
          source_sha, zipped.name, sha256(zipped.read_bytes()), flush=True)
    return zipped


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bridge-dir", type=Path, required=True)
    ap.add_argument("--dxvk", type=Path, required=True)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--m73-evidence", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--source-sha", required=True)
    ap.add_argument("--ci-run", required=True)
    ap.add_argument("--require-m75", action="store_true",
                    help="Refuse to package unless every true M74/M75 paired mode "
                         "has an independent one-session Host route/Reset receipt")
    a = ap.parse_args()
    build(a.bridge_dir, a.dxvk, a.config, a.m73_evidence,
          a.out, a.source_sha, a.ci_run,require_m75=a.require_m75)


if __name__ == "__main__":
    main()
