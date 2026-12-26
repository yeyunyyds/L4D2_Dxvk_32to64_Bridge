#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Mutation tests for C38 source fail-closed contract."""
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("c38_audit", HERE.parent / "scripts/check_c38_submission.py")
c38 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c38)

CLIENT = '''static Result submitNativeScalar(
std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex,
lock.lock();
pbCmdInProgress->exchange(true
s_commandOwned=true;
const auto uid=static_cast<uint32_t>(s_cmdUID);
q->pending()&&q->due( )&&!q->flush()
bridge_exception::recordCommand(true
uidOut=uid;
q->submitNative(
pbCmdInProgress->store(false
++s_cmdUID;++s_cmdCounter;s_commandOwned=false;
#endif""")
''' + 'DeviceBridge::submitNativeScalar(' * 8 + '''
SEND_OPTIONAL_SERVER_RESPONSE(hr,h.uid);
'''
MODEL = 'class PreUidOrderedPublisher {}; bool response_required = true;'

class SubmissionAuditTest(unittest.TestCase):
    def test_minimal_contract(self):
        c38.audit(CLIENT, MODEL, '')

    def test_mutation_fail_closed(self):
        changes = [
            CLIENT.replace('lock.lock();', '/* removed lock */'),
            CLIENT.replace('++s_cmdUID;++s_cmdCounter;', '++s_cmdCounter;'),
            CLIENT.replace('SEND_OPTIONAL_SERVER_RESPONSE(hr,h.uid);', '/* omitted */'),
            CLIENT.replace('DeviceBridge::submitNativeScalar(', 'OtherSubmit(', 1),
            CLIENT.replace('const auto uid=static_cast<uint32_t>(s_cmdUID);',
                           'const auto uid=static_cast<uint32_t>(s_cmdUID + 1);'),
        ]
        for changed in changes:
            with self.subTest(change=changed[-110:]):
                with self.assertRaises(ValueError):
                    c38.audit(changed, MODEL, '')
        with self.assertRaises(ValueError):
            c38.audit(CLIENT, MODEL, 'PreUidOrderedPublisher prod;')
        with self.assertRaises(ValueError):
            c38.audit(CLIENT, 'no model', '')

if __name__ == '__main__':
    unittest.main()
