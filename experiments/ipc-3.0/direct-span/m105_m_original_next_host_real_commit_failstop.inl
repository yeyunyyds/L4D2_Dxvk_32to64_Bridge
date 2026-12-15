  enum class M105NextOriginalHostOutcome : uint8_t {
    RefusedBeforeMutation=0, Committed=1, StopAfterMutation=2
  };
  // Only the already-owned original 0xfffd FIFO head may call this.
  // Source-level opt-in separately guards the call; the prepared-only
  // default remains unchanged. A failed POST-attach transaction must keep
  // the exact COM/S3/Endpoint owners ALIVE, never return legacy S_FALSE.
  template<class ChainMap,class SurfaceMap,class Owned>
  M105NextOriginalHostOutcome m105CommitOriginalNextEpochAtSameOffer(
      const OriginalOffer& offer,uint32_t originalUid,
      uint32_t originalX86Device,IDirect3DDevice9* realHostDevice,
      const ldb_m105_next_host_offer::Observation& preflight,
      bool exactSourceAndOwnedRoots,
      bool actualS1SameOfferPrepared,
      s1_m105_actual_implicit::ActualHostReaderTrace& shadow,
      const ChainMap& chains,const SurfaceMap& surfaces,
      const Owned& owned,OriginalAccept& originalAck) {
    using Outcome=M105NextOriginalHostOutcome;
    originalAck={};
    // A prior S3/Endpoint COMMIT (successful or uncertain) is NEVER
    // an untouched request. A repeated original 0xfffd must not turn an
    // already-mutated Host into legacy S_FALSE, even on malformed input.
    // The actual original FIFO owner responds with a poisoned 80B ACK and
    // terminates instead. Existing owners stay alive for safe teardown.
    if(m105NewOriginalHostTerminal_ || session_ || s3_ || loanFence_)
      return Outcome::StopAfterMutation;
    if(!actualS1SameOfferPrepared ||
       !exactSourceAndOwnedRoots || !realHostDevice ||
       !validOffer(offer,originalUid,originalX86Device) ||
       offer.expectedDeviceEpoch<=1u ||
       !preflight.onlyReadOnlyCandidate ||
       preflight.result!=ldb_m105_next_host_offer::
         Result::CandidateOnlyNeedsS1ComPromotionAndNewS3 ||
       originalUid!=preflight.originalUid ||
       originalX86Device!=preflight.oldHostSource ||
       offer.expectedDeviceEpoch!=preflight.nextEpoch)
      return Outcome::RefusedBeforeMutation;
    PreparedOriginalNextEpoch fresh{};
    if(!m105PrepareOriginalNextEpochNoAttach(
         offer,originalUid,originalX86Device,realHostDevice,
         preflight,exactSourceAndOwnedRoots,fresh))
      return Outcome::RefusedBeforeMutation;
    // Only a PROVISIONAL 80B ACK. No bytes are published until the
    // genuine installed S3/DXVK261 Endpoint, shadow promotion, and Host
    // EpochGate have each independently completed on this same Offer.
    const ldb_m105::Negotiated agreement{
      ldb_m100::Abi,0,ldb_m105::FullV1Capabilities,
      ldb_m105::FullV1Capabilities,ldb_m105::FullV1Capabilities,
      ldb_m105::CanonicalM100V1Fingerprint,true,true,true};
    OriginalAccept provisional{};
    if(!makeAccept(offer,originalUid,originalX86Device,
         fresh.newKey,agreement,true,true,provisional))
      return Outcome::RefusedBeforeMutation;
    // From THIS invocation forward an install failure is AMBIGUOUS:
    // the global Endpoint or its S3 verified witness may have changed.
    // Retain all owners and do not send S_FALSE or resume old Draw.
    const bool installed=ldb_m105_s3::installRealS3OriginalSession(
        *fresh.session,*fresh.s3,fresh.newKey,
        originalX86Device,offer.originalCommandUid,
        offer.originalCommandOrdinal,realHostDevice,
        fresh.actualComModule,agreement,true,true);
    installedKey_=fresh.newKey;
    installedOriginalX86DeviceHandle_=originalX86Device;
    session_=std::move(fresh.session);
    s3_=std::move(fresh.s3);
    loanFence_=std::move(fresh.loans);
    if(!installed || !session_->ready() || !s3_ ||
       !s3_->isFor(installedKey_,realHostDevice) || !loanFence_) {
      m105NewOriginalHostTerminal_=true;
      return Outcome::StopAfterMutation;
    }
    // The actual S1 shadow→new epoch registry transition is transactional
    // and rechecks the original Offer + COM maps on the SAME reader.
    const ldb_m105_postreset::Key next{
        originalX86Device,installedKey_.streamId,installedKey_.deviceEpoch,
        installedKey_.sessionNonce,installedKey_.hostDeviceId};
    if(m105PromoteS1SameOriginalOffer(shadow,offer,originalUid,
         originalX86Device,next,true,chains,surfaces,owned)!=
         s1_m105_same_offer::Result::Promoted) {
      m105NewOriginalHostTerminal_=true;
      return Outcome::StopAfterMutation;
    }
    // This is a proof of a NEW installed S3/V2 Endpoint, S1 promoted
    // live new COM refs, and a ready but still unpublished 80B ACK.
    if(!m105HostPostresetAdmission_.onActualNewS3AndDxvkInstalled(
         next,true,session_->ready(),true)) {
      m105NewOriginalHostTerminal_=true;
      return Outcome::StopAfterMutation;
    }
    originalAck=provisional;
    return Outcome::Committed;
  }
  bool m105NewOriginalHostTerminal()const noexcept {
    return m105NewOriginalHostTerminal_;
  }
