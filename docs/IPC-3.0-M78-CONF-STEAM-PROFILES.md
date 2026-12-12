# M78 real bridge.conf profiles — Steam launch; no Python process launcher

This **isolated research integration** adds one exact key to the genuine
x86 Client and x64 Host's existing `bridge.conf` parser. Both processes
already read the same game `bin/.l4d2bridge/bridge.conf` when started
normally. Change it only while **both game and Host are completely closed**.

```ini
experimental.m78Profile = A
```

A = Host NativeScalar Draw + native VB/IB v5 uploads; B = Direct v3
Draw + v5; C = texture v4 Direct Draw + v5. All three request a
bounded M75 end-of-Host-session summary. Original v3/v4/v5 ABI,
release main, texture payload, and all synchronizing replies unchanged.
Other existing Bridge options remain untouched.

The current M77 builds **DO NOT support this key**. The research candidate
will be released only after actual x86→x64 paired Windows CI, including
three dedicated contradicted-environment **config A/B/C test modes**, and
real M75 Host `M78_PROFILE_SESSION` provenance have passed.

When this is built and verified, use the normal Steam launch options:

`-vulkan -insecure -windowed`

The script `m78_field_suite.py launch` is no longer a prerequisite or
the recommended game entry. CI-only Native PSCS tests continue to use
original `LDB_*` env flags if `experimental.m78Profile` is missing.
An invalid nonempty profile disables the four controlled routes and
emits `invalid`; it is not a performance sample. M78 profiles do not
disable unrelated debug env flags; S4 rejects invalid detailed logs.

For each genuine Host session an end-of-loop M75 route receipt and
a matching M78 profile receipt are emitted. S4 must match GUID and PID,
require the exact config profile and reject duplicate/unknown sessions.
A config selection is not proof of game FPS or unique executed DXVK
route: actual M75 Draw counts remain independently authoritative.

**Note:** the earlier `igvk32.dll+8AD446` crash is not attributed to
the Python launcher without a crash dump. Changing startup policy
reduces confounders; any recurring Vulkan driver exception still needs
a separate backend/driver/log compatibility investigation.
