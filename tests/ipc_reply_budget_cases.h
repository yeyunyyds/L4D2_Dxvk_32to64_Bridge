// SPDX-License-Identifier: MIT
// Copyright (c) 2026 yeyunyyds.
// Delayed-owner case informed by NPCodex optimization45_ipc_reply_cases.h (MIT).
// Test the real extracted waitForCommand with no explicit deadline unless requested.
template<class B> void extendedReplyCase(const std::wstring& mode) {
  const bool disabled=mode==L"reply-extended-disabled";
  const bool explicitDeadline=mode==L"reply-extended-explicit";
  const bool cancelled=mode==L"reply-extended-cancel";
  const bool deadline=mode==L"reply-extended-deadline";
  const bool success=mode==L"reply-extended-delayed";
  require(disabled||explicitDeadline||cancelled||deadline||success,"unknown extended reply mode");
  GlobalOptions::extendedReplyWait=!disabled;
  // The disabled control reaches the old 10 s hard cap; enabled delayed
  // response uses a much smaller ordinary retry budget to exercise both changes.
  GlobalOptions::timeout=disabled?1000:10;
  GlobalOptions::retries=disabled?20:explicitDeadline?100:2;
#ifdef REMIX_BRIDGE_CLIENT
  UID uid;
  {typename B::Command c(Commands::IDirect3DQuery9_GetData,333);uid=static_cast<UID>(c.get_uid());c.send_data(333);
    require(c.finish()==Result::Success,"extended request finish");}
  std::atomic<bool> early{false};
  std::thread cancelThread;
  if(cancelled) cancelThread=std::thread([&]{Sleep(150);early.store(true);});
  const auto start=GetTickCount64();
  const auto result=B::waitForCommand(Commands::Bridge_Response,disabled?1000:10,cancelled?&early:nullptr,true,uid,explicitDeadline?180:0);
  const auto elapsed=GetTickCount64()-start;
  if(cancelThread.joinable()) cancelThread.join();
  std::printf("IPC_EXTENDED_REPLY_TIMING elapsed_ms=%llu result=%u\n",static_cast<unsigned long long>(elapsed),static_cast<unsigned>(result));
  if(success) {
    require(result==Result::Success&&gbBridgeRunning.load(),"extended wait rejected a delayed reply");
    require(B::get_data()==333&&B::pop_front().pHandle==uid,"extended reply UID/payload");
    require(elapsed>=10000&&elapsed<20000,"delayed reply timing");
  } else {
    require(result==Result::Failure&&!gbBridgeRunning.load(),"extended wait did not fail closed");
    if(deadline) require(elapsed>=59000&&elapsed<64000,"60 second hard deadline");
    else if(disabled) require(elapsed>=9000&&elapsed<11000,"disabled wait changed old hard cap");
    else if(explicitDeadline) require(elapsed>=150&&elapsed<1000,"explicit deadline not preserved");
    else require(elapsed>=100&&elapsed<1000,"cancellation not preserved");
  }
#else
  const auto request=B::waitForCommand(Commands::Bridge_Any,2000);
  require(request==Result::Success,"extended case request wait");
  const auto header=B::pop_front();const auto uid=B::get_data();const auto value=B::get_data();B::end_read_data();
  require(header.pHandle==333&&value==333,"extended request owner");
  if(success) {
    Sleep(11000);
    typename B::Command c(Commands::Bridge_Response,uid);c.send_data(value);
    require(c.finish()==Result::Success,"extended delayed reply publication");
  } else {
    Sleep(deadline?65000:disabled?11500:1200);
  }
#endif
  std::puts("IPC_EXTENDED_REPLY_PASS");
  GlobalOptions::extendedReplyWait=false;
  GlobalOptions::timeout=2000;GlobalOptions::retries=2;
}
template<class B> void replyBudgetCase(const std::wstring& mode) {
  if(mode.find(L"reply-extended-")==0){extendedReplyCase<B>(mode);return;}
  const bool abandoned=mode==L"reply-abandoned", cancelled=mode==L"reply-cancel";
  const bool longPause=mode==L"reply-default-budget"||mode==L"reply-default-budget-long";
  // Keep the 3300ms case. Windows Sleep(10) can round to ~15.6ms, so
  // a separate 6500ms owner pause tests the default budget below its 10s cap.
  const uint32_t pauseMS=mode==L"reply-default-budget-long"?6500:(longPause?3300:120);
  GlobalOptions::retries=longPause?300:2;
#ifdef REMIX_BRIDGE_CLIENT
  std::atomic<bool> firstSent{false}, early{cancelled};
  std::thread first([&] {
    UID uid;
    {typename B::Command c(Commands::IDirect3DQuery9_GetData,111);uid=static_cast<UID>(c.get_uid());c.send_data(111);
      require(c.finish()==Result::Success,"owner request finish");}
    firstSent.store(true);
    if(abandoned||cancelled) {return;}
    Sleep(pauseMS);
    require(B::waitForCommand(Commands::Bridge_Response,10,nullptr,true,uid,10000)==Result::Success,"delayed owner reply");
    require(B::get_data()==111,"delayed owner payload");B::pop_front();
  });
  while(!firstSent.load()) {std::this_thread::yield();}
  UID uid;
  {typename B::Command c(Commands::IDirect3DQuery9_GetData,222);uid=static_cast<UID>(c.get_uid());c.send_data(222);
    require(c.finish()==Result::Success,"second request finish");}
  const auto before=GetTickCount64();
  const auto result=B::waitForCommand(Commands::Bridge_Response,longPause?10:1,cancelled?&early:nullptr,true,uid,abandoned?180:10000);
  const auto elapsed=GetTickCount64()-before;first.join();
  std::printf("IPC_REPLY_BUDGET_TIMING retries=%u owner_pause_ms=%u elapsed_ms=%llu result=%u\n",
    GlobalOptions::retries,pauseMS,static_cast<unsigned long long>(elapsed),static_cast<unsigned>(result));
  if(abandoned||cancelled) {
    require(result==Result::Failure&&!gbBridgeRunning.load(),"missing/cancelled owner did not fail closed");
    require(cancelled?elapsed<1000:elapsed>=150&&elapsed<1000,"reply hard deadline/cancellation");
  } else {
    require(result==Result::Success&&gbBridgeRunning.load(),"another UID consumed our retry budget");
    require(B::get_data()==222&&B::pop_front().pHandle==uid,"reply UID/payload ownership");
    require(elapsed<(longPause?9500u:2000u),"reply completion deadline");
  }
#else
  for(unsigned i=0;i<2;++i) {
    const auto request=B::waitForCommand(Commands::Bridge_Any,2000);
    if(cancelled && request!=Result::Success && !B::healthy()) {std::puts("IPC_REPLY_CANCEL_PEER_PASS");return;}
    require(request==Result::Success,"reply case request wait");
    const auto h=B::pop_front();const auto uid=B::get_data();const auto value=B::get_data();B::end_read_data();
    require(h.pHandle==value,"request owner");typename B::Command c(Commands::Bridge_Response,uid);c.send_data(value);
    const auto sent=c.finish();
    if(cancelled && sent!=Result::Success && !B::healthy()) {std::puts("IPC_REPLY_CANCEL_PEER_PASS");return;}
    require(sent==Result::Success,"reply publication");
  }
  Sleep(longPause?pauseMS+700:400);
#endif
  std::puts("IPC_REPLY_BUDGET_PASS");GlobalOptions::retries=2;
}
