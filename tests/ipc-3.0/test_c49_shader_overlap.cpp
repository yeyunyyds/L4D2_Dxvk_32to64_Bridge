// SPDX-License-Identifier: MIT
#include "c49_shader_overlap.h"
#include <cstdio>
#include <stdexcept>
using pscs_experiment::C49ShaderOverlap;
static void need(bool b,const char* why){if(!b)throw std::runtime_error(why);}
static void set(C49ShaderOverlap& a,uint32_t uid,const char* type,uint32_t first,
                uint32_t count,uint32_t bytes,uint32_t device=7){
  a.begin(uid);a.shader(device,type,first,count,bytes);
  a.complete(uid,true,true,false,false);
}
static void neutral(C49ShaderOverlap& a,uint32_t uid){
  a.begin(uid);a.complete(uid,true,false,false,true);
}
static void draw(C49ShaderOverlap& a,uint32_t uid){
  a.begin(uid);a.complete(uid,true,false,true,false);
}
int main(){
  try{
    {
      C49ShaderOverlap a;
      set(a,0,"SetVertexShaderConstantF",0,4,64);
      set(a,1,"SetVertexShaderConstantF",2,2,32);
      need(a.strict().fullCallOverwrites==0,"partial overwrite is not a full eliminated call");
      need(a.strict().overwrittenRegisterWrites==2,"partial overlap count");
      set(a,2,"SetVertexShaderConstantF",0,2,32);
      need(a.strict().fullCallOverwrites==1,"full-call candidate only after all four overwritten");
      need(a.strict().fullCallBytes==64,"16 bytes per float register");
      need(a.strict().overwrittenRegisterWrites==4,"exact old register count");
      draw(a,3);
      set(a,4,"SetVertexShaderConstantF",0,4,64);
      need(a.strict().fullCallOverwrites==1,"no overlap across Draw");
      set(a,5,"SetPixelShaderConstantF",0,4,64);
      set(a,6,"SetVertexShaderConstantI",0,4,64);
      need(a.strict().fullCallOverwrites==1,"different shader stage/type must not collide");
      a.barrier();
      set(a,7,"SetVertexShaderConstantF",0,4,64);
      need(a.strict().fullCallOverwrites==1,"unknown operation resets");
    }
    {
      C49ShaderOverlap a;
      set(a,100,"SetPixelShaderConstantB",2,1,4);
      neutral(a,101);
      set(a,102,"SetPixelShaderConstantB",2,1,4);
      need(a.strict().fullCallOverwrites==0,"neutral setter strictly fences");
      need(a.drawOnly().fullCallOverwrites==1,"draw-only structural upper bound");
      need(a.drawOnly().fullCallBytes==4,"BOOL payload size");
      draw(a,103);
      set(a,104,"SetPixelShaderConstantB",2,1,4);
      need(a.drawOnly().fullCallOverwrites==1,"draw fences upper bound");
      a.begin(105);a.complete(105,true,false,false,false);
      set(a,106,"SetPixelShaderConstantB",2,1,4);
      need(a.strict().fullCallOverwrites==0 && a.drawOnly().fullCallOverwrites==1,
          "unknown generic operation fences both");
    }
    {
      C49ShaderOverlap a;
      set(a,0xfffffffeu,"SetVertexShaderConstantF",0,1,16);
      set(a,0xffffffffu,"SetVertexShaderConstantF",0,1,16);
      set(a,0u,"SetVertexShaderConstantF",0,1,16);
      set(a,1u,"SetVertexShaderConstantF",0,1,16);
      need(a.strict().uidGaps==0,"modulo-32-bit UID rollover is continuous");
      need(a.strict().fullCallOverwrites==3,"UID rollover preserves observed window");
      a.begin(100);
      set(a,100,"SetVertexShaderConstantF",0,1,16);
      need(a.strict().uidGaps==1 && a.strict().fullCallOverwrites==3,
          "discontinuous UID resets before observing new event");
      a.begin(101);a.complete(101,false,false,false,false);
      need(a.strict().failed==1,"failed submit fences both");
      set(a,102,"SetVertexShaderConstantF",0,1,16);
      need(a.strict().fullCallOverwrites==3,"failed submit cannot carry pending state");
    }
    {
      C49ShaderOverlap a;
      a.begin(1);a.shader(7,"SetVertexShaderConstantF",4090,8,128);
      a.complete(1,true,true,false,false);
      need(a.strict().invalid==1,"register range overflow rejected");
      a.begin(2);a.shader(7,"SetPixelShaderConstantB",1,2,32);
      a.complete(2,true,true,false,false);
      need(a.strict().invalid==2,"incorrect byte length rejected");
      set(a,3,"SetVertexShaderConstantF",0,1,16);
      set(a,4,"SetVertexShaderConstantF",0,1,16,8);
      need(a.strict().fullCallOverwrites==0,"multiple devices isolated");
    }
    std::puts("C49_SHADER_STRUCTURAL_AUDIT_CPU_TEST_PASS");
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"C49 audit test failure: %s\n",e.what());return 1;
  }
}
