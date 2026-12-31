# SPDX-License-Identifier: MIT
"""Ordered external read boundary, pinned to the DXVK 2.6.1 interop ABI."""
from pathlib import Path
import sys


def stage(root):
    changes = {}
    def edit(name, anchor, replacement):
        path = Path(root) / 'src' / name
        source = changes.get(path, path.read_text())
        if source.count(anchor) != 1 or replacement in source:
            raise ValueError(f'Unexpected or previously patched {name}')
        changes[path] = source.replace(anchor, replacement)

    anchor = '    DxvkContextObjects beginExternalRendering();'
    edit('dxvk/dxvk_context.h', anchor, anchor + '''
    // Finish suspended attachments and materialize non-shared deferred clears.
    void prepareHev2Read() { spillRenderPass(false); }
    DxvkImage* hev2Target() const {
      const auto& view=m_state.om.renderTargets.color[0].view;
      return view ? view->image() : nullptr;
    }''')
    edit('d3d9/d3d9_interop.h', '  class D3D9VkInteropDevice final : public ID3D9VkInteropDevice {', '''
  inline constexpr GUID hev2ReadId = {0xd8639064,0xfd42,0x4900,{0x97,0x20,0xb0,0x0a,0x43,0x85,0x21,0x88}};
  struct Hev2ReadDevice : public ID3D9VkInteropDevice {
    virtual void STDMETHODCALLTYPE PrepareRead() = 0;
  };

  inline constexpr GUID hev2PinId = {0xc875436b,0x6f2b,0x427c,{0xba,0xdf,0xd1,0xd3,0x8a,0x47,0xed,0x12}};
  struct Hev2PinDevice : public Hev2ReadDevice {
    virtual void* STDMETHODCALLTYPE PinSurface(IDirect3DSurface9*,uint64_t,uint64_t*,uint64_t*) = 0;
    virtual void STDMETHODCALLTYPE DropSurface(void*) = 0;
  };
  inline constexpr GUID hev2GuardId = {0x4736e1ca,0x29b4,0x4e60,{0x94,0x3e,0x5a,0x48,0x06,0xeb,0xde,0x47}};
  struct Hev2GuardDevice : public Hev2PinDevice {
    virtual bool STDMETHODCALLTYPE GuardQueue(bool stop) = 0;
    virtual bool STDMETHODCALLTYPE CanTransfer(void*) = 0;
  };
  inline constexpr GUID hev2BufferId = {0x9e350c38,0x8811,0x47a2,{0xa2,0xed,0x88,0x15,0x3d,0xbf,0x67,0xab}};
  struct Hev2BufferDevice : public Hev2GuardDevice {
    virtual void STDMETHODCALLTYPE EnableBuffers() = 0;
    virtual void* STDMETHODCALLTYPE PinBuffer(IDirect3DResource9*,uint64_t*) = 0;
  };
  inline constexpr GUID hev2SnapshotId = {0x2f0e6352,0x05a3,0x402d,{0xbf,0x49,0x75,0x72,0x4e,0xcd,0xf6,0x86}};
  struct Hev2SnapshotDevice : public Hev2BufferDevice {
    virtual void* STDMETHODCALLTYPE SnapshotBuffer(IDirect3DResource9*,uint64_t*) = 0;
  };
  class D3D9VkInteropDevice final : public Hev2SnapshotDevice {''')
    anchor = '    void STDMETHODCALLTYPE FlushRenderingCommands();'
    edit('d3d9/d3d9_interop.h', anchor, anchor + '''
    void STDMETHODCALLTYPE PrepareRead() override;
    void* STDMETHODCALLTYPE PinSurface(IDirect3DSurface9*,uint64_t,uint64_t*,uint64_t*) override;
    void STDMETHODCALLTYPE DropSurface(void*) override;
    bool STDMETHODCALLTYPE GuardQueue(bool) override;
    bool STDMETHODCALLTYPE CanTransfer(void*) override;
    void STDMETHODCALLTYPE EnableBuffers() override;
    void* STDMETHODCALLTYPE PinBuffer(IDirect3DResource9*,uint64_t*) override;
    void* STDMETHODCALLTYPE SnapshotBuffer(IDirect3DResource9*,uint64_t*) override;''')
    edit('d3d9/d3d9_device.cpp', 'if (riid == __uuidof(ID3D9VkInteropDevice))',
         'if (riid == __uuidof(ID3D9VkInteropDevice) || riid == hev2ReadId || riid == hev2PinId || riid == hev2GuardId || riid == hev2BufferId || riid == hev2SnapshotId)')
    anchor = '  void STDMETHODCALLTYPE D3D9VkInteropDevice::FlushRenderingCommands() {'
    edit('d3d9/d3d9_interop.cpp', anchor, '''
  // Process-wide logical byte cap, independent of allocator padding.
  static std::atomic<uint64_t> hev2LiveBytes{0};
  struct Hev2Reservation {
    uint64_t bytes=0;
    bool take(uint64_t size) {
      auto used=hev2LiveBytes.load();
      do {
        if (!size || size>16u*1024u*1024u-used) return false;
      } while (!hev2LiveBytes.compare_exchange_weak(used,used+size));
      bytes=size;
      return true;
    }
    ~Hev2Reservation() { if (bytes) hev2LiveBytes.fetch_sub(bytes); }
  };
  struct Hev2Pin {
    Rc<DxvkImage> image;
    Rc<DxvkResourceAllocation> storage;
    Rc<DxvkBuffer> buffer = nullptr;
    Hev2Reservation budget{};
  };

  void STDMETHODCALLTYPE D3D9VkInteropDevice::EnableBuffers() {
    m_device->hev2Buffers.store(true);
  }

  void* STDMETHODCALLTYPE D3D9VkInteropDevice::PinBuffer(IDirect3DResource9* r,uint64_t* fields) {
    if (!r || !fields || !m_device->hev2Buffers.load()) return nullptr;
    D3D9CommonBuffer* common = nullptr;
    switch (r->GetType()) {
      case D3DRTYPE_VERTEXBUFFER: common=static_cast<D3D9VertexBuffer*>(r)->GetCommonBuffer(); break;
      case D3DRTYPE_INDEXBUFFER: common=static_cast<D3D9IndexBuffer*>(r)->GetCommonBuffer(); break;
      default: return nullptr;
    }
    if (common->Desc()->Pool != D3DPOOL_DEFAULT || common->GetLockCount() ||
        !common->DirtyRange().IsDegenerate() ||
        common->GetMapMode()!=D3D9_COMMON_BUFFER_MAP_MODE_BUFFER) return nullptr;
    auto buffer=common->GetBuffer<D3D9_COMMON_BUFFER_TYPE_REAL>();
    if (!buffer || !buffer->storage() || !(buffer->info().usage & VK_BUFFER_USAGE_TRANSFER_SRC_BIT))
      return nullptr;
    auto slice=buffer->getSliceHandle();
    auto pin=new (std::nothrow) Hev2Pin{nullptr,buffer->storage(),buffer};
    if (!pin) return nullptr;
    fields[0]=uint64_t(slice.handle);
    fields[1]=slice.offset;
    fields[2]=slice.length;
    fields[3]=buffer->info().usage;
    fields[4]=buffer->hev2BufferId();
    fields[5]=buffer->hev2StorageGeneration();
    fields[6]=common->hev2Upload;
    return pin;
  }

  void* STDMETHODCALLTYPE D3D9VkInteropDevice::SnapshotBuffer(IDirect3DResource9* r,uint64_t* fields) {
    if (auto pin=PinBuffer(r,fields)) return pin;
    if (!r || !fields || !m_device->hev2Buffers.load()) return nullptr;
    D3D9CommonBuffer* common=nullptr;
    switch (r->GetType()) {
      case D3DRTYPE_VERTEXBUFFER: common=static_cast<D3D9VertexBuffer*>(r)->GetCommonBuffer(); break;
      case D3DRTYPE_INDEXBUFFER: common=static_cast<D3D9IndexBuffer*>(r)->GetCommonBuffer(); break;
      default: return nullptr;
    }
    if (common->Desc()->Pool!=D3DPOOL_DEFAULT || common->GetLockCount() || common->NeedsReadback() ||
        common->GetMapMode()!=D3D9_COMMON_BUFFER_MAP_MODE_DIRECT ||
        !(common->Desc()->Usage & D3DUSAGE_DYNAMIC) || !common->hev2Upload ||
        common->Desc()->Size>1024u*1024u) return nullptr;
    auto original=common->GetBuffer<D3D9_COMMON_BUFFER_TYPE_REAL>();
    auto src=common->GetMappedSlice();
    // PrepareRead synchronized the CS. Match D3D9 READONLY map semantics:
    // SWVP support adds STORAGE_BUFFER even when no shader ever wrote the VB.
    if (!original || !src || !src->mapPtr() || src!=original->storage() ||
        original->isInUse(DxvkAccess::Write)) return nullptr;
    try {
      Hev2Reservation budget;
      if (!budget.take(common->Desc()->Size)) return nullptr;
      DxvkBufferCreateInfo ci{};
      ci.size=common->Desc()->Size;
      ci.usage=VK_BUFFER_USAGE_TRANSFER_SRC_BIT;
      ci.stages=VK_PIPELINE_STAGE_TRANSFER_BIT | VK_PIPELINE_STAGE_HOST_BIT;
      ci.access=VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_HOST_WRITE_BIT;
      auto copy=m_device->GetDXVKDevice()->createBuffer(ci,
        VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
      if (!copy || !copy->mapPtr(0)) return nullptr;
      std::memcpy(copy->mapPtr(0),src->mapPtr(),size_t(ci.size));
      auto slice=copy->getSliceHandle();
      auto pin=new (std::nothrow) Hev2Pin{nullptr,copy->storage(),copy};
      if (!pin) return nullptr;
      pin->budget.bytes=budget.bytes;
      budget.bytes=0;
      fields[0]=uint64_t(slice.handle);
      fields[1]=slice.offset;
      fields[2]=slice.length;
      fields[3]=ci.usage;
      fields[4]=original->hev2BufferId();
      fields[5]=original->hev2StorageGeneration();
      fields[6]=common->hev2Upload;
      fields[7]=1;
      return pin;
    } catch (...) { return nullptr; }
  }

  bool STDMETHODCALLTYPE D3D9VkInteropDevice::GuardQueue(bool stop) {
    auto dev = m_device->GetDXVKDevice();
    if (stop) dev->hev2Stop();
    return dev->getDeviceStatus() == VK_SUCCESS;
  }

  bool STDMETHODCALLTYPE D3D9VkInteropDevice::CanTransfer(void* ptr) {
    auto pin = static_cast<Hev2Pin*>(ptr);
    if (!pin || pin->storage != pin->image->storage()) return false;
    const auto& info = pin->image->info();
    return !info.shared && info.sampleCount == VK_SAMPLE_COUNT_1_BIT &&
      info.mipLevels == 1 && info.numLayers == 1 &&
      (info.usage & VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT) &&
      (info.usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT);
  }

  void* STDMETHODCALLTYPE D3D9VkInteropDevice::PinSurface(IDirect3DSurface9* surface,
      uint64_t expected, uint64_t* id, uint64_t* generation) {
    if (!surface || !id || !generation) return nullptr;
    auto image = static_cast<D3D9Surface*>(surface)->GetCommonTexture()->GetImage();
    if (!image || uint64_t(image->handle()) != expected || !image->storage()) return nullptr;
    auto pin = new (std::nothrow) Hev2Pin{image,image->storage()};
    if (!pin) return nullptr;
    *id = image->hev2Identity();
    *generation = image->hev2Generation();
    return pin;
  }

  void STDMETHODCALLTYPE D3D9VkInteropDevice::DropSurface(void* pin) {
    delete static_cast<Hev2Pin*>(pin);
  }

  void STDMETHODCALLTYPE D3D9VkInteropDevice::PrepareRead() {
    m_device->EmitCs([] (DxvkContext* ctx) { ctx->prepareHev2Read(); });
    FlushRenderingCommands();
  }

''' + anchor)
    key = '    const Rc<DxvkDevice>& GetDXVKDevice() {'
    edit('d3d9/d3d9_device.h', key, '    std::atomic<bool> hev2Buffers{false};\n' + key)
    key = '      info.usage  |= VK_BUFFER_USAGE_TRANSFER_DST_BIT;'
    edit('d3d9/d3d9_common_buffer.cpp', key, key + '''
      if (m_desc.Pool == D3DPOOL_DEFAULT && m_parent->hev2Buffers.load())
        info.usage |= VK_BUFFER_USAGE_TRANSFER_SRC_BIT;''')
    key = '    inline uint32_t GetLockCount() const { return m_lockCount; }'
    edit('d3d9/d3d9_common_buffer.h', key, key + '\n    uint64_t hev2Upload = 0;')
    key = '    pResource->IncrementLockCount();'
    edit('d3d9/d3d9_device.cpp', key, key + '''
    if (directMapping && updateDirtyRange && hev2Buffers.load()) ++pResource->hev2Upload;''')
    key = '    pResource->DirtyRange().Clear();'
    edit('d3d9/d3d9_device.cpp', key, key + '''
    if (m_dxvkDevice && hev2Buffers.load()) ++pResource->hev2Upload;''')
    key = '    Rc<DxvkResourceAllocation> storage() const {'
    edit('dxvk/dxvk_buffer.h', key, '''
    uint64_t hev2BufferId() {
      static std::atomic<uint64_t> serial{0};
      if (!m_hev2BufferId) m_hev2BufferId=++serial;
      return m_hev2BufferId;
    }
    uint64_t hev2StorageGeneration() const { return uint64_t(m_version)+1; }
''' + key)
    key = '    uint32_t                    m_version       = 0u;'
    edit('dxvk/dxvk_buffer.h', key, key + '\n    uint64_t                    m_hev2BufferId  = 0;')
    # The internal barrier ID is a recycled allocation address.
    anchor = '    VkImage handle() const {'
    edit('dxvk/dxvk_image.h', anchor, '''
    // Serialized Host access after CS synchronization.
    uint64_t hev2Identity() {
      static std::atomic<uint64_t> serial{0};
      if (!m_hev2Id) m_hev2Id = ++serial;
      return m_hev2Id;
    }
    uint64_t hev2Generation() const { return uint64_t(m_version) + 1; }
''' + anchor)
    anchor = '    uint32_t                    m_version     = 0u;'
    edit('dxvk/dxvk_image.h', anchor, anchor + '\n    uint64_t                    m_hev2Id      = 0;')
    # Terminal interop isolation is distinct from actual Vulkan device loss.
    # Keep waiting on older timeline values. Rejected entries never hit Vulkan.
    h = 'dxvk/dxvk_queue.h'
    q = 'dxvk/dxvk_queue.cpp'
    edit(h, 'struct DxvkSubmitEntry {', 'struct DxvkSubmitEntry {\n    bool hev2Rejected = false;')
    edit(h, '    VkResult getLastError() const {', '''
    void hev2Stop() { m_hev2Stopped.store(true); }
    bool hev2Stopped() const { return m_hev2Stopped.load(); }

    VkResult getLastError() const {
      if (hev2Stopped()) return VK_ERROR_DEVICE_LOST;''')
    edit(h, '  private:', '  private:\n    std::atomic<bool> m_hev2Stopped{false};')
    anchor = '    void lockSubmission() {'
    edit('dxvk/dxvk_device.h', anchor, '''
    void hev2Stop() { m_submissionQueue.hev2Stop(); }
    bool hev2Stopped() const { return m_submissionQueue.hev2Stopped(); }
''' + anchor)
    anchor = '        std::lock_guard<dxvk::mutex> lock(m_mutexQueue);'
    edit(q, anchor, anchor + '''
        if (hev2Stopped()) {
          entry.hev2Rejected = true;
          entry.result = VK_ERROR_DEVICE_LOST;
        } else {''')
    anchor = '        if (m_callback)\n          m_callback(false);'
    edit(q, anchor, anchor + '\n        }')
    edit(q, 'bool doForward = (entry.result', 'bool doForward = entry.hev2Rejected || (entry.result')
    edit(q, 'if (entry.submit.cmdList != nullptr) {\n        VkResult status',
         'if (entry.submit.cmdList != nullptr && !entry.hev2Rejected) {\n        VkResult status')
    edit('d3d9/d3d9_device.h', 'return m_deviceLostState != D3D9DeviceLostState::Ok;',
         'return m_dxvkDevice->hev2Stopped() || m_deviceLostState != D3D9DeviceLostState::Ok;')
    name = 'd3d9/d3d9_device.cpp'
    for method in ('TestCooperativeLevel', 'Reset', 'ResetEx', 'Present', 'PresentEx'):
        source = changes[Path(root) / 'src' / name]
        pos = source.index('HRESULT STDMETHODCALLTYPE D3D9DeviceEx::' + method + '(')
        anchor = source[pos:source.index('{', pos)+1]
        edit(name, anchor, anchor + '\n    if (m_dxvkDevice->hev2Stopped()) return D3DERR_DEVICELOST;')
    for path, source in changes.items():
        path.write_text(source)


if __name__ == '__main__':
    stage(sys.argv[1])
