// SPDX-License-Identifier: MIT
// M85: bounded successful *native receiver version* counts, never queue guesses.
#pragma once
#include <atomic>
#include <cstdint>
#include <sstream>
#include <string>
namespace ldb_m85 {
enum class Version:unsigned { ResourceV3=0,TextureV4=1,ShaderV5=2 };
class Recorder {
  std::atomic<uint64_t> count_[2][3]{};
public:
  void accepted(Version v,bool afterReset) noexcept {
    count_[afterReset?1:0][static_cast<unsigned>(v)].fetch_add(
      1,std::memory_order_relaxed);
  }
  uint64_t count(bool afterReset,Version v) const noexcept {
    return count_[afterReset?1:0][static_cast<unsigned>(v)].load(
      std::memory_order_relaxed);
  }
  std::string json(const std::string& session,uint32_t pid) const {
    std::ostringstream out;
    out<<"{\"schema\":\"ldb.m85.native-version.v1\","
       <<"\"session_id\":\""<<session<<"\",\"host_pid\":"<<pid
       <<",\"v3_pre\":"<<count(false,Version::ResourceV3)
       <<",\"v3_post\":"<<count(true,Version::ResourceV3)
       <<",\"v4_pre\":"<<count(false,Version::TextureV4)
       <<",\"v4_post\":"<<count(true,Version::TextureV4)
       <<",\"v5_pre\":"<<count(false,Version::ShaderV5)
       <<",\"v5_post\":"<<count(true,Version::ShaderV5)<<"}";
    return out.str();
  }
};
}
