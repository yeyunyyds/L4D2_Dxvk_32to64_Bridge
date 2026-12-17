      // Sample a random 1/256 of real ordered heads. All six timestamps
      // share the Host process QPC clock; do not sum this with Client time.
      static thread_local uint32_t rng111=0x1ca71fabu;
      rng111=rng111*1664525u+1013904223u;
      const bool probe111=(rng111>>24)==0;
      int64_t times111[12]{};
      ldb_m105uid::localTimes111=probe111?times111:nullptr;
      if(probe111){
        LARGE_INTEGER qpc{};QueryPerformanceCounter(&qpc);
        times111[0]=qpc.QuadPart;
      }
