#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate an opt-in candidate header, never mutate canonical source or stage automatically."""
import argparse
import hashlib
from pathlib import Path

EXPECTED = "ef2104d24513115d2bd374eddf8333c497d21edb"
MAPPING = (
    ("return IndexedDrawRoute::StopNoReplay;", "StopBeforeAttempt"),
    ("return IndexedDrawRoute::LegacyBeforePublish;", "LegacyIneligible"),
    ("return IndexedDrawRoute::LegacyBeforePublish;", "LegacyMode0"),
    ("return IndexedDrawRoute::LegacyBeforePublish;", "LegacyOneShotUsed"),
    ("return IndexedDrawRoute::StopNoReplay;", "StopBeforeAttempt"),
    ("return IndexedDrawRoute::OriginalTypedPublished;", "Published"),
    ("return IndexedDrawRoute::LegacyBeforePublish;", "FallbackBeforePublish"),
    ("return IndexedDrawRoute::StopNoReplay;", "StopAfterAttempt"),
)
def generate(raw):
    data = raw.replace(b"\r\n", b"\n")
    blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if blob != EXPECTED:
        raise ValueError("canonical Client source drift; M must rebase exact hook mapping")
    source = data.decode("utf-8")
    anchor = "enum class IndexedDrawRoute:uint8_t"
    if source.count(anchor) != 1:
        raise ValueError("route enum anchor")
    source = source.replace('#include <d3d9.h>', '#include <d3d9.h>\n#include "m105_s2_draw_route_counters.h"')
    source = source.replace(anchor, """inline ldb_m105_s2::RouteCounters& originalIndexedRouteCounters() noexcept {
  static ldb_m105_s2::RouteCounters counters{};
  return counters;
}
inline void noteOriginalIndexedRoute(ldb_m105_s2::Outcome outcome) noexcept {
#if defined(LDB_M105_S2_DRAW_COUNTERS) && LDB_M105_S2_DRAW_COUNTERS
  originalIndexedRouteCounters().note(outcome);
#else
  (void)outcome;
#endif
}
"""+anchor)
    begin = source.index("IndexedDrawRoute originalIndexedDraw(")
    end = source.index("inline bool originalResetMustStop", begin)
    section = source[begin:end]
    import re
    matches = list(re.finditer(r"return IndexedDrawRoute::\w+;", section))
    if [m.group() for m in matches] != [r for r, _ in MAPPING]:
        raise ValueError("route return coverage drift")
    for match, (_, outcome) in reversed(list(zip(matches, MAPPING))):
        old = match.group()
        new = "{ noteOriginalIndexedRoute(ldb_m105_s2::Outcome::" + outcome + "); " + old + " }"
        section = section[:match.start()] + new + section[match.end():]
    return (source[:begin] + section + source[end:]).encode("utf-8")
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.input.resolve() == args.output.resolve() or args.output.exists():
        p.error("refuse in-place or existing output")
    result = generate(args.input.read_bytes())
    with args.output.open("xb") as f:
        f.write(result)
    print("S2_INDEXED_ROUTE_COUNTER_CANDIDATE 8_return_sites source_only")
if __name__ == "__main__":
    main()
