// SPDX-License-Identifier: MIT
#pragma once
#include <cstdint>
#include <limits>

// Research-only accounting of *attempted* game D3D9 Client API calls.
// Never equate a Present attempt, scene boundary or surface bind to a
// verified game world/HUD boundary, completed native GPU command or FSR3 input.
namespace ldgf_command_trace {
enum class Op : uint8_t {
  Begin, End, SetRenderTarget0, SetDepthStencil, Draw,
  DrawIndexed, Clear, Present, Reset
};
struct Receipt {
  uint64_t first=0,last=0,lastTarget=0,lastDepth=0,firstDraw=0,lastDraw=0;
  uint64_t presentAttempt=0,lastSceneEnd=0;
  uint32_t epoch=0,begins=0,ends=0,targets=0,depths=0;
  uint32_t draws=0,indexed=0,clears=0;
  uint32_t completedScenes=0,lastSceneDraws=0,maxSceneDraws=0;
  bool sceneBalanced=false;
  // Hard-coded false: a synchronous call attempt is not a GPU completion.
  bool nativeGpuExecuted=false,worldVerified=false,preHudVerified=false,
       depthPixelsVerified=false,fsr3DispatchEligible=false;
};
class Tracker {
  uint64_t ordinal_=0,presents_=0,first_=0,lastTarget_=0,lastDepth_=0,
           firstDraw_=0,lastDraw_=0;
  uint32_t epoch_=1,begins_=0,ends_=0,targets_=0,depths_=0,draws_=0,
           indexed_=0,clears_=0,sceneDepth_=0;
  uint64_t lastSceneEnd_=0;
  uint32_t sceneDraws_=0,completedScenes_=0,lastSceneDraws_=0,maxSceneDraws_=0;
  bool unbalanced_=false;
  static void inc(uint32_t& n) noexcept {
    if(n<std::numeric_limits<uint32_t>::max())++n;
  }
  void resetSpan() noexcept {
    first_=lastTarget_=lastDepth_=firstDraw_=lastDraw_=0;
    begins_=ends_=targets_=depths_=draws_=indexed_=clears_=0;
    sceneDepth_=0;unbalanced_=false;
    lastSceneEnd_=0;
    sceneDraws_=completedScenes_=lastSceneDraws_=maxSceneDraws_=0;
  }
public:
  // Only Present produces a record. Reset discards the incomplete span.
  bool observe(Op op,Receipt& out) noexcept {
    out={};
    // Once a counter saturates, stop instead of wrapping identity.
    if(ordinal_==std::numeric_limits<uint64_t>::max())return false;
    const uint64_t n=++ordinal_;
    if(op==Op::Reset){
      if(epoch_<std::numeric_limits<uint32_t>::max())++epoch_;
      resetSpan();return false;
    }
    if(!first_)first_=n;
    switch(op){
    case Op::Begin:
      inc(begins_);
      if(!sceneDepth_)sceneDraws_=0;
      if(sceneDepth_<0x7fffffffu)++sceneDepth_;
      else unbalanced_=true;
      break;
    case Op::End:
      inc(ends_);
      if(sceneDepth_){
        --sceneDepth_;
        if(!sceneDepth_){
          inc(completedScenes_);
          lastSceneDraws_=sceneDraws_;
          if(sceneDraws_>maxSceneDraws_)maxSceneDraws_=sceneDraws_;
          lastSceneEnd_=n;
          sceneDraws_=0;
        }
      }else unbalanced_=true;
      break;
    case Op::SetRenderTarget0:inc(targets_);lastTarget_=n;break;
    case Op::SetDepthStencil:inc(depths_);lastDepth_=n;break;
    case Op::Draw:
      inc(draws_);if(sceneDepth_)inc(sceneDraws_);
      if(!firstDraw_)firstDraw_=n;
      lastDraw_=n;
      break;
    case Op::DrawIndexed:
      inc(indexed_);if(sceneDepth_)inc(sceneDraws_);
      if(!firstDraw_)firstDraw_=n;
      lastDraw_=n;
      break;
    case Op::Clear:inc(clears_);break;
    case Op::Present:
      if(presents_<std::numeric_limits<uint64_t>::max())++presents_;
      out.first=first_;out.last=n;
      out.lastTarget=lastTarget_;out.lastDepth=lastDepth_;
      out.firstDraw=firstDraw_;out.lastDraw=lastDraw_;
      out.presentAttempt=presents_;out.epoch=epoch_;
      out.begins=begins_;out.ends=ends_;out.targets=targets_;
      out.depths=depths_;out.draws=draws_;out.indexed=indexed_;
      out.clears=clears_;
      out.completedScenes=completedScenes_;
      out.lastSceneDraws=lastSceneDraws_;
      out.maxSceneDraws=maxSceneDraws_;
      out.lastSceneEnd=lastSceneEnd_;
      out.sceneBalanced=begins_>0&&!unbalanced_&&
        sceneDepth_==0&&begins_==ends_;
      resetSpan();return true;
    case Op::Reset:break;
    }
    return false;
  }
  uint64_t ordinal()const noexcept {return ordinal_;}
  uint64_t presentAttempts()const noexcept {return presents_;}
  uint32_t epoch()const noexcept {return epoch_;}
};
} // namespace ldgf_command_trace
