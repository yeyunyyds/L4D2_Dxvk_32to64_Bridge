#!/usr/bin/env python3
"""S3 M95 frozen M91 issue-index -> one-page downstream attribution (offline).

No runtime instrumentation, FPS extrapolation, or Host/DXVK benchmark claims.
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path

SCHEMA = "ldb.s3.m95.downstream-attribution.v1"
INDEX_SCHEMA = "ldb.s4.m91.observation-index.v1"
EXPECTED_SOURCE = "e4bcac9a1332ec934f7ff097098ecfc5834be223"


class FailClosed(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise FailClosed("S3_M95_FAIL_CLOSED: " + reason)


def uint(x, field):
    require(type(x) is int and x >= 0, "invalid " + field)
    return x


def check(index):
    require(type(index) is dict and index.get("schema") == INDEX_SCHEMA,
            "wrong S4 source schema")
    origin = index.get("s3_snapshot_provenance")
    require(type(origin) is dict
            and origin.get("source_blob_sha") == EXPECTED_SOURCE
            and origin.get("source_branch") == "research/ipc3-s4-evidence-harness",
            "S4 source identity not pinned")
    rows = index.get("observations")
    require(type(rows) is list and len(rows) == 2, "expected frozen C/v5 pair only")
    require(index.get("extra_original_data_available_to_S4") is False,
            "source evidence level changed")
    by_variant = {}
    sessions = set()
    for o in rows:
        require(type(o) is dict, "bad observation")
        v = o.get("variant")
        require(v in ("C", "C+Shader-v5") and v not in by_variant,
                "wrong/duplicate variant")
        require(o.get("profile") == "C"
                and o.get("shader_v5") is (v == "C+Shader-v5"),
                "configuration mismatch")
        require(o.get("m84_s3") is False and o.get("m85_typed") is False,
                "timed observer mode mismatched")
        require(o.get("actual_presented_csv") is None,
                "new displayed data requires fresh independent revalidation")
        require(o.get("original_host_sha256") is None
                and o.get("original_zip_sha256") is None,
                "raw provenance changed")
        s = o.get("session_id")
        require(type(s) is str and bool(s) and s not in sessions,
                "missing/duplicate session")
        sessions.add(s)
        require(type(o.get("build_id")) is str and bool(o["build_id"]),
                "missing build")
        for k in ("host_pid", "client_pid"):
            require(uint(o.get(k), k) > 0, "missing PID")
        require(uint(o.get("m74_hot_lines"), "M74") == 0,
                "per-Draw text hotlogging present")
        m75 = o.get("m75")
        require(type(m75) is dict, "missing M75")
        for k in ("direct", "native_scalar", "generic_scalar",
                  "executed_draws", "duplicate_uid_count", "reset_count"):
            uint(m75.get(k), "M75." + k)
        require(m75["direct"] + m75["native_scalar"]
                + m75["generic_scalar"] == m75["executed_draws"],
                "inconsistent executed Draw accounting")
        require(m75["duplicate_uid_count"] == 0, "duplicate UID present")
        require(m75["reset_count"] == 1, "different lifecycle coverage")
        require(type(o.get("source_url")) is str
                and "/issues/53#issuecomment-" in o["source_url"],
                "missing original M review citation")
        fps = o.get("fps_approx")
        require(type(fps) is dict, "missing approximate observations")
        for key in ("empty", "off", "on"):
            require(type(fps.get(key)) in (int, float)
                    and math.isfinite(fps[key]) and fps[key] > 0,
                    "invalid approximate fps")
        m80 = o.get("m80_v5")
        if v == "C":
            require(m80 is None, "v5 data on v4-only mode")
        else:
            require(type(m80) is dict, "missing original M80")
            for key in ("batches", "constant_records", "direct_draws"):
                uint(m80.get(key), "M80." + key)
            require(0 < m80["direct_draws"] <= m75["direct"],
                    "M80 v5 exceeds total Direct")
        by_variant[v] = o
    require(len({o["build_id"] for o in rows}) == 1, "two build identities")
    ref = index.get("reference")
    require(type(ref) is dict and ref.get("variant") == "A"
            and ref.get("session_id") is None, "historical A was relabeled")
    return by_variant


def build(index):
    d = check(index)
    c, v = d["C"], d["C+Shader-v5"]
    def session(o):
        m = o["m75"]
        return {
            "variant": o["variant"], "build_id": o["build_id"],
            "session_id": o["session_id"], "host_pid": o["host_pid"],
            "client_pid": o["client_pid"], "source_url": o["source_url"],
            "source_level": "M original log summary transcribed by S4, not re-read by S3",
            "approximate_fps_reference_only": o["fps_approx"],
            "host_draw_routes": {k: m[k] for k in
               ("direct", "generic_scalar", "native_scalar", "executed_draws")},
            "m80_shader_v5_confirmed_direct": (
                o["m80_v5"]["direct_draws"] if o["m80_v5"] else None),
            "direct_subtype_unattributed": (
                m["direct"] - o["m80_v5"]["direct_draws"]
                if o["m80_v5"] else m["direct"]),
            "executed_texture_v4_typed_count": None,
            "completed_c63_v5_batches_from_index": None,
            "host_replay_thread_cpu_ms": None,
            "host_resource_resolve_thread_cpu_ms": None,
            "dxvk_upload_staging_cpu_ms": None,
            "swvp_bound_up_bytes": None,
            "original_dxvk_fence_wait_ms": None,
            "gpu_execution_completion_ms": None,
            "physically_displayed_p99_ms": None,
            "long_frames_over_50ms_per_min": None,
            "actual_device_behavior_flags": None,
            "m74_per_draw_lines": o["m74_hot_lines"],
            "m85_typed": False, "m84_stage_up_observer": False
        }
    missing = [
        {
            "priority": "P0", "owner": "M+S4",
            "field": "same-source M90 A and C+v5 (optional C) Host session and exact build/DXVK identity",
            "why": "historical A is a different build; no controlled A baseline",
            "capture": "reuse M/S4 single matched field package; no S3 installation"
        },
        {
            "priority": "P0", "owner": "S4",
            "field": "actual physical displayed-frame times + sample loss + scene boundaries",
            "why": "Present call count and approximate FPS do not establish P99/50ms stalls",
            "capture": "reuse existing PresentMon exporter; A/A first, then balanced paired scenes"
        },
        {
            "priority": "P1", "owner": "M",
            "field": "one-time actual CreateDevice BehaviorFlags and typed executed route evidence",
            "why": "SWVP UP-copy path and v4/v5 receipt cannot be inferred from M75 Direct alone",
            "capture": "existing quiescent metadata or separate bounded diagnostic; NOT timed hotlog"
        },
        {
            "priority": "CONDITIONAL", "owner": "M+S3+S4",
            "field": "nested Host CPU replay/preflight; S3 V8/V9 staging/UP/fence QPC; GPU completion",
            "why": "none exists in M90 timed logs; do not sum overlapping wall-clock regions",
            "capture": "only if paired presented P99 points downstream; separate observer A/A first"
        }
    ]
    return {
        "schema": SCHEMA,
        "confidence": "evidence-source matrix; NOT new original logs or real performance proof",
        "s4_source_blob_sha": EXPECTED_SOURCE,
        "official_dxvk_base": "v2.6.1 (project baseline, not independent loaded-DLL verification here)",
        "sessions": [session(c), session(v)],
        "comparison": {
            "same_host_build": True,
            "same_workload_qualified": False,
            "historical_A_is_same_M90_build": False,
            "physical_presented_frame_provenance": None,
            "p99_improvement": None,
            "c_vs_v5_fps_causal_gain": None,
            "verdict": "INSUFFICIENT_EVIDENCE",
            "warning": "v5 direct remainder is UNATTRIBUTED; it is not proven v4."
        },
        "minimal_missing_observations": missing,
        "constraints": [
            "C63 completed batches=0 reported separately in M #53 only; not in this S4 index; absent here is null, never zero.",
            "M84 OFF in both timed sessions: no DXVK staging, UP copy or fence time can be extracted.",
            "CPU nested times and GPU completion never summed across overlapping intervals.",
            "M90 frozen; M89/M93/M94 not promoted; no new game package or hot-path diagnostics."
        ]
    }


def markdown(result):
    rows = result["sessions"]
    def fmt(s, key):
        x = s[key]
        return str(x) if x is not None else "null"
    lines = [
        "# S3 M95 — 一页 Host / DXVK / GPU 性能归因",
        "",
        "来源：M 对原始游戏日志的 #53 记录 → S4 M91 固定索引 → S3 只读生成。"
        " **不是 S3 重新读取原始 ZIP，也不是受控性能结果。**",
        "",
        "| 层级 / 证据 | M90 C | M90 C+Shader-v5 | 可得结论 |",
        "|---|---:|---:|---|",
        f"| 原始 Host Direct Draw | {rows[0]['host_draw_routes']['direct']:,} | {rows[1]['host_draw_routes']['direct']:,} | 有真实 Direct，非所有调用总量 |",
        f"| M80 已明确 v5 Draw | null | {rows[1]['m80_shader_v5_confirmed_direct']:,} | v5 命中；其余 {rows[1]['direct_subtype_unattributed']:,} 个 Direct 子类型未知 |",
        "| C63 完成 Upload-v5 批次 | null | null | #53 另报告两会话均为 0，索引未覆盖此计数；不等于其它上传为零 |",
        "| Host replay / preflight CPU | null | null | 无嵌套 CPU 计时 |",
        "| DXVK staging / SWVP UP / fence wait | null | null | M84 OFF，不能据此排除成本 |",
        "| GPU 执行 / 同步完成 | null | null | 无实际 GPU 时序 |",
        "| 显示帧 P99 / 每分钟 >50ms | null | null | 无真实呈现序列；体感 FPS 不能代替 |",
        "| 原 M74 逐 Draw 文本日志 | 0 | 0 | 已证实移除高频日志干扰 |",
        "",
        "## M/S4 最小补采（统一一包，不额外要求用户单测）",
        ""
    ]
    for x in result["minimal_missing_observations"]:
        lines.append(f"- **{x['priority']} · {x['owner']}**：{x['field']}。{x['capture']}。")
    lines += [
        "", "**判定：证据不足，暂停 S3 下游微优化。**",
        "先用同构建 A/A、A/C+v5（必要时 C）及真实物理显示帧找长帧；"
        "若指向 Host 或 DXVK，再分开诊断 CPU、UP、staging 与 GPU 等待，"
        "不将嵌套墙钟时间相加，不把未知计数当零。",
        "",
        "参见 [中枢调度](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7650955238) 与 "
        "[M90 原始实机报告](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/53)。",
        ""
    ]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", required=True, type=Path)
    p.add_argument("--out-json", type=Path, required=True)
    p.add_argument("--out-md", type=Path, required=True)
    args = p.parse_args()
    try:
        report = build(json.loads(args.index.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        p.exit(2, str(exc) + "\n")
    args.out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    args.out_md.write_text(markdown(report), encoding="utf-8")

if __name__ == "__main__":
    main()
