from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import sys

variant = sys.argv[1]
assert variant in ('B','C')
base = Path('l4d2-bridge-v2.0.0.zip')
assert sha256(base.read_bytes()).hexdigest() == '0823c0f6b6d4176b6f02644ed4afe8ce19ef00ced434c80fc30a18d822901f02'
with ZipFile(base) as z:
    files = {name:z.read(name) for name in z.namelist()}
client = 'bin/dxvk_d3d9.dll'
config = 'bin/.l4d2bridge/bridge.conf'
dll = Path('probe', client).read_bytes()
assert b'M125_NOABORT_FOREIGN_REVOKE' in dll and b'M125_REVOKE n=' in dll
assert (b'M125_C_STALE_ATTEMPT' in dll) == (variant=='C')
assert (b'M125_C_OVERLAP' in dll) == (variant=='C')
files[client] = dll
conf = files[config].decode()
for key in ('client.m125Raw','client.exceptionDiagnosticsDetailed'):
    assert conf.count(key+' = False') == 1
    conf = conf.replace(key+' = False', key+' = True')
assert 'client.setExceptionHandler = True' in conf and 'threadSafetyPolicy = 2' in conf
files[config] = (f'# NoAbort {variant} 离线诊断包，已开启 RAW 和详细异常报告。\n'+conf).encode()
guide = f"""LDB v2.0.0 | NoAbort {variant} 完整诊断包 | Remote DXVK 2.6.1
已开启 RAW 和详细异常报告，默认 64 位 Host。跨线程撤销可能导致花屏、卡死或崩溃。
仅供离线复现。-insecure 会关闭 VAC 安全模式。

1. 退出游戏及 Host，备份启动选项，移走并备份 bin/dxvk_d3d9.dll 和整个 bin/.l4d2bridge。
2. 将本包 bin 合并至 left4dead2.exe 所在目录。使用 -vulkan -insecure -windowed 启动。
3. 复测此前触发异常的步骤，记录进入地图、切图、退出时的现象。
4. 保留同次运行的 bridge-client.log、Host 日志及生成的 exception-client.txt。
   M125_NOABORT_FOREIGN_REVOKE 表示触发原主动终止条件。grant 字段取自授权时刻。
5. 切换测试包前退出游戏及 Host，整组替换。结束后恢复原文件及启动选项。
"""
guide += ('B 记录跨线程撤销，异常报告最多保留最近 8 条。\n' if variant=='B' else
          'C 增加逐次观测，可能影响时序。M125_C_STALE_ATTEMPT 表示过期追加尝试，M125_C_OVERLAP 表示临界区观测窗口重叠。\n')
files['README.txt'] = guide.replace('\n','\r\n').encode('utf-8-sig')
assert len([k for k in files if k.endswith(('.dll','.exe'))]) == 5
out = Path('full')
for name,data in files.items():
    path = out/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(data)
(out/'SHA256SUMS.txt').write_text(''.join(f'{sha256(v).hexdigest()}  {k}\n' for k,v in files.items()))
