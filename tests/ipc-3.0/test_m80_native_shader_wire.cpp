// SPDX-License-Identifier: MIT
// Portable CPU negative controls: M80 variable-length native F const records.
#include "../../experiments/ipc-3.0/core/m80_native_shader_wire.h"
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <initializer_list>
int main() {
  auto check=[](bool ok){if(!ok) std::abort();};
  for(const auto opcode:{ldb_m80::VertexConstF,ldb_m80::PixelConstF}) {
    for(uint32_t count=1;count<=ldb_m80::MaxVec;++count) {
      std::array<uint8_t,ldb_m80::MaxBytes> raw{};
      const uint32_t start=opcode==ldb_m80::VertexConstF?256-count:224-count;
      std::memcpy(raw.data(),&start,4);
      std::memcpy(raw.data()+4,&count,4);
      const uint32_t bytes=8+16*count;
      check(ldb_m80::valid(opcode,raw.data(),bytes));
      check(!ldb_m80::valid(opcode,raw.data(),bytes+4));
      check(!ldb_m80::valid(opcode,raw.data(),bytes-4));
      uint32_t bad=start+1;std::memcpy(raw.data(),&bad,4);
      check(!ldb_m80::valid(opcode,raw.data(),bytes));
      std::memcpy(raw.data(),&start,4);
    }
  }
  std::array<uint8_t,ldb_m80::MaxBytes> raw{};
  uint32_t count=0;std::memcpy(raw.data()+4,&count,4);
  check(!ldb_m80::valid(ldb_m80::PixelConstF,raw.data(),24));
  count=15;std::memcpy(raw.data()+4,&count,4);
  check(!ldb_m80::valid(ldb_m80::PixelConstF,raw.data(),ldb_m80::MaxBytes));
  check(!ldb_m80::valid(0,raw.data(),24));
  check(!ldb_m80::valid(ldb_m80::VertexConstF,nullptr,24));
  check(!ldb_m80::validLength(ldb_m80::VertexConstF,257));
  std::puts("M80_NATIVE_SHADER_VARIABLE_WIRE_CPU_NEGATIVE_PASS");
}
