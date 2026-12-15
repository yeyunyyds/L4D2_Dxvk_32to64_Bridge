# M105 P0: original acquired C53 Host FIFO Header pHandle → whole production 0xfffc Reset case

M #135 proved that the complete original `server/main.cpp` 0xfffc
C++ switch body can execute unchanged under a real x86 Client32 →
x64 Host64 C53 FIFO native test adapter, using original UID, physical STOP
and UploadPool, the actual production HostOwner/S3, its single UID72 ACK,
real official DXVK261 Reset and subsequent x86 Writer reopening. However,
the adapter was supplying `rpcHeader.pHandle=42u` independently of the
already-acquired physical Queue Header.

This bounded test closes that gap **without changing the actual production
Host or PSCS source**, installing only an additional read-only
`m105CurrentOriginalResetPHandle()` accessor into the disposable
test's prepared C53 `message_queue.h`. It returns the true original
`m_header.pHandle` only when the x64 reader already owns a live
`0xfffc` head. It does NOT peek another head, change the reader cursor,
consume a lease, alter producer state, allocate, or send IPC. The actual
whole production Reset case remains byte-for-byte source-extracted from
the real original Host source; its outer `rpcHeader.pHandle` is now
bound to the value read from the very same physical FIFO queue head as
the genuine original message UID.

Both independent physical process modes are required. The test asserts
the genuine source handle matches the original installed client device
handle, exact opcode and UID provenance, full original S3/HostOwner
one-way finalizer/72B ACK, official261 backend Reset S_OK and original
Client Writer reopening.

Strict boundary: this is **still an extracted original production
switch case in a real two-process native adapter**, not execution
of the entire production game `server/main.cpp` executable. It
does not prove old implicit game COM release, ResetEx, new game
SwapChain/Depth lifecycle, physical DWM-changing pixels or a fixed
frozen menu. Source-only original `server/main.cpp` production Reset
remains default S_FALSE and stable v1.3.8/M100 unchanged. No new game
archive or user FPS test.
