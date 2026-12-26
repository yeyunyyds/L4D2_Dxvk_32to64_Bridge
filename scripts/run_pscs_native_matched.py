#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import run_pscs_matched_commands as m
m.VARIANTS=("production","native")
m.OUT=m.ROOT/"work/pscs-native-matched"
if __name__=="__main__":m.main()
