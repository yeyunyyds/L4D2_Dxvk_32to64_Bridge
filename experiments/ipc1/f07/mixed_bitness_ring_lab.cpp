// SPDX-License-Identifier: MIT
// F07 standalone Windows mixed-bitness laboratory. NOT a game/Bridge build.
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
constexpr uint64_t kMagic=0x4630374c41423032ull; // F07LAB02, incompatible wire
constexpr uint64_t kCapacity=16384, kSlots=16, kCount=80;
constexpr uint64_t kOffset=14695981039346656037ull, kPrime=1099511628211ull;
struct Frame { uint64_t seq,gen,begin,end,words,digest; };
struct alignas(64) Shared {
  uint64_t magic,generation;
  alignas(8) volatile LONG64 published,consumed,ready,closed;
  uint64_t reserved[2];
  Frame frames[kSlots];
  uint32_t data[kCapacity];
};
static_assert(sizeof(Frame)==48 && offsetof(Shared,frames)==64 &&
              offsetof(Shared,data)==832 && sizeof(Shared)==66368,
              "mixed-bitness layout changed");
static_assert(offsetof(Shared,published)%8==0 && offsetof(Shared,consumed)%8==0 &&
              offsetof(Shared,ready)%8==0 && offsetof(Shared,closed)%8==0,
              "interlocked alignment");
