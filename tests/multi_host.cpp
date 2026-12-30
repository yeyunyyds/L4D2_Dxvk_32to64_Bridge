// SPDX-License-Identifier: MIT
#include "m129_host.h"
#include <cassert>
using namespace ldb_host;
static std::string order;
static void WINAPI first(const Event*) { order+='A'; }
static void WINAPI second(const Event*) { order+='B'; }
static void WINAPI fail(const Event*) { throw 1; }
static void WINAPI one(const Message*) { order+='1'; }
static void WINAPI two(const Message*) { order+='2'; }
static void WINAPI broken(const Message*) { throw 2; }

int main() {
  initialize(false,nullptr);
  assert(!initialized && !active());
  initialize(true,nullptr);
  assert(plugins.size()==3 && live==3 && receivers==2);
  assert(plugins[0].name=="A.dll" && plugins[1].name=="B.dll" && plugins[2].name=="C.dll");
  assert(routes.size()==2 && fallback==1);
  auto device=reinterpret_cast<IDirect3DDevice9*>(uintptr_t(1));
  dispatch(BeforePresent,7,device,1);
  SetLastError(0);
  dispatchMessage(7,device,2,3,1,"Z",1);
  assert(GetLastError()==12345);
  plugins[0].event=first;
  plugins[1].event=second;
  plugins[2].event=fail;
  for(auto kind:{DeviceCreated,BeforeReset,AfterReset,BeforePresent,AfterPresent,DeviceDestroy})
    dispatch(kind,7,device,3);
  assert(order=="ABABBAABBABA" && live==2);
  order.clear();
  plugins[0].message=one;
  plugins[1].message=two;
  auto send=[&](unsigned channel){dispatchMessage(7,device,4,channel,1,"Z",1);};
  send(3); send(4); send(8); send(0);
  assert(order=="112");
  plugins[0].message=broken;
  send(3); send(3); send(8);
  assert(order=="1122" && live==1 && receivers==1);
  plugins[1].message=broken;
  send(8);
  assert(!active() && !messagesActive());
}
