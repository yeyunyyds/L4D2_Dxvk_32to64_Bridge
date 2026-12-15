# S2 handoff to M #180 combined diagnostic field package

M #180 actual original C53 reoffer caller CI #49483124707 succeeded but did not stage or enable the S2 writer/native/live observer. Do not infer S2 logs exist merely from merged PRs. #178 actual original x86 CI #49482385631 is terminal SUCCESS, ready for M merge. M retains the only combined package and source provenance.

## Source order (fresh disposable C53 tree)
Run all M #180 stages through actual Client32 post-Reset/ResetEx second 0xfffd reoffer. This must precede #172, because #180 requires the exact #162 sender digest and #172 augments that sender's authenticated arm callback. Then:
```
python scripts/m105_s2_compose_package_source.py --live
```
This requires merged #178, composes #169 -> #172 -> #178, verifies the intermediate receipts and records final SHA256 of actual Client32 C++/headers (not the pre-S2 sender hash). It does not patch the M Reset/ResetEx caller or its mode restore. Do not invoke previous S2 stages separately; no duplicate staging. Without --live the script is for narrower offline composition testing only, not the recommended field image.

Use all emitted `required_client_compile_defines` in the same x86 Client32 build, in addition to the M Host64 COMMIT and S1/S3 flags used by the matching Host. No need for process-global route-counter #153/#158 flag for the coherent typed/native coverage; avoid unnecessary additional instrumentation. The flags are compiled diagnostics, not bridge.conf options; initial/new game session still explicitly opt-in. Check final PE machine 0x14c, source SHA manifest, and actual PE ASCII or UTF-16 marker strings M105_M_REAL_CLIENT32_NEXT_FFFD_REARM, M105_S2_WRITER_PUBLISHED_OLD_DRAIN, M105_S2_NATIVE_DRAW_OLD_DRAIN, M105_S2_DRAW_LIVE_SOURCE. Preserve compiler log and final source/PE SHA in the single M package manifest.

These samples are partial scalar source counts only, never entire Draw API denominator, Host/DXVK execution, GPU completion, or independent FPS evidence. Native acceptance can be pending. Terminal old-drain source cut differs from live active-epoch sample. Do not synthesize an S4 terminal row, and keep performance instrumentation overhead explicitly uncalibrated until measured. No separate player ZIP or repeated Mode0 test.
