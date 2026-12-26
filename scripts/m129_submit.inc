// SPDX-License-Identifier: MIT
// Use the ordinary DeviceBridge writer. Its mutex revokes the M125 lease,
// seals any Direct113 prefix and admits the command through the Reset fence.
// A separate flush before taking the lock would not give the same ordering.
template<bool EnableSync,bool RawWriter>
HRESULT Direct3DDevice9Ex_LSS<EnableSync,RawWriter>::submitHostExtension(
    uint32_t channel,uint32_t type,const void* data,uint32_t bytes) try {
  BRIDGE_DEVICE_LOCKGUARD();
  if (!DeviceBridge::healthy() || m_bIsDestroying || !m_resetState.ready())
    return D3DERR_DEVICELOST;
  const DWORD tid=GetCurrentThreadId();
  if (m_hostExtensionThread && m_hostExtensionThread!=tid) return E_ACCESSDENIED;
  if (!channel && !type && !data && !bytes) {
    if (m_hostExtensionState==1) return S_OK;
    if (m_hostExtensionState==2) return E_NOINTERFACE;
    // Do not retry a possibly published activation after a transport error.
    m_hostExtensionState=2;
    uint32_t uid=0;
    {
      ClientMessage c(Commands::Bridge_HostExtensionActivate,getId(),0,
                      bridge_data::fields(ldb_extension::Version));
      uid=static_cast<uint32_t>(c.get_uid());
      if(c.finish()!=bridge_util::Result::Success) return D3DERR_DEVICELOST;
    }
    if(DeviceBridge::waitForCommand(Commands::Bridge_Response,0,nullptr,true,uid,5000)
       !=bridge_util::Result::Success) return D3DERR_DEVICELOST;
    const HRESULT hr=static_cast<HRESULT>(DeviceBridge::get_data());
    DeviceBridge::pop_front();
    if(hr==S_OK){m_hostExtensionThread=tid;m_hostExtensionState=1;}
    return hr;
  }
  if(m_hostExtensionState!=1) return E_NOINTERFACE;
  if(!channel || !type || !data || !bytes || bytes>ldb_extension::MaxPayload)
    return E_INVALIDARG;
  ClientMessage c(Commands::Bridge_HostExtensionMessage,getId(),0,
                  bridge_data::payload(bytes,data,channel,type));
  return c.finish()==bridge_util::Result::Success?S_OK:D3DERR_DEVICELOST;
} catch (const BridgeReadFailure&) { return D3DERR_DEVICELOST; }
  catch (...) { return E_FAIL; }

