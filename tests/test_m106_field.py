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
        client.write_bytes(client.read_bytes()+b'M109_SOURCE M108_LITE M111_CLIENT M124_OWNER M118_CLIENT M120_LEASE M123_DETAIL M117_WINDOW')
        host=f.paths['host']
        host.write_bytes(host.read_bytes()+b'M111_HOST M117_WINDOW M123_DETAIL')
        f.build()
        src=f.paths['out']
        out=src.with_name('field.zip')
        with self.assertRaises(ValueError):
            field.build(src,out,fixture.SOURCE,'other')
        field.build(src,out,fixture.SOURCE,'LOCAL-CI-NO-GAME')
        with zipfile.ZipFile(out) as z:
            self.assertIn(b'client.m105OriginalGameSession = False',z.read(field.lab.OUT_CONFIG))
            for i in (0,2):
                cfg=z.read('M124-DIRECT.bridge.conf' if i else 'M124-MODE0.bridge.conf').decode()
                self.assertIn('client.m105OriginalGameSession = True',cfg)
                self.assertIn(f'client.m105OriginalDrawMode = {i}',cfg)
                self.assertIn('forceX64Server = True',cfg)
            for mode,name in enumerate(('DIRECT','LEASE','SINGLE','OWNER','OWNER2','MINIMAL')):
                cfg=z.read(f'M124-{name}.bridge.conf').decode()
                self.assertIn('client.m109Features = 7',cfg)
                self.assertIn(f'client.m111Mode = 2',cfg)
                self.assertIn('client.m112Mode = 4',cfg)
                self.assertIn('client.m105OriginalDrawMode = 2',cfg)
                self.assertIn('client.m116Mode = 0',cfg)
                self.assertIn('eliminateRedundantSetterCalls = False',cfg)
                self.assertIn('client.m118Fast = False',cfg)
                self.assertIn('client.m119Probe = False',cfg)
                self.assertIn(f'client.m120Lease = {mode!=0}',cfg)
                self.assertIn('client.m121Inline = False',cfg)
                self.assertIn(f'client.m122Front = False',cfg)
                self.assertEqual(cfg.count('threadSafetyPolicy = '),1)
                self.assertIn(f'threadSafetyPolicy = {[1,1,2,1,2,2][mode]}',cfg)
                self.assertIn(f'client.m124Mode = {[0,0,0,1,1,2][mode]}',cfg)
                for side in ('client','server'):
                    self.assertIn(f'{side}.m117Audit = False',cfg)
                self.assertIn('client.m115Continuous = 0',cfg)
            for path,digest in json.loads(z.read(field.INFO))['files_sha256'].items():
                self.assertEqual(field.sha(z.read(path)),digest)
