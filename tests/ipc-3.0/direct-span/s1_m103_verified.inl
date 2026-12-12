// SPDX-License-Identifier: MIT
// Included in the standalone fixture only. The old PSCS UID oracle is
// represented by six known input pairs. Registry and COM objects are real.
struct VerifiedFixture {
  using Key=ldb_m105::DeviceKey;
  using Token=ldb_m100::ResourceToken;
  using Pin=ldb_m105::PinnedResource;
  Key key;
  std::array<ldb_m102::Pin,ldb_m100::MaxRecords> refs{};
  ldb_m102::Registry table;
  unsigned uidChecks=0;
  bool wrongOwner=false;

  explicit VerifiedFixture(Key k):key(k),table(k.deviceEpoch,{
      [](void* p) noexcept {static_cast<IUnknown*>(p)->AddRef();},
      [](void* p) noexcept {static_cast<IUnknown*>(p)->Release();}}) {}
  static bool verify(void* ctx,const Key& k,uint64_t ordinal,uint32_t uid) {
    auto& f=*static_cast<VerifiedFixture*>(ctx);
    ++f.uidChecks;
    constexpr uint32_t source[]={500,501,502,503,504,505};
    return k.hostDeviceId==f.key.hostDeviceId && ordinal>=1000 && ordinal<1006 &&
      source[ordinal-1000]==uid;
  }
  static bool pin(void* ctx,const Key& k,const Token& t,Pin* out) {
    auto& f=*static_cast<VerifiedFixture*>(ctx);
    if(k.hostDeviceId!=f.key.hostDeviceId)return false;
    for(size_t i=0;i<f.refs.size();++i) {
      if(f.refs[i])continue;
      if(f.table.acquire(t,f.refs[i])!=ldb_m102::Status::Ok)return false;
      *out={f.refs[i].get(),i+1,k.hostDeviceId+(f.wrongOwner?1:0)};
      return true;
    }
    return false;
  }
  static void release(void* ctx,const Key&,Pin* p) {
    auto& f=*static_cast<VerifiedFixture*>(ctx);
    auto& ref=f.refs.at(size_t(p->referenceCookie-1));
    require(ref.get()==p->hostLocalObject,"M102 release cookie mismatch");
    ref.release();*p={};
  }
};

