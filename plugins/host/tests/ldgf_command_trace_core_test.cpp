// SPDX-License-Identifier: MIT
#include "../ldgf_command_trace_core.h"
#include <cassert>
using namespace ldgf_command_trace;
int main() {
 Tracker t;
 Receipt r{};
 assert(!t.observe(Op::Begin,r));
 assert(!t.observe(Op::SetRenderTarget0,r));
 assert(!t.observe(Op::SetDepthStencil,r));
 assert(!t.observe(Op::Clear,r));
 assert(!t.observe(Op::Draw,r));
 assert(!t.observe(Op::DrawIndexed,r));
 assert(!t.observe(Op::End,r));
 assert(t.observe(Op::Present,r));
 assert(r.presentAttempt==1&&r.epoch==1&&r.first==1&&r.last==8);
 assert(r.begins==1&&r.ends==1&&r.targets==1&&r.depths==1);
 assert(r.draws==1&&r.indexed==1&&r.clears==1);
 assert(r.lastTarget==2&&r.lastDepth==3&&r.firstDraw==5&&r.lastDraw==6);
 assert(r.sceneBalanced);
 assert(r.completedScenes==1&&r.lastSceneDraws==2);
 assert(r.maxSceneDraws==2&&r.lastSceneEnd==7);
 assert(!r.nativeGpuExecuted&&!r.worldVerified&&!r.preHudVerified);
 assert(!r.depthPixelsVerified&&!r.fsr3DispatchEligible);
 assert(t.observe(Op::Present,r));
 assert(r.presentAttempt==2&&r.draws==0&&r.indexed==0);
 assert(r.targets==0&&r.depths==0&&r.begins==0&&r.ends==0);
 assert(!r.sceneBalanced); // Present alone cannot prove a scene
 assert(r.completedScenes==0&&r.lastSceneEnd==0);
 assert(r.lastSceneDraws==0&&r.maxSceneDraws==0);
 assert(r.lastTarget==0&&r.lastDepth==0);
 assert(!t.observe(Op::Begin,r));
 assert(!t.observe(Op::Draw,r));
 assert(t.observe(Op::Present,r));
 assert(!r.sceneBalanced&&r.begins==1&&r.ends==0);
 assert(!t.observe(Op::Reset,r));
 assert(t.epoch()==2);
 assert(t.observe(Op::Present,r));
 assert(r.epoch==2&&r.begins==0&&r.completedScenes==0);
 Tracker multi;
 assert(!multi.observe(Op::Begin,r));
 assert(!multi.observe(Op::Draw,r));
 assert(!multi.observe(Op::End,r));
 assert(!multi.observe(Op::Begin,r));
 assert(!multi.observe(Op::Draw,r));
 assert(!multi.observe(Op::DrawIndexed,r));
 assert(!multi.observe(Op::End,r));
 assert(multi.observe(Op::Present,r));
 assert(r.sceneBalanced&&r.completedScenes==2);
 assert(r.lastSceneDraws==2&&r.maxSceneDraws==2&&r.lastSceneEnd==7);
 assert(r.draws==2&&r.indexed==1);
 return 0;
}
