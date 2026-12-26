"""Assemble the RC from fresh matrix artifacts. Run from repository root."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import zipfile

BIN = 'bin/.l4d2bridge/'
VERSION = Path('RC_VERSION').read_text().strip()
QUERY = b'LdbDxvkM105QueryDirectSpanReceiverV2'
STEAM = {'x86': b'f9f98b2bd16e5a9c3fbc188ff79b43ec4ea5f28eb7b6f8516a2c321c5f363de9',
         'x64': b'96f3807a0df644857d0235ae3c3a24584089d903bd90770e43de28992f0472c2'}


def binary(job, name, arch, markers):
    data = (Path('inputs') / ('RC4-' + job) / name).read_bytes()
    off = struct.unpack_from('<I', data, 60)[0]
    machine, magic = (332, 267) if arch == 'x86' else (34404, 523)
    if (data[:2] != b'MZ' or data[off:off+4] != b'PE\0\0' or
            struct.unpack_from('<H', data, off+4)[0] != machine or
            struct.unpack_from('<H', data, off+24)[0] != magic):
        raise ValueError((name, arch))
    if job == 'host32' and not data[off+22] & 32:
        raise ValueError('Host32 missing large address support')
    for marker in markers:
        if marker not in data:
            raise ValueError((job, marker))
    print(job, name, sha256(data).hexdigest())
    return data


def config():
    src = Path('config/bridge.conf').read_text()
    src = src[:src.index('# M105 三端')] + '''# Remote DXVK
client.m105OriginalGameSession = True
client.m105OriginalDrawMode = 2

''' + src[src.index('# Optional long Host-stall'):]
    src = src.replace('threadSafetyPolicy = 1', 'threadSafetyPolicy = 2')
    src += '''
client.m108Profile = 1
client.m109Features = 7
client.m111Mode = 2
client.m112Mode = 4
client.m115Continuous = 0
client.m116Mode = 0
eliminateRedundantSetterCalls = False
client.m118Fast = False
client.m119Probe = False
client.m120Lease = True
client.m121Inline = False
client.m122Front = False
client.m125Raw = False
client.m117Audit = False
server.m117Audit = False
'''
    keys = {}
    for line in src.splitlines():
        if not line.strip() or line.lstrip().startswith(('#', ';')):
            continue
        key, value = map(str.strip, line.split('=', 1))
        if key in keys:
            raise ValueError(key)
        keys[key] = value
    for key, val in {'forceX64Server':'True','client.testX86Server':'False',
                     'server.plugins':'False','threadSafetyPolicy':'2',
                     'client.m125Raw':'False'}.items():
        if keys[key] != val:
            raise ValueError(key)
    return src.encode()


def package(group, name, backend, files):
    files = dict(files)
    for p in [Path('LICENSE'), Path('THIRD_PARTY.md'), *Path('licenses').glob('*.txt')]:
        files[str(p)] = p.read_bytes()
    info = dict(version=VERSION, dxvk=backend, source=os.environ['GITHUB_SHA'],
                runs={k:os.environ[k] for k in ('BRIDGE_RUN','DXVK_RUN')},
                sha256={k:sha256(v).hexdigest() for k,v in files.items()})
    files[group + '-BUILD-INFO.json'] = json.dumps(info, indent=2).encode()
    path = Path('dist') / group / (name + '.zip')
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, 'x', zipfile.ZIP_DEFLATED) as z:
        for key, data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(key), data, zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(path) as z:
        if set(z.namelist()) != set(files) or z.testzip():
            raise ValueError(path)
    digest = sha256(path.read_bytes()).hexdigest()
    print(name, digest)
    with (path.parent/'SHA256SUMS.txt').open('a') as out:
        print(digest, path.name, sep='  ', file=out)


if __name__ == '__main__':
    main = {'bin/dxvk_d3d9.dll': binary('client','d3d9.dll','x86',
            [b'M105_M_REAL_CLIENT32_NEXT_FFFD_REARM method=', b'client.m125Raw', b'server.plugins', b'client.m120Lease']),
            BIN+'bridge.conf': config()}
    for arch, bits in [('x86','32'), ('x64','64')]:
        name = 'L4D2Bridge'+bits+'.exe'
        main[BIN+name] = binary('host'+bits, name, arch, [QUERY, b'M105_M_NEXT_HOST_COMMIT_TERMINAL', STEAM[arch],
            b'LDBHostExtensionGetApiV1', b'LDBHostExtensionOnMessageV1'])
    for path in [Path('RC_VERSION'), Path('README.md'), Path('docs/HOST-EXTENSION-V1.md'), *Path('plugins/host').glob('*.h')]:
        main[str(path)] = path.read_bytes()
    for version in ['v2.3.1','v2.6.1','v3.2.1']:
        pair = {}
        for arch in STEAM:
            name = 'd3d9vk_'+arch+'.dll'
            pair[BIN+name] = binary(version+'-'+arch, name, arch, [QUERY])
        package('backends', 'LDB-RC4-DXVK-'+version, version, pair)
        if version == 'v2.6.1':
            main.update(pair)
    package('bridge', 'l4d2-bridge-v'+VERSION, 'v2.6.1', main)
