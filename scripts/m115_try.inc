    const bool active115=continuous115();
    if(active115 && count==1){
      bool done115=false;
      {
        LdbWriter115::Ticket ticket115(s_pWriterChannel->m_mutex);
        if(ticket115.held){
          if(sample111)locked111=Clock111::now();
          done115=append115(*calls,identity,authority,firstUidOut);
        }
      }
      if(done115){
        if(sample111)record115(start111,locked111,0,0,true,authenticatedEpoch);
        return Result::Success;
      }
    }
