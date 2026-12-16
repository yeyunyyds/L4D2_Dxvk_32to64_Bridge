import json
import unittest
import zipfile
import test_m105_m_complete_true_c53_game_lab_package as fixture
import m106_field as field

class Field(unittest.TestCase):
    def test_pair(self):
        f=fixture.FullOriginalGamePackage()
        f.setUp()
        self.addCleanup(f.tearDown)
        f.paths['config']=fixture.ROOT/'config/bridge.conf'
        client=f.paths['client']
        dll=f.paths['dxvk']
        dll.write_bytes(dll.read_bytes()+b'LdbM107ReadThreadCounters')
        client.write_bytes(client.read_bytes()+b'M109_SOURCE M108_LITE')
        f.build()
        src=f.paths['out']
        out=src.with_name('field.zip')
        with self.assertRaises(ValueError):
            field.build(src,out,fixture.SOURCE,'other')
        field.build(src,out,fixture.SOURCE,'LOCAL-CI-NO-GAME')
        with zipfile.ZipFile(out) as z:
            self.assertIn(b'client.m105OriginalGameSession = False',z.read(field.lab.OUT_CONFIG))
            for i in (0,2):
                cfg=z.read('M110-ABC.bridge.conf' if i else 'M110-MODE0.bridge.conf').decode()
                self.assertIn('client.m105OriginalGameSession = True',cfg)
                self.assertIn(f'client.m105OriginalDrawMode = {i}',cfg)
                self.assertIn('forceX64Server = True',cfg)
            for name,packet,direct in [('ABC',0,0),('PACKET',1,0),('REUSE',2,0),('DIRECT',2,1)]:
                cfg=z.read(f'M110-{name}.bridge.conf').decode()
                self.assertIn('client.m109Features = 7',cfg)
                self.assertIn(f'client.m110Packet = {packet}',cfg)
                self.assertIn(f'client.m110Direct = {direct}',cfg)
                self.assertIn('client.m105OriginalDrawMode = 2',cfg)
            for path,digest in json.loads(z.read(field.INFO))['files_sha256'].items():
                self.assertEqual(field.sha(z.read(path)),digest)
