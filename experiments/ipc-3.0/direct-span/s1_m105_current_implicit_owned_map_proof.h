// SPDX-License-Identifier: MIT
// S1 M105: independently re-read original maps and actual adopted references
// on the original FIFO owner at new Offer admission. No COM calls or IPC.
#pragma once
#include <array>
#include <cstdint>
#include <cstddef>
namespace s1_m105_current_implicit {
enum class Kind : uint8_t { Chain, Backbuffer, Depth };
struct Link {
  uint32_t handle=0;
  Kind kind=Kind::Chain;
  uintptr_t borrowedInterface=0; // exact Link-site interface, not IUnknown address
};
enum class Result : uint8_t {
  Matched, BadShape, UnexpectedOwnedCount, MissingMap, MapIdentityChanged,
  MissingOrWrongOwnedReference
};
// Owned::m105OwnsExactRootReference compares actual stored IUnknown* with
// the standard implicit conversion from the typed map pointer. Do not
// reinterpret a D3D interface address as an IUnknown* (base may adjust).
// This verifier runs only on the serialized original Host reader, not Draw.
template<class ChainMap,class SurfaceMap,class Owned>
Result verify(const std::array<Link,3>& links,const ChainMap& chains,
              const SurfaceMap& surfaces,const Owned& owned) {
  unsigned kinds=0;
  for(size_t i=0;i<links.size();++i) {
    const auto& l=links[i];
    const auto k=static_cast<unsigned>(l.kind);
    if(k>2 || !l.handle || !l.borrowedInterface || (kinds&(1u<<k)))
      return Result::BadShape;
    kinds|=1u<<k;
    for(size_t j=0;j<i;++j)
      if(links[j].handle==l.handle ||
         links[j].borrowedInterface==l.borrowedInterface)
        return Result::BadShape;
  }
  // First scope: exactly these three adopted root references. Extra
  // child/foreign entries require separate coverage, never silent acceptance.
  if(owned.m105P0OwnedReferences()!=links.size())
    return Result::UnexpectedOwnedCount;
  for(const auto& l:links) {
    if(l.kind==Kind::Chain) {
      const auto it=chains.find(l.handle);
      if(it==chains.end() || !it->second)return Result::MissingMap;
      if(reinterpret_cast<uintptr_t>(it->second)!=l.borrowedInterface)
        return Result::MapIdentityChanged;
      if(!owned.m105OwnsExactRootReference(l.handle,it->second))
        return Result::MissingOrWrongOwnedReference;
    }else{
      const auto it=surfaces.find(l.handle);
      if(it==surfaces.end() || !it->second)return Result::MissingMap;
      if(reinterpret_cast<uintptr_t>(it->second)!=l.borrowedInterface)
        return Result::MapIdentityChanged;
      if(!owned.m105OwnsExactRootReference(l.handle,it->second))
        return Result::MissingOrWrongOwnedReference;
    }
  }
  return Result::Matched;
}
} // namespace s1_m105_current_implicit
