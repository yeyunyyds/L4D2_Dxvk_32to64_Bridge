// SPDX-License-Identifier: MIT
// Pure original CreateDevice negotiation wire-contract tests.
// Not a fabricated real Host/DXVK COM handshake; no IPC is activated.
#include "../experiments/ipc-3.0/direct-span/m105_original_create_device_protocol.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <stdexcept>
using namespace ldb_m105_create_device;
using ldb_m105::DeviceKey;
using ldb_m105::Negotiated;
static void ck(bool ok,const char* reason) {
 if(!ok)throw std::runtime_error(reason);
}
int main() {
 try {
  const uint32_t sourceDevice=0xf0000001u;
  OriginalOffer o{};
  ck(!makeOffer(sourceDevice,0,0,77,3,2,false,o),
     "no writer lock => cannot originate a trustworthy original offer");
  ck(o.originalX86DeviceHandle==0 && o.sourceChallenge==0,
     "failure returns no partially valid offer");
  ck(makeOffer(sourceDevice,0,0,77,3,2,true,o),
     "original UID0 and ordinal0 may be first original CreateDevice offer");
  ck(sizeof(o)==56 && validOffer(o,0,sourceDevice),
     "bounded original offer exact opcode/source device UID and M100 V1");
  ck(!validOffer(o,1,sourceDevice) && !validOffer(o,0,77),
     "different original FIFO command or source device never authenticates");
  auto bad=o;bad.canonicalM100Fingerprint^=1;
  ck(!validOffer(bad,0,sourceDevice),"canonical M100 fingerprint cannot drift");
  bad=o;bad.version++;
  ck(!validOffer(bad,0,sourceDevice),"unknown M105 create-device ABI refused");
  bad=o;bad.sourceChallenge=0;
  ck(!validOffer(bad,0,sourceDevice),"zero replay-challenge refused");
  bad=o;bad.reserved=1;
  ck(!validOffer(bad,0,sourceDevice),"unknown offer flags refused");
  const DeviceKey hostKey{0x332211,3,2,0x777};
  const Negotiated negotiated{ldb_m100::Abi,0,
      ldb_m100::SupportedCapabilities,ldb_m100::SupportedCapabilities,
      ldb_m100::SupportedCapabilities,
      ldb_m105::CanonicalM100V1Fingerprint,true,true,true};
  ck(ldb_m105::v1Ready(negotiated,
       ldb_m105::CanonicalM100V1Fingerprint),"official full V1 consensus");
  OriginalAccept a{};
  ck(!makeAccept(o,0,sourceDevice,hostKey,negotiated,false,true,a),
     "unverified Host COM or absent DXVK V2 cannot advertise fastpath");
  ck(!makeAccept(o,0,sourceDevice,hostKey,negotiated,true,false,a),
     "old original FIFO control traffic not drained");
  ck(!makeAccept(o,1,sourceDevice,hostKey,negotiated,true,true,a),
     "original Host command mismatch refuses reply");
  auto wrong=negotiated;wrong.receiverReady=false;
  ck(!makeAccept(o,0,sourceDevice,hostKey,wrong,true,true,a),
     "official V2 not fully negotiated");
  auto keyMismatch=hostKey;keyMismatch.streamId++;
  ck(!makeAccept(o,0,sourceDevice,keyMismatch,negotiated,true,true,a),
     "Host device stream mismatch cannot be accepted");
  ck(makeAccept(o,0,sourceDevice,hostKey,negotiated,true,true,a),
     "host with verified same original queue and actual COM/receiver");
  ck(sizeof(a)==80 && a.hostSessionNonce==hostKey.sessionNonce &&
     a.hostDeviceId==hostKey.hostDeviceId && a.originalCommandUid==0,
     "Host reply binds a real independent identity, not a COM pointer");
  DeviceKey source{};
  ck(!verifyAccept(o,a,0,false,source) && !source.sessionNonce,
     "matching bytes are never a substitute for original Bridge_Response");
  ck(!verifyAccept(o,a,1,true,source) && !source.hostDeviceId,
     "wrong original UID response rejected even if fields unchanged");
  ck(verifyAccept(o,a,0,true,source) &&
     source.sessionNonce==hostKey.sessionNonce &&
     source.hostDeviceId==hostKey.hostDeviceId &&
     source.streamId==hostKey.streamId &&
     source.deviceEpoch==hostKey.deviceEpoch,
     "original UID-correlated ACK can yield one trusted Host DeviceKey");
  auto saved=a;saved.echoedChallenge++;
  ck(!verifyAccept(o,saved,0,true,source) && !source.hostDeviceId,
     "foreign challenge cannot activate original Client");
  saved=a;saved.flags=1;
  ck(!verifyAccept(o,saved,0,true,source),"future response flags fail closed");
  saved=a;saved.reserved64=1;
  ck(!verifyAccept(o,saved,0,true,source),"future response extension fail closed");
  saved=a;saved.originalCommandOrdinal=1;
  ck(!verifyAccept(o,saved,0,true,source),
     "original per-frame ordinal must match the EXACT offered Command");
  saved=a;saved.hostDeviceId=0;
  ck(!verifyAccept(o,saved,0,true,source),"zero Host device identity rejected");
  saved=a;saved.deviceEpoch++;
  ck(!verifyAccept(o,saved,0,true,source),"stale device epoch never authenticated");
  OriginalOffer second{};
  ck(makeOffer(sourceDevice,27,0,99,3,2,true,second),
     "Present counter reset: independent UID27 ordinal0 challenge99");
  ck(!verifyAccept(second,a,0,true,source),
     "old authentic ack rejected after new original UID/challenge");
  ck(!verifyAccept(second,a,27,true,source),
     "old accept cannot be replayed with new original queue UID");
  OriginalAccept b{};
  ck(makeAccept(second,27,sourceDevice,hostKey,negotiated,true,true,b) &&
     verifyAccept(second,b,27,true,source),
     "post-Present new UID, independent ordinal0, new challenge succeeds");
  std::puts("M105_ORIGINAL_CREATEDEVICE_NEGOTIATION_CONTRACT_PASS"
    " original_uid0=1 present_ordinal0=1 fingerprint=1"
    " host_com_gate=1 original_ack=1 challenge_replay=1"
    " strict_device_epoch=1 no_activation=1");
  return 0;
 }catch(const std::exception& e) {
  std::fprintf(stderr,"M105_ORIGINAL_CREATEDEVICE_NEGOTIATION_FAIL %s\n",e.what());
  return 1;
 }
}
