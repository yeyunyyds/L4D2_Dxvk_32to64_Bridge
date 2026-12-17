# SPDX-License-Identifier: MIT
"""Turn the four verified, same-run binaries into one M118 field bundle."""
import json
import re
import sys
import zipfile
from pathlib import Path

import package_m105_original_game_postreset_rearm_lab as lab
from package_m105_original_game import FILES, require, sha

INFO = 'M118-BUILD-INFO.json'
GUIDE = """LDB M118 · DXVK 2.6.1 实验包

1. 完全退出游戏和 Bridge，备份 bin/dxvk_d3d9.dll 和 bin/.l4d2bridge。
2. 合并 bin 到游戏目录。四个二进制必须成套替换。默认关闭实验。
3. 复制 M118-FAST.bridge.conf 到 bin/.l4d2bridge/bridge.conf 覆盖。
4. 检查人物、动画、贴图、光照和切图。若画面异常或卡死，保留双端日志并恢复备份。
5. 依次测空屏、尸潮、尸潮加手电，记录 FPS 和切换时间。高精度多人场景单列。
6. 每次换配置都完全退出。FAST、AUDIT 与 DIRECT 都使用 M113 的 DIRECT 路径，关闭 FNV，存在漏检损坏风险。
   FAST 开启客户端优化，DIRECT 关闭优化用于对照。AUDIT 在 FAST 上开启 M117 探针。检查日志 M118_CLIENT fast=1。MODE0 为旧绘制路径。
7. 每个场景稳定保持至少 20 秒。保留同一会话的 bridge-client.log、bridge-host-x64.log 和 session-info.txt。
   M117_WINDOW 以 Present UID 对齐。各指标依次为次数、累计纳秒、最大纳秒。设备锁与热 API 抽样 1/512。
   等待与 API 时间有嵌套，双端并行，不可相加。Present 耗时不代表 GPU 完成或实际显示时间。
"""
def build(source, output, commit, run):
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None, 'input CRC')
        old=json.loads(z.read(lab.INFO))
        require(old['source_commit']==commit and str(old['github_actions_run'])==str(run),'mixed build')
        files={path:z.read(path) for path in [*FILES,lab.OUT_CONFIG]}
        for path,data in files.items():
            require(old['files_sha256'][path]==sha(data),'hash mismatch '+path)
        require(b'M109_SOURCE' in files['bin/dxvk_d3d9.dll'] and b'M108_LITE' in files['bin/dxvk_d3d9.dll'],'missing M118 field counters')
        require(b'LdbM107ReadThreadCounters' in files['bin/.l4d2bridge/d3d9vk_x64.dll'],'missing M107 native receiver')
        require(all(b'M117_WINDOW' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')),'missing M118 probes')
        require(b'M111_CLIENT' in files['bin/dxvk_d3d9.dll'] and b'M111_HOST' in files['bin/.l4d2bridge/L4D2Bridge64.exe'],'missing timing probes')
        modes=lab.make_modes(z.read(lab.MODE_SOURCE))
        for i in (0,2):
            require(z.read(f'M105-EXPLICIT-OPTIN-MODE{i}.bridge.conf')==modes[i],'mode mismatch')
            files[f'M118-MODE{i}.bridge.conf']=modes[i]
    for name,data in files.items():
        if name.endswith('.conf'):
            files[name]=re.sub(r'(?m)^# M105 三端.*?^client\.m105OriginalGameSession',
                '# M118 matched build only.\nclient.m105OriginalGameSession',
                data.decode(),flags=re.S).replace(
                '# M105 freeze triage: 0=handshake/legacy Draw, 1=one typed Draw, 2=continuous typed Draw.',
                '# M118: 0=baseline, 2=typed state, VB/IB writes and indexed draws.').encode()
    base=files.pop('M118-MODE2.bridge.conf')
    require(b'M118_CLIENT' in files['bin/dxvk_d3d9.dll'],'missing M118 client')
    for name in ('DIRECT','FAST','AUDIT'):
        mode=name=='AUDIT'
        files[f'M118-{name}.bridge.conf']=base+(
            '\nclient.m108Profile = 1\nclient.m109Features = 7\nclient.m111Mode = 2\nclient.m112Mode = 4\n'
            'client.m115Continuous = 0\nclient.m116Mode = 0\neliminateRedundantSetterCalls = False\n'
            f'client.m118Fast = {name!="DIRECT"}\nclient.m117Audit = {bool(mode)}\nserver.m117Audit = {bool(mode)}\n').encode()
    files['M118-README.txt']=GUIDE.encode('utf-8-sig')
    info=dict(schema='ldb.m118.field.v1',source_commit=commit,github_actions_run=str(run),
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
