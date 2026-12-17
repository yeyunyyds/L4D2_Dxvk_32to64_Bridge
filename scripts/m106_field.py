# SPDX-License-Identifier: MIT
"""Turn the four verified, same-run binaries into one M115 field bundle."""
import json
import re
import sys
import zipfile
from pathlib import Path

import package_m105_original_game_postreset_rearm_lab as lab
from package_m105_original_game import FILES, require, sha

INFO = 'M115-BUILD-INFO.json'
GUIDE = """LDB M115 · DXVK 2.6.1 实验包

1. 完全退出游戏和 Bridge，备份 bin/dxvk_d3d9.dll 和 bin/.l4d2bridge。
2. 合并 bin 到游戏目录。四个二进制必须成套替换。默认关闭实验。
3. 复制 M115-STREAM.bridge.conf 到 bin/.l4d2bridge/bridge.conf 覆盖。
4. 检查人物、动画、贴图、光照和切图。若画面异常或卡死，保留双端日志并恢复备份。
5. 依次测空屏、尸潮、尸潮加手电，记录 FPS 和切换时间。高精度多人场景单列。
6. 每次换配置都完全退出。MODE0 是旧绘制路径。M109_SOURCE 中 mode112 对应以下六档。
   0 SMALL 沿用 M111，1 RANGE 在连续编码块上仅核对首尾 UID。
   2 FAST 进一步复用块内相同令牌，保留 S3 引用。3 LITE 再关闭载荷 FNV，有漏检损坏风险。
   4 DIRECT 在 LITE 基础上启用固定引用槽和跨块索引，同样关闭 FNV。
   5 BATCH 按块管理引用，同样关闭 FNV。
   STREAM 使用 DIRECT 和 client.m115Continuous = 1，关闭 FNV。先测 STREAM，再用 DIRECT 对照。
   M109_SOURCE 中 continuous115=1 表示启用，M111_CLIENT 的 continuous_hits 是每 1024 个样本中的短路径次数。
7. small 为小更新记录数，
   hits 为原地直写次数，bounced 为中途迁移次数，direct 为累计直写字节。
   M111_CLIENT 是每次采样提交的均值，M111_HOST 是每个采样共享块的均值，单位 ns。
   时间仅覆盖桥接热点，不含 GPU 整帧时间。
"""
def build(source, output, commit, run):
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None, 'input CRC')
        old=json.loads(z.read(lab.INFO))
        require(old['source_commit']==commit and str(old['github_actions_run'])==str(run),'mixed build')
        files={path:z.read(path) for path in [*FILES,lab.OUT_CONFIG]}
        for path,data in files.items():
            require(old['files_sha256'][path]==sha(data),'hash mismatch '+path)
        require(b'M109_SOURCE' in files['bin/dxvk_d3d9.dll'] and b'M108_LITE' in files['bin/dxvk_d3d9.dll'],'missing M115 field counters')
        require(b'LdbM107ReadThreadCounters' in files['bin/.l4d2bridge/d3d9vk_x64.dll'],'missing M107 native receiver')
        require(b'continuous_hits=' in files['bin/dxvk_d3d9.dll'],'missing M115 stream writer')
        require(b'M111_CLIENT' in files['bin/dxvk_d3d9.dll'] and b'M111_HOST' in files['bin/.l4d2bridge/L4D2Bridge64.exe'],'missing timing probes')
        modes=lab.make_modes(z.read(lab.MODE_SOURCE))
        for i in (0,2):
            require(z.read(f'M105-EXPLICIT-OPTIN-MODE{i}.bridge.conf')==modes[i],'mode mismatch')
            files[f'M115-MODE{i}.bridge.conf']=modes[i]
    for name,data in files.items():
        if name.endswith('.conf'):
            files[name]=re.sub(r'(?m)^# M105 三端.*?^client\.m105OriginalGameSession',
                '# M115 matched build only.\nclient.m105OriginalGameSession',
                data.decode(),flags=re.S).replace(
                '# M105 freeze triage: 0=handshake/legacy Draw, 1=one typed Draw, 2=continuous typed Draw.',
                '# M115: 0=baseline, 2=typed state, VB/IB writes and indexed draws.').encode()
    base=files.pop('M115-MODE2.bridge.conf')
    for mode,name in enumerate(('SMALL','RANGE','FAST','LITE','DIRECT','BATCH')):
        files[f'M115-{name}.bridge.conf']=base+(
            f'\nclient.m108Profile = 1\nclient.m109Features = 7\nclient.m111Mode = 2\nclient.m112Mode = {mode}\n').encode()
    files['M115-STREAM.bridge.conf']=files['M115-DIRECT.bridge.conf']+b'client.m115Continuous = 1\n'
    files['M115-README.txt']=GUIDE.encode('utf-8-sig')
    info=dict(schema='ldb.m115.field.v1',source_commit=commit,github_actions_run=str(run),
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
