// SPDX-License-Identifier: MIT
extern "C" uint32_t LdbHev2RegisterWsiV2(uint64_t owner, const LdbWsiProviderV2* api) {
  if (!owner || !api || api->size<sizeof(*api) || api->version!=2 || !api->create ||
      !api->getImages || !api->acquire || !api->present || !api->destroy) return 0;
  auto& r=ldb_wsi::registry;
  std::lock_guard<std::mutex> guard(r.mutex);
  if (r.owner) return 0;
  r.owner=owner;
  r.api=*api;
  r.draining=false;
  return 1;
}
extern "C" uint32_t LdbHev2ReleaseWsiV2(uint64_t owner) {
  auto& r=ldb_wsi::registry;
  std::lock_guard<std::mutex> guard(r.mutex);
  if (!owner || r.owner!=owner) return 0;
  r.draining=true;
  if (r.leases) return 2;
  r.owner=0;
  r.api={};
  return 1;
}
