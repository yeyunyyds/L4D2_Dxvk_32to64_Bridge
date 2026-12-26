#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Identical production reader and protocol, compare direct/generic/mixed writers."""
import run_pscs_matched_commands as bench

if __name__=="__main__":
    bench.VARIANTS=("production","direct","interleave")
    bench.OUT=bench.ROOT/"work/pscs-direct/comparison"
    bench.main()
