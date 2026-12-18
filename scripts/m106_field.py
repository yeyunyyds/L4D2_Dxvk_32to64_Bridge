# SPDX-License-Identifier: MIT
"""Turn the four verified, same-run binaries into one M124 field bundle."""
import json
import re
import sys
import zipfile
from pathlib import Path

import package_m105_original_game_postreset_rearm_lab as lab
from package_m105_original_game import FILES, require, sha

INFO = 'M124-BUILD-INFO.json'
GUIDE = """LDB M124 · DXVK 2.6.1 实验包

1. 完全退出游戏和 Bridge，备份 bin/dxvk_d3d9.dll 和 bin/.l4d2bridge。
2. 合并 bin 到游戏目录。四个二进制必须成套替换。默认关闭实验。
3. 首测 M124-MINIMAL.bridge.conf，复制为 bin/.l4d2bridge/bridge.conf。仅用于离线实验。
4. MINIMAL 关闭设备锁并使用专用入口，若有其他线程并发访问设备可能发生画面异常、卡死或崩溃。出现异常立即退回 LEASE。
5. LEASE 为 M120 对照，OWNER 保留设备锁，SINGLE 为无设备锁的 M120，OWNER2 为无设备锁的 OWNER。
6. 空屏、尸潮、尸潮加手电各保持 30 秒以上，另查手电光照、动画、切图和重载。每次更换配置应完全退出游戏与 Bridge。
7. 保存同一会话的 bridge-client.log、bridge-host-x64.log 和 session-info.txt。M124_OWNER 的 retired=1 表示外线程接管后独占路径永久退出。
8. 沿用 DIRECT 的关闭载荷 FNV 设置，有漏检损坏风险。恢复原版本时整套还原备份。
"""
def build(source, output, commit, run):
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None, 'input CRC')
        old=json.loads(z.read(lab.INFO))
        require(old['source_commit']==commit and str(old['github_actions_run'])==str(run),'mixed build')
        files={path:z.read(path) for path in [*FILES,lab.OUT_CONFIG]}
        for path,data in files.items():
            require(old['files_sha256'][path]==sha(data),'hash mismatch '+path)
        require(b'M109_SOURCE' in files['bin/dxvk_d3d9.dll'] and b'M108_LITE' in files['bin/dxvk_d3d9.dll'],'missing M124 field counters')
        require(b'LdbM107ReadThreadCounters' in files['bin/.l4d2bridge/d3d9vk_x64.dll'],'missing M107 native receiver')
        require(all(b'M117_WINDOW' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')),'missing M124 probes')
        require(b'M111_CLIENT' in files['bin/dxvk_d3d9.dll'] and b'M111_HOST' in files['bin/.l4d2bridge/L4D2Bridge64.exe'],'missing timing probes')
        modes=lab.make_modes(z.read(lab.MODE_SOURCE))
        for i in (0,2):
            require(z.read(f'M105-EXPLICIT-OPTIN-MODE{i}.bridge.conf')==modes[i],'mode mismatch')
            files[f'M124-MODE{i}.bridge.conf']=modes[i]
    for name,data in files.items():
        if name.endswith('.conf'):
            files[name]=re.sub(r'(?m)^# M105 三端.*?^client\.m105OriginalGameSession',
                '# M124 matched build only.\nclient.m105OriginalGameSession',
                data.decode(),flags=re.S).replace(
                '# M105 freeze triage: 0=handshake/legacy Draw, 1=one typed Draw, 2=continuous typed Draw.',
                '# M124: 0=baseline, 2=typed state, VB/IB writes and indexed draws.').encode()
    base=files.pop('M124-MODE2.bridge.conf')
    require(b'M124_OWNER' in files['bin/dxvk_d3d9.dll'] and b'M120_LEASE' in files['bin/dxvk_d3d9.dll'] and all(b'M123_DETAIL' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')) and b'M118_CLIENT' in files['bin/dxvk_d3d9.dll'],'missing M124 client')
    for name,policy,owner in [('DIRECT',1,0),('LEASE',1,0),('SINGLE',2,0),
                              ('OWNER',1,1),('OWNER2',2,1),('MINIMAL',2,2)]:
        cfg,n=re.subn(rb'(?m)^threadSafetyPolicy[ \t]*=[ \t]*[012][ \t]*(?=\r?$)',
                      f'threadSafetyPolicy = {policy}'.encode(),base)
        require(n==1,'ambiguous threadSafetyPolicy')
        files[f'M124-{name}.bridge.conf']=cfg+(
            '\nclient.m108Profile = 1\nclient.m109Features = 7\nclient.m111Mode = 2\nclient.m112Mode = 4\n'
            'client.m115Continuous = 0\nclient.m116Mode = 0\neliminateRedundantSetterCalls = False\n'
            f'client.m118Fast = False\nclient.m119Probe = False\nclient.m120Lease = {name!="DIRECT"}\nclient.m121Inline = False\nclient.m122Front = False\nclient.m124Mode = {owner}\nclient.m117Audit = False\nserver.m117Audit = False\n').encode()
    files['M124-README.txt']=GUIDE.encode('utf-8-sig')
    info=dict(schema='ldb.m124.field.v1',source_commit=commit,github_actions_run=str(run),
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
