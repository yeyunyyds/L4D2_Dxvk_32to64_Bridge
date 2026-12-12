# M80 nine-mode source evidence and legacy seven-mode packager

The real C66 x86 Client/x64 Host/custom DXVK test now covers nine modes,
including real nonnull programmable Pixel Shader scalar and S1 v5 Draw
routes. The preexisting M77 packager correctly accepts EXACTLY seven
M73/M74 actual Host provenance rows. No weakening is acceptable.

`split_m80_verified_receipts.py` refuses to project unless all nine
finished and the two shader modes have 16 real VS/PS Float4 records,
8 direct v5 Draws, 8 scalar control Draws, one Reset, correct UID
ownership, and full-frame parity (distinct from the fixed-function
textured reference). It calls the ORIGINAL seven-mode validators.

Output consists of the seven untouched original real sessions for the
unchanged M77 packager, original full nine-mode source receipts plus
SHA256-bound M80 attestation for independent review. Profile A package
is NOT a live L4D2 Shader v5 gameplay test: gaming FPS and color parity
remain unverified. Original M79 AppHang report is independently recorded.
