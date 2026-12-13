# SPDX-License-Identifier: MIT
"""Only synthetic logs; never publish genuine game logs to GitHub."""
import importlib.util
from pathlib import Path
import unittest
import tempfile
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 's1_m105_p0_present_chronology.py'
spec = importlib.util.spec_from_file_location('s1_chronology', SCRIPT)
s1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s1)


def row(clock, text):
    return f'[2026-12-12 23:48:{clock}] [info] {text}\n'


class TimelineTests(unittest.TestCase):
    def test_known_9point7s_prior_to_reset_is_not_present_block(self):
        c = (row('00.000','M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1') +
             row('00.009','M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1') +
             row('00.010','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0') +
             row('09.700','M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=2') +
             row('09.705','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2 hr=0') +
             row('09.900','M105_GAME_CLIENT_RESET_BLOCKED method=Reset draw_mode=0'))
        h = row('03.000', 'M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1') + row('03.010', 'M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0')
        x = s1.classify(c,h)
        self.assertEqual(x['client_swap_present_count1_to_count2_return_gap_ms'],9695)
        self.assertEqual(x['client_return1_to_enter2_gap_ms'],9690)
        self.assertEqual(x['client_swap_present_enter_to_return_ms'], {'1':10,'2':5})
        self.assertEqual(x['reset_blocked_after_second_client_return'], True)
        self.assertEqual(x['evidence_stage'], 'CLIENT_TWO_PRESENT_CALLS_LOCATED_NO_CAUSAL_ATTRIBUTION')
        self.assertFalse(x['cross_process_time_join_allowed'])
        self.assertIsNone(x['host_session_device_authenticated'])
        self.assertFalse(x['displayed_pixels_updated_proven'])
        self.assertFalse(x['causal_root_cause_proven'])

    def test_present_itself_can_be_slow_without_assigning_root_cause(self):
        c = (row('00.000', 'M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1') +
             row('09.700', 'M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0') +
             row('09.701', 'M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=2') +
             row('09.710', 'M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2 hr=0'))
        x=s1.classify(c,'')
        self.assertEqual(x['client_swap_present_enter_to_return_ms']['1'], 9700)
        self.assertEqual(x['client_return1_to_enter2_gap_ms'], 1)
        self.assertFalse(x['causal_root_cause_proven'])

    def test_sampled_host_paths_not_joined_by_count(self):
        h=(row('01.000','M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1')+
           row('01.001','M105_GAME_HOST_PRESENT_RETURN path=DEVICE count=1 hr=0'))
        x=s1.classify('',h)
        self.assertFalse(x['host_sampled_present_spans'][0]['both_events_sampled'])
        self.assertIsNone(x['host_sampled_present_spans'][0]['enter_to_return_ms'])

    def test_no_clock_or_reverse_clock_or_duplicate_fails_closed(self):
        c=('M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1\n'+
           'M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2\n')
        self.assertIsNone(s1.classify(c,'')['client_swap_present_count1_to_count2_return_gap_ms'])
        c=(row('09.700','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1')+
           row('00.000','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2'))
        self.assertIsNone(s1.classify(c,'')['client_swap_present_count1_to_count2_return_gap_ms'])
        c=(row('00.000','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1')+
           row('01.000','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1')+
           row('09.700','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2'))
        self.assertEqual(s1.classify(c,'')['evidence_stage'], 'AMBIGUOUS_DUPLICATE_EVENT_COUNTS')

    def test_midnight_full_date_and_time_only_refusal(self):
        c=('[2026-12-12 23:59:59.900] M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1\n'+
           '[2026-12-13 00:00:00.100] M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2\n')
        self.assertEqual(s1.classify(c,'')['client_swap_present_count1_to_count2_return_gap_ms'],200)
        c=('[23:59:59.900] M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1\n'+
           '[00:00:00.100] M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2\n')
        self.assertIsNone(s1.classify(c,'')['client_swap_present_count1_to_count2_return_gap_ms'])

    def test_reset_earlier_than_gap_does_not_misattribute(self):
        c=(row('00.000','M105_GAME_CLIENT_RESET_BLOCKED method=Reset draw_mode=0')+
           row('01.000','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1')+
           row('10.700','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2'))
        x=s1.classify(c,'')
        self.assertEqual(x['reset_blocked_after_second_client_return'],False)
        self.assertEqual(x['client_swap_present_count1_to_count2_return_gap_ms'],9700)


    def test_zip_two_sessions_strict_pairing_no_cross_join(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'logs.zip'
            with zipfile.ZipFile(p, 'w') as z:
                z.writestr('a/bridge-client.log',
                           row('00.000','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1') +
                           row('09.700','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2'))
                z.writestr('a/bridge-host-x64.log',
                           row('01.000','M105_GAME_HOST_PRESENT_ENTER path=DEVICE count=1'))
                z.writestr('b/bridge-client.log',
                           row('00.000','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1') +
                           row('00.005','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2'))
                z.writestr('b/bridge-host-x64.log', '')
            x=s1.analyze_zip(p)
            self.assertEqual(x['session_count'], 2)
            self.assertEqual([v['client_swap_present_count1_to_count2_return_gap_ms']
                              for v in x['sessions']], [9700, 5])
            self.assertFalse(x['cross_session_event_join_allowed'])
            self.assertFalse(x['gameplay_freeze_fixed_proven'])

    def test_zip_missing_pair_is_not_repaired_from_other_session(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'logs.zip'
            with zipfile.ZipFile(p, 'w') as z:
                z.writestr('a/bridge-client.log','M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1')
                z.writestr('b/bridge-host-x64.log','M105_GAME_HOST_PRESENT_RETURN path=DEVICE count=1')
            x=s1.analyze_zip(p)
            self.assertEqual(x['session_count'],2)
            self.assertTrue(all(v['evidence_stage']=='MISSING_PAIRED_CLIENT_OR_HOST_LOG'
                                for v in x['sessions']))
            self.assertTrue(all(not v['displayed_pixels_updated_proven']
                                for v in x['sessions']))

    def test_zip_duplicate_and_traversal_and_large_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'logs.zip'
            with zipfile.ZipFile(p, 'w') as z:
                z.writestr('a/bridge-client.log','one')
                z.writestr('a/bridge-client.log','two')
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                s1.analyze_zip(p)
            with zipfile.ZipFile(p, 'w') as z:
                z.writestr('../bridge-client.log', 'wrong')
            with self.assertRaisesRegex(ValueError,'noncanonical'):
                s1.analyze_zip(p)
            with zipfile.ZipFile(p, 'w',compression=zipfile.ZIP_DEFLATED) as z:
                z.writestr('a/bridge-client.log', 'x'*(16*1024*1024+1))
            with self.assertRaisesRegex(ValueError,'oversized'):
                s1.analyze_zip(p)


if __name__=='__main__':
    unittest.main()
