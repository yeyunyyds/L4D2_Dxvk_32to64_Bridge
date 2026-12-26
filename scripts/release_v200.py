# SPDX-License-Identifier: MIT
"""Promote the exact accepted player zip and validated Remote DXVK pairs."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from struct import unpack_from
from shutil import copyfile
from repack_v2_docs import CONF, settings

out = Path('release')
out.mkdir()
def checked(name, digest):
    src = Path('accepted') / name
    if sha256(src.read_bytes()).hexdigest() != digest:
        raise ValueError(name)
    with ZipFile(src) as z:
        if z.testzip():
            raise ValueError(name)
    return src

def require(ok, what):
    if not ok:
        raise ValueError(what)

player = checked('l4d2-bridge-v2.0.0-rc.4-player.zip',
                 '0823c0f6b6d4176b6f02644ed4afe8ce19ef00ced434c80fc30a18d822901f02')
copyfile(player, out/'l4d2-bridge-v2.0.0.zip')
with ZipFile(player) as z:
    require(z.read(CONF) == Path('config/v2/bridge.conf').read_bytes(), CONF)
    require(len(settings(z.read(CONF))) == 92, 'settings')
    require(z.read('README.txt').decode('utf-8-sig').replace('\r\n','\n') == Path('README.txt').read_text(), 'guide')
    require(sum(p.endswith(('.dll','.exe')) for p in z.namelist()) == 5, 'binary count')
    for ver, digest in {
        '2.3.1':'555f0435beafffeff573c0e4ffeaec7cda6f3b31a0837b166ff83ea4e7787d43',
        '2.6.1':'9ce633e182fb936a092e368c94c2eeb4a8a166c2aeb1339db7a704ba2fda07ee',
        '3.2.1':'f8236c2561cdb92fefdeacbc89abc0469b4f1011e78859513c8e54594b3e6560'
    }.items():
        src = checked(f'LDB-RC4-DXVK-v{ver}.zip',digest)
        with ZipFile(src) as pair:
            for arch, machine in [('x86',332),('x64',34404)]:
                name = f'bin/.l4d2bridge/d3d9vk_{arch}.dll'
                data = pair.read(name)
                require(unpack_from('<H',data,unpack_from('<I',data,60)[0]+4)[0]==machine, name)
                require(b'LdbDxvkM105QueryDirectSpanReceiverV2' in data, name)
                if ver == '2.6.1':
                    require(data == z.read(name),name)
        copyfile(src,out/f'remote-dxvk-{ver}-ldb-v2.0.0.zip')
with ZipFile(out/'ldb-host-sdk-v2.0.0.zip','x') as sdk:
    for f in ['plugins/host/host_extension_api.h','plugins/host/host_extension_client_api.h',
              'docs/HOST-EXTENSION-V1.md','LICENSE','VERSION']:
        sdk.write(f)
(out/'SHA256SUMS.txt').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
                                        for p in sorted(out.glob('*.zip'))))
