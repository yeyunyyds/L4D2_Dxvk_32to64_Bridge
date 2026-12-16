# SPDX-License-Identifier: MIT
"""Turn the four verified, same-run binaries into one M107 field bundle."""
import json
import re
import sys
import zipfile
from pathlib import Path

import package_m105_original_game_postreset_rearm_lab as lab
from package_m105_original_game import FILES, require, sha

INFO = 'M107-BUILD-INFO.json'
GUIDE = """LDB M107 · DXVK 2.6.1 实验包

1. 退出游戏和 L4D2Bridge，备份原 bin/dxvk_d3d9.dll 和 bin/.l4d2bridge。
2. 将本包 bin 合并到游戏目录，四个二进制文件必须成套替换。默认实验关闭。
3. 将 M107-MODE2.bridge.conf 复制到 bin/.l4d2bridge/bridge.conf 并覆盖。
   启动游戏并进图，先检查人物、武器、贴图、光照、移动和切图。
   若卡死、画面异常或设备丢失，请停止测试并保留本次日志。
4. 画面正常再测空屏、尸潮、尸潮加手电，保存本次 Client 和 Host 日志。
   完全退出，改用 M107-MODE0.bridge.conf，在相同地图、位置和设置下复测。
5. 回退时完全退出并恢复备份。请勿与其他版本混用。

Mode 2 启用高频状态、VB/IB 更新与索引绘制实验路径。Mode 0 仅握手，保留原绘制路径。
配置键名沿用 M105。M106_SOURCE 记录客户端发布量，M105_HOST_V2_PROGRESS 记录接收量。
"""

def build(source, output, commit, run):
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None, 'input CRC')
        old=json.loads(z.read(lab.INFO))
        require(old['source_commit']==commit and str(old['github_actions_run'])==str(run),'mixed build')
        files={path:z.read(path) for path in [*FILES,lab.OUT_CONFIG]}
        for path,data in files.items():
            require(old['files_sha256'][path]==sha(data),'hash mismatch '+path)
        require(b'M106_SOURCE' in files['bin/dxvk_d3d9.dll'],'missing M106 client counters')
        require(b'LdbM107ReadThreadCounters' in files['bin/.l4d2bridge/d3d9vk_x64.dll'],'missing M107 native receiver')
        modes=lab.make_modes(z.read(lab.MODE_SOURCE))
        for i in (0,2):
            require(z.read(f'M105-EXPLICIT-OPTIN-MODE{i}.bridge.conf')==modes[i],'mode mismatch')
            files[f'M107-MODE{i}.bridge.conf']=modes[i]
    for name,data in files.items():
        if name.endswith('.conf'):
            files[name]=re.sub(r'(?m)^# M105 三端.*?^client\.m105OriginalGameSession',
                '# M107 matched build only.\nclient.m105OriginalGameSession',
                data.decode(),flags=re.S).replace(
                '# M105 freeze triage: 0=handshake/legacy Draw, 1=one typed Draw, 2=continuous typed Draw.',
                '# M107: 0=baseline, 2=typed state, VB/IB writes and indexed draws.').encode()
    files['M107-README.txt']=GUIDE.encode('utf-8-sig')
    info=dict(schema='ldb.m107.field.v1',source_commit=commit,github_actions_run=str(run),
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
