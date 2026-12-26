# SPDX-License-Identifier: MIT
"""C53 original Writer source-locked Reset ordinal + UID frontier contract."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
class C53ResetOrdinalSource(unittest.TestCase):
    def test_c53_original_command_counter_increments_in_dtor_not_ctor(self):
        patch=(ROOT/"patches/l4d2-bridge.patch").read_text(encoding="utf-8")
        start=patch.index("+DECL_COMMAND_FUNC(, Command, Commands::D3D9Command")
        finish=patch.index("+DECL_COMMAND_FUNC(, ~Command)",start)
        sub=patch[start:finish]
        self.assertNotIn("+  ++s_cmdCounter;",sub)
        self.assertIn("+  ++s_cmdCounter;",patch[finish:finish+4000])
        self.assertIn("+    m_exceptionContext.setUid(s_cmdUID);",sub)
    def test_reset_offer_uses_pre_destructor_original_ordinal(self):
        c=(ROOT/"experiments/ipc-3.0/direct-span/m105_original_create_device_client.h").read_text(encoding="utf-8")
        self.assertIn("uint64_t(command.get_counter())==priorOrdinal &&",c)
        self.assertNotIn("uint64_t(command.get_counter())==priorOrdinal+1",c)
        self.assertIn("uint32_t(command.get_uid())==reservedUid",c)
        self.assertIn("m105SealOriginalWriterForReset",c)
        self.assertIn("m105FinishOriginalResetAfterAck",c)
    def test_genuine_unrelated_original_ordered_hello_still_unchanged(self):
        c=(ROOT/"experiments/ipc-3.0/direct-span/m105_original_create_device_client.h").read_text(encoding="utf-8")
        self.assertIn("uint64_t(command.get_counter()),challenge",c)
        self.assertIn("uint32_t(command.get_uid())",c)
if __name__=="__main__":unittest.main()
