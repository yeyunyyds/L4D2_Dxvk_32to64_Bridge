# S1 review of M #189 current-chain child admission: repeated Reset safety

M's genuine second field Mode0 archive (reported on issue #29) shows three
current implicit root matches, one matching child of the same current
swapchain (global owned count 4), complete ownership inventory and no
foreign/wrong/unscoped references. This explains the second original
0xfffd UID30365 preflight Result=5 veto. It does not prove the previously
observed frozen display was solely caused by that veto.

The M #189 narrow change allows a single matching current-chain child at
the Offer head and rechecks the same exact child handle/interface at S1
prepare and promote, while preserving the strict verifier in other
callers. S1 confirms that the second Reset's old-epoch ledger contains
exactly three **implicit** root rows, while adopted child references are
owned by the original global SwapchainReferences map and are retired
through actual original swapchain releaseChildren. The global-empty
condition at the next old drain MUST remain mandatory independent of
the three-root metadata ledger's AllRetired state.

The added native regression starts at an already-authenticated first
old epoch, enters second epoch with a single current child and S1
promotion, calls the second genuine old Host gate and release trace,
and requires the global-empty gate to block while that child survives.
Only after independent child retirement may the next old drain be
considered; a new backend result, genuine three ordered shadow Links,
the next Offer and same-Offer S1 transaction then reach epoch three.
Negative variants reject missing/changed/foreign/extra children at
prepare/promote. The test does NOT execute COM, original C53 PE, GPU,
ACK or a real L4D2 process.

Review boundary: the current M #189 `ChildWitness` retains handle and
typed interface pointer, but **not an adoption-generation counter**.
If the original Host reader can re-enter adopted-ref release and adopt
between prepare and promote with exactly the same handle and interface
address, the copied pair alone cannot distinguish that ABA. The
single-owner original FIFO reader is a reason this may be unreachable,
not independent proof. Preserve same-head non-reentrance, or add an
actual source-owned generation witness if the Host install path is
found to dispatch nested original resource commands. Never treat this
test as permission to drop the old global-empty veto.

M owns gameplay packaging and next field verification; do not add
this CI-only test to a new user test ZIP, or combine S2 #185/S3 #188
behavior changes with M's isolated #189 fix.
