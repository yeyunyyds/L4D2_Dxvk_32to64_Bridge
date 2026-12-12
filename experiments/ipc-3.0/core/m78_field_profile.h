// SPDX-License-Identifier: MIT
// M78 shared x86 Client / x64 Host real bridge.conf profile adapter.
// Config initialized BEFORE command processing. No per-Draw config I/O.
// Keep the original getenv path when experimental.m78Profile is absent.
#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <string>
#include <sstream>
#include "../log/log.h"
#include "../config/config.h"
#include "m78_profile_logic.h"

namespace ldb_m78 {
inline Profile selected() {
  static const Profile p=[] {
    const auto raw=bridge_util::Config::getOption<std::string>(
      "experimental.m78Profile","");
    const Profile v=parse(raw);
    if(v==Profile::Invalid)
      bridge_util::Logger::err("M78 invalid experimental.m78Profile; all M78 controlled routes disabled");
    else
      bridge_util::Logger::info(std::string("M78_CONFIG_SELECTED profile=")+label(v)+
                   " process_pid="+std::to_string(GetCurrentProcessId()));
    return v;
  }();
  return p;
}
inline DWORD flag(const char* key,char* out,DWORD capacity) {
  bool on=false;
  if(!controlled(selected(),key,on))
    return GetEnvironmentVariableA(key,out,capacity);
  if(!out || capacity<2) return 2;
  out[0]=on?'1':'0';
  out[1]=0;
  return 1;
}
inline bool switch_on(const char* key) {
  char c[4]{};
  return flag(key,c,DWORD(sizeof(c)))==1 && c[0]=='1';
}
// Called ONCE at real x64 Host graceful command-loop shutdown.
inline std::string receipt(const std::string& session,uint32_t pid,
                           uint64_t device) {
  std::ostringstream out;
  out << "{\"schema\":\"ldb.m78.conf-profile.v1\","
      << "\"session_id\":\"" << session << "\","
      << "\"host_pid\":" << pid << ","
      << "\"device_id\":\"" << device << "\","
      << "\"config_profile\":\"" << label(selected()) << "\","
      << "\"requested_from_bridge_conf\":"
      << (selected()!=Profile::Legacy?"true":"false") << ","
      << "\"invalid_config\":"
      << (selected()==Profile::Invalid?"true":"false") << ","
      << "\"c51_direct\":"<<(switch_on("LDB_C51_DXVK_RESOURCES")?"true":"false")<<","
      << "\"c63_upload_v5\":"<<(switch_on("LDB_C63_BUFFER_UPLOAD_V5")?"true":"false")<<","
      << "\"m74_texture_v4\":"<<(switch_on("LDB_M74_TEXTURE_V4")?"true":"false")<<","
      << "\"m75_summary\":"<<(switch_on("LDB_M75_SUMMARY")?"true":"false")
      << "}";
  return out.str();
}
} // namespace ldb_m78
