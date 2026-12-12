#!/usr/bin/env python3
"""Build complete offline S3 M95 handoff ZIP; no game DLL/EXE or runtime patches."""
from __future__ import annotations
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "s3_m95_handoff.py"
INDEX = ROOT / "docs" / "IPC-3.0-S3-M95-FROZEN-M91-INDEX.json"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def package(out):
    spec = importlib.util.spec_from_file_location("s3_m95_handoff", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.build(json.loads(INDEX.read_text(encoding="utf-8")))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp) / "measurement" / "s3_m95"
        base.mkdir(parents=True)
        shutil.copy2(SCRIPT, base / "run.py")
        shutil.copy2(INDEX, base / "frozen-s4-m91-index.json")
        (base / "S3-M95-ATTRIBUTION.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (base / "S3-M95-ONE-PAGE.md").write_text(
            module.markdown(result), encoding="utf-8")
        (base / "README.md").write_text(
            "# S3 M95: official DXVK 2.6.1 offline evidence handoff\n\n"
            "This is NOT a playable game package; there are NO DLL/EXE, ABI or runtime changes.\n"
            "Data are transcribed from M-reviewed #53 real-game logs by S4's frozen M91 index; "
            "the original raw ZIP was NOT independently re-read by S3.\n\n"
            "From this folder run:\n"
            "python run.py --index frozen-s4-m91-index.json --out-json fresh.json --out-md fresh.md\n"
            "No absent DXVK Host/GPU timing may be represented as zero. "
            "Do not infer typed v4 from M75 Direct. The M90 A control is unavailable. "
            "Use existing M/S4 unified future capture for physical P99 and paired noise calibration. "
            "For integration, copy the entire measurement/s3_m95/ folder into M96 measurement-only ZIP; "
            "keep frozen M90 binaries and configuration unchanged.\n",
            encoding="utf-8")
        manifest = {
            "schema": "ldb.s3.m95.offline-drop-in-manifest.v1",
            "source_level": result["confidence"],
            "files": {}
        }
        for file in sorted(base.iterdir()):
            if file.name == "SHA256-MANIFEST.json":
                continue
            manifest["files"][file.name] = sha(file.read_bytes())
        (base / "SHA256-MANIFEST.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(base.iterdir()):
                z.write(path, arcname="measurement/s3_m95/" + path.name)
    return out


def verify(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        prefix = "measurement/s3_m95/"
        if len(names) != 6 or len(names) != len(set(names)):
            raise ValueError("unexpected package members")
        if any(not n.startswith(prefix) or n.lower().endswith((".exe", ".dll", ".pdb", ".lib"))
               for n in names):
            raise ValueError("binary or escaped member")
        manifest = json.loads(z.read(prefix + "SHA256-MANIFEST.json"))
        files = manifest["files"]
        if set(prefix + k for k in files) != set(names) - {prefix + "SHA256-MANIFEST.json"}:
            raise ValueError("missing/unlisted file")
        for name, digest in files.items():
            if sha(z.read(prefix + name)) != digest:
                raise ValueError("tampered " + name)
        if json.loads(z.read(prefix + "S3-M95-ATTRIBUTION.json"))["comparison"]["p99_improvement"] is not None:
            raise ValueError("invented measured performance")
    return True


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("build", "verify"):
        raise SystemExit("usage: python scripts/s3_m95_package.py build|verify path.zip")
    if sys.argv[1] == "build":
        target = package(sys.argv[2])
        verify(target)
        print("S3_M95_OFFLINE_DROPIN_READY", target.name, sha(target.read_bytes()))
    else:
        verify(sys.argv[2])
        print("S3_M95_OFFLINE_DROPIN_VERIFY_PASS")


if __name__ == "__main__":
    main()
