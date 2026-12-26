    using Clock111=std::chrono::steady_clock;
    static thread_local uint32_t rand111=0x7f4a7c15u;
    rand111=1664525u*rand111+1013904223u;
    const bool sample111=(rand111>>22)==0;
    Clock111::time_point start111{},locked111{};
    if(sample111)start111=Clock111::now();
