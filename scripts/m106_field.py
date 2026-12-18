# SPDX-License-Identifier: MIT
"""Turn the four verified, same-run binaries into one M125 field bundle."""
import json
import re
import sys
import zipfile
from pathlib import Path

import package_m105_original_game_postreset_rearm_lab as lab
from package_m105_original_game import FILES, require, sha

INFO = 'M125-BUILD-INFO.json'
GUIDE = """LDB M125 · DXVK 2.6.1 实验包

1. 完全退出游戏和 Bridge，备份 bin/dxvk_d3d9.dll 和 bin/.l4d2bridge。
2. 合并 bin 到游戏目录。四个二进制必须成套替换。默认关闭实验。
3. 离线专用。复制 M125-RAW.bridge.conf 为 bin/.l4d2bridge/bridge.conf。禁止混用旧配置。
4. RAW 仅支持单写线程。并发进入普通写入路径可能触发主动终止，另有画面错误、卡死和崩溃风险。异常时还原备份。
5. 三场景各保持 30 秒以上，保存 Client、Host 日志和帧数。周期性能统计已关闭，请用外部帧率工具记录。
6. DIRECT 为关闭快速写入的诊断配置。性能对照请整套换回 M124 SINGLE 或 M120 原包。
"""
def build(source, output, commit, run):
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None, 'input CRC')
        old=json.loads(z.read(lab.INFO))
        require(old['source_commit']==commit and str(old['github_actions_run'])==str(run),'mixed build')
        files={path:z.read(path) for path in [*FILES,lab.OUT_CONFIG]}
        for path,data in files.items():
            require(old['files_sha256'][path]==sha(data),'hash mismatch '+path)
        client=files['bin/dxvk_d3d9.dll']
        require(b'client.m125Raw' in client and b'client.m120Lease' in client,'missing M125 RAW path')
        require(not any(tag in client for tag in (b'M109_SOURCE',b'M108_LITE',b'M111_CLIENT',b'M125_RAW',b'M120_LEASE',b'M116_DELTA')),'unexpected periodic client counters')
        require(b'LdbM107ReadThreadCounters' in files['bin/.l4d2bridge/d3d9vk_x64.dll'],'missing M107 native receiver')
        require(all(b'M117_WINDOW' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')),'missing M125 probes')
        require(b'M111_HOST' not in files['bin/.l4d2bridge/L4D2Bridge64.exe'],'unexpected host timing probe')
        modes=lab.make_modes(z.read(lab.MODE_SOURCE))
        for i in (0,2):
            require(z.read(f'M105-EXPLICIT-OPTIN-MODE{i}.bridge.conf')==modes[i],'mode mismatch')
            files[f'M125-MODE{i}.bridge.conf']=modes[i]
    for name,data in files.items():
        if name.endswith('.conf'):
            files[name]=re.sub(r'(?m)^# M105 三端.*?^client\.m105OriginalGameSession',
                '# M125 matched build only.\nclient.m105OriginalGameSession',
                data.decode(),flags=re.S).replace(
                '# M105 freeze triage: 0=handshake/legacy Draw, 1=one typed Draw, 2=continuous typed Draw.',
                '# M125: 0=baseline, 2=typed state, VB/IB writes and indexed draws.').encode()
    base=files.pop('M125-MODE2.bridge.conf')
    require(all(b'M123_DETAIL' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')) and b'M118_CLIENT' in files['bin/dxvk_d3d9.dll'],'missing M125 client')
    for name,policy in [('DIRECT',1),('RAW',2)]:
        cfg,n=re.subn(rb'(?m)^threadSafetyPolicy[ \t]*=[ \t]*[012][ \t]*(?=\r?$)',
                      f'threadSafetyPolicy = {policy}'.encode(),base)
        require(n==1,'ambiguous threadSafetyPolicy')
        files[f'M125-{name}.bridge.conf']=cfg+(
            '\nclient.m108Profile = 1\nclient.m109Features = 7\nclient.m111Mode = 2\nclient.m112Mode = 4\n'
            'client.m115Continuous = 0\nclient.m116Mode = 0\neliminateRedundantSetterCalls = False\n'
            f'client.m118Fast = False\nclient.m119Probe = False\nclient.m120Lease = {name!="DIRECT"}\nclient.m121Inline = False\nclient.m122Front = False\nclient.m125Raw = {name=="RAW"}\nclient.m117Audit = False\nserver.m117Audit = False\n').encode()
    files['M125-README.txt']=GUIDE.encode('utf-8-sig')
    info=dict(schema='ldb.m125.field.v1',source_commit=commit,github_actions_run=str(run),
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
