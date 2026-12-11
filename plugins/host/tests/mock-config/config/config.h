// SPDX-License-Identifier: MIT
#pragma once
#include <windows.h>
#include <string>
namespace bridge_util {
struct Config {
 template<class T> static T getOption(const char* key,T fallback){
   if(std::string(key)!="client.ldgfD3d9CommandTrace")return fallback;
   wchar_t v[3]{};
   auto n=GetEnvironmentVariableW(L"LDGF_TEST_CONF",v,3);
   return n==1&&v[0]==L'1' ? T(true) : T(false);
 }
};
}
