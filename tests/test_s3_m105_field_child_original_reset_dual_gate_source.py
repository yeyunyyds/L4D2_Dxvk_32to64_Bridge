#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 read-only original C53 source-topology guard for M #189 field-child Reset.

This is NOT an executable D3D9/COM/IPC or gameplay proof. It detects removal or
unsafe reordering of the independently required old Host owned-COM and verified
S3 retirement gates while the next 0xfffd allows one current-chain child.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "offer": "scripts/m105_m_stage_actual_host_owned_roots_at_original_offer.py",
    "reset": "scripts/m105_p0_stage_actual_old_implicit_com_reset_veto.py",
    "gate": "experiments/ipc-3.0/direct-span/m105_p0_old_implicit_com_reset_gate.h",
    "owner": "experiments/ipc-3.0/direct-span/m105_original_create_device_host.h",
    "s1": "experiments/ipc-3.0/direct-span/m105_m_original_s1_same_offer_before_fresh_s3.inl",
    "commit": "experiments/ipc-3.0/direct-span/m105_m_original_next_host_real_commit_failstop.inl",
}

def require(source, needle, label, count=1):
    if source.count(needle) != count:
        raise ValueError("%s missing or duplicated: %s" % (label, needle))

def ordered(source, keys, label):
    positions = []
    for key in keys:
        if key not in source:
            raise ValueError("%s missing: %s" % (label, key))
        positions.append(source.index(key))
    if positions != sorted(set(positions)):
        raise ValueError("%s wrong order" % label)

def verify(texts):
    offer, reset, gate = texts["offer"], texts["reset"], texts["gate"]
    owner, s1, commit = texts["owner"], texts["s1"], texts["commit"]

    # New original 0xfffd: the child's fourth COM reference is a read-only
    # exception to the three-root classification, NOT a fabricated S3 token.
    require(offer, "s1_m105_root_detail::singleCurrentChainChild(", "current child")
    require(offer, "m105CurrentThreeOwnedRoots;", "offer admission Boolean", 2)
    require(offer, "m105RootVerdict=static_cast<int>(m105OwnedResult);", "strict verdict")
    require(offer, "m105RootSnapshotReady", "source snapshot", 3)
    require(offer, "m105RootLinkUidOrder", "source UID", 3)
    ordered(offer, [
        "s1_m105_current_implicit::verify(",
        "s1_m105_root_detail::singleCurrentChainChild(",
        "m105ShadowMetadataValid="
    ], "field child must precede original Host next-offer admission")
    require(s1, "m105S1SameOfferCommit_.prepare<true>(", "S1 same-offer prepare")
    require(s1, "m105S1SameOfferCommit_.promote<true>(", "S1 same-offer promote")
    ordered(commit, [
        "installRealS3OriginalSession(",
        "m105PromoteS1SameOriginalOffer(",
        "onActualNewS3AndDxvkInstalled(",
        "originalAck=provisional;"
    ], "no original next ACK before verified S3 and S1 promotion")
    require(commit, "return Outcome::StopAfterMutation;", "post-install terminal", 3)
    if "if(!installed || !session_->ready()" not in commit:
        raise ValueError("partial post-install cannot be a clean refusal")

    # Old original 0xfffc: all three observed original releases AND the
    # *entire* actual Host COM-owned map must be drained independently.
    for needle in (
        "oldRefs.state==State::AllObservedOldReferencesRetired",
        "actualOwnedRefReleases==actualOriginalLinks",
        "actualHostOwnedRefMapEntries==0"
    ):
        require(gate, needle, "real old owned-COM frontier")
    require(reset, "canAttemptOneWayHostReset(", "original Host old-map veto", 2)
    require(reset, "m105OldImplicitCOMClean;", "old-map veto result", 3)
    require(reset, "LAB_ANCHOR[:-1]+' &&\\n'", "reset conjunctive guard")
    require(reset, "m105Owner.receiveOriginalResetDrain(", "actual Host finalizer site", 3)
    ordered(reset, [
        "canAttemptOneWayHostReset(",
        "m105OldImplicitCOMClean;",
        "m105Owner.receiveOriginalResetDrain("
    ], "old Host global-map veto must precede finalizer")

    # Real owner callback: its independent S3 Pin/COM revocation preflight
    # must precede any irreversible Host Ledger and native COM mutation;
    # the next 72B response is only constructed *after* detach succeeds.
    require(owner, "s3_->canBeginOriginalHostEpochRevocation()", "S3 old/new owner preflight sites", 2)
    original_reset = owner[owner.index("bool receiveOriginalResetDrain("):]
    ordered(original_reset, [
        "bool receiveOriginalResetDrain(",
        "loanFence_->closeToNewBorrows();",
        "loanFence_->tryOneFinalDrainClassified(",
        "session_->canRevokeHostRegistrationsAtOriginalReset(",
        "s3_->canBeginOriginalHostEpochRevocation()",
        "session_->revokeOriginalHostRegistrations(",
        "detachAfterRealDrain(request.nextEpoch,true,true)",
        "makeAcceptAfterVerifiedHostDetach("
    ], "verified S3 frontier and original Host ACK order")
    require(owner, "return Outcome::UnknownOrPartiallyCommitted; // partial COM",
            "post-mutation poison")
    require(owner, "if(acknowledged)loanFence_.reset();",
            "loan cannot retire before true ACK")

def source_texts():
    return {key: (ROOT / path).read_text(encoding="utf-8")
            for key, path in FILES.items()}

class SourceGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = source_texts()

    def test_exact_current_source(self):
        verify(self.original)

    def test_safety_mutations_fail_closed(self):
        mutations = (
            ("offer", "s1_m105_root_detail::singleCurrentChainChild("),
            ("offer", "m105CurrentThreeOwnedRoots;"),
            ("s1", "m105S1SameOfferCommit_.promote<true>("),
            ("commit", "m105PromoteS1SameOriginalOffer("),
            ("gate", "actualHostOwnedRefMapEntries==0"),
            ("reset", "m105OldImplicitCOMClean;"),
            ("reset", "LAB_ANCHOR[:-1]+' &&\\n'"),
            ("owner", "s3_->canBeginOriginalHostEpochRevocation()"),
            ("owner", "return Outcome::UnknownOrPartiallyCommitted; // partial COM"),
        )
        for key, target in mutations:
            with self.subTest(key=key, target=target):
                changed = dict(self.original)
                self.assertIn(target, changed[key])
                changed[key] = changed[key].replace(target, "", 1)
                with self.assertRaises(ValueError):
                    verify(changed)

    def test_order_mutations_fail_closed(self):
        for key, a, b in (
            ("commit", "installRealS3OriginalSession(",
             "m105PromoteS1SameOriginalOffer("),
            ("owner", "s3_->canBeginOriginalHostEpochRevocation()",
             "session_->revokeOriginalHostRegistrations("),
        ):
            with self.subTest(key=key):
                changed = dict(self.original)
                raw = changed[key]
                self.assertIn(a, raw)
                self.assertIn(b, raw)
                changed[key] = raw.replace(a, "@@A@@", 1).replace(
                    b, a, 1).replace("@@A@@", b, 1)
                with self.assertRaises(ValueError):
                    verify(changed)

if __name__ == "__main__":
    unittest.main(verbosity=2)
