// SPDX-License-Identifier: MIT
// Offline only. Execute against the staged x64 backend and a software Vulkan ICD.
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include "m129_host.h"
#include "ldb_device.h"
#include "ldb_history.h"
#include "hev2_present.h"
#include <cstdio>
#include <cstdlib>
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr,"HEV2 failure line %d: %s\n",__LINE__,#x); std::exit(1); } } while (0)
#include "hev2_wsi_probe.h"
#include "hev2_worker_probe.h"
#include "hev2_pass_probe.h"
#include "hev2_render_probe.h"
#include "hev2_submit_probe.h"
struct Capture {
  VkCommandBuffer consumer{};
  uint32_t family{};
  VkCommandPool pool{};
  VkBuffer buffer{};
  VkDeviceMemory memory{};
};
static void* WINAPI record(void* user,const LDBGpuContext* c,const LDBGpuImage* images,uint32_t n) {
  auto& dst=*static_cast<Capture*>(user);
  CHECK(n==2 && images[0].width==64 && images[1].height==64);
  const auto& color=images[0];
  CHECK(color.usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT);
  VkDevice d=static_cast<VkDevice>(c->device);
  auto get=reinterpret_cast<PFN_vkGetInstanceProcAddr>(c->getInstanceProcAddr);
#define VK(name) reinterpret_cast<PFN_##name>(get(static_cast<VkInstance>(c->instance),#name))
  VkCommandPoolCreateInfo pool{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
  pool.queueFamilyIndex=c->queueFamily;
  CHECK(!VK(vkCreateCommandPool)(d,&pool,nullptr,&dst.pool));
  VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
  b.size=8; b.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT;
  uint32_t families[]={c->queueFamily,dst.family};
  if (dst.consumer && families[0]!=families[1]) {
    b.sharingMode=VK_SHARING_MODE_CONCURRENT;
    b.queueFamilyIndexCount=2;
    b.pQueueFamilyIndices=families;
  }
  CHECK(!VK(vkCreateBuffer)(d,&b,nullptr,&dst.buffer));
  VkMemoryRequirements req{};
  VK(vkGetBufferMemoryRequirements)(d,dst.buffer,&req);
  VkPhysicalDeviceMemoryProperties mem{};
  VK(vkGetPhysicalDeviceMemoryProperties)(static_cast<VkPhysicalDevice>(c->physicalDevice),&mem);
  VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
  alloc.allocationSize=req.size;
  constexpr auto flags=VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
  while (alloc.memoryTypeIndex<mem.memoryTypeCount &&
      (!(req.memoryTypeBits&(1u<<alloc.memoryTypeIndex)) ||
       (mem.memoryTypes[alloc.memoryTypeIndex].propertyFlags&flags)!=flags)) ++alloc.memoryTypeIndex;
  CHECK(alloc.memoryTypeIndex<mem.memoryTypeCount);
  CHECK(!VK(vkAllocateMemory)(d,&alloc,nullptr,&dst.memory));
  CHECK(!VK(vkBindBufferMemory)(d,dst.buffer,dst.memory,0));
  VkCommandBufferAllocateInfo ai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
  ai.commandPool=dst.pool; ai.commandBufferCount=1;
  VkCommandBuffer cmd{};
  CHECK(!VK(vkAllocateCommandBuffers)(d,&ai,&cmd));
  VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
  CHECK(!VK(vkBeginCommandBuffer)(cmd,&begin));
  VkImageMemoryBarrier image{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
  image.image=reinterpret_cast<VkImage>(color.image);
  image.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
  image.srcQueueFamilyIndex=image.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
  image.oldLayout=static_cast<VkImageLayout>(color.layout);
  image.newLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
  image.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;
  image.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT;
  VK(vkCmdPipelineBarrier)(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,1,&image);
  VkBufferImageCopy region{};
  region.imageExtent={1,1,1};
  region.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
  VK(vkCmdCopyImageToBuffer)(cmd,image.image,image.newLayout,dst.buffer,1,&region);
  image.oldLayout=image.newLayout; image.newLayout=static_cast<VkImageLayout>(color.layout);
  image.srcAccessMask=VK_ACCESS_TRANSFER_READ_BIT;
  image.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
  VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
  host.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT; host.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
  VK(vkCmdPipelineBarrier)(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT|VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,nullptr,1,&image);
  CHECK(!VK(vkEndCommandBuffer)(cmd));
  if (dst.consumer) {
    CHECK(!VK(vkBeginCommandBuffer)(dst.consumer,&begin));
    VkBufferCopy region{0,4,4};
    VK(vkCmdCopyBuffer)(dst.consumer,dst.buffer,dst.buffer,1,&region);
    VK(vkCmdPipelineBarrier)(dst.consumer,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,nullptr,0,nullptr);
    CHECK(!VK(vkEndCommandBuffer)(dst.consumer));
  }
  return cmd;
}
int main() {
  HMODULE mod=LoadLibraryW(L".\\d3d9vk_x64.dll");
  CHECK(mod);
  hev2_wsi_probe::start(mod);
  ldb_host::initialize(true,[](const char* msg){std::puts(msg);});
  CHECK(ldb_host::live==2 && ldb_host::presentHandler());
  auto request=reinterpret_cast<LdbHev2RequestDeviceFn>(GetProcAddress(mod,"LdbHev2RequestDeviceV2"));
  auto query=reinterpret_cast<LdbHev2QueryDeviceFn>(GetProcAddress(mod,"LdbHev2QueryDeviceV2"));
  auto create=reinterpret_cast<decltype(&Direct3DCreate9)>(GetProcAddress(mod,"Direct3DCreate9"));
  auto batch=reinterpret_cast<LDBPresentBatchV2>(GetProcAddress(mod,"LdbHev2PresentBatchV2"));
  CHECK(request && query && create && batch && request(123,LDB_DEVICE_TIMELINE|LDB_DEVICE_COMPUTE|LDB_DEVICE_WORKER));
  HWND w=CreateWindowW(L"STATIC",L"HEV2",WS_OVERLAPPEDWINDOW|WS_VISIBLE,0,0,200,150,nullptr,nullptr,nullptr,nullptr);
  CHECK(w);
  auto api=create(D3D_SDK_VERSION);
  CHECK(api);
  D3DPRESENT_PARAMETERS pp{};
  pp.Windowed=TRUE; pp.hDeviceWindow=w; pp.BackBufferWidth=64; pp.BackBufferHeight=64;
  pp.BackBufferFormat=D3DFMT_A8R8G8B8; pp.BackBufferCount=1;
  pp.SwapEffect=D3DSWAPEFFECT_DISCARD; pp.PresentationInterval=D3DPRESENT_INTERVAL_IMMEDIATE;
  pp.EnableAutoDepthStencil=TRUE; pp.AutoDepthStencilFormat=D3DFMT_D24S8;
  IDirect3DDevice9* dev=nullptr;
  CHECK(SUCCEEDED(api->CreateDevice(0,D3DDEVTYPE_HAL,w,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&dev)));
  ldb_host::dispatch(ldb_host::DeviceCreated,1,dev,1);
  LDBGpuContext context{};
  CHECK(ldb_gpu::context(dev,&context)==S_OK);
  const auto* c=&context;
  QueueProbe queueProbe;
  queueProbe.start(mod,c->device);
  LdbHev2DeviceGrant grant{sizeof(grant)};
  CHECK(query(123,c->device,&grant) && (grant.flags&LDB_DEVICE_TIMELINE));
  CHECK(grant.flags & LDB_DEVICE_WORKER);
  CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff112233,1.f,0)==S_OK);
  IDirect3DSurface9 *color=nullptr,*depth=nullptr;
  CHECK(dev->GetRenderTarget(0,&color)==S_OK && dev->GetDepthStencilSurface(&depth)==S_OK);
  IDirect3DResource9* inputs[]={color,depth};
  IDirect3DSurface9* source=nullptr;
  CHECK(dev->CreateRenderTarget(64,64,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&source,nullptr)==S_OK);
  // No intervening Present, layout marker or D3D readback.
  for (uint32_t frame=0;frame<=80;++frame) {
    uint32_t expected=0xff112233u+frame*0x010101u;
    if (frame&1) {
      CHECK(dev->ColorFill(source,nullptr,expected)==S_OK);
      CHECK(dev->StretchRect(source,nullptr,color,nullptr,D3DTEXF_NONE)==S_OK);
    } else if (frame) {
      CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET,expected,1.f,0)==S_OK);
    }
    Capture dst{};
    uint64_t token=0;
    {
      ldb_gpu::ReadScope scope(dev);
      auto hr=ldb_gpu::submitRead(dev,inputs,2,record,&dst,&token);
      std::printf("read result %08lx token %llu\n",hr,token);
      CHECK(hr==S_OK && token);
    }
    auto end=GetTickCount64()+5000;
    while (ldb_gpu::completion(dev,token)==S_FALSE && GetTickCount64()<end) Sleep(1);
    CHECK(ldb_gpu::completion(dev,token)==S_OK);
    auto get=reinterpret_cast<PFN_vkGetInstanceProcAddr>(c->getInstanceProcAddr);
    auto d=static_cast<VkDevice>(c->device);
    void* data=nullptr;
    CHECK(!VK(vkMapMemory)(d,dst.memory,0,4,0,&data));
    auto pixel=*static_cast<uint32_t*>(data);
    std::printf("HEV2 software pixel %08x, grants %u\n",pixel,grant.flags);
    CHECK(pixel==expected);
    if (frame==4) queueProbe.verify();
    VK(vkUnmapMemory)(d,dst.memory);
    VK(vkDestroyCommandPool)(d,dst.pool,nullptr);
    VK(vkDestroyBuffer)(d,dst.buffer,nullptr);
    VK(vkFreeMemory)(d,dst.memory,nullptr);
    CHECK(ldb_gpu::release(dev,token)==S_OK && ldb_gpu::retire(dev));
  }
  std::puts("HEV2 ordered reads 80/80 (40 Clear + 40 ColorFill/StretchRect)");
  {
    auto get=reinterpret_cast<PFN_vkGetInstanceProcAddr>(c->getInstanceProcAddr);
    auto d=static_cast<VkDevice>(c->device);
    bool separate=(grant.flags & LDB_DEVICE_COMPUTE)!=0;
    Capture snapshot{};
    snapshot.family=separate ? grant.family : c->queueFamily;
    VkCommandPoolCreateInfo pi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    pi.queueFamilyIndex=snapshot.family;
    VkCommandPool pool{};
    CHECK(!VK(vkCreateCommandPool)(d,&pi,nullptr,&pool));
    VkCommandBufferAllocateInfo ai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    ai.commandPool=pool; ai.commandBufferCount=1;
    CHECK(!VK(vkAllocateCommandBuffers)(d,&ai,&snapshot.consumer));
    VkSemaphoreCreateInfo si{VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
    VkSemaphore sem{};
    CHECK(!VK(vkCreateSemaphore)(d,&si,nullptr,&sem));
    LDBGpuChain chain{separate ? 123ull : 0ull,reinterpret_cast<uint64_t>(sem),snapshot.consumer};
    ldb::History<1> history;
    unsigned slot=0;
    CHECK(history.advance(1) && history.reserve(1,81,slot));
    CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET,0xff468ace,1.f,0)==S_OK);
    uint64_t proof=0;
    {
      ldb_gpu::ReadScope scope(dev);
      CHECK(ldb_gpu::submitChain(dev,inputs,2,record,&snapshot,&proof,&chain)==S_OK);
    }
    CHECK(history.commit(slot,1,81,proof,true));
    CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET,0xffabcdef,1.f,0)==S_OK);
    bool freed=false;
    auto collect=[&]{
      history.poll([&](uint64_t t){
        return ldb_gpu::completion(dev,t)==S_OK && ldb_gpu::release(dev,t)==S_OK;
      },[](uint64_t){return false;},[&](unsigned){freed=true;});
    };
    auto deadline=GetTickCount64()+5000;
    uint64_t lease=0;
    do {
      collect();
      lease=history.acquire(1,81,slot);
      if (!lease) Sleep(1);
    } while (!lease && GetTickCount64()<deadline);
    CHECK(lease && history.advance(2));
    collect();
    CHECK(!freed);
    void* data=nullptr;
    CHECK(!VK(vkMapMemory)(d,snapshot.memory,0,8,0,&data));
    CHECK(static_cast<uint32_t*>(data)[1]==0xff468ace);
    VK(vkUnmapMemory)(d,snapshot.memory);
    CHECK(history.release(lease,0));
    collect();
    CHECK(freed && ldb_gpu::retire(dev));
    VK(vkDestroySemaphore)(d,sem,nullptr);
    VK(vkDestroyCommandPool)(d,pool,nullptr);
    VK(vkDestroyCommandPool)(d,snapshot.pool,nullptr);
    VK(vkDestroyBuffer)(d,snapshot.buffer,nullptr);
    VK(vkFreeMemory)(d,snapshot.memory,nullptr);
    std::printf("HEV2_HISTORY_PASS separate=%d families=%u/%u\n",int(separate),c->queueFamily,snapshot.family);
  }
  queueProbe.start(mod,c->device);
  RenderProbe renderProbe{dev,color,depth,source};
  renderProbe.run(mod);
  source->Release(); color->Release(); depth->Release();
  CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET,0xff112233,1.f,0)==S_OK);
  PassProbe pass;
  pass.start(mod,c);
  ldb_host::dispatch(ldb_host::BeforePresent,1,dev,2);
  auto hr=ldb_host::routePresent(ldb_host::presentHandler(1),1,2,dev,nullptr,0,
    [&]{return dev->Present(nullptr,nullptr,nullptr,nullptr);},ldb_host::disablePresent);
  CHECK(hr==D3D_OK);
  ldb_host::dispatch(ldb_host::AfterPresent,1,dev,2,hr);
  queueProbe.verify(renderProbe.drawn);
  LDBFrameTimingV2 latest{};
  CHECK(ldb_host::readTiming(1,&latest) && latest.commandUid==2 && latest.presentBeginNs);
  CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET,0xff112233,1.f,0)==D3D_OK);
  CHECK(batch(2,dev,[](void* p)->int32_t {
    return static_cast<IDirect3DDevice9*>(p)->Present(nullptr,nullptr,nullptr,nullptr);
  })==D3D_OK);
  auto output=reinterpret_cast<LDBOutputSurfaceV2>(GetProcAddress(mod,"LdbHev2OutputSurfaceV2"));
  CHECK(output);
  IDirect3DSurface9* extra=nullptr;
  CHECK(dev->CreateRenderTarget(64,64,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&extra,nullptr)==D3D_OK);
  CHECK(dev->ColorFill(extra,nullptr,0xffaabbcc)==D3D_OK);
  IDirect3DSurface9 *prev=nullptr,*next=nullptr;
  CHECK(dev->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,&prev)==S_OK);
  CHECK(output(dev,prev)==D3DERR_INVALIDCALL);
  CHECK(output(dev,extra)==S_OK);
  CHECK(dev->GetBackBuffer(0,0,D3DBACKBUFFER_TYPE_MONO,&next)==S_OK && next==prev);
  next->Release(); prev->Release();
  worker_probe::run(mod,dev,extra,output);
  extra->Release();
  ldb_host::dispatch(ldb_host::BeforeReset,1,dev,3);
  CHECK(dev->Reset(&pp)==D3D_OK);
  ldb_host::dispatch(ldb_host::AfterReset,1,dev,3);
  CHECK(!ldb_host::readTiming(1,&latest));
  pass.finish();
  CHECK(pass.recorded.load()>=2);
  std::puts("HEV2_INDEPENDENT_OUTPUT_PASS");
  ldb_host::dispatch(ldb_host::DeviceDestroy,1,dev,4);
  dev->Release(); api->Release(); hev2_wsi_probe::finish(); DestroyWindow(w);
  std::puts("HEV2_NATIVE_RASTER_PASS");
}
