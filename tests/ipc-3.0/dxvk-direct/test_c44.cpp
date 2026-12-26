// SPDX-License-Identifier: MIT
// C44 CPU-only ABI probe: proves no Host-side payload repacking is necessary.
// Deliberately does NOT link to real DXVK, nor predict performance.
#include "pscs_dxvk_batch_probe.h"
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <stdexcept>
#include <vector>
using namespace ldb_c44;
void check(bool ok, const char* label) {
  if (!ok) throw std::runtime_error(label);
}
void emit(std::vector<uint8_t>& out, uint16_t op, uint16_t lane, uint32_t uid,
          uint32_t object, std::initializer_list<uint32_t> fields) {
  NativeHeader h{op,lane,uid,object,static_cast<uint32_t>(fields.size()*4)};
  const auto* head = reinterpret_cast<const uint8_t*>(&h);
  out.insert(out.end(),head,head+sizeof(h));
  for (uint32_t value:fields) {
    const auto* p=reinterpret_cast<const uint8_t*>(&value);
    out.insert(out.end(),p,p+sizeof(value));
  }
}
bool width(uint16_t op,uint32_t n) {
  // Synthetic opcode numbers: no Bridge opcode identity is being claimed.
  return (op==100&&n==2)||(op==101&&n==3)||(op==102&&n==6);
}
void test() {
  std::vector<uint8_t> bytes;
  emit(bytes,100,NativeLane,1,88,{7,33});
  emit(bytes,101,NativeLane,2,88,{0,1,2});
  emit(bytes,102,NativeLane,3,88,{4,5,6,7,8,9});
  std::vector<uint32_t> order;
  const uint8_t* original=bytes.data();
  auto run=[&](const std::vector<uint8_t>& src,uint32_t count) {
    return dispatchNativePrefix(src.data(),static_cast<uint32_t>(src.size()),count,width,
      [&](const NativeHeader& h,const uint8_t* payload,uint32_t length) {
        check(payload>=src.data()+sizeof(NativeHeader) &&
              payload+length<=src.data()+src.size(),"original payload within received block");
        if (&src==&bytes && h.uid==1)
          check(payload==original+sizeof(NativeHeader),"original payload not repacked");
        order.push_back(h.uid);
        return true;
      });
  };
  check(run(bytes,3)==Result::Accepted,"valid native prefix");
  check(order==std::vector<uint32_t>({1,2,3}),"UID order");
  order.clear();
  check(run(bytes,2)==Result::Malformed && order.empty(),"reject trailing record without effects");
  auto altered=bytes;
  altered[2]=3;
  check(run(altered,3)==Result::Malformed && order.empty(),"generic lane barrier");
  altered=bytes;
  altered[0]=103;
  check(run(altered,3)==Result::NotSupported && order.empty(),"unknown opcode");
  altered=bytes;
  altered[12]=0xff;altered[13]=0xff;altered[14]=0xff;altered[15]=0xff;
  check(run(altered,3)==Result::Malformed && order.empty(),"bad width");
  altered=bytes;altered.pop_back();
  check(run(altered,3)==Result::Malformed && order.empty(),"truncated payload");
  const auto failure=dispatchNativePrefix(bytes.data(),static_cast<uint32_t>(bytes.size()),3,width,
       [&](const NativeHeader& h,const uint8_t*,uint32_t) {
         order.push_back(h.uid);return h.uid != 2;
       });
  check(failure==Result::IncompleteExecution &&
        order==std::vector<uint32_t>({1,2}),"partial execution must never replay");
  ReceiverV1 receiver{sizeof(ReceiverV1),ReceiverAbi,0x77,0,nullptr};
  check(!compatible(&receiver,0x77),"reject missing entrypoint");
  receiver.submit=+[](void*,const uint8_t*,uint32_t,uint32_t){return Result::Accepted;};
  check(compatible(&receiver,0x77),"ABI handshake");
  check(!compatible(&receiver,0x78),"protocol fingerprint guard");
  receiver.abi=2;
  check(!compatible(&receiver,0x77),"ABI version guard");
}
int main() {
  try {
    test();
    std::puts("C44_DXVK_ZERO_REPACK_ABI_PASS");
    return 0;
  } catch (const std::exception& e) {
    std::fprintf(stderr,"C44 FAIL: %s\n",e.what());
    return 1;
  }
}