uint64_t load(volatile LONG64& value) {
  return static_cast<uint64_t>(InterlockedCompareExchange64(&value,0,0));
}
void store(volatile LONG64& value,uint64_t next) {
  if(next>static_cast<uint64_t>((std::numeric_limits<LONG64>::max)()))
    throw std::runtime_error("counter overflow");
  InterlockedExchange64(&value,static_cast<LONG64>(next));
}
struct Mapping {
  HANDLE handle=nullptr; Shared* data=nullptr;
  Mapping(const std::wstring& name,bool writer) {
    if(writer) {
      handle=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,
                               0,static_cast<DWORD>(sizeof(Shared)),name.c_str());
      if(!handle || GetLastError()==ERROR_ALREADY_EXISTS) {
        if(handle) CloseHandle(handle);
        throw std::runtime_error("fresh mapping required");
      }
    } else {
      const auto start=GetTickCount64();
      do {
        handle=OpenFileMappingW(FILE_MAP_ALL_ACCESS,FALSE,name.c_str());
        if(handle) break;
        Sleep(2);
      } while(GetTickCount64()-start<10000);
      if(!handle) throw std::runtime_error("mapping not found");
    }
    data=static_cast<Shared*>(MapViewOfFile(handle,FILE_MAP_ALL_ACCESS,0,0,sizeof(Shared)));
    if(!data) {CloseHandle(handle);throw std::runtime_error("map view failed");}
  }
  ~Mapping(){if(data)UnmapViewOfFile(data);if(handle)CloseHandle(handle);}
  Mapping(const Mapping&)=delete;
  Mapping& operator=(const Mapping&)=delete;
};
uint64_t hash_bytes(uint64_t state,const void* ptr,size_t size) {
  const auto* bytes=static_cast<const unsigned char*>(ptr);
  for(size_t i=0;i<size;++i) {state^=bytes[i];state*=kPrime;}
  return state;
}
uint32_t blob_size(uint64_t seq,unsigned field) {
  // Two heterogeneous, frequently unaligned blobs; some null/zero length.
  if(field==0) return static_cast<uint32_t>(9001+(seq%5)*701);
  return seq%7==0?0u:static_cast<uint32_t>(4103+(seq%11)*107);
}
unsigned char pattern(uint64_t seq,unsigned field,uint32_t index) {
  return static_cast<unsigned char>((seq*17+field*53+index*31+(index>>4))&255);
}
void append_blob(std::vector<uint32_t>& packet,uint64_t seq,unsigned field) {
  const uint32_t size=blob_size(seq,field);
  packet.push_back(size);
  const size_t old=packet.size();
  const size_t words=(static_cast<size_t>(size)+3)/4;
  if(words>kCapacity-1 || old>kCapacity-1-words)
    throw std::runtime_error("oversized staged command");
  packet.resize(old+words,0);
  auto* dst=reinterpret_cast<unsigned char*>(packet.data()+old);
  for(uint32_t i=0;i<size;++i)dst[i]=pattern(seq,field,i);
}
std::vector<uint32_t> encode(uint64_t seq) {
  // Private staging: no shared ring write until complete size is known.
  std::vector<uint32_t> p;
  p.push_back(319);p.push_back(static_cast<uint32_t>(seq));
  p.push_back(static_cast<uint32_t>(seq*13));
  append_blob(p,seq,0);
  p.push_back(static_cast<uint32_t>(seq^0xa55au));
  append_blob(p,seq,1);
  if(p.empty() || p.size()>kCapacity-1)throw std::runtime_error("packet capacity");
  return p;
}
bool decode(const std::vector<uint32_t>& p,uint64_t seq) {
  // Independent cursor walk. Reject truncation, excess words, wrong field
  // lengths, wrong bytes and non-zero padding before releasing any credit.
  size_t pos=0;
  auto scalar=[&](uint32_t expected) {
    return pos<p.size() && p[pos++]==expected;
  };
  auto blob=[&](unsigned field) {
    if(pos>=p.size())return false;
    const uint32_t size=p[pos++];
    if(size!=blob_size(seq,field))return false;
    const size_t words=(static_cast<size_t>(size)+3)/4;
    if(words>p.size()-pos)return false;
    const auto* bytes=reinterpret_cast<const unsigned char*>(p.data()+pos);
    for(size_t i=0;i<words*4;++i) {
      const auto expected=i<size?pattern(seq,field,static_cast<uint32_t>(i)):0;
      if(bytes[i]!=expected)return false;
    }
    pos+=words;return true;
  };
  return scalar(319)&&scalar(static_cast<uint32_t>(seq))&&
         scalar(static_cast<uint32_t>(seq*13))&&blob(0)&&
         scalar(static_cast<uint32_t>(seq^0xa55au))&&blob(1)&&pos==p.size();
}
uint64_t padding(uint64_t previous,uint64_t words) {
  const auto offset=previous%kCapacity;
  return offset+words>=kCapacity?kCapacity-offset:0;
}
int fail(Shared& s,const char* msg,int code) {
  store(s.closed,1);
  std::cout<<msg<<" published="<<load(s.published)<<" consumed="<<load(s.consumed)
           <<" bits="<<sizeof(void*)*8<<std::endl;
  return code;
}
int writer(Shared& s,uint64_t gen,const std::string& mode) {
  std::memset(&s,0,sizeof(s));
  s.magic=kMagic;s.generation=gen;
  // ready=1 by writer, ready=2 by reader; interlocked publication.
  store(s.ready,1);
  const auto start=GetTickCount64();
  while(load(s.ready)!=2) {
    if(GetTickCount64()-start>10000)return fail(s,"F07_WRITER_NO_PEER",10);
    Sleep(1);
  }
  uint64_t end=0,credited=0,ack=0,waits=0,wraps=0,aggregate=kOffset,bytes=0;
  std::array<Frame,kSlots> sent{};
  for(uint64_t seq=1;seq<=kCount;++seq) {
    auto p=encode(seq);
    const uint64_t words=p.size();
    const auto pad=padding(end,words);
    if(end>(std::numeric_limits<uint64_t>::max)()-pad-words)
      return fail(s,"F07_WRITER_COUNTER_OVERFLOW",11);
    const auto begin=end+pad,next=begin+words;
    const auto wait_start=GetTickCount64();
    bool waited=false;
    while(true) {
      if(load(s.closed))return fail(s,"F07_WRITER_PEER_CLOSED",12);
      const auto observed=load(s.consumed);
      if(observed<ack || observed>=seq)
        return fail(s,"F07_WRITER_BAD_CREDIT",13);
      if(observed!=ack) {
        const auto& old=sent[static_cast<size_t>((observed-1)%kSlots)];
        if(old.seq!=observed || old.gen!=gen || old.end<credited || old.end>end)
          return fail(s,"F07_WRITER_BAD_CREDIT_WITNESS",13);
        ack=observed;credited=old.end;
      }
      if(seq-ack<=kSlots && (credited==end || next-credited<=kCapacity-1))break;
      if(!waited){++waits;waited=true;}
      const uint64_t limit=mode=="stall"?1200u:8000u;
      if(GetTickCount64()-wait_start>=limit)
        return fail(s,"F07_WRITER_CREDIT_TIMEOUT",14);
      Sleep(1);
    }
    if(pad)++wraps;
    // Both negative cases preserve publication ordering but force reader
    // validation to fail before it can acknowledge the first frame.
    if(mode=="malformed" && seq==1)p[3]=0xffffffffu;
    const auto digest=hash_bytes(kOffset,p.data(),p.size()*4);
    if(mode=="corrupt" && seq==1)p[4]^=1u;
    const Frame frame{seq,gen,begin,next,words,digest};
    std::memcpy(s.data+static_cast<size_t>(begin%kCapacity),p.data(),p.size()*4);
    s.frames[static_cast<size_t>((seq-1)%kSlots)]=frame;
    sent[static_cast<size_t>((seq-1)%kSlots)]=frame;
    aggregate=hash_bytes(aggregate,p.data(),p.size()*4);
    bytes+=words*4;
    // Last operation: actual cross-process Header availability witness.
    // Win32 Interlocked full barrier orders both payload and Header writes.
    store(s.published,seq);
    end=next;
    if((mode=="malformed"||mode=="corrupt") && seq==1) {
      const auto t=GetTickCount64();
      while(!load(s.closed) && GetTickCount64()-t<8000)Sleep(1);
      if(load(s.closed) && load(s.consumed)==0)
        return fail(s,"F07_WRITER_BAD_FRAME_REJECTED",15);
      return fail(s,"F07_WRITER_NEGATIVE_NOT_REJECTED",16);
    }
  }
  const auto t=GetTickCount64();
  while(load(s.consumed)!=kCount) {
    if(load(s.closed)||GetTickCount64()-t>=8000)
      return fail(s,"F07_WRITER_FINAL_ACK_FAILED",17);
    Sleep(1);
  }
  std::cout<<"F07_WRITER_PASS bits="<<sizeof(void*)*8<<" gen="<<gen
           <<" frames="<<kCount<<" bytes="<<bytes<<" digest="<<aggregate
           <<" waits="<<waits<<" wraps="<<wraps<<" end="<<end<<std::endl;
  return 0;
}
int reader(Shared& s,uint64_t gen,const std::string& mode) {
  const auto start=GetTickCount64();
  while(load(s.ready)!=1) {
    if(GetTickCount64()-start>10000)return fail(s,"F07_READER_NO_PEER",20);
    Sleep(1);
  }
  if(s.magic!=kMagic || s.generation!=gen)
    return fail(s,"F07_READER_WRONG_IDENTITY",21);
  store(s.ready,2);
  if(mode=="delayed")Sleep(1500);
  if(mode=="stall") {
    const auto t=GetTickCount64();
    while(!load(s.closed)&&GetTickCount64()-t<6000)Sleep(1);
    if(load(s.closed)&&load(s.consumed)==0)
      return fail(s,"F07_READER_STALL_CLOSED",22);
    return fail(s,"F07_READER_STALL_NOT_CLOSED",23);
  }
  uint64_t end=0,aggregate=kOffset,bytes=0,wraps=0;
  for(uint64_t seq=1;seq<=kCount;++seq) {
    const auto t=GetTickCount64();
    uint64_t published=0;
    while((published=load(s.published))<seq) {
      if(load(s.closed)||GetTickCount64()-t>=8000)
        return fail(s,"F07_READER_WAIT_FAILED",24);
      Sleep(1);
    }
    if(load(s.closed)||published-seq>=kSlots)
      return fail(s,"F07_READER_SLOT_OVERRUN",25);
    // Header has been release-published, slot cannot be reused until ACK.
    const Frame f=s.frames[static_cast<size_t>((seq-1)%kSlots)];
    if(f.seq!=seq||f.gen!=gen||!f.words||f.words>=kCapacity ||
       f.begin<end||f.end<f.begin||f.end-f.begin!=f.words||
       f.begin%kCapacity+f.words>=kCapacity)
      return fail(s,"F07_READER_BAD_HEADER",26);
    const auto pad=padding(end,f.words);
    if(end>(std::numeric_limits<uint64_t>::max)()-pad || f.begin!=end+pad)
      return fail(s,"F07_READER_BAD_GEOMETRY",26);
    // Own a private copy; credit does not precede copying or validation.
    std::vector<uint32_t> own(static_cast<size_t>(f.words));
    std::memcpy(own.data(),s.data+static_cast<size_t>(f.begin%kCapacity),own.size()*4);
    if(hash_bytes(kOffset,own.data(),own.size()*4)!=f.digest)
      return fail(s,"F07_READER_BAD_DIGEST",27);
    if(!decode(own,seq))
      return fail(s,"F07_READER_BAD_PAYLOAD",28);
    aggregate=hash_bytes(aggregate,own.data(),own.size()*4);
    bytes+=f.words*4;if(pad)++wraps;end=f.end;
    // No borrowed ring pointer survives this point.
    store(s.consumed,seq);
  }
  std::cout<<"F07_READER_PASS bits="<<sizeof(void*)*8<<" gen="<<gen
           <<" frames="<<kCount<<" bytes="<<bytes<<" digest="<<aggregate
           <<" wraps="<<wraps<<" end="<<end<<std::endl;
  return 0;
}
}
int main(int argc,char** argv) {
  try {
    if(argc!=5)throw std::runtime_error("role mapping generation mode");
    const std::string role=argv[1],name=argv[2],mode=argv[4];
    if(role!="writer"&&role!="reader")throw std::runtime_error("bad role");
    if((role=="writer"&&sizeof(void*)!=4)||(role=="reader"&&sizeof(void*)!=8))
      throw std::runtime_error("wrong PE role");
    if(mode!="healthy"&&mode!="delayed"&&mode!="malformed"&&mode!="corrupt"&&mode!="stall")
      throw std::runtime_error("bad mode");
    const auto gen=std::stoull(argv[3]);
    if(!gen)throw std::runtime_error("zero generation");
    Mapping m(std::wstring(name.begin(),name.end()),role=="writer");
    return role=="writer"?writer(*m.data,gen,mode):reader(*m.data,gen,mode);
  } catch(const std::exception& e) {std::cerr<<"F07_LAB_EXCEPTION "<<e.what()<<std::endl;return 99;}
}
