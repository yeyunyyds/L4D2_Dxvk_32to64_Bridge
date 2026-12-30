# SPDX-License-Identifier: MIT
import hashlib
from pathlib import Path
import struct
from zipfile import ZipFile

base = Path('l4d2-bridge-v2.0.0.zip')
assert hashlib.sha256(base.read_bytes()).hexdigest() == '0823c0f6b6d4176b6f02644ed4afe8ce19ef00ced434c80fc30a18d822901f02'
out = Path('full')
with ZipFile(base) as archive:
    archive.extractall(out)
root = out/'bin/.l4d2bridge'
for bits, machine, subdir in [(32,332,'x86'),(64,34404,'')]:
    name = f'L4D2Bridge{bits}.exe'
    data = (Path('hosts')/f'Multi-host{bits}'/name).read_bytes()
    assert struct.unpack_from('<H',data,struct.unpack_from('<I',data,60)[0]+4)[0] == machine
    assert b'invalid or conflicting channel' in data and b'LdbDxvkM105QueryDirectSpanReceiverV2' in data
    (root/name).write_bytes(data)
    folder = root/'HostPlugins'/subdir
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'plugins.example.txt').write_text('LDBHostExtension.dll *\n# Capture.dll\n# Metrics.dll 101 102\n')
conf = root/'bridge.conf'
text = conf.read_text().replace('加载本地插件。默认关闭。','加载本地插件。本实验包默认开启，清单见 MULTI-HOST.md。')
assert text.count('server.plugins = False') == 1
conf.write_text(text.replace('server.plugins = False','server.plugins = True'))
(out/'MULTI-HOST.md').write_bytes(Path('docs/MULTI-HOST.md').read_bytes())
guide = out/'README.txt'
guide.write_text('MultiHost 实验包已启用 server.plugins，请先阅读 MULTI-HOST.md。以下为正式版参考。\n'+guide.read_text(encoding='utf-8-sig'),encoding='utf-8-sig')
