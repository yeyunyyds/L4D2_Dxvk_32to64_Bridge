// SPDX-License-Identifier: MIT
// F07LAB03: standalone duplex/lifecycle experiment, never a game build.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
constexpr uint64_t Magic=0x4630374c41423033ull, Slots=4, Count=64;
constexpr uint64_t Basis=14695981039346656037ull, Prime=1099511628211ull;
struct Packet {
  uint64_t generation,seq,uid;
  uint32_t result,words;
  uint32_t payload[8];
};
struct alignas(64) Channel {
  alignas(8) volatile LONG64 published,consumed;
  uint64_t pad[6];
  Packet slots[Slots];
};
struct alignas(64) Shared {
  uint64_t magic,generation;
  alignas(8) volatile LONG64 phase,closed;
  uint64_t client_birth,host_birth;
  uint32_t client_pid,host_pid;
  uint64_t pad;
  Channel request,response;
};
static_assert(sizeof(Packet)==64 && sizeof(Channel)==320 &&
  offsetof(Shared,request)==64 && offsetof(Shared,response)==384 &&
  sizeof(Shared)==704,"mixed-bitness ABI");
uint64_t load(volatile LONG64& v) {
  return static_cast<uint64_t>(InterlockedCompareExchange64(&v,0,0));
}
void store(volatile LONG64& v,uint64_t value) {
  InterlockedExchange64(&v,static_cast<LONG64>(value));
}
uint64_t birth(HANDLE h) {
  FILETIME create{},exit{},kernel{},user{};
  if(!GetProcessTimes(h,&create,&exit,&kernel,&user))
    throw std::runtime_error("GetProcessTimes");
  return (static_cast<uint64_t>(create.dwHighDateTime)<<32)|create.dwLowDateTime;
}
struct Handle {
  HANDLE value=nullptr;
  explicit Handle(HANDLE h=nullptr):value(h){}
  ~Handle(){if(value)CloseHandle(value);}
  Handle(const Handle&)=delete;
  Handle& operator=(const Handle&)=delete;
};
struct Mapping {
  Handle handle;
  Shared* data=nullptr;
  Mapping(const std::wstring& name,bool client) {
    if(client) {
      handle.value=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,
                                    0,static_cast<DWORD>(sizeof(Shared)),name.c_str());
      if(!handle.value||GetLastError()==ERROR_ALREADY_EXISTS)
        throw std::runtime_error("fresh mapping required");
    } else {
      const auto start=GetTickCount64();
      do {
        handle.value=OpenFileMappingW(FILE_MAP_ALL_ACCESS,FALSE,name.c_str());
        if(handle.value)break;
        Sleep(2);
      } while(GetTickCount64()-start<10000);
      if(!handle.value)throw std::runtime_error("mapping not found");
    }
    data=static_cast<Shared*>(MapViewOfFile(handle.value,FILE_MAP_ALL_ACCESS,0,0,sizeof(Shared)));
    if(!data)throw std::runtime_error("map failed");
  }
  ~Mapping(){if(data)UnmapViewOfFile(data);}
};
uint64_t uid(uint64_t seq){return 10000+seq*3;}
uint32_t word(uint64_t seq,unsigned i,bool reply){
  return static_cast<uint32_t>((seq*127+i*31)^(reply?0xabcdef01u:0x12345678u));
}
Packet make(uint64_t gen,uint64_t seq,bool reply) {
  Packet p{};
  p.generation=gen;p.seq=seq;p.uid=uid(seq);
  // S_FALSE-like reply has zero words; not a success-with-blob.
  p.result=reply&&seq%3==0?1u:0u;
  p.words=p.result?0u:static_cast<uint32_t>(1+seq%8);
  for(unsigned i=0;i<p.words;++i)p.payload[i]=word(seq,i,reply);
  return p;
}
bool valid(const Packet& p,uint64_t gen,uint64_t seq,bool reply) {
  const Packet expected=make(gen,seq,reply);
  return std::memcmp(&p,&expected,sizeof(p))==0;
}
uint64_t hash(uint64_t h,const Packet& p) {
  // Generation is checked separately, excluded from deterministic oracle.
  const auto* b=reinterpret_cast<const unsigned char*>(&p.seq);
  for(size_t i=0;i<sizeof(Packet)-sizeof(uint64_t);++i){h^=b[i];h*=Prime;}
  return h;
}
enum class Send {Ok,Full,Bad};
Send publish(Channel& c,uint64_t& local,uint64_t& credit,const Packet& p) {
  const auto ack=load(c.consumed);
  if(ack<credit||ack>local||p.seq!=local+1)return Send::Bad;
  credit=ack;
  if(local-ack>=Slots)return Send::Full;
  c.slots[static_cast<size_t>(local%Slots)]=p;
  store(c.published,++local);
  return Send::Ok;
}
enum class Read {Ok,Empty,Bad};
Read copy(Channel& c,uint64_t local,Packet& p) {
  const auto n=load(c.published);
  if(n<local||n-local>Slots)return Read::Bad;
  if(n==local)return Read::Empty;
  p=c.slots[static_cast<size_t>(local%Slots)];
  return Read::Ok;
}
int fail(Shared& s,const char* marker,int code) {
  store(s.closed,1);
  std::cout<<marker<<" bits="<<sizeof(void*)*8<<" req_pub="<<load(s.request.published)
    <<" req_ack="<<load(s.request.consumed)<<" rsp_pub="<<load(s.response.published)
    <<" rsp_ack="<<load(s.response.consumed)<<std::endl;
  return code;
}
bool wait_phase(Shared& s,uint64_t phase,HANDLE peer=nullptr) {
  const auto start=GetTickCount64();
  while(load(s.phase)<phase) {
    if(load(s.closed)||GetTickCount64()-start>=10000)return false;
    if(peer&&WaitForSingleObject(peer,0)!=WAIT_TIMEOUT)return false;
    Sleep(1);
  }
  return !load(s.closed);
}
int run(Shared& s,bool client,uint64_t gen,const std::string& mode) {
  if(client) {
    std::memset(&s,0,sizeof(s));s.magic=Magic;s.generation=gen;
    s.client_pid=GetCurrentProcessId();s.client_birth=birth(GetCurrentProcess());
    store(s.phase,1);
    if(!wait_phase(s,2))return fail(s,"DUPLEX_HANDSHAKE_FAIL",10);
  } else {
    if(!wait_phase(s,1)||s.magic!=Magic||s.generation!=gen)
      return fail(s,"DUPLEX_HANDSHAKE_FAIL",10);
    s.host_pid=GetCurrentProcessId();s.host_birth=birth(GetCurrentProcess());
    store(s.phase,2);
  }
  const DWORD pid=client?s.host_pid:s.client_pid;
  const uint64_t stamp=client?s.host_birth:s.client_birth;
  Handle peer(OpenProcess(SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION,FALSE,pid));
  if(!peer.value||birth(peer.value)!=stamp)return fail(s,"DUPLEX_PEER_IDENTITY_FAIL",11);
  // Both hold a real process object before either starts/crashes.
  if(client) {
    store(s.phase,3);
    if(!wait_phase(s,4,peer.value))return fail(s,"DUPLEX_HANDSHAKE_FAIL",10);
  } else {
    if(!wait_phase(s,3,peer.value))return fail(s,"DUPLEX_HANDSHAKE_FAIL",10);
    store(s.phase,4);
  }
  Channel& outgoing=client?s.request:s.response;
  Channel& incoming=client?s.response:s.request;
  uint64_t tx=0,rx=0,credit=0,tx_hash=Basis,rx_hash=Basis,full=0,zero=0;
  bool started=false,initial_block=false;
  auto last=GetTickCount64();
  while(tx<Count||rx<Count||load(outgoing.consumed)!=Count) {
    // A normal peer may finish first only once both directions drained.
    if(load(s.closed))return fail(s,"DUPLEX_REMOTE_CLOSED",12);
    const DWORD state=WaitForSingleObject(peer.value,0);
    if(state==WAIT_OBJECT_0) {
      if(tx==Count&&rx==Count&&load(outgoing.consumed)==Count)break;
      return fail(s,"DUPLEX_PEER_EXIT",13);
    }
    if(state!=WAIT_TIMEOUT)return fail(s,"DUPLEX_PEER_WAIT_FAIL",14);
    bool progress=false;
    // Force actual request slot saturation before the Host receives.
    // Also force response saturation before Client reads. No side ever
    // blocks inside publish: receive must remain available to break cycles.
    if(!client&&!started)started=load(s.request.published)>=Slots;
    if(client&&!started)started=load(s.response.published)>=Slots;
    // Initial full probes establish slot-only backpressure deterministically.
    if(client&&!initial_block&&tx==Slots) {
      if(publish(outgoing,tx,credit,make(gen,tx+1,false))==Send::Full) {
        ++full;initial_block=true;
        // phase 5 releases Host's initial receive gate.
        store(s.phase,5);
      } else return fail(s,"DUPLEX_REQUEST_GATE_FAIL",15);
    }
    if(!client&&tx==Slots&&!initial_block) {
      if(publish(outgoing,tx,credit,make(gen,tx+1,true))==Send::Full) {
        ++full;initial_block=true;store(s.phase,6);
      } else return fail(s,"DUPLEX_RESPONSE_GATE_FAIL",16);
    }
    if(client&&tx<Count&&(tx<Slots||initial_block)) {
      const Packet p=make(gen,tx+1,false);
      const auto st=publish(outgoing,tx,credit,p);
      if(st==Send::Bad)return fail(s,"DUPLEX_BAD_CREDIT",17);
      if(st==Send::Ok){tx_hash=hash(tx_hash,p);progress=true;}
      else ++full;
      if(mode=="client_exit"&&tx==1) {
        std::cout<<"DUPLEX_CLIENT_EXIT_INJECTED"<<std::endl;
        ExitProcess(31);
      }
    }
    // Host only consumes another request if no prior reply is pending.
    // A pending reply is stored in private memory until the reverse ring frees.
    bool allow_read=client?(started&&load(s.phase)>=6):
        (started&&load(s.phase)>=5&&rx==tx);
    if(allow_read&&rx<Count) {
      Packet p{};
      const auto st=copy(incoming,rx,p);
      if(st==Read::Bad)return fail(s,"DUPLEX_BAD_SEQUENCE",18);
      if(st==Read::Ok) {
        if(!valid(p,gen,rx+1,client))
          return fail(s,"DUPLEX_BAD_PACKET",19);
        if(client&&p.seq>tx)return fail(s,"DUPLEX_UNSOLICITED_REPLY",20);
        rx_hash=hash(rx_hash,p);if(client&&p.result==1)++zero;
        // Credit only after a complete private copy/validation. RPC result
        // remains a separate event even if the request credit advances.
        store(incoming.consumed,++rx);progress=true;
        if(!client&&mode=="host_exit"&&rx==1) {
          std::cout<<"DUPLEX_HOST_EXIT_INJECTED"<<std::endl;
          ExitProcess(32);
        }
      }
    }
    if(!client&&rx>tx&&(tx<Slots||initial_block)) {
      Packet p=make(gen,tx+1,true);
      if(mode=="wrong_uid"&&p.seq==1)++p.uid;
      const auto st=publish(outgoing,tx,credit,p);
      if(st==Send::Bad)return fail(s,"DUPLEX_BAD_CREDIT",17);
      if(st==Send::Ok){tx_hash=hash(tx_hash,p);progress=true;}
      else ++full;
    }
    // Wrong UID scenario must allow the client to receive the malformed reply
    // through the same initial saturation gate before rejecting it.
    if(progress)last=GetTickCount64();
    else if(GetTickCount64()-last>=5000)return fail(s,"DUPLEX_NO_PROGRESS",21);
    else Sleep(1);
  }
  std::cout<<"DUPLEX_PASS bits="<<sizeof(void*)*8<<" generation="<<gen
    <<" tx="<<tx<<" rx="<<rx<<" tx_hash="<<tx_hash<<" rx_hash="<<rx_hash
    <<" full="<<full<<" zero="<<zero<<std::endl;
  return 0;
}
}
int main(int argc,char** argv) {
  try {
    if(argc!=5)throw std::runtime_error("role mapping generation mode");
    const std::string role=argv[1],name=argv[2],mode=argv[4];
    if(role!="client"&&role!="host")throw std::runtime_error("role");
    const bool client=role=="client";
    if((client&&sizeof(void*)!=4)||(!client&&sizeof(void*)!=8))
      throw std::runtime_error("PE role");
    if(mode!="duplex"&&mode!="client_exit"&&mode!="host_exit"&&mode!="wrong_uid")
      throw std::runtime_error("mode");
    const auto gen=std::stoull(argv[3]);if(!gen)throw std::runtime_error("generation");
    Mapping m(std::wstring(name.begin(),name.end()),client);
    try {return run(*m.data,client,gen,mode);}
    catch(const std::exception& e) {
      std::cerr<<e.what()<<std::endl;
      return fail(*m.data,"DUPLEX_EXCEPTION",99);
    }
  } catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 98;}
}
