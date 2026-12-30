#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
trap 'rm -f "$dir"/{device,gpu,latest,present,render,submit,dynamic}; rmdir "$dir"' EXIT
python3 -B tests/test_m129_plugins.py "$@"
python3 -B tests/test_hev2_host.py
build() {
  g++ -std=c++17 -O2 -pthread -Wall -Wextra -Werror "${@:2}" "tests/hev2_$1.cpp" -o "$dir/$1"
  "$dir/$1"
  echo "PASS $1"
}
build device -Iplugins/backend -Iplugins/sdk/v2
build render -Iplugins/backend -Iplugins/sdk/v2
build submit -Iplugins/backend -Iplugins/sdk/v2
build gpu -Itests/hev2_gpu_mocks -Iplugins/sdk/v2
build latest
build present -Iscripts -Iplugins/host
build dynamic -Iscripts -Iplugins/host
