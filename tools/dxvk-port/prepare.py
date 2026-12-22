# SPDX-License-Identifier: MIT
"""Prepare a disposable DXVK worktree for the RC2 receiver. No bridge builds."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

PINS = {
    "v2.3.1": "037d0fa1ad093065b18dad968d5898cbcd143e0e",
    "v2.6.1": "2b1a284f8453baa2bd193709b67e5183074c74ba",
    "v3.2.1": "83247ae03db742faee609d31619a86dcdbfe0a3e"
}
S1 = "ce8da1f35bc0b606bb85de0743aa9414d4783a4c"
RC2 = "cf7129bcd100a8e23d735cee36085c36d07d4bf7"
COMMANDS = "137ac46e3292159a591b70a2bb1468ae79a53992cc8ceab5af7310ef379ade55"


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def adapt(root, version):
    def edit(name, old, new, count):
        p = root / 'scripts' / name
        s = p.read_text(encoding='utf8')
        if s.count(old) != count:
            raise ValueError(f'{name} unexpected match count for {old}')
        p.write_text(s.replace(old, new), encoding='utf8')

    if version == 'v2.6.1':
        return
    for stage in ('c45', 'c48', 'm103_direct_span'):
        edit(f's1_261_{stage}.py', PINS['v2.6.1'], PINS[version], 1)
    if version == 'v2.3.1':
        edit('s1_261_c48.py', 'template<bool AllowFlush = true, typename Cmd>',
             'DxvkCsChunkRef AllocCsChunk() {', 2)
        return
    if version != 'v3.2.1':
        raise ValueError(version)
    edit('s1_261_c45.py', 'bool extended = m_parent->IsExtended()',
         'if (riid == __uuidof(IUnknown)', 2)
    edit('s1_261_shader_v5.py', 'DxsoProgramTypes::', 'D3D9ShaderType::', 3)
    edit('m107_device.inc', 'DxsoProgramTypes::', 'D3D9ShaderType::', 8)
    # Storage assignment moved out of the header in 3.2.1.
    name = 's1_261_m79_oom_guard.py'
    edit(name, '      "dxvk_buffer.h":transform_buffer_header,', '', 1)
    edit(name, 'def transform_buffer_cpp(src):', r'''def transform_buffer_cpp(src):
    marker = "    Rc<DxvkResourceAllocation> old = std::move(m_storage);"
    src = once(src, marker, """    if (unlikely(ldb_m79::consumeBuffer()))
      slice = nullptr;
    if (unlikely(!slice))
      throw DxvkError("LDB M79: Buffer allocation failed");
""" + marker)
    src = once(src, '#include "dxvk_buffer.h"', '#include "../util/util_error.h"\n#include "dxvk_buffer.h"')''', 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', choices=PINS)
    for name in ('dxvk', 's1', 'rc2', 'commands', 'output'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    version = a.version
    out = a.output.resolve()
    if digest(a.commands) != COMMANDS:
        raise ValueError('unexpected util_commands.h')
    for repo, sha in [(a.dxvk, PINS[version]), (a.s1, S1), (a.rc2, RC2)]:
        if subprocess.check_output(['git','rev-parse','HEAD'], cwd=repo, text=True).strip() != sha:
            raise ValueError(f'wrong revision in {repo}')
        if subprocess.check_output(['git','status','--porcelain'], cwd=repo):
            raise ValueError(f'dirty input {repo}')
        if repo.resolve() in out.parents or repo.resolve() == out:
            raise ValueError('output must be outside the input trees')
    out.mkdir(parents=True, exist_ok=False)
    root = out / 'ldb'
    dx = out / 'dxvk-s1'
    subprocess.run(['git','clone','--no-local','--no-checkout',str(a.dxvk.resolve()),str(dx)],check=True)
    subprocess.run(['git','checkout','--detach',PINS[version]],cwd=dx,check=True)
    inputs = json.loads(Path(__file__).with_name('inputs.json').read_text())
    for name, (origin, expected) in inputs.items():
        src = getattr(a, origin) / name
        if digest(src) != expected:
            raise ValueError(f'source drift in {src}')
        dest = root / name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(src.read_bytes().replace(b'\r\n',b'\n'))
    adapt(root, version)
    for stage in ('c45','c48','c50','c51','texture_v4','shader_v5',
                  'c62_upload_v5','m79_oom_guard','m103_direct_span'):
        if version == 'v2.3.1' and stage == 'm79_oom_guard':
            print('2.3.1 has no assignStorage path. M79 coverage pending.')
            continue
        args = [sys.executable, root/'scripts'/f's1_261_{stage}.py',
                '--dxvk',dx,'--manifest',out/f'{stage}.json']
        if stage in ('c45','shader_v5'):
            args.extend(['--bridge-commands',a.commands.resolve()])
        if stage == 'm103_direct_span':
            args.extend(['--module',root/'experiments/ipc-3.0/direct-span'])
        subprocess.run(args, cwd=out,check=True)
    subprocess.run([sys.executable,root/'scripts/m106_stage.py','receiver'],cwd=out,check=True)
    d = dx/'src/d3d9'
    expected = json.loads(Path(__file__).with_name('receiver.json').read_text())
    for name, sha in expected.items():
        if digest(d/name) != sha:
            raise ValueError(f'receiver drift in {name}')
    result = dict(upstream=PINS[version], version=version, s1=S1, bridge=RC2,
                  m79_staged=version!='v2.3.1', compiled=False, gameplay_verified=False)
    (out/'port.json').write_text(json.dumps(result,indent=2))
    print(result)


if __name__ == '__main__':
    main()