void verified(HMODULE dll,IDirect3DDevice9* d,const RegistryState& resources,
              const std::vector<uint8_t>& input,IDirect3DSurface9* rt,
              IDirect3DSurface9* readback,const std::vector<uint32_t>& scalar,
              IDirect3DTexture9* alternate) {
  using namespace ldb_m105;
  using ldb_m102::Status;
  auto fn=reinterpret_cast<ConsumeBorrowedFn>(
      GetProcAddress(dll,ldb_s1m103::VerifiedExport));
  require(fn!=nullptr,"M105 verified consumer export");
  BlockHeader header{};std::memcpy(&header,input.data(),sizeof(header));
  VerifiedFixture f({header.sessionNonce,header.streamId,header.deviceEpoch,17});
  for(const auto& e:resources.entries)
    require(f.table.registerExact(e.token,e.object)==Status::Ok,"M102 COM register");
  ResourceApi api{&f,nullptr,nullptr,VerifiedFixture::pin,
                  VerifiedFixture::release,VerifiedFixture::verify};
  std::array<ldb_s1m103::RecordResult,64> result{};
  ldb_s1m103::Costs costs{};
  ldb_s1m103::VerifiedContext c{};
  c.device=d;c.binding=f.key;c.results=result.data();c.capacity=64;
  c.handshake={1,0,7,7,7,CanonicalM100V1Fingerprint,true,true,true};
  c.costs=&costs;
  auto invoke=[&](const std::vector<uint8_t>& bytes) {
    const auto status=fn(&c,f.key,bytes.data(),uint32_t(bytes.size()),header,api);
    const auto counts=f.table.counters();
    require(counts.outstandingPins==0 && counts.pins==counts.releases,
            "M105 S3 outstanding references");
    return status;
  };
  auto resign=[](std::vector<uint8_t>& bytes) {
    const auto hash=ldb_m100::fnv1a(bytes.data()+80,bytes.size()-80);
    std::memcpy(bytes.data()+72,&hash,4);
  };
  checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"verified clear");
  const auto blank=pixels(d,rt,readback);
  const float sentinel[4]={0,0,0,1};
  checked(d->SetVertexShaderConstantF(3,sentinel,1),"verified VS sentinel");
  checked(d->SetTexture(0,nullptr),"verified unbind texture");
  checked(d->BeginScene(),"verified scene");
  auto reject=[&](const std::vector<uint8_t>& b) {
    c.executed=99;
    require(invoke(b)==Delivery::PreflightRejectedNoEffects && !c.executed,
            "verified rejected input reached apply");
  };
  for(uint32_t caps:{3u,15u}) {
    c.handshake.receiverCaps=caps;reject(input);
  }
  c.handshake.receiverCaps=7;
  c.handshake.sourceFingerprint^=1;reject(input);
  c.handshake.sourceFingerprint^=1;
  ++c.binding.hostDeviceId;reject(input);--c.binding.hostDeviceId;
  api.verifyOriginalUid=nullptr;reject(input);api.verifyOriginalUid=VerifiedFixture::verify;
  auto reduced=input;reduced[12]=3;reject(reduced);
  auto malformed=input;malformed[300]=0;resign(malformed);reject(malformed);
  require(!f.uidChecks && !f.table.counters().pins,"bad envelope/tail touched UID or Pin");
  // Last UID 506 is monotone and the FNV valid. Only the original oracle rejects it.
  require(input.size()==304,"unexpected M100 fixture length");
  auto mismatch=input;
  const uint32_t last=506;
  std::memcpy(mismatch.data()+268,&last,4);
  resign(mismatch);reject(mismatch);
  require(f.uidChecks==6 && costs.decodeCalls==1 && !f.table.counters().pins,
          "UID oracle was skipped or ran after pin");
  f.wrongOwner=true;reject(input);f.wrongOwner=false;
  require(f.table.counters().pins==1,"wrong-owner Pin must roll back");
  checked(d->EndScene(),"rejected end");
  require(pixels(d,rt,readback)==blank,"rejected block drew pixels");
  float read[4]{};
  checked(d->GetVertexShaderConstantF(3,read,1),"verified rejected VS read");
  Com<IDirect3DBaseTexture9> unbound;
  checked(d->GetTexture(0,unbound.out()),"verified rejected texture read");
  require(!unbound.p && !std::memcmp(read,sentinel,sizeof(read)),
          "rejected block changed state");
  auto draw=[&](const std::vector<uint8_t>& bytes) {
    checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"verified clear");
    checked(d->BeginScene(),"verified begin");
    require(invoke(bytes)==Delivery::Accepted && c.executed==6,"verified submit");
    checked(d->EndScene(),"verified end");
    for(uint32_t i=0;i<6;++i)
      require(result[i].uid==500+i && HRESULT(result[i].hresult)==D3D_OK,
              "verified HRESULT or UID mismatch");
    return pixels(d,rt,readback);
  };
  require(draw(input)==scalar,"M105 M102 original scalar pixel mismatch");
  require(costs.decodeCalls==1 && costs.fnvBytes==224 && costs.uidChecks==6 &&
          costs.records==6 && costs.pinCalls==3 && costs.qiCalls==9 &&
          !costs.clockFailed,"verified diagnostics mismatch");
  std::printf("S1_M103_THREAD_CYCLES_ONE_SAMPLE decode_incl_fnv=%llu uid=%llu "
      "resolve=%llu com=%llu apply=%llu release=%llu fnv_bytes=%u "
      "descriptor_bytes=%u pin_storage_bytes=%u index_bytes=%u\n",
      costs.decodeWithFnv,costs.verifyUid,costs.resolve,costs.comChecks,
      costs.apply,costs.release,costs.fnvBytes,costs.descriptorBytes,
      costs.pinStorageBytes,costs.indexBytes);
  // Isolated hash-only reference for the exact 224-byte body. No extra
  // receiver traversal. Volatile input prevents loop-invariant hoisting.
  const volatile uint8_t* body=input.data()+80;
  ULONG64 t0=0,t1=0;
  constexpr uint32_t repeats=4096;
  checked(QueryThreadCycleTime(GetCurrentThread(),&t0)?S_OK:E_FAIL,"FNV clock");
  for(uint32_t i=0;i<repeats;++i) {
    uint32_t hash=2166136261u;
    for(size_t j=0;j<224;++j)hash=(hash^body[j])*16777619u;
    require(hash==header.fnv1aPayload,"standalone FNV mismatch");
  }
  require(QueryThreadCycleTime(GetCurrentThread(),&t1) && t1>=t0,"FNV clock");
  std::printf("S1_M103_FNV_ONLY_REFERENCE thread_cycles=%llu iterations=%u "
              "bytes_each=224 receiver_rescan=0\n",t1-t0,repeats);
  c.costs=nullptr;
  auto token=resources.entries[2].token;
  ++token.generation;
  require(f.table.registerExact(token,static_cast<IUnknown*>(alternate))==Status::Ok,
          "M102 replace texture");
  checked(d->SetTexture(0,alternate),"scalar alternate texture");
  checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"alternate clear");
  checked(d->BeginScene(),"alternate begin");
  checked(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,3,0,1),"alternate scalar");
  checked(d->EndScene(),"alternate end");
  const auto replacement=pixels(d,rt,readback);
  require(replacement!=scalar,"alternate texture not observable");
  checked(d->SetTexture(0,nullptr),"unbind alternate");
  checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"stale clear");
  checked(d->BeginScene(),"stale begin");
  const auto before=f.table.counters();
  reject(input);
  checked(d->EndScene(),"stale end");
  require(f.table.counters().pins==before.pins+2 && pixels(d,rt,readback)==blank,
          "old generation reached apply or failed to release earlier pins");
  auto replaced=input;std::memcpy(replaced.data()+176,&token.generation,4);
  resign(replaced);
  require(draw(replaced)==replacement,"M102 replacement pixels incorrect");
  require(f.table.reset(3)==Status::Ok,"M102 reset with no outstanding pins");
  reject(replaced);
  const auto counts=f.table.counters();
  require(!counts.liveSlots && !counts.outstandingPins,"M102 epoch cleanup");
  std::printf("S1_M103_VERIFIED_M105_M102_PIXELS_PASS uid_tail_rejected=1 "
              "pins=%llu releases=%llu replaced_texture=1 registry_reset=1\n",
              counts.pins,counts.releases);
}
