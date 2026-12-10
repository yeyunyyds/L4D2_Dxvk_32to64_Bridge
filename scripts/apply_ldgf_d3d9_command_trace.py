# SPDX-License-Identifier: MIT
"""Research-only, reversible observer overlay for the EXACT pinned Bridge.

Apply AFTER scripts/prepare_bridge.py. This never writes a release binary,
changes IPC, installs hooks, or references game engine implementation.
The observable events are x86 Client-side D3D9 method ATTEMPTS only.
"""
from __future__ import annotations
import argparse
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
UPSTREAM = "9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
RELATIVE = pathlib.Path("bridge/src/client/d3d9_device.cpp")
SWAPCHAIN_RELATIVE = pathlib.Path("bridge/src/client/d3d9_swapchain.cpp")
SWAPCHAIN_ANCHOR = '#include "d3d9_swapchain.h"\n'
SWAPCHAIN_PUBLISH = '    ClientMessage c(Commands::IDirect3DSwapChain9_Present, getId());\n'
SWAPCHAIN_FINISH = '    if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }\n'
SWAPCHAIN_WIRE = ('    const auto ldgfWireUid = static_cast<uint32_t>(c.get_uid());\n'
                  + SWAPCHAIN_FINISH
                  + '    ldgf_d3d9_trace::observePublishedPresent(ldgfWireUid, getId());\n')
CORE_NAME = "ldgf_command_trace_core.h"
ADAPTER_NAME = "ldgf_d3d9_command_trace.h"
HEADER = '#include "ldgf_d3d9_command_trace.h"\n'
INCLUDE_ANCHOR = '#include "host_extension_client.h"\n'
GUARD = '  if (!gbBridgeRunning.load(std::memory_order_acquire)) { return D3DERR_DEVICELOST; }\n'
# Every target must have a matching healthy-Bridge guard. Record only
# API attempts; do not emit false world-render/HUD/gpu completion phases.
HOOKS = {
    "BeginScene": ("Begin", ""),
    "EndScene": ("End", ""),
    "SetRenderTarget": ("SetRenderTarget0", "if (RenderTargetIndex == 0) "),
    "SetDepthStencilSurface": ("SetDepthStencil", ""),
    "DrawPrimitive": ("Draw", ""),
    "DrawIndexedPrimitive": ("DrawIndexed", ""),
    "DrawPrimitiveUP": ("Draw", ""),
    "DrawIndexedPrimitiveUP": ("DrawIndexed", ""),
    "Clear": ("Clear", ""),
    "Reset": ("Reset", ""),
    "ResetEx": ("Reset", ""),
}
PATTERN = (r"(HRESULT Direct3DDevice9Ex_LSS<EnableSync>::{method}"
           r"\([^\n]*\)(?: try)? \{{\n"
           r"  if \(!gbBridgeRunning\.load\(std::memory_order_acquire\)\)"
           r" \{{ return D3DERR_DEVICELOST; \}}\n)")


def injection(op: str, prefix: str) -> str:
    return ("  " + prefix + "ldgf_d3d9_trace::observe("
            "ldgf_command_trace::Op::" + op + ");\n")


def anchors(content: str):
    for method in HOOKS:
        rx = re.compile(PATTERN.format(method=method))
        matches = list(rx.finditer(content))
        if len(matches) != 1:
            raise ValueError(f"Expected precisely one healthy D3D9 {method} guard, got {len(matches)}")
        yield method, rx, matches[0]


def instrument(content: str) -> str:
    if HEADER in content:
        # We refuse to double-instrument, including partial old overlays.
        verify_instrumented(content)
        return content
    if content.count(INCLUDE_ANCHOR) != 1:
        raise ValueError("Expected pinned Bridge Client extension header exactly once")
    out = content.replace(INCLUDE_ANCHOR, INCLUDE_ANCHOR + HEADER)
    for method, (op, prefix) in HOOKS.items():
        rx = re.compile(PATTERN.format(method=method))
        matches = list(rx.finditer(out))
        if len(matches) != 1:
            raise ValueError(f"Missing/drifted pinned D3D9 method: {method}")
        match = matches[0]
        after = match.end()
        out = out[:after] + injection(op, prefix) + out[after:]
    verify_instrumented(out)
    return out


def verify_instrumented(content: str) -> None:
    if content.count(HEADER) != 1:
        raise ValueError("Missing/duplicated observer include")
    for method, rx, _ in anchors(content):
        op, prefix = HOOKS[method]
        m = rx.search(content)
        if content[m.end():m.end()+len(injection(op, prefix))] != injection(op, prefix):
            raise ValueError(f"Partial or relocated observer method: {method}")


