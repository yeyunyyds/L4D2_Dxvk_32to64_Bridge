# M89 Shader-v5 map-free prefix hint (research, unverified game FPS)

The M80 Host calls the full `ldb_m80::build` resource-map snapshot on
every native packet under v5, even when the packet has no shader constant.
That fails v5 eligibility only *after* resolving resources, so Host
resolves the same IDs a second time in the existing v4 builder.

M89 checks only 16-byte original Native record headers (two bounds, exact
record count, constant+Draw present). Without both, no v5 work can
happen; skip wasted map lookup and retain the original v4 fallback.
With both, full original M80 resource preflight and actual DXVK v5
receiver are unchanged. This is not a protocol change and does not
alter renderer state or Host COM replay.

Sits only on top of completed M88 logging fix. Its unit tests assert
rejection of shader-less, malformed, truncated, missing-Draw prefixes.
The real x86/x64/DXVK triple parity CI is mandatory. No in-game FPS
benefit claimed; preserve M90 as separate single-variable log-fix
test before comparing any optional M89 optimization.
