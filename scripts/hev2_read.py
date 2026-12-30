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
    void prepareHev2Read() { spillRenderPass(false); }''')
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
  class D3D9VkInteropDevice final : public Hev2PinDevice {''')
    anchor = '    void STDMETHODCALLTYPE FlushRenderingCommands();'
    edit('d3d9/d3d9_interop.h', anchor, anchor + '''
    void STDMETHODCALLTYPE PrepareRead() override;
    void* STDMETHODCALLTYPE PinSurface(IDirect3DSurface9*,uint64_t,uint64_t*,uint64_t*) override;
    void STDMETHODCALLTYPE DropSurface(void*) override;''')
    edit('d3d9/d3d9_device.cpp', 'if (riid == __uuidof(ID3D9VkInteropDevice))',
         'if (riid == __uuidof(ID3D9VkInteropDevice) || riid == hev2ReadId || riid == hev2PinId)')
    anchor = '  void STDMETHODCALLTYPE D3D9VkInteropDevice::FlushRenderingCommands() {'
    edit('d3d9/d3d9_interop.cpp', anchor, '''
  struct Hev2Pin {
    Rc<DxvkImage> image;
    Rc<DxvkResourceAllocation> storage;
  };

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
    for path, source in changes.items():
        path.write_text(source)


if __name__ == '__main__':
    stage(sys.argv[1])
