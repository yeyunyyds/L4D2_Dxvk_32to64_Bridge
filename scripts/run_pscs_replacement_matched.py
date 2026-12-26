#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import run_pscs_matched_commands as bench
if __name__=="__main__":
    bench.VARIANTS=("production","replacement-lock","replacement-spsc")
    bench.OUT=bench.ROOT/"work/pscs-replacement/matched"
    bench.main()
