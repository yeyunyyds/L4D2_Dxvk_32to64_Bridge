# SPDX-License-Identifier: MIT
"""Present an independent, plugin-owned RT without rotating the game's buffers."""
import sys
from pathlib import Path
from hev2_dxvk import replace

def stage(root):
    folder=Path(root)/'src/d3d9'
    cpp=folder/'d3d9_swapchain.cpp'
    header=folder/'d3d9_swapchain.h'
    defs=folder/'d3d9.def'
    device=folder/'d3d9_device.cpp'
    impl=replace(device.read_text(),'namespace dxvk {','#include "../dxvk/hev2_device.h"\nnamespace dxvk {')
    impl=replace(impl,'m_behaviorFlags      ( BehaviorFlags )',
        'm_behaviorFlags      ( BehaviorFlags | (ldb_device::workerEnabled(dxvkDevice->vkd()->device()) ? D3DCREATE_MULTITHREADED : 0) )')
    impl=replace(impl,'m_multithread        ( BehaviorFlags & D3DCREATE_MULTITHREADED )',
        'm_multithread        ( m_behaviorFlags & D3DCREATE_MULTITHREADED )')
    device.write_text(impl)
    decl='    D3D9Surface* GetBackBuffer(UINT iBackBuffer);'
    h=replace(header.read_text(),decl,decl+'\n    HRESULT Hev2Output(D3D9Surface* source);')
    code=replace(cpp.read_text(),'  thread_local uint32_t hev2Outputs = 1;', '''  thread_local uint32_t hev2Outputs = 1;
  thread_local dxvk::D3D9Surface* hev2Source = nullptr;''')
    begin='  void D3D9SwapChainEx::PresentImage(UINT SyncInterval) {'
    code=replace(code,begin,'''  HRESULT D3D9SwapChainEx::Hev2Output(D3D9Surface* source) {
    D3D9DeviceLock lock = m_parent->LockDevice();
    if (!source || hev2Source || !m_wctx || !m_wctx->presenter ||
        m_backBuffers.empty() || m_partialCopy || m_latencyTracker ||
        m_parent->IsDeviceLost() || source->GetDevice() != GetDevice())
      return D3DERR_INVALIDCALL;
    for (const auto& buffer : m_backBuffers)
      if (buffer.ptr() == source) return D3DERR_INVALIDCALL;
    D3DSURFACE_DESC desc{};
    if (source->GetDesc(&desc) != D3D_OK || desc.Pool != D3DPOOL_DEFAULT ||
        !(desc.Usage & D3DUSAGE_RENDERTARGET) || desc.MultiSampleType != D3DMULTISAMPLE_NONE ||
        desc.Width != m_presentParams.BackBufferWidth || desc.Height != m_presentParams.BackBufferHeight ||
        desc.Format != m_presentParams.BackBufferFormat) return D3DERR_INVALIDCALL;
    struct Reset { ~Reset() { hev2Source = nullptr; } } reset;
    try {
      if (!source->GetCommonTexture()->GetImage() || !source->GetImageView(false))
        return D3DERR_INVALIDCALL;
      hev2Source = source;
      uint64_t before = m_wctx->frameId;
      PresentImage(0);
      return before != m_wctx->frameId ? D3D_OK : D3DERR_WASSTILLDRAWING;
    } catch (...) { return D3DERR_DRIVERINTERNALERROR; }
  }

  extern "C" int32_t LdbHev2PinOutputV2(IDirect3DDevice9* device, IDirect3DSurface9* surface) {
    if (!device || !surface) return 0;
    D3DDEVICE_CREATION_PARAMETERS cp{};
    if (FAILED(device->GetCreationParameters(&cp)) || !(cp.BehaviorFlags & D3DCREATE_MULTITHREADED))
      return 0;
    auto* src = static_cast<D3D9Surface*>(surface);
    if (src->GetDevice() != device) return 0;
    IDirect3DSurface9* back = nullptr;
    if (FAILED(device->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,&back))) return 0;
    D3DSURFACE_DESC a{},b{};
    const bool valid = back != surface && SUCCEEDED(surface->GetDesc(&a)) && SUCCEEDED(back->GetDesc(&b)) &&
      a.Pool == D3DPOOL_DEFAULT && (a.Usage & D3DUSAGE_RENDERTARGET) &&
      a.MultiSampleType == D3DMULTISAMPLE_NONE && a.Width == b.Width && a.Height == b.Height && a.Format == b.Format;
    back->Release();
    if (!valid) return 0;
    surface->AddRef();
    return 1;
  }

  extern "C" HRESULT LdbHev2OutputSurfaceV2(IDirect3DDevice9* device, IDirect3DSurface9* source) {
    if (!device || !source) return D3DERR_INVALIDCALL;
    IDirect3DSwapChain9* chain = nullptr;
    HRESULT hr = device->GetSwapChain(0, &chain);
    if (FAILED(hr)) return hr;
    hr = static_cast<D3D9SwapChainEx*>(chain)->Hev2Output(static_cast<D3D9Surface*>(source));
    chain->Release();
    return hr;
  }

'''+begin)
    code=replace(code,'    Rc<DxvkImage> swapImage = m_backBuffers[0]->GetCommonTexture()->GetImage();',
        '''    auto* outputSource = hev2Source ? hev2Source : m_backBuffers[0].ptr();
    Rc<DxvkImage> swapImage = outputSource->GetCommonTexture()->GetImage();''')
    code=replace(code,'m_backBuffers[0]->GetImageView(false);','outputSource->GetImageView(false);')
    code=replace(code,'    // Rotate swap chain buffers so that the back','''    if (hev2Source) return;
    // Rotate swap chain buffers so that the back''')
    code=replace(code,'    m_parent->EndFrame(m_latencyTracker);','''    if (hev2Source)
      m_parent->EmitCs([] (DxvkContext* ctx) { ctx->prepareHev2Read(); });
    else
      m_parent->EndFrame(m_latencyTracker);''')
    cpp.write_text(code)
    header.write_text(h)
    defs.write_text(defs.read_text().rstrip()+'\n  LdbHev2OutputSurfaceV2\n  LdbHev2PinOutputV2\n')

if __name__=='__main__':
    stage(sys.argv[1])
