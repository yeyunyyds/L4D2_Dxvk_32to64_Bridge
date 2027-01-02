# SPDX-License-Identifier: MIT
"""Source-only checks. Run with python -B tests/test_m129_plugins.py [staged src]."""
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import m129_plugins as plugin

SRC=Path(sys.argv.pop()) if __name__=='__main__' and len(sys.argv)==2 and Path(sys.argv[1]).is_dir() else None


class Plugin(unittest.TestCase):
    @unittest.skipUnless(SRC,'pass staged sources')
    def test_exit_dialog(self):
        host=(SRC/'server/main.cpp').read_text(encoding='utf8')
        case=host.split('case Bridge_Terminate:',1)[1].split('break;',1)[0]
        self.assertLess(case.index('hev2ClientExit.onTerminate();'),case.index('done = true;'))
        self.assertEqual(host.count('hev2ClientExit.onTerminate();'),1)
        callback=host.split('void CALLBACK OnClientExited(',1)[1].split('bool RegisterExitCallback(',1)[0]
        self.assertRegex(callback,r'(?s)logPeerExit\(.*if \(hev2ClientExit.shouldCheckReport\(showClientExitCrashDialog\)\) \{\s*l4d2_peer_error::show\("client", exitCode, showClientExitCrashDialog\);\s*\}\s*bridge_exception::terminateAfterPeerException\(\);')

    def test_sdk_v2(self):
        sdk=(plugin.SDK/'hev2.h').read_text(encoding='utf8')
        self.assertIn('LDBHostExtensionGetApiV2',sdk)
        impl=(plugin.HERE/'m129_host.h').read_text(encoding='utf8')
        self.assertNotIn('LDBHostExtensionGetApiV1',impl)
        self.assertNotIn('LDBHostExtension.dll',impl)
        self.assertIn('Version=2,',(plugin.SDK/'host_extension_client_api.h').read_text())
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
        self.assertIn('ldb_host::idlePeek(',read(util/'util_bridgecommand.cpp'))
        self.assertEqual(read(util/'hev2_schedule.h'),read(plugin.HERE/'hev2_schedule.h'))
        host=read(SRC/'server/main.cpp')
        self.assertEqual(host.count('ldb_host::initialize('),1)
        self.assertLess(host.index('GetProcAddress(ghModule, "Direct3DCreate9")'),host.index('ldb_host::initialize('))
        self.assertLess(host.index('ldb_host::initialize('),host.index('gpD3D = Direct3DCreate9('))
        for op in ('Activate','Message'):
            self.assertEqual(client.count('Commands::Bridge_HostExtension'+op),1)
            self.assertEqual(host.count('case Bridge_HostExtension'+op+':'),1)
        for event in ('Present','Reset'):
            for when in ('Before','After'):
                self.assertEqual(host.count('ldb_host::dispatch(ldb_host::'+when+event),2)
        self.assertIn('ldb_host::streams().count(pHandle)',host)
        self.assertIn('ldb_host::streams().erase(pD3DDeviceHandle)',host)
        self.assertEqual(host.count('ldb_host::routePresent('),2)
        self.assertEqual(host.count('ldb_host::primarySwapchain = ldb_host::isPrimarySwapchain;'),1)
        route=(plugin.HERE/'hev2_route.h').read_text(encoding='utf8')
        self.assertIn('primaryOutputTarget(device,chain)',route)
        self.assertNotIn('outputSurface && !chain',route)
        for when in ('Before','After'):
            self.assertEqual(host.count('ldb_host::dispatch(ldb_host::'+when+'Draw'),4)
        for name in ('host_extension_api.h','host_extension_client_api.h','hev2.h','hev2_present.h','hev2_latest.h'):
            self.assertEqual(read(util/name),read(plugin.SDK/name))

if __name__=='__main__':unittest.main()
