// SPDX-License-Identifier: MIT
// Candidate 36: CPU-only final-state equivalence under explicit safe admission.
#include "../../experiments/ipc-3.0/core/draw_state_compactor.h"
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <map>
#include <random>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>
using namespace pscs_experiment;

static void check(bool ok, const char* message) {
  if (!ok) throw std::runtime_error(message);
}
static Event state(uint32_t device, uint32_t key, uint32_t value, uint64_t uid,
                   bool admissible = true) {
  Event e{};
  e.action = Action::RenderState; e.device = device;
  e.state = key; e.value = value; e.uid = uid;
  e.locally_validated = admissible;
  e.response_required = !admissible;
  e.externally_observable = !admissible;
  // These are synthetic trace IDs, not preallocated transport UIDs.
  e.transport_uid_reserved = !admissible;
  return e;
}
static Event barrier(Action a, uint32_t device, uint64_t uid) {
  Event e{}; e.action = a; e.device = device; e.uid = uid;
  return e; // Any non-RenderState operation *always* flushes.
}
static std::vector<Event> compact(const std::vector<Event>& in, std::size_t cap = 64,
                                  CoalesceStats* stats = nullptr) {
  DrawStateCompactor c(cap);
  std::vector<Event> out;
  for (const auto& e : in) c.submit(e, [&](const Event& x) { out.push_back(x); });
  c.finish([&](const Event& x) { out.push_back(x); });
  if (stats) *stats = c.stats();
  return out;
}
static bool same(const Event& a, const Event& b) {
  return a.action == b.action && a.device == b.device &&
    a.state == b.state && a.value == b.value && a.uid == b.uid;
}
static void onlyBarriersAndSurvivors(const std::vector<Event>& in,
                                    const std::vector<Event>& out) {
  // Every surviving message was in input; order strictly remains monotonic.
  std::size_t pos = 0;
  for (const auto& item : out) {
    while (pos < in.size() && !same(in[pos], item)) ++pos;
    check(pos < in.size(), "output invented an event or reordered survivors");
    ++pos;
  }
  // No observable/unsafe message may disappear (including reply-required).
  for (const auto& item : in) {
    if (item.action != Action::RenderState || !item.locally_validated ||
        item.response_required || item.recording_stateblock ||
        item.externally_observable || item.transport_uid_reserved) {
      check(std::any_of(out.begin(), out.end(),
        [&](const Event& x) { return same(item, x); }), "dropped a barrier or observable write");
    }
  }
}
using StateMap = std::map<std::pair<uint32_t, uint32_t>, uint32_t>;
struct Observation {
  Action kind;
  uint32_t device;
  StateMap states;
  bool operator==(const Observation& other) const {
    return kind == other.kind && device == other.device && states == other.states;
  }
};
static std::vector<Observation> observe(const std::vector<Event>& sequence) {
  StateMap states;
  std::vector<Observation> events;
  for (const auto& e : sequence) {
    if (e.action == Action::RenderState) states[{e.device, e.state}] = e.value;
    else events.push_back({e.action, e.device, states});
  }
  // Final shadow state is also observable at the end of the stream.
  events.push_back({Action::Generic, UINT32_MAX, states});
  return events;
}
static void simpleCases() {
  std::vector<Event> in{state(7, 10, 1, 1), state(7, 11, 8, 2),
                        state(7, 10, 2, 3), barrier(Action::Draw, 7, 4)};
  CoalesceStats stats{};
  auto out = compact(in, 64, &stats);
  check(out.size() == 3 && out[0].uid == 2 && out[1].uid == 3 &&
        out[2].uid == 4, "last-writer order");
  check(stats.overwritten == 1 && stats.emitted == 3 &&
        stats.barriers == 1, "stats consistency");
  check(observe(in) == observe(out), "draw-visible state mismatch");
  onlyBarriersAndSurvivors(in, out);
}
static void explicitBarriers() {
  const Action stop[] = {Action::Draw, Action::DrawIndexed, Action::Query,
    Action::StateBlockBegin, Action::StateBlockEnd, Action::StateBlockCapture,
    Action::Resource, Action::Present, Action::Reset, Action::Readback,
    Action::Generic};
  for (auto a : stop) {
    auto out = compact({state(1, 2, 5, 1), barrier(a, 1, 2),
                        state(1, 2, 6, 3), barrier(Action::Draw, 1, 4)});
    check(out.size() == 4, "coalesced state across semantic barrier");
    check(out[0].uid == 1 && out[2].uid == 3, "barrier ordering");
  }
}
static void deniedAdmission() {
  auto unsafe = state(1, 2, 3, 2);
  unsafe.response_required = true;
  auto out = compact({state(1, 2, 1, 1), unsafe,
                      state(1, 2, 4, 3), barrier(Action::Draw, 1, 4)});
  check(out.size() == 4 && out[1].uid == 2, "suppressed reply-required state");
  unsafe = state(1, 2, 3, 2); unsafe.recording_stateblock = true;
  out = compact({state(1, 2, 1, 1), unsafe,
                 state(1, 2, 4, 3), barrier(Action::Draw, 1, 4)});
  check(out.size() == 4, "suppressed StateBlock recorded write");
  unsafe = state(1, 2, 3, 2); unsafe.externally_observable = true;
  out = compact({state(1, 2, 1, 1), unsafe});
  check(out.size() == 2 && out[0].uid == 1 && out[1].uid == 2, "suppressed observable write");
  unsafe = state(1, 2, 3, 2, false);
  out = compact({state(1, 2, 1, 1), unsafe});
  check(out.size() == 2, "suppressed unvalidated state");
  unsafe = state(1, 2, 3, 2);
  unsafe.transport_uid_reserved = true;
  out = compact({state(1, 2, 1, 1), unsafe, state(1, 2, 5, 3)});
  check(out.size() == 3 && out[1].uid == 2,
        "dropped a transport-UID-reserved state call");
}
static void separateDevicesAndCapacity() {
  auto out = compact({state(1, 1, 1, 1), state(2, 1, 2, 2),
                      state(1, 1, 3, 3), barrier(Action::Draw, 1, 4)});
  check(out.size() == 4 && out[0].uid == 1, "cross-device coalescing");
  CoalesceStats stats{};
  out = compact({state(1, 10, 1, 1), state(1, 11, 1, 2),
                 state(1, 10, 2, 3), barrier(Action::Draw, 1, 4)}, 1, &stats);
  check(out.size() == 4 && stats.forced_flushes == 3,
        "bounded-buffer forced flush");
}
static void randomizedStateEquivalence() {
  std::mt19937 gen(0xC36D9);
  std::uniform_int_distribution<int> which(0, 19), key(0, 11), device(1, 3), val(0, 1000);
  const Action stops[] = {Action::Draw, Action::DrawIndexed, Action::Query,
    Action::StateBlockBegin, Action::StateBlockEnd, Action::StateBlockCapture,
    Action::Resource, Action::Present, Action::Reset, Action::Readback,
    Action::Generic};
  uint64_t totalInput = 0, totalOutput = 0, removed = 0;
  for (unsigned round = 0; round < 700; ++round) {
    std::vector<Event> input;
    for (unsigned i = 0; i < 150; ++i) {
      int kind = which(gen);
      auto d = uint32_t(device(gen));
      if (kind <= 11) {
        auto e = state(d, uint32_t(key(gen)), uint32_t(val(gen)),
                       uint64_t(round) * 150 + i + 1);
        if (kind == 10) e.response_required = true;
        if (kind == 11) e.recording_stateblock = true;
        input.push_back(e);
      } else {
        input.push_back(barrier(stops[(kind - 12) % 11], d,
                                uint64_t(round) * 150 + i + 1));
      }
    }
    const auto output = compact(input, round % 4 + 1);
    onlyBarriersAndSurvivors(input, output);
    check(observe(input) == observe(output), "random draw/barrier final-state mismatch");
    totalInput += input.size();
    totalOutput += output.size();
    removed += input.size() - output.size();
  }
  check(totalInput == 105000 && totalOutput <= totalInput &&
        totalOutput + removed == totalInput, "random accounting");
  // No fabricated FPS or gain ratio: the random generator is not a game trace.
  std::printf("C36_DRAW_STATE_COMPACTOR_PASS synthetic_events=%llu emitted=%llu "
              "eligible_overwritten=%llu rounds=700\n",
              static_cast<unsigned long long>(totalInput),
              static_cast<unsigned long long>(totalOutput),
              static_cast<unsigned long long>(removed));
}
static Event preUidBarrier(Action a, uint32_t device, uint64_t trace) {
  auto e = barrier(a, device, trace);
  e.transport_uid_reserved = false;
  return e;
}
static void orderedPublicationContract() {
  const std::vector<Event> input{state(7, 10, 1, 11), state(7, 11, 8, 12),
    state(7, 10, 2, 13), preUidBarrier(Action::Draw, 7, 14),
    preUidBarrier(Action::Query, 7, 15), state(7, 10, 3, 16)};
  for (bool enable : {false, true}) {
    PreUidOrderedPublisher publisher(enable, 64, 101);
    std::vector<NumberedEvent> out;
    auto sink = [&](const NumberedEvent& e) { out.push_back(e); };
    for (const auto& e : input) publisher.submit(e, sink);
    publisher.finish(sink);
    check(out.size() == (enable ? 5u : 6u), "pre-UID output count");
    std::vector<Event> events;
    for (std::size_t i = 0; i < out.size(); ++i) {
      check(out[i].transport_uid == 101 + i, "transport UID gap or reorder");
      events.push_back(out[i].event);
    }
    check(observe(input) == observe(events), "numbering changed observable state");
    onlyBarriersAndSurvivors(input, events);
    check(publisher.nextUid() == 101 + out.size() && !publisher.poisoned(),
          "publisher successful accounting");
    if (!enable)
      for (std::size_t i = 0; i < input.size(); ++i)
        check(same(input[i], events[i]), "disabled publisher changed input");
    bool rejected = false;
    try { publisher.submit(input.front(), sink); }
    catch (const std::logic_error&) { rejected = true; }
    check(rejected, "accepted after finish");
  }
}
static void mixedSubmissionAndReplies() {
  // Logical native state, generic command, upload resource, query/reply,
  // StateBlock, Present and Reset share an ordered publisher in this
  // synthetic fixture; the real Bridge writer is NOT wired to this model.
  std::vector<Event> input{
    state(1,7,10,1),state(1,7,11,2),
    preUidBarrier(Action::Generic,1,3),
    state(1,8,12,4),state(1,9,13,5),
    preUidBarrier(Action::Resource,1,6),
    state(1,9,14,7),preUidBarrier(Action::Query,1,8),
    state(1,10,15,9),state(1,10,16,10),
    preUidBarrier(Action::StateBlockBegin,1,11),
    state(1,10,17,12),preUidBarrier(Action::StateBlockEnd,1,13),
    preUidBarrier(Action::Present,1,14),
    state(2,10,18,15),preUidBarrier(Action::Reset,2,16),
    preUidBarrier(Action::Generic,2,17)
  };
  input[11].response_required = true;
  for (bool allResponses : {false,true}) {
    auto trace = input;
    if (allResponses)
      for (auto& e : trace)
        if (e.action == Action::RenderState) e.response_required = true;
    PreUidOrderedPublisher publisher(true, 64, 200);
    std::vector<NumberedEvent> output;
    auto sink = [&](const NumberedEvent& e) { output.push_back(e); };
    for (const auto& e : trace) publisher.submit(e, sink);
    publisher.finish(sink);
    const std::size_t removed = trace.size() - output.size();
    check(removed == (allResponses ? 0u : 2u), "mixed transport suppression contract");
    std::vector<Event> surviving;
    std::size_t required = 0, replied = 0;
    std::map<uint64_t,uint64_t> hostReplyToTrace;
    for (std::size_t i = 0; i < output.size(); ++i) {
      const auto& item = output[i];
      check(item.transport_uid == 200 + i, "mixed transport UID gap/reorder");
      surviving.push_back(item.event);
      if (item.event.response_required) {
        ++replied;
        hostReplyToTrace[item.transport_uid] = item.event.uid;
      }
    }
    onlyBarriersAndSurvivors(trace, surviving);
    check(observe(trace) == observe(surviving), "mixed transport final state drift");
    for (const auto& e : trace) if (e.response_required) {
      ++required;
      const auto it = std::find_if(output.begin(), output.end(),
        [&](const NumberedEvent& x) { return x.event.uid == e.uid; });
      check(it != output.end() && hostReplyToTrace[it->transport_uid] == e.uid,
            "reply-required command omitted or misrouted");
    }
    check(required == replied, "mixed reply cardinality mismatch");
  }
  std::puts("C38_MIXED_SUBMISSION_REPLY_PASS");
}
static void publicationFailureContract() {
  PreUidOrderedPublisher publisher(true, 64, 1);
  unsigned attempts = 0;
  auto sink = [&](const NumberedEvent&) {
    if (++attempts == 2) throw std::runtime_error("ambiguous partial publication");
  };
  publisher.submit(state(1, 1, 1, 1), sink);
  publisher.submit(state(1, 2, 2, 2), sink);
  bool failed = false;
  try { publisher.submit(preUidBarrier(Action::Draw, 1, 3), sink); }
  catch (const std::runtime_error&) { failed = true; }
  check(failed && publisher.poisoned() && attempts == 2, "partial publication did not poison");
  bool rejected = false;
  try { publisher.finish(sink); }
  catch (const std::logic_error&) { rejected = true; }
  check(rejected && attempts == 2, "retried ambiguous publication");
  rejected = false;
  try { publisher.submit(state(1, 1, 3, 4), sink); }
  catch (const std::logic_error&) { rejected = true; }
  check(rejected && attempts == 2, "accepted input after failure");

  PreUidOrderedPublisher mixed;
  rejected = false;
  try { mixed.submit(barrier(Action::Query, 1, 1), sink); }
  catch (const std::invalid_argument&) { rejected = true; }
  check(rejected && mixed.poisoned() && attempts == 2, "accepted pre-reserved UID");

  PreUidOrderedPublisher exhausted(false, 64, UINT64_MAX);
  rejected = false;
  try { exhausted.submit(preUidBarrier(Action::Draw, 1, 1), sink); }
  catch (const std::overflow_error&) { rejected = true; }
  check(rejected && exhausted.poisoned() && attempts == 2, "UID overflow reached sink");

  PreUidOrderedPublisher finalFlush(true);
  finalFlush.submit(state(1, 1, 1, 1), sink);
  auto badSink = [](const NumberedEvent&) { throw std::runtime_error("final flush failed"); };
  failed = false;
  try { finalFlush.finish(badSink); }
  catch (const std::runtime_error&) { failed = true; }
  check(failed && finalFlush.poisoned(), "final flush did not poison");
  std::puts("C37_PRE_UID_ORDERED_PUBLICATION_PASS");
}
int main() {
  try {
    simpleCases();
    explicitBarriers();
    deniedAdmission();
    separateDevicesAndCapacity();
    randomizedStateEquivalence();
    orderedPublicationContract();
    publicationFailureContract();
    mixedSubmissionAndReplies();
    return 0;
  } catch (const std::exception& err) {
    std::fprintf(stderr, "C36_DRAW_STATE_COMPACTOR_FAIL %s\n", err.what());
    return 1;
  }
}
