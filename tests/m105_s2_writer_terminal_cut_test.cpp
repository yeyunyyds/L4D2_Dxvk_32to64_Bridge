// SPDX-License-Identifier: MIT
#include "m105_s2_writer_epoch_publications.h"
#include <cassert>
using namespace ldb_m105_s2;
int main(){
  PublishedWindow out{};
  PublishedKey a{1,2,3,1}, b{9,2,3,2};
  WriterEpochPublications w;
  assert(w.note(a,0,out)==PublicationNote::Sample);
  assert(w.note(a,5,out)==PublicationNote::Sample);
  assert(w.closeAtVerifiedDrain(a,7,out));
  assert(out.complete && out.count==2 && out.firstUid==0 && out.lastUid==5 && out.drainUid==7);
  assert(w.note(b,9,out)==PublicationNote::Sample && !out.complete);
  assert(w.closeAtVerifiedDrain(b,10,out) && out.count==1 && out.key==b);
  assert(w.read(0,out) && out.complete && out.count==2);
  assert(w.note(a,11,out)==PublicationNote::Unattributed && w.incomplete());
  WriterEpochPublications zero;
  assert(zero.closeAtVerifiedDrain(a,3,out) && out.complete && out.count==0);
  assert(zero.closeAtVerifiedDrain(b,4,out) && out.count==0);
  assert(!zero.closeAtVerifiedDrain(b,4,out) && zero.incomplete());
  WriterEpochPublications bad;
  assert(bad.note(a,9,out)==PublicationNote::Sample);
  assert(!bad.closeAtVerifiedDrain(a,9,out) && bad.incomplete());
  WriterEpochPublications wrong;
  assert(wrong.note(a,1,out)==PublicationNote::Sample);
  assert(!wrong.closeAtVerifiedDrain(b,5,out));
  WriterEpochPublications late;
  assert(late.note(a,1,out)==PublicationNote::Sample);
  assert(late.closeAtVerifiedDrain(a,2,out));
  assert(late.note(a,3,out)==PublicationNote::Unattributed);
  WriterEpochPublications full;
  for(unsigned e=1;e<=16;++e)
    assert(full.closeAtVerifiedDrain({1,2,3,e},e,out));
  assert(!full.closeAtVerifiedDrain({1,2,3,17},17,out) && full.incomplete());
}
