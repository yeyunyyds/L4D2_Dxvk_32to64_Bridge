// SPDX-License-Identifier: MIT
extern "C" uint32_t LdbHev2RequestDeviceV2(uint64_t id, uint32_t flags) {
  if (!id || (flags & ~31u)) return 0;
  std::lock_guard<std::mutex> guard(ldb_device::lock);
  for (auto& r : ldb_device::requests) if (r.id==id) {
    r={flags ? id : 0, flags};
    return 1;
  }
  if (!flags) return 1;
  for (auto& r : ldb_device::requests) if (!r.id) { r={id,flags}; return 1; }
  return 0;
}
extern "C" uint32_t LdbHev2QueryDeviceV2(uint64_t id, void* device, LdbHev2DeviceGrant* out) {
  if (!id || !device || !out || out->size<sizeof(*out)) return 0;
  std::lock_guard<std::mutex> guard(ldb_device::lock);
  for (const auto& r : ldb_device::records) if (r.device==device)
    for (const auto& e : r.grants) if (e.id==id) { *out=e.grant; return 1; }
  return 0;
}
