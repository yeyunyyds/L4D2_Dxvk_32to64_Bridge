# SPDX-License-Identifier: MIT
"""Repackage the accepted RC4, without compiling or replacing runtime code."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import sys

SOURCE = 'eecdf2eabf4713f75ecd5473ee8c59444f779d9ca13bbd366e55f7455391a129'
CONF = 'bin/.l4d2bridge/bridge.conf'


def settings(data):
    result = {}
    for line in data.decode('utf-8').splitlines():
        if not line.strip() or line.lstrip().startswith(('#', ';')):
            continue
        k, v = map(str.strip, line.split('=', 1))
        if k in result:
            raise ValueError('Duplicate key ' + k)
        result[k] = v
    return result


def build(src):
    if sha256(src.read_bytes()).hexdigest() != SOURCE:
        raise ValueError('Unexpected RC4 source archive')
    with ZipFile(src) as z:
        original = {p:z.read(p) for p in z.namelist()}
    files = {p:v for p,v in original.items() if p.startswith(('bin/', 'licenses/')) or p == 'LICENSE'}
    files[CONF] = Path('config/v2/bridge.conf').read_bytes()
    files['README.txt'] = Path('README.txt').read_text().replace('\n','\r\n').encode('utf-8-sig')
    files['THIRD_PARTY.md'] = Path('THIRD_PARTY.md').read_bytes()
    extra = {p:v for p,v in original.items() if p.startswith(('plugins/', 'docs/')) or p == 'RC_VERSION'}
    extra['original-rc4/bridge-BUILD-INFO.json'] = original['bridge-BUILD-INFO.json']
    extra['LICENSE'] = files['LICENSE']
    for group, payload in [('player',files),('developer',extra)]:
        path = Path('dist') / group / ('l4d2-bridge-v2.0.0-rc.4-'+group+'.zip')
        path.parent.mkdir(exist_ok=True, parents=True)
        with ZipFile(path,'x') as z:
            for name,data in sorted(payload.items()):
                z.writestr(ZipInfo(name),data,ZIP_DEFLATED)
        with ZipFile(path) as z:
            if z.testzip() or set(z.namelist()) != set(payload):
                raise ValueError(path)
            if group == 'player':
                old = settings(original[CONF])
                if old != settings(z.read(CONF)) or len(old) != 92:
                    raise ValueError('Configuration drift')
                binaries = [p for p in original if p.endswith(('.dll','.exe'))]
                if len(binaries) != 5:
                    raise ValueError('Unexpected binary count')
                for name in binaries:
                    if z.read(name) != original[name]:
                        raise ValueError(name)
                    print(name, sha256(z.read(name)).hexdigest())
                print('Verified 92 settings and 5 identical binaries')
        digest = sha256(path.read_bytes()).hexdigest()
        path.with_name('SHA256SUMS.txt').write_text(f'{digest}  {path.name}\n')
        print(path.name, digest)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
