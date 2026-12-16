# SPDX-License-Identifier: MIT
"""Turn the four verified, same-run binaries into one M110 field bundle."""
import json
import re
import sys
import zipfile
from pathlib import Path

import package_m105_original_game_postreset_rearm_lab as lab
from package_m105_original_game import FILES, require, sha

INFO = 'M110-BUILD-INFO.json'
GUIDE = """LDB M110 · DXVK 2.6.1 实验包

1. 完全退出游戏和 Bridge，备份 bin/dxvk_d3d9.dll 和 bin/.l4d2bridge。
2. 合并 bin 到游戏目录。四个二进制必须成套替换。默认关闭实验。
3. 复制 M110-REUSE.bridge.conf 到 bin/.l4d2bridge/bridge.conf 覆盖。
4. 检查人物、动画、贴图、光照和切图。若画面异常或卡死，保留双端日志并恢复备份。
5. 依次测空屏、尸潮、尸潮加手电，记录 FPS 和切换时间。高精度多人场景单列。
6. 每次换配置都完全退出。MODE0 是旧绘制路径，ABC 为 M109 对照。
   PACKET 合并绘制前常量、渲染和采样器状态，REUSE 增加同块相同常量复用。
   DIRECT 另启用大块动态 WRITEONLY VB/IB 直写，可能增加提交次数，仅作独立对照。
   遇到异常先退出恢复备份，不混用 M109 二进制。
7. M109_SOURCE 参数 mask 为 ABC=7、PACKET=15、REUSE=31。DIRECT 同时看 direct 累计字节。
"""
def build(source, output, commit, run):
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None, 'input CRC')
        old=json.loads(z.read(lab.INFO))
        require(old['source_commit']==commit and str(old['github_actions_run'])==str(run),'mixed build')
        files={path:z.read(path) for path in [*FILES,lab.OUT_CONFIG]}
        for path,data in files.items():
            require(old['files_sha256'][path]==sha(data),'hash mismatch '+path)
        require(b'M109_SOURCE' in files['bin/dxvk_d3d9.dll'] and b'M108_LITE' in files['bin/dxvk_d3d9.dll'],'missing M110 field counters')
        require(b'LdbM107ReadThreadCounters' in files['bin/.l4d2bridge/d3d9vk_x64.dll'],'missing M107 native receiver')
        modes=lab.make_modes(z.read(lab.MODE_SOURCE))
        for i in (0,2):
            require(z.read(f'M105-EXPLICIT-OPTIN-MODE{i}.bridge.conf')==modes[i],'mode mismatch')
            files[f'M110-MODE{i}.bridge.conf']=modes[i]
    for name,data in files.items():
        if name.endswith('.conf'):
            files[name]=re.sub(r'(?m)^# M105 三端.*?^client\.m105OriginalGameSession',
                '# M110 matched build only.\nclient.m105OriginalGameSession',
                data.decode(),flags=re.S).replace(
                '# M105 freeze triage: 0=handshake/legacy Draw, 1=one typed Draw, 2=continuous typed Draw.',
                '# M110: 0=baseline, 2=typed state, VB/IB writes and indexed draws.').encode()
    base=files.pop('M110-MODE2.bridge.conf')
    for name,packet,direct in [('ABC',0,0),('PACKET',1,0),('REUSE',2,0),('DIRECT',2,1)]:
        files[f'M110-{name}.bridge.conf']=base+(
            f'\nclient.m108Profile = 1\nclient.m109Features = 7\nclient.m110Packet = {packet}\nclient.m110Direct = {direct}\n').encode()
    files['M110-README.txt']=GUIDE.encode('utf-8-sig')
    info=dict(schema='ldb.m110.field.v1',source_commit=commit,github_actions_run=str(run),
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
