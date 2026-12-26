# SPDX-License-Identifier: MIT
"""Source-only checks. Run with python -B tests/test_m129_plugins.py [staged src]."""
from pathlib import Path
import hashlib
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import m129_plugins as plugin

SRC=Path(sys.argv.pop()) if __name__=='__main__' and len(sys.argv)==2 and Path(sys.argv[1]).is_dir() else None


class Plugin(unittest.TestCase):
    def test_sdk_exact_ldgf(self):
        for name,digest in [
            ('host_extension_api.h','189468f5682c909b4fd7db8e55f02d31552950f200e9f6d89458bfe83852d856'),
            ('host_extension_client_api.h','bbdd7526666c7377e21b8716b0302364f9b5ec06c07f40af94c503b8af39de93')]:
            data=(plugin.SDK/name).read_text(encoding='utf8').encode()
            self.assertEqual(hashlib.sha256(data).hexdigest(),digest)
        self.assertEqual((ROOT/'config/bridge.conf').read_text(encoding='utf8').count('server.plugins = False'),1)

    def test_no_opcode_reuse(self):
        data='    Bridge_TestReadbackRecovery = 0xff00,\n    case Bridge_TestReadbackRecovery:'
        self.assertIn('Bridge_HostExtensionMessage = 0xff02',plugin.commands(data))
        for tag in ('0xff01','0xFF02'):
            with self.assertRaises(ValueError):plugin.commands(data+tag)

    @unittest.skipUnless(SRC,'pass the staged bridge/src directory')
    def test_order(self):
        util=SRC/'util'
        read=lambda p:p.read_text(encoding='utf8')
        impl=read(util/'util_bridgecommand.cpp')
        writer=impl.split('DECL_COMMAND_FUNC(, Command,')[1].split('DECL_COMMAND_FUNC(Result, finish)')[0]
        self.assertLess(writer.index('m_mutex.lock()'),writer.index('m105AdmitOriginalCommandUnderWriterLock'))
        self.assertLess(writer.index('m105AdmitOriginalCommandUnderWriterLock'),writer.index('commands->begin('))
        gate=read(util/'util_bridgecommand.h').split('static bool m105AdmitOriginalCommandUnderWriterLock')[1]
        self.assertLess(gate.index('m108FlushLocked()'),gate.index('admitOriginalCommand('))
        self.assertIn('commands->finish(force)',impl)
        for name in ['ipc_c32_message_queue.h','ipc_full/message_queue.h','ipc_full/m108_stream.h','util_bridgecommand.h']:
            self.assertNotIn('HostExtension',read(util/name))
        client=read(SRC/'client/d3d9_device.cpp')
        self.assertIn('true,uid,5000',client)
        self.assertIn('m_hostExtensionThread!=tid',client)
        self.assertIn('bytes>ldb_extension::MaxPayload',client)
        self.assertNotIn('HostExtension',read(SRC/'client/lockable_buffer.h'))
        host=read(SRC/'server/main.cpp')
        for op in ('Activate','Message'):
            self.assertEqual(client.count('Commands::Bridge_HostExtension'+op),1)
            self.assertEqual(host.count('case Bridge_HostExtension'+op+':'),1)
        for event in ('Present','Reset'):
            for when in ('Before','After'):
                self.assertEqual(host.count('ldb_host::dispatch(ldb_host::'+when+event),2)
        self.assertIn('ldb_host::streams().count(pHandle)',host)
        self.assertIn('ldb_host::streams().erase(pD3DDeviceHandle)',host)
        for name in ('host_extension_api.h','host_extension_client_api.h'):
            self.assertEqual(read(util/name),read(plugin.SDK/name))

if __name__=='__main__':unittest.main()
