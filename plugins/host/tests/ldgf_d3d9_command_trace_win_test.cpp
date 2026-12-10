// SPDX-License-Identifier: MIT
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "../ldgf_d3d9_command_trace.h"
#include <windows.h>
#include <string>
#include <cstring>
int main(int argc,char** argv){
  const bool disabled=argc==2&&std::strcmp(argv[1],"--disabled")==0;
  const bool malformed=argc==2&&std::strcmp(argv[1],"--malformed")==0;
  if(argc>2||(argc==2&&!disabled&&!malformed))return 8;
  if(!SetEnvironmentVariableW(L"LDGF_BRIDGE_D3D9_COMMAND_TRACE",
                                disabled?L"0":malformed?L"yes":L"1"))return 1;
  if(ldgf_d3d9_trace::enabled()==(disabled||malformed))return 2;
  using namespace ldgf_command_trace;
  ldgf_d3d9_trace::observe(Op::Begin);
  ldgf_d3d9_trace::observe(Op::SetRenderTarget0);
  ldgf_d3d9_trace::observe(Op::SetDepthStencil);
  ldgf_d3d9_trace::observe(Op::DrawIndexed);
  ldgf_d3d9_trace::observe(Op::End);
  ldgf_d3d9_trace::observePublishedPresent(2718u,19u);
  wchar_t path[MAX_PATH]{};
  DWORD size=GetModuleFileNameW(nullptr,path,MAX_PATH);
  if(!size||size>=MAX_PATH)return 3;
  wchar_t* slash=std::wcsrchr(path,L'\\');
  if(!slash)return 4;
  constexpr wchar_t leaf[]=L"LDBCommandTrace.log";
  std::wmemcpy(slash+1,leaf,sizeof(leaf)/sizeof(leaf[0]));
  HANDLE h=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,
                       nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
  if(disabled||malformed)
    return h==INVALID_HANDLE_VALUE?0:9;
  if(h==INVALID_HANDLE_VALUE)return 5;
  char raw[2048]{};
  DWORD actual=0;
  const BOOL ok=ReadFile(h,raw,sizeof(raw)-1,&actual,nullptr);
  CloseHandle(h);
  if(!ok||actual==0)return 6;
  const std::string text(raw,actual);
  if(text.find("schema=3 origin=client_publish")==std::string::npos ||
     text.find("client_uid=2718")==std::string::npos ||
     text.find("swapchain_id=19")==std::string::npos ||
     text.find("scenes=1")==std::string::npos ||
     text.find("last_scene_draws=1")==std::string::npos ||
     text.find("max_scene_draws=1")==std::string::npos ||
     text.find("set_rt0=1")==std::string::npos ||
     text.find("set_depth=1")==std::string::npos ||
     text.find("draw_indexed=1")==std::string::npos ||
     text.find("world_verified=0")==std::string::npos ||
     text.find("prehud_verified=0")==std::string::npos ||
     text.find("sdk_dispatch=0")==std::string::npos)
    return 7;
  return 0;
}
