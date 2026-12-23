# SPDX-License-Identifier: MIT
"""Remove legacy StudioRender attribution from the v2 staged bridge only."""
from pathlib import Path
import re
import sys

def strip(root):
    edits = {}
    for name, count in [('client/d3d9_lss.cpp', 4), ('client/d3d9_module.cpp', 3),
                        ('util/exception_diagnostics.cpp', 2)]:
        path = root / name
        data = path.read_text(encoding='utf8')
        def keep(match):
            block = match.group()
            return '' if 'studio_model' in block else block
        result = re.sub(r'(?m)^ *// NV-DXVK start:[^\n]*\n(?:(?! *// NV-DXVK (?:start:|end))[^\n]*\n)* *// NV-DXVK end\n', keep, data)
        if data.count('// NV-DXVK start:') - result.count('// NV-DXVK start:') != count:
            raise ValueError('Studio source drift in '+name)
        if name.endswith('d3d9_lss.cpp'):
            result = result.replace('ClientOptions::getSetExceptionHandler() || studio_model::enabled()',
                                    'ClientOptions::getSetExceptionHandler()')
            if 'if (ClientOptions::getSetExceptionHandler())' not in result:
                raise ValueError('missing general handler')
        edits[path] = result
    remove = []
    for folder, stem in [('client','studio_model_diagnostics'), ('util','studio_model_context')]:
        path = root / folder / 'meson.build'
        data = path.read_text(encoding='utf8')
        for ext in ('.cpp','.h'):
            name = stem + ext
            if data.count(name) != 1 or not (path.parent / name).is_file():
                raise ValueError(name)
            remove.append(path.parent / name)
            data = ''.join(line for line in data.splitlines(True) if name not in line)
        edits[path] = data
    dialog = root / 'util/peer_error_dialog.cpp'
    edits[dialog] = dialog.read_text(encoding='utf8').replace(
        '"studio_model kind=active",\n    "studio_model kind=recent_completed", ', '')
    for path, data in edits.items():
        if 'studio_model' in data or 'studioModelDiagnostics' in data:
            raise ValueError(str(path))
    for path, data in edits.items():
        path.write_text(data, encoding='utf8')
    for path in remove:
        path.unlink()

def verify(folder):
    binaries = [folder/'dxvk_d3d9.dll', *(folder/'.l4d2bridge'/name for name in
                ('L4D2Bridge32.exe','L4D2Bridge64.exe'))]
    for path in binaries:
        data = path.read_bytes()
        for tag in ('studioModelDiagnostics','studio_model ','studiorender.dll'):
            if any(tag.encode(enc) in data for enc in ('ascii','utf-16le')):
                raise ValueError(f'{path} retains {tag}')
    client = binaries[0].read_bytes()
    for tag in (b'client.crashDiagnostics', b'exception_code=', b'current_command=', b'client.m125RawMode'):
        if tag not in client:
            raise ValueError(f'missing {tag}')
    print('V2_STUDIO_REMOVED_GENERAL_REPORT_RETAINED')

if __name__ == '__main__':
    {'strip':strip, 'verify':verify}[sys.argv[1]](Path(sys.argv[2]))
