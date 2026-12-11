// SPDX-License-Identifier: MIT
#include <windows.h>
#include "ldgf_d3d9_command_trace.h"
int main(int argc,char** argv){
 if(argc!=2)return 2;
 SetEnvironmentVariableW(L"LDGF_BRIDGE_D3D9_COMMAND_TRACE",nullptr);
 if(argv[1][0]=='0')SetEnvironmentVariableW(L"LDGF_TEST_CONF",L"0");
 else if(argv[1][0]=='1')SetEnvironmentVariableW(L"LDGF_TEST_CONF",L"1");
 else return 2;
 return ldgf_d3d9_trace::enabled()==(argv[1][0]=='1')?0:1;
}
