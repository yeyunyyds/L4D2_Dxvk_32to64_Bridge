# SPDX-License-Identifier: MIT
"""Turn the four verified, same-run binaries into one M123 field bundle."""
import json
import re
import sys
import zipfile
from pathlib import Path

import package_m105_original_game_postreset_rearm_lab as lab
from package_m105_original_game import FILES, require, sha

INFO = 'M123-BUILD-INFO.json'
GUIDE = """LDB M123 · DXVK 2.6.1 实验包

1. 完全退出游戏和 Bridge，备份 bin/dxvk_d3d9.dll 和 bin/.l4d2bridge。
2. 合并 bin 到游戏目录。四个二进制必须成套替换。默认关闭实验。
3. 复制 M123-AUDIT.bridge.conf 到 bin/.l4d2bridge/bridge.conf 覆盖。
4. 检查人物、动画、贴图、光照和切图。若画面异常或卡死，保留双端日志并恢复备份。
5. 依次测空屏、尸潮、尸潮加手电，记录 FPS 和切换时间。高精度多人场景单列。
6. AUDIT 在 M120 连续追加上开启双端计时。LEASE 关闭审计，作为同包性能对照。
   DIRECT 为 M113 配置。三者关闭 FNV，存在漏检损坏风险。更换配置须完全退出后重启。
7. 每个场景稳定保持至少 20 秒。保留同一会话的 bridge-client.log、bridge-host-x64.log 和 session-info.txt。
   AUDIT 应出现 M120_LEASE 及 M123_DETAIL。两端均应出现 M117_WINDOW 和 M123_DETAIL。M121、M122 关闭。计时有额外开销。
"""
def build(source, output, commit, run):
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None, 'input CRC')
        old=json.loads(z.read(lab.INFO))
        require(old['source_commit']==commit and str(old['github_actions_run'])==str(run),'mixed build')
        files={path:z.read(path) for path in [*FILES,lab.OUT_CONFIG]}
        for path,data in files.items():
            require(old['files_sha256'][path]==sha(data),'hash mismatch '+path)
        require(b'M109_SOURCE' in files['bin/dxvk_d3d9.dll'] and b'M108_LITE' in files['bin/dxvk_d3d9.dll'],'missing M123 field counters')
        require(b'LdbM107ReadThreadCounters' in files['bin/.l4d2bridge/d3d9vk_x64.dll'],'missing M107 native receiver')
        require(all(b'M117_WINDOW' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')),'missing M123 probes')
        require(b'M111_CLIENT' in files['bin/dxvk_d3d9.dll'] and b'M111_HOST' in files['bin/.l4d2bridge/L4D2Bridge64.exe'],'missing timing probes')
        modes=lab.make_modes(z.read(lab.MODE_SOURCE))
        for i in (0,2):
            require(z.read(f'M105-EXPLICIT-OPTIN-MODE{i}.bridge.conf')==modes[i],'mode mismatch')
            files[f'M123-MODE{i}.bridge.conf']=modes[i]
    for name,data in files.items():
        if name.endswith('.conf'):
            files[name]=re.sub(r'(?m)^# M105 三端.*?^client\.m105OriginalGameSession',
                '# M123 matched build only.\nclient.m105OriginalGameSession',
                data.decode(),flags=re.S).replace(
                '# M105 freeze triage: 0=handshake/legacy Draw, 1=one typed Draw, 2=continuous typed Draw.',
                '# M123: 0=baseline, 2=typed state, VB/IB writes and indexed draws.').encode()
    base=files.pop('M123-MODE2.bridge.conf')
    require(b'M120_LEASE' in files['bin/dxvk_d3d9.dll'] and all(b'M123_DETAIL' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')) and b'M118_CLIENT' in files['bin/dxvk_d3d9.dll'],'missing M123 client')
    for name in ('DIRECT','LEASE','AUDIT'):
        files[f'M123-{name}.bridge.conf']=base+(
            '\nclient.m108Profile = 1\nclient.m109Features = 7\nclient.m111Mode = 2\nclient.m112Mode = 4\n'
            'client.m115Continuous = 0\nclient.m116Mode = 0\neliminateRedundantSetterCalls = False\n'
            f'client.m118Fast = False\nclient.m119Probe = False\nclient.m120Lease = {name!="DIRECT"}\nclient.m121Inline = False\nclient.m122Front = False\nclient.m117Audit = {name=="AUDIT"}\nserver.m117Audit = {name=="AUDIT"}\n').encode()
    files['M123-README.txt']=GUIDE.encode('utf-8-sig')
    info=dict(schema='ldb.m123.field.v1',source_commit=commit,github_actions_run=str(run),
              official_dxvk_upstream=old['official_dxvk_upstream'],gameplay_validated=False,
              default_opt_in_enabled=False,files_sha256={k:sha(v) for k,v in files.items()})
    files[INFO]=(json.dumps(info,indent=2,sort_keys=True)+'\n').encode()
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED) as z:
        for name,data in files.items():
            z.writestr(name,data)
    with zipfile.ZipFile(output) as z:
        require(z.testzip() is None and set(z.namelist())==set(files),'output CRC or inventory')
        for name,data in files.items():
            require(z.read(name)==data,'round trip '+name)
    print('M106_FIELD_VERIFIED',commit,run,sha(output.read_bytes()))

if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:])
