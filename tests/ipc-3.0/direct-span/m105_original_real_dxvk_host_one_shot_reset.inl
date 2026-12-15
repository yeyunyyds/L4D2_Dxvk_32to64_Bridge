// SPDX-License-Identifier: MIT
// Host positive *subsystem* test with REAL official DXVK261 Device9,
// real S3 VerifiedRegistry, COM VB9, original in-band protocol structures.
// The x86 Source STOP and original UploadPool frontiers are TEST-SUPPLIED,
// not physically observed here. NEVER treat as gameplay Reset permission.
struct M105TestOriginalHostBridge {
  struct Command {
    template<class OpcodeT> Command(OpcodeT,uint32_t) noexcept {}
    void send_data(uint32_t) noexcept {}
    void send_data(uint32_t,const void*) noexcept {}
  };
  static bool healthy() noexcept {return true;}
};
void verifyM105HostS3OneShotWithTestSuppliedStop(IDirect3DDevice9* dev) {
  using namespace ldb_m105;
  using namespace ldb_m105_create_device;
  using namespace ldb_m105_control;
  require(dev!=nullptr,"M105 Host positive test requires real official DXVK261 Device9");
  OriginalHostCreateDeviceOwner<M105TestOriginalHostBridge> host{};
  OriginalOffer offer{};
  OriginalAccept accepted{};
  constexpr uint32_t Source=42,OpenUid=12,CreateUid=13,ResetUid=14;
  require(makeOffer(Source,OpenUid,0,0x5374616765533101ULL,1,2,true,offer),
          "real Host subsystem test valid original 56B Create offer");
  require(host.receiveOriginalOffer(offer,OpenUid,Source,dev,accepted) &&
          host.installed(),"real DXVK261 Host has active S3 verified session");
  const DeviceKey key{accepted.hostSessionNonce,accepted.streamId,
                      accepted.deviceEpoch,accepted.hostDeviceId};
  require(key.sessionNonce && key.hostDeviceId && key.streamId==1 &&
          key.deviceEpoch==2 &&
          ldb_m105_host_runtime::active().load(
              std::memory_order_acquire)!=nullptr,
          "real Host COM/DXVK261 official V2 active under fresh session key");
  Com<IDirect3DVertexBuffer9> vb;
  checked(dev->CreateVertexBuffer(96,0,D3DFVF_XYZ,D3DPOOL_MANAGED,
                                 vb.out(),nullptr),
          "real DXVK261 VB9 resource for original Host S3 one-shot Reset");
  require(vb.p!=nullptr,"real COM VB9 must be created");
  constexpr uint32_t SourceResource=101;
  Hint hint{};
  require(ldb_m105_control::create(
         Source,SourceResource,ldb_m100::Kind::VertexBuffer,
         Event::Create,CreateUid,1,hint) &&
      ldb_m105_host_runtime::originalCreateHintRequired(Source) &&
      ldb_m105_host_runtime::observeOriginalControlHint(
         CreateUid,SourceResource,ldb_m100::Kind::VertexBuffer,
         Event::Create,&hint,sizeof(hint)),
      "actual S3 session binds original source UID/ordinal CreateVB hint");
  require(ldb_m105_host_runtime::onOriginalCreated(
         Source,SourceResource,ldb_m100::Kind::VertexBuffer,
         vb.p,CreateUid)==
         ldb_m105_host_runtime::OriginalLifetimeResult::ExtendedReceiptSent,
      "actual Host S3 registers native VB COM ref and publishes test reply");
  ldb_m105_reset::OriginalDrainOffer drain{};
  ldb_m105_reset::OriginalDrainAccept ack{};
  require(ldb_m105_reset::makeOffer(key,Source,ResetUid,2,
          0x5374616765533202ULL,true,true,drain),
      "original 72B Reset offer binds exact real session and prior epoch");
  using ResetGate=decltype(host)::ResetDrainPreflight;
  require(host.inspectOriginalResetDrain(drain,ResetUid,Source,
           false,true,true)==ResetGate::UnattributedHead &&
          host.inspectOriginalResetDrain(drain,ResetUid,Source,
           true,false,true)==ResetGate::SourceStopMissing &&
          host.inspectOriginalResetDrain(drain,ResetUid,Source,
           true,true,false)==ResetGate::PoolOrReaderBusy &&
          host.inspectOriginalResetDrain(drain,ResetUid+1,Source,
           true,true,true)==ResetGate::UnattributedHead &&
          host.inspectOriginalResetDrain(drain,ResetUid,Source,
           true,true,true)==ResetGate::ReadyForOneWayFinalizer,
      "read-only REAL S3 preflight must separate head/stop/pool from COM readiness");
  require(!host.receiveOriginalResetDrain(
           drain,ResetUid,Source,true,false,true,ack) &&
          host.installed() && !ack.oldSessionNonce,
      "no source STOP means Host original epoch cannot begin COM revoke");
  require(!host.receiveOriginalResetDrain(
           drain,ResetUid+1,Source,true,true,true,ack) &&
          host.installed() && !ack.oldSessionNonce,
      "wrong original UID cannot trick actual Host S3 epoch revoke");
  require(!host.receiveOriginalResetDrain(
           drain,ResetUid,Source,true,true,false,ack) &&
          host.installed() && !ack.oldSessionNonce,
      "outstanding original Pool credit prevents actual Host COM revoke");
  // TEST-SUPPLIED source STOP and Pool facts; in real game these MUST be
  // derived independently from the real x86->Host64 original reader.
  require(host.receiveOriginalResetDrain(
          drain,ResetUid,Source,true,true,true,ack) &&
          !host.installed() &&
          ldb_m105_host_runtime::active().load(
               std::memory_order_acquire)==nullptr,
      "REAL S3 host one-shot: live VB COM revoke, strict next epoch and detach");
  require(host.inspectOriginalResetDrain(drain,ResetUid,Source,
           true,true,true)==ResetGate::MissingSession,
      "one-way Host detach cannot appear eligible for a second Reset ACK");
  uint32_t next=0;
  require(ldb_m105_reset::verifyAccept(
          drain,ack,ResetUid,true,key,&next) && next==3 &&
          !ldb_m105_reset::verifyAccept(
          drain,ack,ResetUid+1,true,key,&next),
      "real Host S3 positive ack structurally requires matching old UID");
  D3DVERTEXBUFFER_DESC desc{};
  checked(vb->GetDesc(&desc),
          "real game-owned DXVK261 VB9 remains valid after extra Host AddRef retire");
  require(desc.Size==96,"S3 must not release the game's original COM VB9 owner");
  std::puts("M105_REAL_DXVK261_HOST_S3_LIVE_VB_ONE_SHOT_RETIRE_ACK_PASS"
      " true_dxvk_com=1 original_host_session=1"
      " s3_vb_retired=1 game_vb_com_retained=1"
      " host_detached=1 exact_uid_ack=1"
      " source_stop_physically_proven=0 pool_physically_proven=0"
      " backend_reset_executed=0 real_game_pixels=0");
}