def remove_instrumentation(content: str) -> str:
    verify_instrumented(content)
    out = content.replace(HEADER, "", 1)
    for method, (op, prefix) in HOOKS.items():
        rx = re.compile(PATTERN.format(method=method))
        m = rx.search(out)
        if not m:
            raise ValueError(f"Missing observer origin method: {method}")
        after = m.end()
        call = injection(op, prefix)
        if out[after:after+len(call)] != call:
            raise ValueError(f"Observer removal refused unexpected code: {method}")
        out = out[:after] + out[after+len(call):]
    return out


def instrument_swapchain(content: str) -> str:
    if HEADER in content:
        verify_swapchain(content)
        return content
    if content.count(SWAPCHAIN_ANCHOR) != 1 or content.count(SWAPCHAIN_PUBLISH) != 1:
        raise ValueError("Unrecognized pinned swapchain Present source")
    if content.count(SWAPCHAIN_FINISH) != 1:
        raise ValueError("Missing unique published Present finish site")
    updated = content.replace(SWAPCHAIN_ANCHOR, SWAPCHAIN_ANCHOR + HEADER)
    updated = updated.replace(SWAPCHAIN_FINISH, SWAPCHAIN_WIRE, 1)
    verify_swapchain(updated)
    return updated


def verify_swapchain(content: str) -> None:
    if content.count(HEADER) != 1 or content.count(SWAPCHAIN_PUBLISH) != 1:
        raise ValueError("Missing/duplicated swapchain observer include or command")
    if content.count(SWAPCHAIN_WIRE) != 1:
        raise ValueError("Missing/duplicated published Present UID observation")
    if content.count(SWAPCHAIN_FINISH) != 1:
        raise ValueError("Unexpected swapchain publish path")


def remove_swapchain(content: str) -> str:
    verify_swapchain(content)
    return content.replace(HEADER, "", 1).replace(SWAPCHAIN_WIRE, SWAPCHAIN_FINISH, 1)


def _git(source: pathlib.Path, *args):
    return subprocess.run(["git", "-C", str(source), *args],
                          capture_output=True, text=True)


def _write_lf(path: pathlib.Path, text: str) -> None:
    # The pinned upstream checkout explicitly sets core.autocrlf=false.
    # Python's default Windows newline translation would rewrite the entire
    # 1MB-patched D3D9 source to CRLF and break git-apply reversibility.
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def apply(source: pathlib.Path, *, check: bool = False, remove: bool = False) -> str:
    source = source.resolve()
    if _git(source, "rev-parse", "HEAD").stdout.strip() != UPSTREAM:
        raise ValueError("Refused: checkout is not the exact pinned upstream Bridge commit")
    path = source / RELATIVE
    swap_path = source / SWAPCHAIN_RELATIVE
    if not path.is_file() or not swap_path.is_file():
        raise ValueError("Missing pinned D3D9 Client source or swapchain")
    raw = path.read_text(encoding="utf-8")
    raw_swap = swap_path.read_text(encoding="utf-8")
    dest = path.parent
    core = ROOT / "plugins/host" / CORE_NAME
    adapter = ROOT / "plugins/host" / ADAPTER_NAME
    originals = ((dest / CORE_NAME, core.read_bytes()),
                 (dest / ADAPTER_NAME, adapter.read_bytes()))
    already = HEADER in raw
    if already != (HEADER in raw_swap):
        raise ValueError("Partial Client/swapchain instrumentation")
    if already:
        verify_instrumented(raw)
        verify_swapchain(raw_swap)
        for filename, content in originals:
            if not filename.is_file() or filename.read_bytes() != content:
                raise ValueError(f"Partial or drifted observer: {filename.name}")
    elif not remove:
        # A preexisting, fully applied base patch is the only supported
        # integration point. We never patch arbitrary game/D3D9 DLL source.
        base = ROOT / "patches/l4d2-bridge.patch"
        if _git(source, "apply", "--reverse", "--check", str(base)).returncode:
            raise ValueError("Refused: original pinned Bridge patch is not applied intact")
        for filename, _ in originals:
            if filename.exists():
                raise ValueError(f"Refused preexisting unexpected observer file: {filename}")
    if remove:
        if not already:
            return "already removed"
        updated = remove_instrumentation(raw)
        updated_swap = remove_swapchain(raw_swap)
        if not check:
            _write_lf(path, updated)
            _write_lf(swap_path, updated_swap)
            for filename, _ in originals:
                filename.unlink()
        return "removed" if not check else "would remove"
    if already:
        return "already applied"
    updated = instrument(raw)
    updated_swap = instrument_swapchain(raw_swap)
    if not check:
        for filename, contents in originals:
            filename.write_bytes(contents)
        _write_lf(path, updated)
        _write_lf(swap_path, updated_swap)
    return "applied" if not check else "would apply"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=pathlib.Path,
                        default=ROOT / ".deps/dxvk-remix")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--remove", action="store_true")
    a = parser.parse_args()
    try:
        print(apply(a.source, check=a.check, remove=a.remove))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"LDGF D3D9 observer refused: {exc}\n")


if __name__ == "__main__":
    main()
