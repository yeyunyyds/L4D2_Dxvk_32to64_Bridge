// SPDX-License-Identifier: MIT
// Offline only. Execute against the staged x64 backend and a software Vulkan ICD.
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include "m129_host.h"
#include "ldb_device.h"
#include "ldb_history.h"
#include "ldb_timestamp.h"
#include <vector>
#include "ldb_ownership.h"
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
  ldb::TimestampPair* timing=nullptr;
  VkCommandBuffer consumer{},reacquire{};
  VkImage exclusive{};
  VkDeviceMemory imageMemory{};
  uint32_t family{};
  VkCommandPool pool{};
  VkBuffer buffer{};
  VkDeviceMemory memory{};
  bool dynamic=false;
  uint32_t offset=16;
  uint64_t ids[2]{},uploads[2]{},storage[2]{};
};
static void* capture(void* user,const LDBGpuContext* c,const LDBGpuImage* images,
                     const LDBGpuBuffer* buffers,uint32_t n) {
  auto& dst=*static_cast<Capture*>(user);
  CHECK(n==2);
  VkDevice d=static_cast<VkDevice>(c->device);
  auto get=reinterpret_cast<PFN_vkGetInstanceProcAddr>(c->getInstanceProcAddr);
#define VK(name) reinterpret_cast<PFN_##name>(get(static_cast<VkInstance>(c->instance),#name))
  VkCommandPoolCreateInfo pool{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
  pool.queueFamilyIndex=c->queueFamily;
  CHECK(!VK(vkCreateCommandPool)(d,&pool,nullptr,&dst.pool));
  VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
  b.size=12; b.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT;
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
  if (buffers) {
    VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    barrier.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;
    barrier.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT;
    VK(vkCmdPipelineBarrier)(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,
        0,1,&barrier,0,nullptr,0,nullptr);
    for (uint32_t i=0;i<2;++i) {
      const auto& v=buffers[i];
      CHECK(v.flags==(dst.dynamic ? LDB_GPU_BUFFER_SNAPSHOT : 0u));
      CHECK(v.resourceType==uint32_t(i ? D3DRTYPE_INDEXBUFFER : D3DRTYPE_VERTEXBUFFER));
      CHECK(v.buffer && v.length==64 && v.bufferId && v.storageGeneration && v.uploadSerial);
      CHECK(v.deviceGeneration==ldb_gpu::readGeneration && (v.usage&VK_BUFFER_USAGE_TRANSFER_SRC_BIT));
      dst.ids[i]=v.bufferId; dst.uploads[i]=v.uploadSerial; dst.storage[i]=v.storageGeneration;
      VkBufferCopy copy{v.offset+dst.offset,i*4u,4};
      VK(vkCmdCopyBuffer)(cmd,reinterpret_cast<VkBuffer>(v.buffer),dst.buffer,1,&copy);
    }
    barrier.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT|VK_ACCESS_TRANSFER_READ_BIT;
    barrier.dstAccessMask=VK_ACCESS_HOST_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
    VK(vkCmdPipelineBarrier)(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,
        VK_PIPELINE_STAGE_HOST_BIT|VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,1,&barrier,0,nullptr,0,nullptr);
    CHECK(!VK(vkEndCommandBuffer)(cmd));
    return cmd;
  }
  CHECK(images[0].width==64 && images[1].height==64);
  const auto& color=images[0];
  CHECK(color.usage & VK_IMAGE_USAGE_TRANSFER_SRC_BIT);
  if (dst.timing) dst.timing->begin(cmd,VK(vkCmdResetQueryPool),VK(vkCmdWriteTimestamp));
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
  if (dst.reacquire) {
    VkImageCreateInfo spec{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
    spec.imageType=VK_IMAGE_TYPE_2D;
    spec.format=static_cast<VkFormat>(color.format);
    spec.extent={1,1,1}; spec.mipLevels=spec.arrayLayers=1;
    spec.samples=VK_SAMPLE_COUNT_1_BIT;
    spec.tiling=VK_IMAGE_TILING_OPTIMAL;
    spec.usage=VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    spec.sharingMode=VK_SHARING_MODE_EXCLUSIVE;
    CHECK(!VK(vkCreateImage)(d,&spec,nullptr,&dst.exclusive));
    VK(vkGetImageMemoryRequirements)(d,dst.exclusive,&req);
    alloc.memoryTypeIndex=0; alloc.allocationSize=req.size;
    while (alloc.memoryTypeIndex<mem.memoryTypeCount &&
           !(req.memoryTypeBits&(1u<<alloc.memoryTypeIndex))) ++alloc.memoryTypeIndex;
    CHECK(alloc.memoryTypeIndex<mem.memoryTypeCount);
    CHECK(!VK(vkAllocateMemory)(d,&alloc,nullptr,&dst.imageMemory));
    CHECK(!VK(vkBindImageMemory)(d,dst.exclusive,dst.imageMemory,0));
    VkImageMemoryBarrier init{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
    init.image=dst.exclusive;
    init.subresourceRange=image.subresourceRange;
    init.srcQueueFamilyIndex=init.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
    init.newLayout=VK_IMAGE_LAYOUT_GENERAL;
    init.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
    VK(vkCmdPipelineBarrier)(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,
      0,0,nullptr,0,nullptr,1,&init);
    VkImageCopy copy{};
    copy.extent=region.imageExtent;
    copy.srcSubresource=copy.dstSubresource=region.imageSubresource;
    VK(vkCmdCopyImage)(cmd,image.image,image.newLayout,dst.exclusive,VK_IMAGE_LAYOUT_GENERAL,1,&copy);
  }
  image.oldLayout=image.newLayout; image.newLayout=static_cast<VkImageLayout>(color.layout);
  image.srcAccessMask=VK_ACCESS_TRANSFER_READ_BIT;
  image.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
  VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
  host.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT; host.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
  VK(vkCmdPipelineBarrier)(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT|VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,nullptr,1,&image);
  if (dst.consumer) {
    CHECK(!VK(vkBeginCommandBuffer)(dst.consumer,&begin));
    CHECK(!VK(vkBeginCommandBuffer)(dst.reacquire,&begin));
    ldb::ImageHandoff outbound(dst.exclusive,image.subresourceRange,c->queueFamily,dst.family);
    ldb::ImageHandoff inbound(dst.exclusive,image.subresourceRange,dst.family,c->queueFamily);
    outbound.record(VK(vkCmdPipelineBarrier),cmd,dst.consumer);
    region.bufferOffset=4;
    VK(vkCmdCopyImageToBuffer)(dst.consumer,dst.exclusive,VK_IMAGE_LAYOUT_GENERAL,dst.buffer,1,&region);
    inbound.record(VK(vkCmdPipelineBarrier),dst.consumer,dst.reacquire);
    region.bufferOffset=8;
    VK(vkCmdCopyImageToBuffer)(dst.reacquire,dst.exclusive,VK_IMAGE_LAYOUT_GENERAL,dst.buffer,1,&region);
    VK(vkCmdPipelineBarrier)(dst.reacquire,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,nullptr,0,nullptr);
    CHECK(!VK(vkEndCommandBuffer)(dst.reacquire));
    VK(vkCmdPipelineBarrier)(dst.consumer,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,nullptr,0,nullptr);
    CHECK(!VK(vkEndCommandBuffer)(dst.consumer));
  }
  if (dst.timing) dst.timing->end(cmd,VK(vkCmdWriteTimestamp));
  CHECK(!VK(vkEndCommandBuffer)(cmd));
  return cmd;
}
static void* WINAPI record(void* user,const LDBGpuContext* c,const LDBGpuImage* images,uint32_t n) {
  return capture(user,c,images,nullptr,n);
}
static void* WINAPI recordBuffers(void* user,const LDBGpuContext* c,const LDBGpuBuffer* buffers,uint32_t n) {
  return capture(user,c,nullptr,buffers,n);
}
static void probeBuffers(IDirect3DDevice9* dev,const LDBGpuContext* c,uint64_t epoch,bool dynamic=false) {
  auto api=static_cast<const LDBGpuBufferApi*>(ldb_gpu::queryInterface(LDB_GPU_BUFFER_V2,dynamic ? 2 : 1));
  CHECK(api && api->enable(dev)==S_OK);
  IDirect3DVertexBuffer9* vb=nullptr;
  IDirect3DIndexBuffer9* ib=nullptr;
  const DWORD usage=dynamic ? D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY : 0;
  CHECK(dev->CreateVertexBuffer(64,usage,0,D3DPOOL_DEFAULT,&vb,nullptr)==S_OK);
  CHECK(dev->CreateIndexBuffer(64,usage,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&ib,nullptr)==S_OK);
  IDirect3DResource9* pair[]={vb,ib};
  const unsigned rounds=dynamic ? 3u : 2u;
  Capture dst[3]{};
  dst[0].dynamic=dst[1].dynamic=dst[2].dynamic=dynamic;
  dst[2].offset=32;
  uint64_t token[3]{};
  ldb_gpu::ReadScope scope(dev,epoch);
  CHECK(api->submit(dev,pair,2,recordBuffers,dst,token,epoch+1)==E_INVALIDARG && !*token);
  for (unsigned i=0;i<rounds;++i) {
    void* data=nullptr;
    const DWORD flags=i==2 ? D3DLOCK_NOOVERWRITE : dynamic ? D3DLOCK_DISCARD : 0;
    const UINT start=i==2 ? 32 : 0;
    const UINT size=i==2 ? 4 : 64;
    CHECK(vb->Lock(start,size,&data,flags)==S_OK);
    std::memset(data,0,size);
    data=static_cast<char*>(data)+(dst[i].offset-start);
    *static_cast<uint32_t*>(data)=0x1234abcd+i;
    CHECK(vb->Unlock()==S_OK);
    CHECK(ib->Lock(start,size,&data,flags)==S_OK);
    std::memset(data,0,size);
    data=static_cast<char*>(data)+(dst[i].offset-start);
    CHECK(api->submit(dev,pair,2,recordBuffers,&dst[i],&token[i],epoch)==E_NOINTERFACE && !token[i]);
    *static_cast<uint32_t*>(data)=0x98765432u+i;
    CHECK(ib->Unlock()==S_OK);
    const auto hr=api->submit(dev,pair,2,recordBuffers,&dst[i],&token[i],epoch);
    std::printf("HEV2 buffer dynamic=%u iteration=%u hr=%08lx token=%llu\n",unsigned(dynamic),i,hr,token[i]);
    CHECK(hr==S_OK && token[i]);
  }
  if (dynamic) CHECK(token[2]!=token[0] && token[2]!=token[1]);
  CHECK(token[0]!=token[1] && dst[0].ids[0]!=dst[0].ids[1]);
  vb->Release(); ib->Release();
  CHECK(ldb_gpu::retire(dev));
  auto get=reinterpret_cast<PFN_vkGetInstanceProcAddr>(c->getInstanceProcAddr);
  auto d=static_cast<VkDevice>(c->device);
  for (unsigned i=0;i<2;++i) {
    CHECK(dst[0].ids[i]==dst[1].ids[i] && dst[0].uploads[i]<dst[1].uploads[i]);
    CHECK(dst[0].storage[i]<=dst[1].storage[i]);
    if (dynamic) {
      CHECK(dst[0].storage[i]<dst[1].storage[i]);
      CHECK(dst[1].storage[i]==dst[2].storage[i] && dst[1].ids[i]==dst[2].ids[i]);
      CHECK(dst[2].uploads[i]>dst[1].uploads[i]);
    }
  }
  for (unsigned i=0;i<rounds;++i) {
    void* data=nullptr;
    CHECK(!VK(vkMapMemory)(d,dst[i].memory,0,8,0,&data));
    auto words=static_cast<uint32_t*>(data);
    CHECK(words[0]==0x1234abcd+i && words[1]==0x98765432u+i);
    VK(vkUnmapMemory)(d,dst[i].memory);
    VK(vkDestroyCommandPool)(d,dst[i].pool,nullptr);
    VK(vkDestroyBuffer)(d,dst[i].buffer,nullptr);
    VK(vkFreeMemory)(d,dst[i].memory,nullptr);
  }
  if (dynamic) {
    // Exercise the pin budget through the private backend interface,
    // without submitting GPU reads or manufacturing queue failures.
    ldb_gpu::Ref<ldb_gpu::SnapshotDevice> reader;
    CHECK(reader.query(dev,ldb_gpu::snapshotId)==S_OK);
    IDirect3DIndexBuffer9* large=nullptr;
    constexpr uint32_t bytes=1024u*1024u;
    CHECK(dev->CreateIndexBuffer(bytes,usage,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&large,nullptr)==S_OK);
    void* mapped=nullptr;
    CHECK(large->Lock(0,bytes,&mapped,D3DLOCK_DISCARD)==S_OK);
    std::memset(mapped,11,bytes);
    CHECK(large->Unlock()==S_OK);
    reader.p->prepareRead();
    uint64_t fields[8]{};
    void* holds[16]{};
    for (auto& h:holds) {
      h=reader.p->snapshotBuffer(large,fields);
      CHECK(h && fields[7]==1);
    }
    CHECK(!reader.p->snapshotBuffer(large,fields));
    reader.p->drop(holds[0]);
    holds[0]=reader.p->snapshotBuffer(large,fields);
    CHECK(holds[0]);
    for (auto h:holds) reader.p->drop(h);
    large->Release();
    std::puts("HEV2_SNAPSHOT_BUDGET_PASS capped=16MiB reclaimed=1MiB");
  }
  if (dynamic) std::puts("HEV2_DYNAMIC_BUFFER_PASS VB+IB DISCARD renamed NOOVERWRITE stable snapshots preserved");
  else std::puts("HEV2_BUFFER_PASS VB+IB offset=16 two uploads, stale and locked rejected");
}
int main(int argc,char** argv) {
  const bool dynamicOnly=argc==2 && !std::strcmp(argv[1],"--dynamic-only");
  const bool integrationOnly=argc==2 && !std::strcmp(argv[1],"--integration-only");
  CHECK(argc==1 || dynamicOnly || integrationOnly);
  HMODULE mod=LoadLibraryW(L".\\d3d9vk_x64.dll");
  CHECK(mod);
  if (!dynamicOnly) {
    hev2_wsi_probe::start(mod);
    ldb_host::initialize(true,[](const char* msg){std::puts(msg);});
    ldb_host::primarySwapchain=ldb_host::isPrimarySwapchain;
    CHECK(ldb_host::live==2 && ldb_host::presentHandler());
  }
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
  if (!dynamicOnly) ldb_host::dispatch(ldb_host::DeviceCreated,1,dev,1);
  LDBGpuContext context{};
  CHECK(ldb_gpu::context(dev,&context)==S_OK);
  const auto* c=&context;
  if (dynamicOnly) {
    probeBuffers(dev,c,1,true);
    dev->Release(); api->Release(); DestroyWindow(w);
    return 0;
  }
  probeBuffers(dev,c,ldb_host::frames.at(1).generation);
  if (!integrationOnly) probeBuffers(dev,c,ldb_host::frames.at(1).generation,true);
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
  auto pin=static_cast<const LDBGpuPinApi*>(ldb_gpu::queryInterface(LDB_GPU_PIN_V2,1));
  CHECK(pin);
  const auto beforeReset=ldb_host::frames.at(1).generation;
  CHECK(beforeReset);
  LDBGpuIdentity previous[2]{};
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
      ldb_gpu::ReadScope scope(dev,beforeReset);
      LDBGpuIdentity ids[2]{};
      CHECK(pin->submit(dev,inputs,2,record,&dst,&token,beforeReset+1,ids)==E_INVALIDARG && !token);
      auto hr=pin->submit(dev,inputs,2,record,&dst,&token,beforeReset,ids);
      CHECK(ids[0].imageId!=ids[1].imageId);
      for (unsigned i=0;i<2;++i) {
        CHECK(ids[i].deviceGeneration==beforeReset && ids[i].imageId && ids[i].storageGeneration);
        if (frame) CHECK(previous[i].imageId==ids[i].imageId &&
                         previous[i].storageGeneration<=ids[i].storageGeneration);
        previous[i]=ids[i];
      }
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
  std::puts("HEV2_PIN_PASS color+depth 81 stale epochs rejected");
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
    VkCommandPool graphicsPool{};
    pi.queueFamilyIndex=c->queueFamily;
    CHECK(!VK(vkCreateCommandPool)(d,&pi,nullptr,&graphicsPool));
    ai.commandPool=graphicsPool;
    CHECK(!VK(vkAllocateCommandBuffers)(d,&ai,&snapshot.reacquire));
    VkSemaphore sem{},returned{};
    CHECK(!VK(vkCreateSemaphore)(d,&si,nullptr,&returned));
    CHECK(!VK(vkCreateSemaphore)(d,&si,nullptr,&sem));
    LDBGpuChain chain{separate ? 123ull : 0ull,reinterpret_cast<uint64_t>(sem),snapshot.consumer};
    LDBGpuRoundTrip trip{chain,reinterpret_cast<uint64_t>(returned),snapshot.reacquire,c->queueFamily,snapshot.family};
    ldb::History<1> history;
    unsigned slot=0;
    CHECK(history.advance(1) && history.reserve(1,81,slot));
    CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET,0xff468ace,1.f,0)==S_OK);
    uint64_t proof=0;
    {
      ldb_gpu::ReadScope scope(dev,beforeReset);
      LDBGpuIdentity ids[2]{};
      LDBGpuOutcome result{};
      auto recovery=static_cast<const LDBGpuRecoveryApi*>(ldb_gpu::queryInterface(LDB_GPU_CHAIN_V2,3));
      CHECK(recovery && recovery->submit(dev,inputs,2,record,&snapshot,&proof,&trip,beforeReset,ids,&result)==S_OK);
      CHECK(ids[0].imageId==previous[0].imageId && result.disposition==LDB_GPU_RETURN_QUEUED);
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
    CHECK(!VK(vkMapMemory)(d,snapshot.memory,0,12,0,&data));
    CHECK(static_cast<uint32_t*>(data)[1]==0xff468ace);
    CHECK(static_cast<uint32_t*>(data)[2]==0xff468ace);
    VK(vkUnmapMemory)(d,snapshot.memory);
    CHECK(history.release(lease,0));
    collect();
    CHECK(freed && ldb_gpu::retire(dev));
    VK(vkDestroySemaphore)(d,returned,nullptr);
    VK(vkDestroyCommandPool)(d,graphicsPool,nullptr);
    VK(vkDestroyImage)(d,snapshot.exclusive,nullptr);
    VK(vkFreeMemory)(d,snapshot.imageMemory,nullptr);
    std::printf("HEV2_EXCLUSIVE_PASS queues=%u/%u pixel=ff468ace\n",c->queueFamily,snapshot.family);
    VK(vkDestroySemaphore)(d,sem,nullptr);
    VK(vkDestroyCommandPool)(d,pool,nullptr);
    VK(vkDestroyCommandPool)(d,snapshot.pool,nullptr);
    VK(vkDestroyBuffer)(d,snapshot.buffer,nullptr);
    VK(vkFreeMemory)(d,snapshot.memory,nullptr);
    std::printf("HEV2_HISTORY_PASS separate=%d families=%u/%u\n",int(separate),c->queueFamily,snapshot.family);
  }
  queueProbe.start(mod,c->device);
  PassProbe staged;
  staged.start(mod,c,true);
  RenderProbe renderProbe{dev,color,depth,source};
  renderProbe.run(mod);
  {
    ldb_gpu::Ref<ldb_gpu::ReadDevice> boundary;
    CHECK(boundary.query(dev,ldb_gpu::readId)==S_OK);
    boundary.p->prepareRead();
  }
  staged.finish();
  CHECK(staged.operation==renderProbe.drawn);
  source->Release(); color->Release(); depth->Release();
  CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET,0xff112233,1.f,0)==S_OK);
  PassProbe pass;
  ldb_host::setOrigin=reinterpret_cast<ldb_host::SetOrigin>(GetProcAddress(mod,"LdbHev2SetOriginV2"));
  CHECK(ldb_host::setOrigin);
  pass.start(mod,c);
  hev2_wsi_probe::marker(dev,hev2_wsi_probe::nativeClient);
  ldb_host::dispatch(ldb_host::BeforePresent,1,dev,2);
  auto hr=ldb_host::routePresent(ldb_host::presentHandler(1),1,2,dev,nullptr,0,
    [&]{return dev->Present(nullptr,nullptr,nullptr,nullptr);},ldb_host::disablePresent);
  CHECK(hr==D3D_OK);
  ldb_host::dispatch(ldb_host::AfterPresent,1,dev,2,hr);
  CHECK(staged.accepted==renderProbe.drawn && staged.rejected==renderProbe.filtered);
  queueProbe.verify(renderProbe.drawn,renderProbe.filtered);
  std::puts("HEV2_FILTER_PASS two draws finished one injected");
  LDBFrameTimingV2 latest{};
  CHECK(ldb_host::readTiming(1,&latest) && latest.commandUid==2 && latest.presentBeginNs);
  const auto expectedRender=latest.renderFrameId;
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
  hev2_wsi_probe::marker(dev,hev2_wsi_probe::workerClient);
  worker_probe::run(mod,dev,extra,output);
  extra->Release();
  IDirect3DSwapChain9* primaryChain=nullptr;
  CHECK(dev->GetSwapChain(0,&primaryChain)==S_OK && primaryChain);
  CHECK(ldb_host::isPrimarySwapchain(dev,primaryChain));
  CHECK(!ldb_host::isPrimarySwapchain(dev,nullptr));
  IDirect3DSurface9* swapchainSurface=nullptr;
  CHECK(dev->CreateRenderTarget(64,64,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&swapchainSurface,nullptr)==S_OK);
  CHECK(dev->ColorFill(swapchainSurface,nullptr,0xff3388cc)==S_OK);
  hev2_wsi_probe::marker(dev,hev2_wsi_probe::workerClient);
  worker_probe::run(mod,dev,swapchainSurface,output,primaryChain);
  swapchainSurface->Release();
  primaryChain->Release();
  std::puts("HEV2_PRIMARY_SWAPCHAIN_OUTPUT_PASS");
  ldb_host::dispatch(ldb_host::BeforeReset,1,dev,3);
  CHECK(dev->Reset(&pp)==D3D_OK);
  ldb_host::dispatch(ldb_host::AfterReset,1,dev,3);
  CHECK(!ldb_host::readTiming(1,&latest));
  pass.finish();
  CHECK(pass.recorded.load()>=2);
  CHECK(pass.nativeRender && pass.nativeRender.load()==expectedRender);
  std::puts("HEV2_ORIGIN_PASS native Host to final blit");
  std::puts("HEV2_INDEPENDENT_OUTPUT_PASS");
  {
    auto current=ldb_host::frames.at(1).generation;
    CHECK(current>beforeReset);
    IDirect3DSurface9 *fresh=nullptr,*z=nullptr;
    CHECK(dev->CreateRenderTarget(64,64,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&fresh,nullptr)==S_OK);
    CHECK(dev->ColorFill(fresh,nullptr,0xff789abc)==S_OK && dev->GetDepthStencilSurface(&z)==S_OK);
    IDirect3DResource9* pair[]={fresh,z};
    ldb_gpu::ReadScope scope(dev,current);
    LDBGpuIdentity ids[2]{};
    auto timingGet=reinterpret_cast<PFN_vkGetInstanceProcAddr>(c->getInstanceProcAddr);
    auto physical=static_cast<VkPhysicalDevice>(c->physicalDevice);
    VkPhysicalDeviceProperties props{};
    auto instance=static_cast<VkInstance>(c->instance);
    reinterpret_cast<PFN_vkGetPhysicalDeviceProperties>(timingGet(instance,"vkGetPhysicalDeviceProperties"))(physical,&props);
    auto families=reinterpret_cast<PFN_vkGetPhysicalDeviceQueueFamilyProperties>(timingGet(instance,"vkGetPhysicalDeviceQueueFamilyProperties"));
    uint32_t n=0;
    families(physical,&n,nullptr);
    std::vector<VkQueueFamilyProperties> q(n);
    families(physical,&n,q.data());
    CHECK(c->queueFamily<n);
    ldb::TimestampPair timer;
    Capture dst{};
    if (q[c->queueFamily].timestampValidBits) {
      CHECK(timer.create(static_cast<VkDevice>(c->device),q[c->queueFamily],props,
        reinterpret_cast<PFN_vkCreateQueryPool>(timingGet(instance,"vkCreateQueryPool")))==VK_SUCCESS);
      dst.timing=&timer;
    } else std::puts("HEV2_GPU_TIME_SKIP no timestamp bits");
    uint64_t token=0;
    CHECK(pin->submit(dev,pair,2,record,&dst,&token,beforeReset,ids)==E_INVALIDARG && !token && !dst.pool);
    CHECK(pin->submit(dev,pair,2,record,&dst,&token,current,ids)==S_OK && token);
    CHECK(ids[0].deviceGeneration==current && ids[0].imageId!=previous[0].imageId);
    fresh->Release(); z->Release();
    CHECK(ldb_gpu::retire(dev));
    auto get=reinterpret_cast<PFN_vkGetInstanceProcAddr>(c->getInstanceProcAddr);
    auto d=static_cast<VkDevice>(c->device);
    void* data=nullptr;
    CHECK(!VK(vkMapMemory)(d,dst.memory,0,4,0,&data));
    CHECK(*static_cast<uint32_t*>(data)==0xff789abc);
    if (dst.timing) {
      double ns=-1;
      CHECK(timer.read(d,VK(vkGetQueryPoolResults),ns)==VK_SUCCESS && ns>=0);
      std::printf("HEV2_GPU_TIME_PASS bits=%u ns=%.1f\n",timer.bits,ns);
      timer.destroy(d,VK(vkDestroyQueryPool));
    }
    VK(vkUnmapMemory)(d,dst.memory);
    VK(vkDestroyCommandPool)(d,dst.pool,nullptr);
    VK(vkDestroyBuffer)(d,dst.buffer,nullptr);
    VK(vkFreeMemory)(d,dst.memory,nullptr);
    std::puts("HEV2_PIN_RESET_PASS stale rejected fresh pixel ff789abc");
  }
  ldb_host::dispatch(ldb_host::DeviceDestroy,1,dev,4);
  {
    // Trip the real backend latch only after the plugin test finishes.
    ldb_gpu::Ref<ldb_gpu::GuardDevice> gate;
    CHECK(gate.query(dev,ldb_gpu::guardId)==S_OK);
    auto g=gate.p;
    CHECK(g->guardQueue(false));
    // Pending D3D9 work must still be rejected when the CS later flushes.
    CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET,0xffbadbad,1.f,0)==D3D_OK);
    queueProbe.start(mod,c->device);
    g->lockQueue();
    CHECK(!g->guardQueue(true));
    g->unlockQueue();
    CHECK(!g->guardQueue(false));
    CHECK(dev->TestCooperativeLevel()==D3DERR_DEVICELOST);
    CHECK(dev->Present(nullptr,nullptr,nullptr,nullptr)==D3DERR_DEVICELOST);
    CHECK(dev->Reset(&pp)==D3DERR_DEVICELOST);
    // Force a CS flush to exercise the submission thread after isolation.
    g->prepareRead();
    g->lockQueue();
    CHECK(!g->guardQueue(false));
    g->unlockQueue();
    LdbSubmitEvent events[32]{};
    uint32_t n=0;
    uint64_t missed=0;
    CHECK(queueProbe.read(56,c->device,events,32,&n,&missed) && !missed);
    unsigned rejected=0;
    for (uint32_t i=0;i<n;++i) {
      if (events[i].phase==LDB_Q_RESULT && events[i].result==VK_ERROR_DEVICE_LOST) {
        CHECK(!events[i].graphics && !events[i].transfer);
        ++rejected;
      }
    }
    CHECK(rejected && queueProbe.stop(56,c->device));
    std::printf("HEV2_PENDING_REJECT_PASS lists=%u\n",rejected);
    std::puts("HEV2_ISOLATION_PASS blocked Present Reset and queue reentry");
  }
  dev->Release(); api->Release(); hev2_wsi_probe::finish(); DestroyWindow(w);
  std::puts("HEV2_NATIVE_RASTER_PASS");
}
