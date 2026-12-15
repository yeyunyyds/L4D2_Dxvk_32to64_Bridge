// SPDX-License-Identifier: MIT
// F07LAB04: unified variable-length duplex ring and lifetime laboratory.
// This is NOT NVIDIA IPC1, LDB or a DXVK backend.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
constexpr uint64_t Magic=0x4630374c41423034ull, Slots=4, Capacity=4096, Count=96;
constexpr uint64_t Basis=14695981039346656037ull, Prime=1099511628211ull;
struct Frame {
  uint64_t generation,seq,uid,begin,end,words,digest;
  uint32_t result,reserved;
};
struct alignas(64) Channel {
  alignas(8) volatile LONG64 published,consumed;
  uint64_t pad[6];
  Frame slots[Slots];
  uint32_t data[Capacity];
};
struct alignas(64) Shared {
  uint64_t magic,generation;
  alignas(8) volatile LONG64 phase,closed;
  uint64_t client_birth,host_birth;
  uint32_t client_pid,host_pid;
  uint64_t pad;
  Channel request,response;
};
static_assert(sizeof(Frame)==64 && offsetof(Channel,slots)==64 &&
  offsetof(Channel,data)==320 && sizeof(Channel)==16704 &&
  offsetof(Shared,request)==64 && offsetof(Shared,response)==16768 &&
  sizeof(Shared)==33472,"mixed-bitness layout");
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
  Handle handle; Shared* data=nullptr;
  Mapping(const std::wstring& name,bool client) {
    if(client) {
      handle.value=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,
          0,static_cast<DWORD>(sizeof(Shared)),name.c_str());
      if(!handle.value||GetLastError()==ERROR_ALREADY_EXISTS)
        throw std::runtime_error("fresh mapping required");
    } else {
      auto start=GetTickCount64();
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
uint64_t hash(uint64_t h,const void* p,size_t n) {
  const auto* b=static_cast<const unsigned char*>(p);
  for(size_t i=0;i<n;++i){h^=b[i];h*=Prime;}return h;
}
uint64_t uid(uint64_t seq){return 20000+seq*7;}
uint32_t result(uint64_t seq,bool reply){return reply&&seq%5==0?1u:0u;}
uint32_t blob_size(uint64_t seq,unsigned field,bool reply) {
  // First 8 frames are tiny: exercise descriptor exhaustion independently.
  // Later frames force byte-ring pressure before all four descriptors fill.
  if(seq<=8)return static_cast<uint32_t>(7+seq+field*3);
  if(field==0)return static_cast<uint32_t>((reply?3901:4801)+(seq%3)*401);
  return seq%7==0?0u:static_cast<uint32_t>((reply?2103:3003)+(seq%4)*109);
}
unsigned char pattern(uint64_t seq,unsigned field,uint32_t i,bool reply) {
  return static_cast<unsigned char>((seq*17+field*53+i*31+(i>>4)+(reply?91:0))&255);
}
void append(std::vector<uint32_t>& p,uint64_t seq,unsigned field,bool reply) {
  const uint32_t n=blob_size(seq,field,reply);
  p.push_back(n);
  const size_t pos=p.size(),words=(static_cast<size_t>(n)+3)/4;
  if(words>=Capacity||pos>Capacity-1-words)throw std::runtime_error("payload too large");
  p.resize(pos+words,0);
  auto* dst=reinterpret_cast<unsigned char*>(p.data()+pos);
  for(uint32_t i=0;i<n;++i)dst[i]=pattern(seq,field,i,reply);
}
std::vector<uint32_t> encode(uint64_t seq,bool reply) {
  // S_FALSE is a descriptor-only message: no payload allocation.
  if(result(seq,reply))return {};
  std::vector<uint32_t> p{reply?0x80000319u:319u,static_cast<uint32_t>(seq)};
  append(p,seq,0,reply);
  p.push_back(static_cast<uint32_t>(seq^0xa55au));
  append(p,seq,1,reply);
  return p;
}
bool decode(const std::vector<uint32_t>& p,uint64_t seq,bool reply) {
  if(result(seq,reply))return p.empty();
  size_t pos=0;
  auto scalar=[&](uint32_t v){return pos<p.size()&&p[pos++]==v;};
  auto blob=[&](unsigned field) {
    if(pos>=p.size())return false;
    auto n=p[pos++];
    if(n!=blob_size(seq,field,reply))return false;
    const size_t words=(static_cast<size_t>(n)+3)/4;
    if(words>p.size()-pos)return false;
    const auto* b=reinterpret_cast<const unsigned char*>(p.data()+pos);
    for(size_t i=0;i<words*4;++i)
      if(b[i]!=(i<n?pattern(seq,field,static_cast<uint32_t>(i),reply):0))return false;
    pos+=words;return true;
  };
  return scalar(reply?0x80000319u:319u)&&scalar(static_cast<uint32_t>(seq))&&
    blob(0)&&scalar(static_cast<uint32_t>(seq^0xa55au))&&blob(1)&&pos==p.size();
}
uint64_t padding(uint64_t end,uint64_t words) {
  const auto offset=end%Capacity;
  return words&&offset+words>=Capacity?Capacity-offset:0;
}
struct Ledger {
  uint64_t seq=0,end=0,credit=0,credited_end=0,digest=Basis,bytes=0,wraps=0;
  uint64_t slot_full=0,byte_full=0;
  std::array<Frame,Slots> sent{};
};
enum class Send {Ok,SlotFull,ByteFull,Bad};
Send publish(Channel& c,Ledger& l,uint64_t gen,bool reply,bool wrong_uid=false) {
  const auto ack=load(c.consumed);
  if(ack<l.credit||ack>l.seq)return Send::Bad;
  if(ack!=l.credit) {
    const Frame& old=l.sent[static_cast<size_t>((ack-1)%Slots)];
    if(old.generation!=gen||old.seq!=ack||old.end<l.credited_end||old.end>l.end)
      return Send::Bad;
    l.credit=ack;l.credited_end=old.end;
  }
  if(l.seq-ack>=Slots){++l.slot_full;return Send::SlotFull;}
  const auto seq=l.seq+1;
  const auto p=encode(seq,reply);
  const uint64_t words=p.size(),pad=padding(l.end,words);
  if(words>=Capacity||l.end>(std::numeric_limits<uint64_t>::max)()-pad-words)
    return Send::Bad;
  const auto begin=l.end+pad,end=begin+words;
  if(l.credited_end!=l.end&&end-l.credited_end>Capacity-1){
    ++l.byte_full;return Send::ByteFull;
  }
  const Frame f{gen,seq,uid(seq)+(wrong_uid?1u:0u),begin,end,words,
    hash(Basis,p.data(),p.size()*4),result(seq,reply),0};
  if(words)std::memcpy(c.data+static_cast<size_t>(begin%Capacity),p.data(),p.size()*4);
  const auto slot=static_cast<size_t>(l.seq%Slots);
  c.slots[slot]=f;l.sent[slot]=f;
  // Publish only AFTER every descriptor and payload byte is written.
  store(c.published,seq);
  l.seq=seq;l.end=end;l.bytes+=words*4;l.digest=hash(l.digest,p.data(),p.size()*4);
  if(pad)++l.wraps;
  return Send::Ok;
}
struct Borrowed {
  Frame frame{};
  const uint32_t* data=nullptr;
  bool active=false;
};
enum class Read {Ok,Empty,Bad};
Read borrow(Channel& c,Ledger& l,uint64_t gen,bool reply,Borrowed& b) {
  if(b.active)return Read::Bad;
  const auto n=load(c.published);
  if(n<l.seq||n-l.seq>Slots)return Read::Bad;
  if(n==l.seq)return Read::Empty;
  const Frame f=c.slots[static_cast<size_t>(l.seq%Slots)];
  if(f.generation!=gen||f.seq!=l.seq+1||f.uid!=uid(f.seq)||f.reserved||
     f.result!=result(f.seq,reply)||f.words>=Capacity||
     (f.result&&f.words)||(!f.result&&!f.words)||
     f.begin<l.end||f.end<f.begin||f.end-f.begin!=f.words||
     (f.words&&f.begin%Capacity+f.words>=Capacity))return Read::Bad;
  const auto pad=padding(l.end,f.words);
  if(l.end>(std::numeric_limits<uint64_t>::max)()-pad||f.begin!=l.end+pad)
    return Read::Bad;
  b.frame=f;b.data=c.data+static_cast<size_t>(f.begin%Capacity);b.active=true;
  return Read::Ok;
}
bool retire(Channel& c,Ledger& l,Borrowed& b,bool reply) {
  if(!b.active||load(c.consumed)!=l.seq)return false;
  const Frame f=b.frame;
  // Delayed borrow must still contain every original byte. No credit during
  // borrow; subsequent private ownership is demonstrated by this actual copy.
  std::vector<uint32_t> own(static_cast<size_t>(f.words));
  if(f.words)std::memcpy(own.data(),b.data,own.size()*4);
  if(hash(Basis,own.data(),own.size()*4)!=f.digest||!decode(own,f.seq,reply))return false;
  l.digest=hash(l.digest,own.data(),own.size()*4);l.bytes+=f.words*4;
  if(f.begin!=l.end)++l.wraps;
  l.end=f.end;l.seq=f.seq;
  b.active=false;b.data=nullptr; // ring ownership ends before release-store
  store(c.consumed,l.seq);
  return true;
}
int fail(Shared& s,const char* marker,int code) {
  store(s.closed,1);
  std::cout<<marker<<" bits="<<sizeof(void*)*8<<" req_pub="<<load(s.request.published)
    <<" req_ack="<<load(s.request.consumed)<<" rsp_pub="<<load(s.response.published)
    <<" rsp_ack="<<load(s.response.consumed)<<std::endl;
  return code;
}
bool wait_phase(Shared& s,uint64_t phase,HANDLE peer=nullptr) {
  auto start=GetTickCount64();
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
    if(!wait_phase(s,2))return fail(s,"UNIFIED_HANDSHAKE_FAIL",10);
  } else {
    if(!wait_phase(s,1)||s.magic!=Magic||s.generation!=gen)
      return fail(s,"UNIFIED_HANDSHAKE_FAIL",10);
    s.host_pid=GetCurrentProcessId();s.host_birth=birth(GetCurrentProcess());
    store(s.phase,2);
  }
  Handle peer(OpenProcess(SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION,FALSE,
      client?s.host_pid:s.client_pid));
  if(!peer.value||birth(peer.value)!=(client?s.host_birth:s.client_birth))
    return fail(s,"UNIFIED_PEER_IDENTITY_FAIL",11);
  if(client) {
    store(s.phase,3);if(!wait_phase(s,4,peer.value))return fail(s,"UNIFIED_HANDSHAKE_FAIL",10);
  } else {
    if(!wait_phase(s,3,peer.value))return fail(s,"UNIFIED_HANDSHAKE_FAIL",10);
    store(s.phase,4);
  }
  Channel& outgoing=client?s.request:s.response;
  Channel& incoming=client?s.response:s.request;
  Ledger tx,rx;Borrowed pending;
  uint64_t zero=0,held=0,borrow_at=0;
  bool first_full=false;
  auto last=GetTickCount64();
  while(tx.seq<Count||rx.seq<Count||load(outgoing.consumed)!=Count) {
    if(load(s.closed))return fail(s,"UNIFIED_REMOTE_CLOSED",12);
    const DWORD state=WaitForSingleObject(peer.value,0);
    if(state==WAIT_OBJECT_0) {
      if(tx.seq==Count&&rx.seq==Count&&load(outgoing.consumed)==Count)break;
      return fail(s,"UNIFIED_PEER_EXIT",13);
    }
    if(state!=WAIT_TIMEOUT)return fail(s,"UNIFIED_PEER_WAIT_FAIL",14);
    bool progress=false;
    // Controlled first slot-pressure probes. The real variable-size rings
    // are then pumped without blocking in either direction.
    if(!first_full&&tx.seq==Slots) {
      if(publish(outgoing,tx,gen,!client)!=Send::SlotFull)
        return fail(s,"UNIFIED_SLOT_GATE_FAIL",15);
      first_full=true;store(s.phase,client?5:6);
    }
    if(client&&tx.seq<Count&&(tx.seq<Slots||first_full)) {
      const auto st=publish(outgoing,tx,gen,false);
      if(st==Send::Bad)return fail(s,"UNIFIED_BAD_CREDIT",16);
      if(st==Send::Ok)progress=true;
    }
    const bool allow=client?load(s.phase)>=6:
      (load(s.phase)>=5&&rx.seq==tx.seq);
    if(allow&&rx.seq<Count&&!pending.active) {
      const auto st=borrow(incoming,rx,gen,client,pending);
      if(st==Read::Bad)return fail(s,"UNIFIED_BAD_FRAME",17);
      if(st==Read::Ok) {
        if(client&&pending.frame.seq>tx.seq)return fail(s,"UNIFIED_UNSOLICITED",18);
        borrow_at=GetTickCount64();progress=true;
      }
    }
    if(pending.active) {
      // Hold actual pointers into the ring across pump iterations. In the
      // lease-exit negative, depart BEFORE copy/credit, leaving the lease live.
      const bool delay=mode=="lease"||mode=="lease_exit";
      if(!client&&mode=="lease_exit"&&pending.frame.seq==1) {
        std::cout<<"UNIFIED_LEASE_EXIT_INJECTED"<<std::endl;ExitProcess(41);
      }
      if(delay&&GetTickCount64()-borrow_at<12) {
        if(load(incoming.consumed)!=rx.seq)return fail(s,"UNIFIED_EARLY_CREDIT",19);
        ++held;
      } else {
        if(client&&pending.frame.result==1)++zero;
        if(!retire(incoming,rx,pending,client))return fail(s,"UNIFIED_BAD_PAYLOAD",20);
        progress=true;
        if(!client&&mode=="after_ack_exit"&&rx.seq==1) {
          std::cout<<"UNIFIED_AFTER_ACK_EXIT_INJECTED"<<std::endl;ExitProcess(42);
        }
      }
    }
    if(!client&&rx.seq>tx.seq&&(tx.seq<Slots||first_full)) {
      const auto st=publish(outgoing,tx,gen,true,mode=="wrong_uid"&&tx.seq==0);
      if(st==Send::Bad)return fail(s,"UNIFIED_BAD_CREDIT",16);
      if(st==Send::Ok)progress=true;
    }
    if(progress)last=GetTickCount64();
    else if(GetTickCount64()-last>=8000)return fail(s,"UNIFIED_NO_PROGRESS",21);
    else Sleep(1);
  }
  std::cout<<"UNIFIED_PASS bits="<<sizeof(void*)*8<<" generation="<<gen
    <<" tx="<<tx.seq<<" rx="<<rx.seq<<" tx_hash="<<tx.digest<<" rx_hash="<<rx.digest
    <<" tx_bytes="<<tx.bytes<<" rx_bytes="<<rx.bytes<<" tx_wraps="<<tx.wraps
    <<" rx_wraps="<<rx.wraps<<" tx_end="<<tx.end<<" rx_end="<<rx.end
    <<" slot_full="<<tx.slot_full<<" byte_full="<<tx.byte_full
    <<" zero="<<zero<<" held="<<held<<std::endl;
  return 0;
}
}
int main(int argc,char** argv) {
  try {
    if(argc!=5)throw std::runtime_error("role mapping generation mode");
    const std::string role=argv[1],name=argv[2],mode=argv[4];
    if(role!="client"&&role!="host")throw std::runtime_error("role");
    const bool client=role=="client";
    if((client&&sizeof(void*)!=4)||(!client&&sizeof(void*)!=8))throw std::runtime_error("PE role");
    if(mode!="duplex"&&mode!="lease"&&mode!="lease_exit"&&mode!="after_ack_exit"&&mode!="wrong_uid")
      throw std::runtime_error("mode");
    const auto gen=std::stoull(argv[3]);if(!gen)throw std::runtime_error("generation");
    Mapping m(std::wstring(name.begin(),name.end()),client);
    try{return run(*m.data,client,gen,mode);}
    catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return fail(*m.data,"UNIFIED_EXCEPTION",99);}
  }catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 98;}
}
