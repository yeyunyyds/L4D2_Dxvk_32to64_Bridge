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

  class D3D9VkInteropDevice final : public Hev2ReadDevice {''')
    anchor = '    void STDMETHODCALLTYPE FlushRenderingCommands();'
    edit('d3d9/d3d9_interop.h', anchor, anchor + '''
    void STDMETHODCALLTYPE PrepareRead() override;''')
    edit('d3d9/d3d9_device.cpp', 'if (riid == __uuidof(ID3D9VkInteropDevice))',
         'if (riid == __uuidof(ID3D9VkInteropDevice) || riid == hev2ReadId)')
    anchor = '  void STDMETHODCALLTYPE D3D9VkInteropDevice::FlushRenderingCommands() {'
    edit('d3d9/d3d9_interop.cpp', anchor, '''
  void STDMETHODCALLTYPE D3D9VkInteropDevice::PrepareRead() {
    m_device->EmitCs([] (DxvkContext* ctx) { ctx->prepareHev2Read(); });
    FlushRenderingCommands();
  }

''' + anchor)
    for path, source in changes.items():
        path.write_text(source)


if __name__ == '__main__':
    stage(sys.argv[1])
