# SPDX-License-Identifier: MIT
"""Package RC3 from the verified no-Studio build."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SOURCE = '0351c6fc51cb19f82113adc7952b9087643997b4'
DIGEST = 'acc8440f2bb59a47d8ad0df382cf4c2920b0d3c1bdd9ab1a2f8261fc787d01c6'
CONFIG = 'bin/.l4d2bridge/bridge.conf'
PAYLOAD = {
    'bin/dxvk_d3d9.dll', 'bin/.l4d2bridge/L4D2Bridge64.exe',
    'bin/.l4d2bridge/L4D2Bridge32.exe', 'bin/.l4d2bridge/d3d9vk_x64.dll',
    CONFIG,
}


def package(source, output, commit):
    expected = SOURCE
    digest = sha256(source.read_bytes()).hexdigest()
    if digest != DIGEST:
        raise ValueError('Unexpected M125 archive')
    with ZipFile(source) as old:
        info = json.loads(old.read('M125-BUILD-INFO.json'))
        if info['source_commit'] != expected or info['github_actions_run'] != '50971508096':
            raise ValueError('Wrong source build')
        files = {}
        for name in sorted(PAYLOAD):
            original = 'M125-RAW.bridge.conf' if name == CONFIG else name
            data = old.read(original)
            if sha256(data).hexdigest() != info['files_sha256'][original]:
                raise ValueError(original)
            files[name] = data
    for path in [ROOT/'RC_VERSION', ROOT/'README.md', ROOT/'LICENSE',
                 ROOT/'THIRD_PARTY.md', *sorted((ROOT/'licenses').glob('*.txt'))]:
        files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    version = files['RC_VERSION'].decode().strip()
    if version != '2.0.0-rc.3':
        raise ValueError(version)
    manifest = dict(version=version, packaging_commit=commit, source_commit=expected,
                    source_run=info['github_actions_run'], source_sha256=digest,
                    official_dxvk_upstream=info['official_dxvk_upstream'],
                    config_source='M125-RAW.bridge.conf',
                    files_sha256={k:sha256(v).hexdigest() for k,v in files.items()})
    files['BUILD-INFO.json'] = (json.dumps(manifest, indent=2)+'\n').encode()
    output.mkdir(parents=True, exist_ok=True)
    target = output/f'l4d2-bridge-v{version}.zip'
    with ZipFile(target, 'x', ZIP_DEFLATED) as z:
        for name,data in files.items():
            z.writestr(name,data)
    with ZipFile(target) as z:
        if set(z.namelist()) != set(files) or any(z.read(k)!=v for k,v in files.items()):
            raise ValueError('Package mismatch')
    checksum = f'{sha256(target.read_bytes()).hexdigest()}  {target.name}\n'
    (output/'SHA256SUMS.txt').write_text(checksum)
    print('RC3_IDENTICAL_PAYLOAD', len(PAYLOAD), expected, checksum)


if __name__ == '__main__':
    package(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
