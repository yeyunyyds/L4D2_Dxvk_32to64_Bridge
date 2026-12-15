#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate exact-source writer publication witness; never edit canonical inputs."""
import argparse
import hashlib
from pathlib import Path

BLOB = "e0c8d9293465c2b6f68fdd9a415a0acc1c9313be"
TAIL = "    firstUidOut=first;\n    return Result::Success;"
HOOK = r'''    firstUidOut=first;
#if defined(LDB_M105_S2_WRITER_EPOCH_COUNTERS) && LDB_M105_S2_WRITER_EPOCH_COUNTERS
    // The original writer lock is still held. All fields below are the
    // authenticated values used by this successful publication.
    if(count==1 && calls[0].kind==ldb_m101_callsite::CallKind::DrawIndexed) {
      auto& publishedEpochs=ldb_m105_s2::originalWriterEpochPublications();
      ldb_m105_s2::PublishedWindow sample{};
      const auto note=publishedEpochs.note(
          {authenticatedSession,identity.sourceDeviceIdentity,
           authenticatedStream,authenticatedEpoch},first,sample);
      // At most four live samples per tracked epoch; never a terminal cut.
      // Diagnostics cannot alter the already successful result.
      static bool incompleteReported=false;
      if(note==ldb_m105_s2::PublicationNote::Unattributed && !incompleteReported) {
        incompleteReported=true;
        try { Logger::info("M105_S2_WRITER_PUBLISHED_INCOMPLETE terminal=0"); }
        catch (...) { /* diagnostic only */ }
      }
      if(note==ldb_m105_s2::PublicationNote::Sample) {
        try {
          Logger::info("M105_S2_WRITER_PUBLISHED_LIVE session="+
              std::to_string(sample.key.session)+" source="+
              std::to_string(sample.key.source)+" stream="+
              std::to_string(sample.key.stream)+" epoch="+
              std::to_string(sample.key.epoch)+" count="+
              std::to_string(sample.count)+" first_uid="+
              std::to_string(sample.firstUid)+" last_uid="+
              std::to_string(sample.lastUid)+" terminal=0 incomplete="+
              std::to_string(uint32_t(publishedEpochs.incomplete())));
        } catch (...) { /* diagnostics never change transport success */ }
      }
    }
#endif
    return Result::Success;'''
def generate(raw):
    data=raw.replace(b"\r\n",b"\n")
    blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    if blob!=BLOB:
        raise ValueError("canonical typed method drift")
    source=data.decode("utf-8")
    if source.count(TAIL)!=1:
        raise ValueError("success path anchor drift")
    if not source.index("std::unique_lock<std::mutex> lock(")<source.index("s_cmdUID+=count;")<source.index(TAIL):
        raise ValueError("writer success ordering drift")
    return source.replace(TAIL,HOOK,1).encode("utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    data=generate(a.input.read_bytes())
    with a.output.open("xb") as f:
        f.write(data)
    print("S2_WRITER_EPOCH_PUBLICATION_CANDIDATE source_only=1")
if __name__=="__main__":
    main()
