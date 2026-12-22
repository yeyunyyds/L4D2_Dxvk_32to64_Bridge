# RC.2 DXVK backend source preparation

Source staging only. Keep the Client, both Hosts and bridge.conf from RC.2 build 50768888067. The only prospective replacement is bin/.l4d2bridge/d3d9vk_x64.dll. No release payload or automatic upstream update is produced here.

## Inputs

Use Python 3.10+, Git, clean checkouts at the listed revisions and a new output directory outside all inputs. Use a full DXVK clone with the target revision reachable from a branch/tag. The upstream submodules and Windows build tools are separate build prerequisites.

| Input | Revision |
| --- | --- |
| LDB S1 | ce8da1f35bc0b606bb85de0743aa9414d4783a4c |
| LDB RC2 with issue 197 | cf7129bcd100a8e23d735cee36085c36d07d4bf7 |
| NVIDIA dxvk-remix bridge/src/util/util_commands.h | 9aa74f8dfad2188efbd0f717c64d9f8fa909787e |
| doitsujin/dxvk v2.3.1 | 037d0fa1ad093065b18dad968d5898cbcd143e0e |
| doitsujin/dxvk v2.6.1 | 2b1a284f8453baa2bd193709b67e5183074c74ba |
| doitsujin/dxvk v3.2.1 | 83247ae03db742faee609d31619a86dcdbfe0a3e |

Run this script from the prep branch and provide two separate clean LDB input checkouts. Example for a DXVK checkout at v3.2.1

```sh
python tools/dxvk-port/prepare.py v3.2.1 ../dxvk ../ldb-s1 ../ldb-rc2 ../util_commands.h ../stage321
```

The tool checks Git revisions and LF-normalized file hashes, clones DXVK under output/dxvk-s1 and assembles disposable backend scripts in output/ldb. It copies only required inputs. Older stage messages still use their original 261 names. Use port.json for the actual upstream revision. On failure discard the incomplete output. No output is a release package.

## Comparison

All three passed local source generation using file snapshots and local fixture Git revisions. Production revision checks against full clones, Windows compilation and runtime behavior of the new ports remain untested. receiver.json pins the five common generated files to the 2.6.1 baseline. This checks source parity only.

* 2.6.1 uses the original transformation chain. Keep this as the default.
* 2.3.1 uses AllocCsChunk as the private declaration anchor for C48. C62 lock/unlock extraction and M107 device methods staged. M79 is explicitly absent. Review allocation, bind failure cleanup and existing storage lifetime for direct Vulkan buffer/image allocation before claiming equivalent coverage. No assignStorage is present.
* 3.2.1 changes the C45 marker position inside QueryInterface while retaining upstream D3D9Ex eligibility. Shader v5 and M107 use D3D9ShaderType. M79 guards storage before moving m_storage in dxvk_buffer.cpp. Image and constructor rollback transforms staged unchanged.
* M107 shares ten native method bodies and instruments 24 public entry points. Retest native method locking, constant types, C62 buffer writes and COM ownership after every upstream change.

## Next checks

Build the x64 D3D9 DLL independently, starting with 3.2.1. Verify LdbDxvkM105QueryDirectSpanReceiverV2, the RC.2 fingerprint, real pixel probes, UID wrap and device reset. Exercise buffer and image allocation failures and verify cleanup. Use the unchanged RC.2 Host for real-game testing. Preserve a rollback copy of the original DLL. Add future stable versions by exact revision after inspecting upstream differences and rerunning checks.
