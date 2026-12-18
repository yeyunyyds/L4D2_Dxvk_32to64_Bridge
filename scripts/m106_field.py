# SPDX-License-Identifier: MIT
"""Turn the four verified, same-run binaries into one LDB-v2.0.0-rc.1 field bundle."""
import json
import re
import sys
import zipfile
from pathlib import Path

import package_m105_original_game_postreset_rearm_lab as lab
from package_m105_original_game import FILES, require, sha

INFO = 'LDB-v2.0.0-rc.1-BUILD-INFO.json'
GUIDE = """LDB v2.0.0-rc.1 · Remote DXVK 2.6.1
本包供已有 LDB 安装离线验证，保留原有加载器。请勿混用不同版本的四个二进制或配置。
1. 完全退出游戏和 Bridge，备份 bin/dxvk_d3d9.dll 和整个 bin/.l4d2bridge。
2. 将本包 bin 合并至游戏目录，允许覆盖。随包配置已启用 RC1。Steam 启动选项 -vulkan -insecure -windowed 会关闭 VAC 安全模式，请离线测试并备份原选项。
3. 空屏、尸潮、尸潮加手电各保持 30 秒以上。切图、重载、切换窗口并检查模型、光照和材质。
4. 保存 bridge-client.log、bridge-host-x64.log 和 session-info.txt。若出现异常，请附异常文件。
5. LDB_RC1 中 retired=1 表示外线程接管，本次通道结束前将沿用普通写入路径。
6. 排查时可完全退出后用 diagnostics/standard.bridge.conf 覆盖 bin/.l4d2bridge/bridge.conf，关闭快速写入。
7. 如需回退，完全退出，移走候选版文件并成套还原备份。快速写入关闭配置仅供诊断。
"""
def build(source, output, commit, run):
    with zipfile.ZipFile(source) as z:
        require(z.testzip() is None, 'input CRC')
        old=json.loads(z.read(lab.INFO))
        require(old['source_commit']==commit and str(old['github_actions_run'])==str(run),'mixed build')
        files={path:z.read(path) for path in [*FILES,lab.OUT_CONFIG]}
        for path,data in files.items():
            require(old['files_sha256'][path]==sha(data),'hash mismatch '+path)
        require(b'M109_SOURCE' in files['bin/dxvk_d3d9.dll'] and b'M108_LITE' in files['bin/dxvk_d3d9.dll'],'missing LDB-v2.0.0-rc.1 field counters')
        require(b'LdbM107ReadThreadCounters' in files['bin/.l4d2bridge/d3d9vk_x64.dll'],'missing M107 native receiver')
        require(all(b'M117_WINDOW' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')),'missing LDB-v2.0.0-rc.1 probes')
        require(b'M111_CLIENT' in files['bin/dxvk_d3d9.dll'] and b'M111_HOST' in files['bin/.l4d2bridge/L4D2Bridge64.exe'],'missing timing probes')
        modes=lab.make_modes(z.read(lab.MODE_SOURCE))
        for i in (0,2):
            require(z.read(f'M105-EXPLICIT-OPTIN-MODE{i}.bridge.conf')==modes[i],'mode mismatch')
            files[f'LDB-v2.0.0-rc.1-MODE{i}.bridge.conf']=modes[i]
    for name,data in files.items():
        if name.endswith('.conf'):
            files[name]=re.sub(r'(?m)^# M105 三端.*?^client\.m105OriginalGameSession',
                '# LDB-v2.0.0-rc.1 matched build only.\nclient.m105OriginalGameSession',
                data.decode(),flags=re.S).replace(
                '# M105 freeze triage: 0=handshake/legacy Draw, 1=one typed Draw, 2=continuous typed Draw.',
                '# LDB-v2.0.0-rc.1: 0=baseline, 2=typed state, VB/IB writes and indexed draws.').encode()
    files.pop('LDB-v2.0.0-rc.1-MODE0.bridge.conf')
    base=files.pop('LDB-v2.0.0-rc.1-MODE2.bridge.conf')
    require(b'LDB_RC1' in files['bin/dxvk_d3d9.dll'] and b'M120_LEASE' in files['bin/dxvk_d3d9.dll'] and all(b'M123_DETAIL' in files[k] for k in ('bin/dxvk_d3d9.dll','bin/.l4d2bridge/L4D2Bridge64.exe')) and b'M118_CLIENT' in files['bin/dxvk_d3d9.dll'],'missing LDB-v2.0.0-rc.1 client')
    for name,policy in [('DIRECT',1),('RC',1)]:
        cfg,n=re.subn(rb'(?m)^threadSafetyPolicy[ \t]*=[ \t]*[012][ \t]*(?=\r?$)',
                      f'threadSafetyPolicy = {policy}'.encode(),base)
        require(n==1,'ambiguous threadSafetyPolicy')
        files[lab.OUT_CONFIG if name=='RC' else 'diagnostics/standard.bridge.conf']=cfg+(
            '\nclient.m108Profile = 1\nclient.m109Features = 7\nclient.m111Mode = 2\nclient.m112Mode = 4\n'
            'client.m115Continuous = 0\nclient.m116Mode = 0\neliminateRedundantSetterCalls = False\n'
            f'client.m118Fast = False\nclient.m119Probe = False\nclient.m120Lease = {name!="DIRECT"}\nclient.m121Inline = False\nclient.m122Front = False\nclient.rcDirectWriter = {name=="RC"}\nclient.m117Audit = False\nserver.m117Audit = False\n').encode()
    root=Path(__file__).resolve().parents[1]
    files["RC_VERSION"]=(root/"RC_VERSION").read_bytes()
    require(files["RC_VERSION"].strip()==b"2.0.0-rc.1","unexpected RC version")
    for path in [root/'LICENSE',root/'THIRD_PARTY.md',*sorted((root/'licenses').glob('*.txt'))]:
        files[path.relative_to(root).as_posix()]=path.read_bytes()
    files['README.txt']=GUIDE.encode('utf-8-sig')
    info=dict(schema='ldb.rc.field.v1',source_commit=commit,github_actions_run=str(run),
              official_dxvk_upstream=old['official_dxvk_upstream'],gameplay_validated=False,
              version="2.0.0-rc.1",baseline="f27121c0371eefa67c9ebd0788ea0d9b14be40e2",default_opt_in_enabled=True,files_sha256={k:sha(v) for k,v in files.items()})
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
