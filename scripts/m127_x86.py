# SPDX-License-Identifier: MIT
"""Apply to the disposable Win32 build tree only, after M126 staging."""
from pathlib import Path
import sys

# These descriptors never enter the shared FIFO. Keep assertions for both peers.
ABI = {
    'm103_dxvk_receiver.h': [('Registry',32,20),('Receiver',32,28)],
    'm105_dxvk_uid_v2.h': [('RegistryV2',80,52),('ReceiverV2',32,28)],
    'c51_bridge_receiver.h': [('ResourceRef',16,12)],
    'c61_bridge_receiver_contract.h': [('ResourceRef',16,12)],
    's1_v5_shader_receiver.h': [('ResourceRef',16,12)],
    'c62_upload_receiver.h': [('Update',40,28)],
}

def local_abi(root,probe=False):
    for file, layouts in ABI.items():
        p=root/file
        if probe and file not in ('m103_dxvk_receiver.h','m105_dxvk_uid_v2.h'):
            continue
        if not p.exists() and file not in list(ABI)[:3]:
            continue
        s=p.read_text(encoding='utf8')
        for name,old,new in layouts:
            key=f'sizeof({name})=={old}'
            if s.count(key)!=1: raise ValueError((p,key))
            s=s.replace(key,f'sizeof({name})=={new}')
        p.write_text('#if !defined(_M_IX86) || defined(_WIN64)\n#error M127 requires Win32 x86\n#endif\n'+s.replace('x64','x86'),encoding='utf8')

def host(src):
    ipc=src/'util/ipc_full'
    local_abi(ipc)
    for p in [*ipc.glob('m10*.h'),*list((src/'server').glob('*.cpp')), *list((src/'server').glob('*.h'))]:
        s=p.read_text(encoding='utf8')
        out=s.replace('#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK)',
                      '#if defined(_M_IX86) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK)')
        if p.parent==ipc:
            out=out.replace('#if !defined(_WIN64)\n#error','#if !defined(_M_IX86)\n#error')
        if out!=s:p.write_text(out,encoding='utf8')
    if 'defined(_M_IX86) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK)' not in (src/'server/main.cpp').read_text(encoding='utf8'):
        raise ValueError('missing M105 Host path')

if __name__=='__main__':
    {'host':host,'dxvk':local_abi}[sys.argv[1]](Path(sys.argv[2]))
