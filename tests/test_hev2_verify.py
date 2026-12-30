# SPDX-License-Identifier: MIT
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from hev2_verify import PLUGIN_ID, verify_logs, verify_zip


class Field(unittest.TestCase):
    def test_pair(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            producer,observer=[root/f'HEV2-{PLUGIN_ID+i}.log' for i in range(2)]
            events=[(1,1,2,0),(4,1,2,1),(5,1,3,1),(6,4,5,1),(2,4,5,1)]
            def write(sequence):
                rows=[f'event={e} device=1 gen={g} frame={f} vk=1 callbacks={n} shared={n} timed=0 failed=0 native_ns=0 plugin_ns=0'
                      for e,g,f,n in sequence]
                producer.write_text('\n'.join(rows))
                observer.write_text('\n'.join(row+f' routed={item[-1]}' for row,item in zip(rows,sequence)))
            write(events)
            self.assertEqual(verify_logs(root)['resets'],1)
            for seq in (events[:-1], events*2, events[:3]+[(6,1,5,1),(2,1,5,1)]):
                write(seq)
                with self.assertRaises(ValueError):
                    verify_logs(root)
            for old,new in [('routed=1','routed=0'),('shared=1','shared=0'),('vk=1','vk=0'),('failed=0','failed=1')]:
                write(events)
                observer.write_text(observer.read_text().replace(old,new))
                with self.assertRaises(ValueError):
                    verify_logs(root)
            with self.assertRaises(ValueError):
                verify_zip(producer)


if __name__=='__main__':
    unittest.main()
