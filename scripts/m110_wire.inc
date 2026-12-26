// One asynchronous UID per ordered run, ending at a draw or an external barrier.
// Each step is four bytes followed by its operand. No user pointers on wire.
struct Step110 { uint8_t kind,index; uint16_t count; };
static_assert(sizeof(Step110)==4);
enum : uint8_t { VS110=1, PS110, Render110, Sampler110, Draw110, RefVS110, RefPS110 };
inline bool valid110(const uint8_t* p,uint32_t size,const uint8_t* base){
  if(!size)return false;
  unsigned steps=0;
  while(size){
    if(size<4 || ++steps>64)return false;
    Step110 x;std::memcpy(&x,p,4);p+=4;size-=4;
    uint32_t n=4;
    switch(x.kind){
      case Render110: if(!x.index || x.index>209 || x.count)return false;break;
      case Sampler110: if(x.index>=16 || !x.count || x.count>13)return false;break;
      case VS110:case PS110:case RefVS110:case RefPS110:{
        if(!x.count || uint32_t(x.index)+x.count>256)return false;
        if(x.kind==VS110 || x.kind==PS110)n=16u*x.count;
        else {
          if(size<4)return false;
          uint32_t back;std::memcpy(&back,p,4);
          if(back%4 || back<16u*x.count+4u || back>size_t(p-base)-4u)return false;
          Step110 src;std::memcpy(&src,p-back-4,4);
          if(src.kind!=(x.kind==RefVS110?VS110:PS110) || src.index!=x.index || src.count!=x.count)return false;
        }
        break;
      }
      case Draw110:{
        if(x.index || x.count || size!=sizeof(DrawIndexed))return false;
        DrawIndexed d;std::memcpy(&d,p,sizeof(d));
        return d.primitiveType==4 && d.numVertices && d.primitiveCount;
      }
      default:return false;
    }
    if(n>size)return false;
    p+=n;size-=n;
  }
  return true;
}
