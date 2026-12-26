# SPDX-License-Identifier: MIT
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from m127_x86 import local_abi

root=Path(sys.argv[1])
local_abi(root,probe=True)
for path in root.glob('m10*.h'):
    source=path.read_text(encoding='utf8')
    if '#if !defined(_WIN64)' in source:
        path.write_bytes(source.replace('#if !defined(_WIN64)','#if !defined(_M_IX86)').encode())
