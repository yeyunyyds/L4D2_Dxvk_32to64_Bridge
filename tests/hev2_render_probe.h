// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_render.h"

struct RenderProbe {
  IDirect3DDevice9* device;
  IDirect3DSurface9 *color,*depth,*other;
  IDirect3DVertexBuffer9* vb=nullptr;
  IDirect3DIndexBuffer9* ib=nullptr;
  uint64_t skipped=0,filtered=0,drawn=0;
  uint64_t pending[LDB_R_COUNT]{};
  unsigned calls[LDB_R_COUNT]{};
  static void event(void* p,const LdbRenderEvent* e) {
    auto& s=*static_cast<RenderProbe*>(p);
    CHECK(e->device==s.device && e->generation==9 && e->operation && e->kind<LDB_R_COUNT);
    if (e->kind==LDB_R_CLEAR) {
      CHECK(e->size>=sizeof(*e) && e->streams[2].buffer==s.vb && e->indices==s.ib);
      CHECK(e->streams[2].offset==16 && e->streams[2].stride==16 && e->streams[2].frequency==1);
    }
    auto& id=s.pending[e->kind];
    if (e->after) {
      CHECK(id==e->operation);
      id=0;
      ++s.calls[e->kind];
    } else {
      CHECK(!id);
      id=e->operation;
    }
    if (e->kind==LDB_R_TARGET) {
      CHECK(e->index==0);
      if (e->after && FAILED(e->result)) {
        CHECK(e->result==D3DERR_INVALIDCALL && !e->destination && e->targets[0]==s.color);
      } else if (e->destination==s.other) {
        CHECK(e->targets[0]==(e->after ? s.other : s.color));
      }
    }
    if (e->kind==LDB_R_UP) {
      if (e->after) {
        if (!s.skipped) s.skipped=e->operation;
        else if (!s.filtered) s.filtered=e->operation;
        else s.drawn=e->operation;
      }
      CHECK(e->targets[0]==s.other && e->depth==s.depth && e->textureCount==21);
      CHECK(!e->after || e->result==D3D_OK);
    }
    if (e->kind==LDB_R_RESOLVE)
      CHECK(s.pending[LDB_R_STRETCH] && e->source && e->destination==s.other);
  }
  void run(HMODULE mod) {
    auto subscribe=reinterpret_cast<LdbRegisterRenderFn>(GetProcAddress(mod,"LdbHev2RegisterRenderV2"));
    auto release=reinterpret_cast<LdbReleaseRenderFn>(GetProcAddress(mod,"LdbHev2ReleaseRenderV2"));
    LdbRenderSink sink{sizeof(sink),2,LDB_RENDER_BIT(LDB_R_COUNT)-1,0,9,this,event};
    CHECK(subscribe && release && subscribe(901,device,&sink));
    CHECK(device->SetRenderTarget(0,nullptr)==D3DERR_INVALIDCALL);
    CHECK(device->SetRenderTarget(0,other)==D3D_OK);
    CHECK(device->SetDepthStencilSurface(nullptr)==D3D_OK);
    CHECK(device->SetDepthStencilSurface(depth)==D3D_OK);
    CHECK(device->CreateVertexBuffer(128,0,0,D3DPOOL_DEFAULT,&vb,nullptr)==S_OK);
    CHECK(device->CreateIndexBuffer(32,0,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&ib,nullptr)==S_OK);
    CHECK(device->SetStreamSource(2,vb,16,16)==S_OK && device->SetIndices(ib)==S_OK);
    CHECK(device->BeginScene()==D3D_OK);
    CHECK(device->Clear(0,nullptr,D3DCLEAR_TARGET,0xff122334,1.f,0)==D3D_OK);
    CHECK(device->SetStreamSource(2,nullptr,0,0)==S_OK && device->SetIndices(nullptr)==S_OK);
    vb->Release(); ib->Release();
    std::puts("HEV2_STREAM_BINDINGS_PASS offset=16 stride=16");
    CHECK(device->SetFVF(D3DFVF_XYZRHW)==D3D_OK);
    const float triangle[]={1,1,0,1, 1,30,0,1, 30,1,0,1};
    CHECK(device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,0,triangle,16)==D3D_OK);
    CHECK(device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,1,triangle,16)==D3D_OK);
    CHECK(device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,1,triangle,16)==D3D_OK);
    CHECK(device->EndScene()==D3D_OK);
    CHECK(device->SetRenderTarget(0,color)==D3D_OK);
    CHECK(device->StretchRect(color,nullptr,other,nullptr,D3DTEXF_NONE)==D3D_OK);
    CHECK(!calls[LDB_R_RESOLVE]);
    IDirect3DSurface9* ms=nullptr;
    CHECK(device->CreateRenderTarget(64,64,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_4_SAMPLES,0,FALSE,&ms,nullptr)==D3D_OK);
    CHECK(device->ColorFill(ms,nullptr,0xff334455)==D3D_OK);
    CHECK(device->StretchRect(ms,nullptr,other,nullptr,D3DTEXF_NONE)==D3D_OK);
    ms->Release();
    CHECK(calls[LDB_R_RESOLVE]==1 && calls[LDB_R_STRETCH]==2 && calls[LDB_R_UP]==3 && skipped && drawn && skipped!=drawn);
    CHECK(calls[LDB_R_TARGET]==3 && calls[LDB_R_DEPTH]==2 && calls[LDB_R_CLEAR]==1);
    CHECK(calls[LDB_R_BEGIN]==1 && calls[LDB_R_END]==1);
    for (auto id:pending) CHECK(!id);
    CHECK(release(901,device));
    std::puts("HEV2_RENDER_PASS paired draw, bindings, failed RT, copy and MSAA4 resolve");
  }
};
