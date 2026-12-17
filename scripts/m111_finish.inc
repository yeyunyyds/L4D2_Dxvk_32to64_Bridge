      ldb_m105uid::localTimes111=nullptr;
      if(probe111){
        LARGE_INTEGER qpc{};QueryPerformanceCounter(&qpc);times111[5]=qpc.QuadPart;
        static thread_local uint64_t totals111[5]{};
        static thread_local unsigned n111=0;
        for(unsigned k=0;k<5;k++)totals111[k]+=uint64_t(times111[k+1]-times111[k]);
        if(++n111==512){
          LARGE_INTEGER freq{};QueryPerformanceFrequency(&freq);
          auto mean111=[&](unsigned k){return std::to_string(uint64_t(
            1.e9*double(totals111[k])/(double(freq.QuadPart)*512.)));};
          try{
            Logger::info("M111_HOST n=512 enter_ns="+mean111(0)+" decode_uid_ns="+mean111(1)+
              " resolve_ns="+mean111(2)+" execute_ns="+mean111(3)+" release_ns="+mean111(4));
          }catch(...){}
          for(auto& v:totals111)v=0;
          n111=0;
        }
      }
