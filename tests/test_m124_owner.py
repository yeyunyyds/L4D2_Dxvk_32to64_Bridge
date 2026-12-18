# SPDX-License-Identifier: MIT
import subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class Owner(unittest.TestCase):
    def test_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'handoff'
            subprocess.run(['g++','-O2','-std=c++17','-pthread','-I',str(ROOT/'scripts'),
                            str(ROOT/'tests/test_m124_owner.cpp'),'-o',str(exe)],check=True)
            subprocess.run([exe],check=True,cwd=tmp,timeout=20)
