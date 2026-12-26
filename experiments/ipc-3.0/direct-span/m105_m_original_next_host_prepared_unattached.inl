  // Next original 0xfffd transaction, PREPARE phase only.
  // All unique_ptrs are local/RAII: no global Endpoint, S3 original UID
  // witness, Source arm, Host Reply or S1 ledger epoch mutation yet.
  // A later separate COMMIT stage must prove official261 V2 and S1 promotion.
  struct PreparedOriginalNextEpoch {
    std::unique_ptr<HostSession> session{};
    std::unique_ptr<ldb_m105_s3::OriginalD3D9S3Device> s3{};
    std::unique_ptr<ldb_m102_original_loan::HostLoanFence> loans{};
    ldb_m105::DeviceKey newKey{};
    HMODULE actualComModule=nullptr;
    uint32_t offerUid=UINT32_MAX,sourceDevice=0;
    uint64_t offerOrdinal=UINT64_MAX,challenge=0;
    bool prepared() const noexcept {
      return session && s3 && loans && actualComModule &&
        newKey.sessionNonce && newKey.hostDeviceId &&
        sourceDevice && offerUid!=UINT32_MAX && challenge;
    }
  };

  bool m105PrepareOriginalNextEpochNoAttach(
      const OriginalOffer& offer,uint32_t actualOwnedOriginalUid,
      uint32_t actualOriginalX86Device,
      IDirect3DDevice9* actualOriginalHostDevice,
      const ldb_m105_next_host_offer::Observation& originalPreflight,
      bool allThreeCurrentOwnedRootComAndLinkUidVerified,
      PreparedOriginalNextEpoch& output) {
    // This method must never accept a partial or replayed previous attempt:
    // no old Host endpoint, loan ticket, or installed x86 identity may live.
    if(output.session || output.s3 || output.loans || output.prepared() ||
       session_ || s3_ || loanFence_ || installed() ||
       installedKey_.hostDeviceId || installedOriginalX86DeviceHandle_ ||
       !allThreeCurrentOwnedRootComAndLinkUidVerified ||
       m105HostPostresetAdmission_.phase()!=
         ldb_m105_postreset::Phase::ImplicitReady ||
       !actualOriginalHostDevice ||
       !validOffer(offer,actualOwnedOriginalUid,actualOriginalX86Device) ||
       offer.expectedDeviceEpoch<=1u ||
       actualOwnedOriginalUid>=UINT32_MAX-1u ||
       !originalPreflight.onlyReadOnlyCandidate ||
       originalPreflight.result!=ldb_m105_next_host_offer::
           Result::CandidateOnlyNeedsS1ComPromotionAndNewS3 ||
       originalPreflight.freshAckProduced ||
       originalPreflight.newS3Installed ||
       originalPreflight.newComPromoted ||
       originalPreflight.originalUid!=actualOwnedOriginalUid ||
       originalPreflight.oldHostSource!=actualOriginalX86Device ||
       originalPreflight.nextEpoch!=offer.expectedDeviceEpoch)
      return false;
    const auto old=m105HostPostresetAdmission_.previousVerifiedKeyForNextOffer();
    const uint32_t realOldAckUid=
        m105HostPostresetAdmission_.authenticatedOldDrainUidForNextOffer();
    if(!ldb_m105_postreset::valid(old) ||
       old.source!=actualOriginalX86Device ||
       old.stream!=offer.proposedStreamId ||
       realOldAckUid==UINT32_MAX || realOldAckUid>=actualOwnedOriginalUid ||
       !ldb_m105_postreset::validNextEpoch(
          old.epoch,offer.expectedDeviceEpoch) ||
       !m105HostPostresetAdmission_.nextOfferMayEnter(
          actualOriginalX86Device,offer.proposedStreamId,
          offer.expectedDeviceEpoch))
      return false;
    HMODULE actualModule=nullptr;
    if(!originalHostComModule(actualOriginalHostDevice,actualModule))
      return false;
    uint64_t sessionNonce=0,hostDeviceId=0;
    if(!originalHostSecureNonce(sessionNonce) ||
       !originalHostSecureNonce(hostDeviceId) ||
       sessionNonce==hostDeviceId ||
       sessionNonce==old.sessionNonce ||
       hostDeviceId==old.hostDeviceId)
      return false;
    const ldb_m105::DeviceKey fresh{
        sessionNonce,offer.proposedStreamId,
        offer.expectedDeviceEpoch,hostDeviceId};
    PreparedOriginalNextEpoch candidate{};
    try {
      candidate.session.reset(new HostSession());
      candidate.s3.reset(new ldb_m105_s3::OriginalD3D9S3Device(
          fresh,actualOriginalHostDevice));
      candidate.loans.reset(new ldb_m102_original_loan::HostLoanFence(fresh));
    }catch(const std::bad_alloc&) {
      return false;
    }
    if(!candidate.s3->isFor(fresh,actualOriginalHostDevice))
      return false; // RAII drops temporary COM AddRef
    candidate.newKey=fresh;
    candidate.actualComModule=actualModule;
    candidate.offerUid=actualOwnedOriginalUid;
    candidate.sourceDevice=actualOriginalX86Device;
    candidate.offerOrdinal=offer.originalCommandOrdinal;
    candidate.challenge=offer.sourceChallenge;
    if(!candidate.prepared())return false;
    output=std::move(candidate);
    // Explicitly NO makeAccept, installRealS3OriginalSession,
    // promoteAttestedShadow or onActualNewS3AndDxvkInstalled here.
    return true;
  }
  // Compile AND exercise the genuine original next 0xfffd precommit on
  // its single Host FIFO reader, but RAII-discard every temporary before
  // the existing old initial-Offer S_FALSE is published. NO global attach.
  bool m105ProbeOriginalNextEpochNoAttach(
      const OriginalOffer& offer,uint32_t actualOwnedOriginalUid,
      uint32_t actualOriginalX86Device,
      IDirect3DDevice9* actualOriginalHostDevice,
      const ldb_m105_next_host_offer::Observation& originalPreflight,
      bool allThreeCurrentOwnedRootComAndLinkUidVerified) {
    PreparedOriginalNextEpoch transient{};
    return m105PrepareOriginalNextEpochNoAttach(
        offer,actualOwnedOriginalUid,actualOriginalX86Device,
        actualOriginalHostDevice,originalPreflight,
        allThreeCurrentOwnedRootComAndLinkUidVerified,transient);
  }
