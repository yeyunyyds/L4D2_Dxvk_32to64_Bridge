#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3: source-exact read-only root vs non-root Host COM inventory.

Import only after the S1 exact original SwapchainReferences accessor stage.
The diagnostic does NOT authorize second 0xfffd, Reset, any COM Release,
S3 binding, Native Draw, or pixel output; do not relax existing verifier.
"""
import argparse
from pathlib import Path
import s1_m105_stage_current_implicit_owned_map_proof as prior

ROOT = prior.audit.ROOT
SOURCE = ROOT / "experiments/ipc-3.0/direct-span/s1_m105_current_implicit_owned_map_proof.h"

# Only append to exact original C53 class from PATCH_BLOB via S1's already
# proven source-lock extraction, preserving all existing production COM calls.
ANCHOR = prior.ACCESSOR
ADD = """  // S3 rejection-only scope fingerprint. No COM getters/AddRef/Release:
  // these are counts of already-owned original Host map entries, not a
  // new authorization to accept next-epoch 0xfffd, Reset, or typed Draw.
  struct M105S3RootFootprint {
    uint64_t total=0, ownerZero=0, ownerTagged=0;
    uint64_t candidatePresent=0, candidateOwnerZero=0;
    uint64_t candidateOwnerTagged=0, extraOwnerZero=0, extraOwnerTagged=0;
  };
  M105S3RootFootprint m105S3RootFootprint(
      uint32_t chainHandle,uint32_t backbufferHandle,
      uint32_t depthHandle) const noexcept {
    M105S3RootFootprint out{};
    for(const auto& item:m_entries) {
      ++out.total;
      const bool candidate=
          item.first==chainHandle || item.first==backbufferHandle ||
          item.first==depthHandle;
      const bool root=item.second.owner==0;
      if(root)++out.ownerZero;
      else ++out.ownerTagged;
      if(candidate) {
        ++out.candidatePresent;
        if(root)++out.candidateOwnerZero;
        else ++out.candidateOwnerTagged;
      } else if(root)++out.extraOwnerZero;
      else ++out.extraOwnerTagged;
    }
    return out;
  }
"""
MARK = "m105S3RootFootprint("


def originals():
    original, s1_staged = prior.original_and_staged()
    if original.count(prior.ANCHOR) != 1 or (
            s1_staged.count(prior.ANCHOR) != 1):
        raise RuntimeError("S3_ROOT_SCOPE_FAIL_CLOSED source-exact S1 accessor not unique")
    if MARK in s1_staged:
        raise RuntimeError("S3_ROOT_SCOPE_FAIL_CLOSED double-stage already applied")
    added = s1_staged.replace(ANCHOR, ANCHOR + ADD, 1)
    if added.count(MARK) != 1 or (
            added.count("m105P0OwnedReferences()") != 1) or (
            added.count("m105OwnsExactRootReference(") != 1) or (
            added.count("object->Release();") != s1_staged.count("object->Release();")):
        raise RuntimeError("S3_ROOT_SCOPE_FAIL_CLOSED reference/owner contract drift")
    return s1_staged, added


def native_fixture(destination):
    before, after = originals()
    if destination.exists():
        raise RuntimeError("S3_ROOT_SCOPE_FAIL_CLOSED fixture path already exists")
    start = after.index("class SwapchainReferences {")
    end = after.index("\n};", start) + len("\n};")
    source = ("#pragma once\n#include <cstdint>\n#include <unordered_map>\n" +
              after[start:end] + "\n")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(source, encoding="utf-8", newline="\n")
    print("S3_M105_SOURCE_EXACT_ROOT_SCOPE_NATIVE_FIXTURE_PASS"
          " original_patch_locked=1 real_owner_map_class=1"
          " read_only=1 no_real_game=1")


def stage_original(destination):
    before, after = originals()
    if not destination.is_file() or (
            destination.read_bytes().replace(b"\r\n", b"\n") !=
            before.encode("utf-8")):
        raise RuntimeError("S3_ROOT_SCOPE_FAIL_CLOSED not exact original S1 staging preimage")
    destination.write_bytes(after.encode("utf-8"))
    print("S3_M105_SOURCE_EXACT_ROOT_SCOPE_POST_S1_STAGED_PASS"
          " original_canonical_untouched=1 read_only=1"
          " no_gate_bypass=1 game=0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    cmd = parser.add_mutually_exclusive_group(required=True)
    cmd.add_argument("--native-fixture", type=Path)
    cmd.add_argument("--stage-map", type=Path)
    args = parser.parse_args()
    if args.native_fixture is not None:
        native_fixture(args.native_fixture)
    else:
        stage_original(args.stage_map)
