# SPDX-License-Identifier: MIT
"""Run real PE32 writer and PE32+ reader in isolated named mappings.

Never loads d3d9.dll, LDB, DXVK, or NVIDIA IPC. Independent byte oracle.
"""
from pathlib import Path
import argparse
import re
import secrets
import struct
import subprocess
import uuid
import json

COUNT = 80
CAPACITY = 16384
MASK = (1 << 64) - 1

def require(ok, reason):
    if not ok:
        raise AssertionError(reason)

def machine(path, expected):
    with path.open("rb") as f:
        head = f.read(64)
        require(head[:2] == b"MZ", "DOS signature")
        f.seek(struct.unpack_from("<I", head, 60)[0])
        pe = f.read(26)
    require(pe[:4] == b"PE\0\0", "PE signature")
    require((struct.unpack_from("<H", pe, 4)[0],
             struct.unpack_from("<H", pe, 24)[0]) == expected, "PE role mismatch")

def oracle():
    end = wraps = count_bytes = 0
    digest = 14695981039346656037
    for seq in range(1, COUNT + 1):
        p = bytearray(struct.pack("<III", 319, seq, seq * 13))
        sizes = (9001 + (seq % 5) * 701, 0 if seq % 7 == 0 else 4103 + (seq % 11) * 107)
        for field, size in enumerate(sizes):
            if field:
                p += struct.pack("<I", seq ^ 0xa55a)
            p += struct.pack("<I", size)
            p += bytes((seq*17+field*53+i*31+(i>>4)) & 255 for i in range(size))
            p += bytes((-size) % 4)
        require(len(p) % 4 == 0, "oracle alignment")
        words = len(p) // 4
        off = end % CAPACITY
        if off + words >= CAPACITY:
            end += CAPACITY - off
            wraps += 1
        end += words
        count_bytes += len(p)
        for b in p:
            digest = ((digest ^ b) * 1099511628211) & MASK
    return dict(frames=COUNT, bytes=count_bytes, digest=digest, wraps=wraps, end=end)

def parse(log, marker):
    lines = [line for line in log.splitlines() if line.startswith(marker + " ")]
    require(len(lines) == 1, f"missing/duplicate {marker}: {log}")
    return {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", lines[0])}

def run_pair(writer, reader, mode, expected):
    name = "Local\\IPC1-F07-" + uuid.uuid4().hex
    gen = secrets.randbits(62) + 1
    processes = []
    try:
        for path, role in ((writer, "writer"), (reader, "reader")):
            processes.append(subprocess.Popen([str(path), role, name, str(gen), mode],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
        wlog = processes[0].communicate(timeout=30)[0]
        rlog = processes[1].communicate(timeout=30)[0]
        rc = tuple(p.returncode for p in processes)
    finally:
        for p in processes:
            if p.poll() is None:
                p.kill()
                p.communicate()
    print(f"IPC1_F07_PAIR mode={mode} rc={rc}\n{wlog.rstrip()}\n{rlog.rstrip()}", flush=True)
    if mode in ("healthy", "delayed"):
        require(rc == (0, 0), f"{mode} process failure")
        w = parse(wlog, "F07_WRITER_PASS")
        r = parse(rlog, "F07_READER_PASS")
        for result, bits in ((w, 32), (r, 64)):
            require(result["bits"] == bits and result["gen"] == gen, "identity mismatch")
            require(all(result[k] == v for k, v in expected.items()), "independent bytes/geometry mismatch")
        require(w["wraps"] >= 10, "insufficient ring wraps")
        if mode == "delayed":
            require(w["waits"] > 0, "no actual backpressure observed")
        return {"mode": mode, "writer": w, "reader": r, "status": "pass"}
    if mode in ("malformed", "corrupt"):
        reader_code = 28 if mode == "malformed" else 27
        reader_marker = "F07_READER_BAD_PAYLOAD" if mode == "malformed" else "F07_READER_BAD_DIGEST"
        require(rc == (15, reader_code), "bad frame not rejected by both roles")
        w = parse(wlog, "F07_WRITER_BAD_FRAME_REJECTED")
        r = parse(rlog, reader_marker)
        for result, bits in ((w, 32), (r, 64)):
            require(result == dict(published=1, consumed=0, bits=bits), "bad frame was credited")
        return {"mode": mode, "status": "expected_negative", "writer": w, "reader": r}
    require(mode == "stall" and rc == (14, 22), "bounded credit stall not closed")
    w = parse(wlog, "F07_WRITER_CREDIT_TIMEOUT")
    r = parse(rlog, "F07_READER_STALL_CLOSED")
    require(w["bits"] == 32 and r["bits"] == 64, "stall role mismatch")
    require(w["published"] == r["published"] and 0 < w["published"] < COUNT
            and w["consumed"] == r["consumed"] == 0, "stall credit escaped")
    return {"mode": mode, "status": "expected_negative", "writer": w, "reader": r}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--writer", required=True, type=Path)
    p.add_argument("--reader", required=True, type=Path)
    p.add_argument("--receipt", required=True, type=Path)
    a = p.parse_args()
    w, r = a.writer.resolve(), a.reader.resolve()
    machine(w, (0x14c, 0x10b))
    machine(r, (0x8664, 0x20b))
    expected = oracle()
    results = [run_pair(w, r, mode, expected)
               for mode in ("healthy", "delayed", "malformed", "corrupt", "stall")]
    receipt = {"profile": "F07LAB02", "actual_mixed_bitness_processes": True,
               "independent_byte_oracle": expected, "scenarios": results,
               "original_ipc_runtime": False, "d3d9_runtime": False, "player_ready": False}
    a.receipt.parent.mkdir(parents=True, exist_ok=True)
    a.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print("IPC1_F07_MIXED_BITNESS_LAB_PASS positive=2 negative=3 "+
          "frames_per_positive="+str(expected["frames"])+" words_ring="+str(CAPACITY)+
          " wraps="+str(expected["wraps"])+" independent_bytes="+str(expected["bytes"])+
          " original_transport_modified=0 actual_ldb=0 player_ready=0")

if __name__ == "__main__":
    main()
