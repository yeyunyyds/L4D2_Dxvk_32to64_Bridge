# S1 M105: original owned-reference scope, result=5

Field observation from M #184: old Reset and the three new Link candidates
were observed, then the new Offer was rejected. This is not yet proof that
the owned count was the failing predicate, or that the rejection caused
the earlier frozen image.

## Exact original source observation

The pinned LDB patch has one global SwapchainReferences map and five
adoption sites: implicit chain, implicit backbuffer, implicit depth,
additional chain, and the swapchain GetBackBuffer child. The first four
omit the owner argument; the fifth supplies a swapchain handle. Thus
owner==0 means no swapchain parent, not a proven x86 device association.
The old drain's global-empty check is intentionally conservative. The
new Offer's exact-three check includes children and additional chains,
not only the three required implicit root references.

Consequently a correctly adopted extra child can cause a false-negative
three-root admission check even when each root still matches. Equally,
a count of three can hide a missing required root plus an unrelated ref.
Neither is a reason to loosen the gate without actual field evidence.

## Optional rejection-only discriminator

The new bounded visitor is staged on the exact post-#168 real map
preimage. The classifier independently checks each of the three required
roots even if the global count differs, and classifies extras as
current-chain matching child, current-chain missing/wrong surface map,
unscoped, or other owner. Parent handles are not device identities.
It uses typed pointer comparison, does not call COM, release refs,
retain pointers, or authorize promotion. Above 256 entries it reports
inventoryComplete=false rather than claim complete evidence.

M may selectively use it only on the actual next-Offer rejection with
the existing validated Link array and original FIFO owner, reporting
aggregate counts and inventoryComplete alongside #184's current UID.
No need to alter the already-running #184 test package solely for
this diagnostic. If field evidence establishes an additional-child
case, a later remedy must explicitly account for its provenance,
current map ownership and retirement in the next Reset, including
repeated Reset and foreign-device cases. Do not remove the global-count
check or ignore extra refs based on this classifier.

The native tests extract the exact real owned-map class and compile it
with a test IUnknown stand-in, not an actual game/DXVK runtime. This
module has no current Host callsite, no positive admission change,
no raw user logs, and no new package or pixel/FPS claim.
