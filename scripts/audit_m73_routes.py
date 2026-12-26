#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M73: strict Host-side route audit of an 8-Draw real Bridge run.

This audits *Host handler/receiver receipts*, not a guess based on pixel
parity. It cannot estimate game-wide direct-path coverage from this synthetic
eight-cycle workload.
"""
import re

KINDS = ("DRAW", "INDEXED_DRAW", "DRAW_UP", "INDEXED_DRAW_UP")


def analyze(host_log: str, *, direct_expected: bool) -> dict:
    """Prove exactly one exclusive execution route per test Draw and Reset half."""
    counts = {}
    for phase in ("PRE", "POST"):
        direct = host_log.count(
            f"M73_DIRECT_ROUTE_{phase}_RESET_RESOURCE_DRAW_ACCEPTED")
        by_kind = {
            kind: len(re.findall(
                rf"M73_SCALAR_ROUTE_{phase}_RESET_{kind}(?![A-Z_])", host_log))
            for kind in KINDS
        }
        scalar = sum(by_kind.values())
        counts[phase.lower()] = {
            "direct_v3_resource_draws": direct,
            "scalar_draw_handlers": scalar,
            "scalar_by_kind": by_kind,
            "total": direct + scalar,
        }
        if direct_expected:
            if (direct, scalar) != (4, 0):
                raise RuntimeError(
                    f"M73 {phase} reset: expected 4 direct, 0 scalar "
                    f"but saw {direct} direct and {scalar} scalar Draw handlers")
        elif (direct, scalar) != (0, 4):
            raise RuntimeError(
                f"M73 {phase} reset: expected 0 direct, 4 scalar "
                f"but saw {direct} direct and {scalar} scalar Draw handlers")
        # Indexed and non-indexed are both exercised twice per Reset half
        # in baseline modes. Native receiver payload coverage is confirmed
        # by the matching C54/C55 and actual pixel tests separately.
        if not direct_expected and (
            by_kind["DRAW"] != 2 or by_kind["INDEXED_DRAW"] != 2 or
            by_kind["DRAW_UP"] or by_kind["INDEXED_DRAW_UP"]
        ):
            raise RuntimeError(f"M73 {phase} scalar opcode mix drift: {by_kind}")
    return {
        "scope": "exactly eight synthetic resource-bound Draws / one real Reset",
        "expected_route": "direct-v3" if direct_expected else "scalar-host",
        "pre_reset": counts["pre"],
        "post_reset": counts["post"],
        "direct_share_of_synthetic_draws": 1.0 if direct_expected else 0.0,
        "game_fps_claim": False,
    }


if __name__ == "__main__":
    # Portable pure-Python negative controls, no Bridge or SDK dependency.
    lines = []
    for p in ("PRE", "POST"):
        for _ in range(2):
            lines += [f"M73_SCALAR_ROUTE_{p}_RESET_DRAW",
                      f"M73_SCALAR_ROUTE_{p}_RESET_INDEXED_DRAW"]
    scalar = "\n".join(lines)
    assert analyze(scalar, direct_expected=False)["pre_reset"]["total"] == 4
    try:
        analyze(scalar, direct_expected=True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("M73 failed to reject scalar fallback")

    direct = "\n".join(
        f"M73_DIRECT_ROUTE_{p}_RESET_RESOURCE_DRAW_ACCEPTED"
        for p in ("PRE", "POST") for _ in range(4))
    assert analyze(direct, direct_expected=True)["post_reset"]["total"] == 4
    try:
        analyze(direct + "\nM73_SCALAR_ROUTE_POST_RESET_DRAW",
                direct_expected=True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("M73 failed to reject double execution")
    print("M73_HOST_EXCLUSIVE_DRAW_ROUTE_PARSER_NEGATIVE_CONTROLS_PASS")
