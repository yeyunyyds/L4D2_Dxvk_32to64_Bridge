// SPDX-License-Identifier: MIT
      case Bridge_HostExtensionActivate:
      {
        GET_HND(pHandle);
        const auto packet=DeviceBridge::get_packet<1>(false);
        const auto device=lookupHostHandle(gpD3DDevices,pHandle);
        const HRESULT hr=device && packet.fields[0]==ldb_extension::Version &&
          ldb_host::messagesActive() ? S_OK : E_NOINTERFACE;
        if(hr==S_OK)ldb_host::streams().insert(pHandle);
        ServerMessage response(Commands::Bridge_Response,currentUID);
        response.send_data(static_cast<uint32_t>(hr));
        break;
      }
      case Bridge_HostExtensionMessage:
      {
        GET_HND(pHandle);
        const auto packet=DeviceBridge::get_packet<2>();
        const auto device=lookupHostHandle(gpD3DDevices,pHandle);
        if(ldb_host::streams().count(pHandle) && packet.bytes<=ldb_extension::MaxPayload)
          ldb_host::dispatchMessage(pHandle,device,currentUID,packet.fields[0],
              packet.fields[1],packet.data,static_cast<uint32_t>(packet.bytes));
        break;
      }
