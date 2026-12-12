// SPDX-License-Identifier: MIT
// One fixed x64-only read-only S1+C62+M79+S3 composition identity.
// This header is shared by custom pinned DXVK and M's x64 Host.
// No x86 IPC ABI or source-game identifiers, no dynamic allocations.
#pragma once
#include <cstdint>
#include <type_traits>
namespace ldb_s3_integrated261 {
constexpr uint32_t Schema=1;
constexpr uint32_t FeatureS1V3=1u<<0,FeatureS1V4=1u<<1,
                   FeatureS1V5=1u<<2,FeatureS1C62=1u<<3,
                   FeatureS1M79=1u<<4,FeatureS3Staging=1u<<5,
                   FeatureS3UpDraw=1u<<6;
constexpr uint32_t RequiredFeatures=FeatureS1V3|FeatureS1V4|
    FeatureS1V5|FeatureS1C62|FeatureS1M79|FeatureS3Staging|FeatureS3UpDraw;
constexpr const char* Upstream="2b1a284f8453baa2bd193709b67e5183074c74ba";
struct Identity {
  uint32_t size=sizeof(Identity);
  uint32_t version=Schema;
  uint32_t features=RequiredFeatures;
  uint32_t reserved=0;
  char upstream[41]{};
  char s1_c62_device_sha256[65]{};
  char s1_m79_manifest_sha256[65]{};
};
static_assert(std::is_standard_layout_v<Identity> && std::is_trivially_copyable_v<Identity>,
              "Host/DXVK identity must be a plain ABI POD");
static_assert(sizeof(Identity)==188,"x64 identity ABI drift");
} // namespace ldb_s3_integrated261
