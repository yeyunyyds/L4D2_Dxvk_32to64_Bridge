# SPDX-License-Identifier: MIT
"""Check the actual version/patch pair, including in shallow checkouts."""
from hashlib import sha256

PAIRS = {
    ('2e2fb4f506f3685f920a391c93c20293c9abb742cfc74456834bf4aaf0dd1c2b',
     '1bf042a155620f6263194d83af5c7e643f5def521514b40a1950e6f8fbdced76'):
        ('v1.3.7', '77c654d4f66bc0b0612460cd0ced8e4a68ca427f'),
    ('c28fcca53637bc88e124af1725df13cb98c69dedefd62fb3cdbe1cdb6b760624',
     '836988252abb96ab1ee3f5b3f0207383d8512528978566debd07cff45e0418bf'):
        ('v2.0.0', '0750c0e1d12cbc830e33420df2e2514d72180fda'),
}


def identify(root):
    digests = tuple(sha256((root / p).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
                    for p in ('VERSION', 'patches/l4d2-bridge.patch'))
    if digests not in PAIRS:
        raise RuntimeError(f'Unsupported PSCS VERSION / bridge patch pair: {digests}')
    return PAIRS[digests]


def patch_blob(root):
    # The reviewed mainline delta affects shutdown diagnostics, not Reset,
    # implicit COM references or the IPC transport. Pin the exact Git objects.
    return {
        'v1.3.7': 'e98cff72056a3cfba1e55f3f61b5134b3e15348d',
        'v2.0.0': 'fc03c502aa04bb852d1d566dbcc7aabed49b7df9',
    }[identify(root)[0]]
