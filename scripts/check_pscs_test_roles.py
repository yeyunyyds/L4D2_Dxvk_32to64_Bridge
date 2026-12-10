#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reject silent wrong-architecture builds after a broken MSVC environment switch."""
import struct,sys
from pathlib import Path
OUT=Path(__file__).resolve().parents[1]/"work/ipc-full-native"
ROLES={"client32":(0x14c,0x10b),"host32":(0x14c,0x10b),"host64":(0x8664,0x20b)}
for role in sys.argv[1:]:
    if role not in ROLES:raise ValueError("invalid role: "+role)
    expected,opt=ROLES[role];p=OUT/("transport-"+role+".exe");b=p.read_bytes()
    if len(b)<0x100 or b[:2]!=b"MZ":raise ValueError(f"{role}: bad MZ")
    pe=struct.unpack_from("<I",b,0x3c)[0]
    if pe+26>len(b) or b[pe:pe+4]!=b"PE\0\0":raise ValueError(f"{role}: bad PE")
    machine=struct.unpack_from("<H",b,pe+4)[0];magic=struct.unpack_from("<H",b,pe+24)[0]
    if machine!=expected or magic!=opt:
        raise ValueError(f"{role}: actual PE {machine:#x}/{magic:#x}, expected {expected:#x}/{opt:#x}. MSVC architecture switch failure.")
    print(f"PSCS_PE_ROLE_PASS {role} machine={machine:#x} optional={magic:#x} bytes={len(b)}",flush=True)
