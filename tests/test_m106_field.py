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
        client.write_bytes(client.read_bytes()+b'client.m125Raw client.m120Lease M118_CLIENT M123_DETAIL M117_WINDOW')
        host=f.paths['host']
        host.write_bytes(host.read_bytes()+b'M117_WINDOW M123_DETAIL')
        f.build()
        src=f.paths['out']
        out=src.with_name('field.zip')
        with self.assertRaises(ValueError):
            field.build(src,out,fixture.SOURCE,'other')
        field.build(src,out,fixture.SOURCE,'LOCAL-CI-NO-GAME')
        with zipfile.ZipFile(out) as z:
            self.assertIn(b'client.m105OriginalGameSession = False',z.read(field.lab.OUT_CONFIG))
            for i in (0,2):
                cfg=z.read('M125-SYNC.bridge.conf' if i else 'M125-MODE0.bridge.conf').decode()
                self.assertIn('client.m105OriginalGameSession = True',cfg)
                self.assertIn(f'client.m105OriginalDrawMode = {i}',cfg)
                self.assertIn('forceX64Server = True',cfg)
            for mode in (False,True):
                name='RAW' if mode else 'SYNC'
                cfg=z.read(f'M125-{name}.bridge.conf').decode()
                self.assertIn('client.m109Features = 7',cfg)
                self.assertIn(f'client.m111Mode = 2',cfg)
                self.assertIn('client.m112Mode = 4',cfg)
                self.assertIn('client.m105OriginalDrawMode = 2',cfg)
                self.assertIn('client.m116Mode = 0',cfg)
                self.assertIn('eliminateRedundantSetterCalls = False',cfg)
                self.assertIn('client.m118Fast = False',cfg)
                self.assertIn('client.m119Probe = False',cfg)
                self.assertIn(f'client.m120Lease = True',cfg)
                self.assertIn('client.m121Inline = False',cfg)
                self.assertIn(f'client.m122Front = False',cfg)
                self.assertEqual(cfg.count('threadSafetyPolicy = '),1)
                self.assertIn(f'threadSafetyPolicy = 2',cfg)
                self.assertNotIn('client.m125RawMode =',cfg)
                self.assertIn(f'client.m125Raw = {mode}',cfg)
                normalized=cfg.replace(f'client.m125Raw = {mode}','client.m125Raw = False')
                self.assertEqual(normalized,z.read('M125-SYNC.bridge.conf').decode())
                for side in ('client','server'):
                    self.assertIn(f'{side}.m117Audit = False',cfg)
                self.assertIn('client.m115Continuous = 0',cfg)
            for path,digest in json.loads(z.read(field.INFO))['files_sha256'].items():
                self.assertEqual(field.sha(z.read(path)),digest)
