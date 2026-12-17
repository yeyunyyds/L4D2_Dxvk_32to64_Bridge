// SPDX-License-Identifier: MIT
#pragma once
#include "m108_stream.h"
#include <atomic>
namespace ldb_m116 {
using namespace ldb_m100;
inline std::atomic<uint32_t> upstream{0};
struct Delta {
  // Offset into the CURRENT unpublished payload, never a borrowed pointer.
  struct Entry { uint64_t known=0, writable=0; uint32_t value=0,offset=0; };
  Entry table[210+16*14+8*33]{};
  uint64_t epoch=1,run=1;
  struct Counts {
    uint64_t setters=0,same=0,overwrites=0,draws=0,records=0,frames=0,blocked=0;
  } totals;
  void boundary(){++epoch;++run;}
  void freeze(){++run;}
  static int key(Opcode op,const State106& s){
    if(op==Opcode::Render106){
      // Exclude driver escape codes, state pairs with implicit writes and
      // unclassified states. In particular POINTSIZE and ADAPTIVETESS.
      switch(s.a){
        case 7: case 8: case 9: case 14: case 15: case 16:
        case 22: case 23: case 24: case 25: case 26: case 27: case 28:
        case 34: case 35: case 36: case 37: case 38:
        case 52: case 53: case 54: case 55: case 56: case 57: case 58:
        case 59: case 60: case 137: case 141: case 161: case 162:
        case 168: case 171: case 174: case 175: case 176:
        case 185: case 186: case 187: case 188: case 189:
        case 190: case 191: case 192: case 193: case 194: case 195:
        case 206: case 207: case 208: case 209:return int(s.a);
        default:return -1;
      }
    }
    if(op==Opcode::Sampler106 && s.a<16 && s.b>=1 && s.b<=11)
      return int(210+s.a*14+s.b);
    if(op==Opcode::Stage106 && s.a<8 && s.b>=1 && s.b<=32)
      return int(210+16*14+s.a*33+s.b);
    return -1;
  }
  bool append(ldb_m108::Stream& stream,Opcode op,const void* body,uint32_t bytes,
              bool recording,bool enabled){
    ++totals.setters;
    State106 s{};
    if(bytes!=sizeof(s) || !body)return false;
    std::memcpy(&s,body,sizeof(s));
    const int k=key(op,s);
    if(!enabled || recording || k<0){
      if(enabled){boundary();++totals.blocked;}
      return stream.append(op,body,bytes);
    }
    auto& e=table[k];
    const auto value=op==Opcode::Render106?s.b:s.c;
    if(stream.count() && e.known==epoch){
      if(e.value==value){++totals.same;return true;}
      if(e.writable==run && e.offset<=stream.header.payloadBytes &&
         stream.header.payloadBytes-e.offset>=4){
        std::memcpy(stream.bytes+sizeof(BlockHeader)+e.offset,&value,4);
        e.value=value;++totals.overwrites;return true;
      }
    }
    if(!stream.append(op,body,bytes))return false;
    // Both compact Render and full Sampler/Stage end with a DWORD value.
    e={epoch,run,value,stream.header.payloadBytes-4};
    return true;
  }
};
}
