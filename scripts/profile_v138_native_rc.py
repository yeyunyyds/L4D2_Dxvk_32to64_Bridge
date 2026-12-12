#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C19 RC representative C8/C32 mixed-command paired fixture, NOT game FPS."""
import profile_pscs_native_gears as profile

profile.BATCHES = (8, 32)
profile.MODES = ("mixed",)
profile.COUNT = 60003
profile.OUT = profile.ROOT / "work/v138-native-rc-profile"

if __name__ == "__main__":
    profile.main()
