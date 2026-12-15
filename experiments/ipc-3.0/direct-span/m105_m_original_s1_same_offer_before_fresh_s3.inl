  // This exact original Host FIFO same-Offer proof is independent from
  // fresh S3 allocation. It can only prepare new implicit COM ledger
  // metadata AFTER the old 0xfffc UID/owner was authenticated and all
  // three current gpD3D{SwapChains,Resources} + root IUnknown map identities
  // are known; no new V2/Host ACK or COM promotion is performed here.
  template<class ChainMap,class SurfaceMap,class Owned>
  s1_m105_same_offer::Result m105PrepareS1SameOriginalOffer(
      const s1_m105_actual_implicit::ActualHostReaderTrace& trace,
      const OriginalOffer& offer,uint32_t uid,uint32_t source,
      const ldb_m105_next_host_offer::Observation& inspection,
      const ChainMap& chains,const SurfaceMap& surfaces,const Owned& owned) {
    return m105S1SameOfferCommit_.prepare<true>(
        m105HostPostresetAdmission_,trace,offer,uid,source,inspection,
        chains,surfaces,owned);
  }
  // Defined now for the future irreversible Host commit. No current caller:
  // the actual new Host S3/DXVK261 Endpoint must be installed first, then
  // this promotes S1 only if the SAME original 0xfffd UID, challenge,
  // three borrowed COM Link identities, and owner==0 current roots survive.
  template<class ChainMap,class SurfaceMap,class Owned>
  s1_m105_same_offer::Result m105PromoteS1SameOriginalOffer(
      s1_m105_actual_implicit::ActualHostReaderTrace& trace,
      const OriginalOffer& offer,uint32_t uid,uint32_t source,
      ldb_m105_postreset::Key independentlyInstalledNewKey,
      bool actualNewS3AndDxvk261Verified,
      const ChainMap& chains,const SurfaceMap& surfaces,const Owned& owned) {
    return m105S1SameOfferCommit_.promote<true>(
        m105HostPostresetAdmission_,trace,offer,uid,source,
        independentlyInstalledNewKey,actualNewS3AndDxvk261Verified,
        chains,surfaces,owned);
  }
