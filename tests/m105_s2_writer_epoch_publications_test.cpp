// SPDX-License-Identifier: MIT
#include "m105_s2_writer_epoch_publications.h"
#include <cassert>
using namespace ldb_m105_s2;
int main() {
  WriterEpochPublications w;
  PublishedWindow sample;
  PublishedKey a{11,22,3,1}, b{11,22,3,2};
  assert(w.note(a,0,sample)==PublicationNote::Sample && sample.count==1 && sample.firstUid==0);
  assert(w.note(a,2,sample)==PublicationNote::Sample && sample.count==2 && sample.lastUid==2);
  for(uint32_t i=3;i<=64;++i) {
    auto result=w.note(a,i,sample);
    assert(result==(i==64?PublicationNote::Sample:PublicationNote::Counted));
  }
  assert(sample.count==64 && !sample.complete);
  assert(w.note(b,70,sample)==PublicationNote::Sample && sample.count==1 && sample.key==b);
  assert(w.read(0,sample) && sample.count==64 && sample.key==a);
  assert(w.note(a,71,sample)==PublicationNote::Unattributed && w.incomplete());
  assert(w.note(b,70,sample)==PublicationNote::Unattributed);
  for(uint32_t e=3;e<=16;++e) assert(w.note({11,22,3,e},70+e,sample)==PublicationNote::Sample);
  assert(w.windows()==16);
  assert(w.note({11,22,3,17},100,sample)==PublicationNote::Unattributed);
  assert(!w.read(16,sample));
  WriterEpochPublications invalid;
  assert(invalid.note({},0,sample)==PublicationNote::Unattributed && invalid.incomplete());
}
