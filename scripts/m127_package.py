# SPDX-License-Identifier: MIT
"""Distribute only the two x86 files. Never mix a new Client into the test."""
import hashlib
from pathlib import Path
import struct
import zipfile
import os

def package(root):
    base=root/'l4d2-bridge-v2.0.1-test.2.zip'
    if hashlib.sha256(base.read_bytes()).hexdigest()!='68f7605d255c9e290fcda57cbe0bb1afbcbbcbc4b2d2d8c525ad8c764f6e0599':
        raise ValueError('wrong M126 base')
    with zipfile.ZipFile(base) as z:
        cfg=z.read('bin/.l4d2bridge/bridge.conf')
        for key in [b'client.testX86Server = False',b'forceX64Server = True', b'client.m125Raw = False']:
            if cfg.count(key)!=1: raise ValueError(key)
    files={}
    for name in ['L4D2Bridge32.exe','d3d9vk_x86.dll']:
        b=(root/name).read_bytes()
        off=struct.unpack_from('<I',b,60)[0]
        if b[:2]!=b'MZ' or b[off:off+6]!=b'PE\0\0L\x01' or b[off+24:off+26]!=b'\x0b\x01':
            raise ValueError('not PE32 i386')
        if b'LdbDxvkM105QueryDirectSpanReceiverV2' not in b:
            raise ValueError('no V2')
        if name.endswith('.exe') and not (struct.unpack_from('<H',b,off+22)[0]&32):
            raise ValueError('missing large address support')
        files['bin/.l4d2bridge/'+name]=b
    out=root/'dist'
    out.mkdir(exist_ok=True)
    target=out/'LDB-v2.0.0-M127-Host32-DXVK261.zip'
    with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED) as z:
        for name,b in files.items():z.writestr(name,b)
    with zipfile.ZipFile(target) as z:
        if set(z.namelist())!=set(files) or any(z.read(k)!=v for k,v in files.items()):
            raise ValueError('wrong overlay')
    digest=hashlib.sha256(target.read_bytes()).hexdigest()
    (out/'SHA256SUMS.txt').write_text(f'{digest}  {target.name}\n')
    print('M127_OVERLAY',os.environ.get('GITHUB_SHA'),digest)

if __name__=='__main__':package(Path.cwd())
