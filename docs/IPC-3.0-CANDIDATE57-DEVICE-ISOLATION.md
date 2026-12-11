# C57 — real DXVK cross-device lifetime/identity isolation

**Experimental branch only.** This is a DXVK receiver correctness test, not a full game session, and does not change IPC, graphics state or release packaging.

C51/C54 proved that the v3 receiver can map original Bridge resource IDs to Host-local DXVK resources, validate typed COM identity, bind and draw. C56 separately validated that the shared C53 **source map** rejects released IDs and resolves recycled numeric IDs to the new Host-local pointer. Those facts still do not establish **device ownership isolation**.

C57 extends the existing real D3D9 device/pixel parity test to create a **second real DXVK D3D9 device** from the exact same customized DLL. It submits a genuine Native State→VB/IB→Draw batch to that second device, but supplies VB/IB resources created by the first device. A correct receiver must return `Status::Unsupported`, with `executed=0` and unchanged foreign-device RenderState. It also submits the same valid batch under a deliberately wrong original device object ID and requires preflight rejection before changing state. These checks use the actual DXVK COM implementation and device ownership checks, not fake pointer tokens.

The real-host Reset path is a separate C55 gate. **Do not mark C57 passed before the real DXVK Windows CI emits `C57_REAL_DXVK_FOREIGN_DEVICE_AND_OBJECT_ID_REJECT_PASS`.** C57 does not exercise concurrent Release/Draw races or genuine cross-process source handle recycling.

## Verified real DXVK receiver outcome

[Windows CI #48752465862](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48752465862) completed SUCCESS and printed `C57_REAL_DXVK_FOREIGN_DEVICE_AND_OBJECT_ID_REJECT_PASS`. This is the actual modified x64 DXVK COM/device receiver with a second genuine D3D9 device; it did not execute any command (`executed=0`) when the first device's VB/IB or an incorrect device object ID were supplied. C54 and C55 also passed in the same run. This is preflight device isolation, not concurrent release proof.
