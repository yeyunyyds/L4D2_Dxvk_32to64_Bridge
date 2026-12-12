// SPDX-License-Identifier: MIT
// Production-shaped M Host drop-in. No implicit DLL loads, config writes,
// game memory access, per-Draw IO or existing pipeline synchronization.
#include "s3_dxvk261_host_collector.h"
#include <cstdio>
#include <cstring>
#include <cwchar>
namespace ldb_s3_host261 {
namespace {
constexpr char Pin[]="2b1a284f8453baa2bd193709b67e5183074c74ba";
bool flag(const char* name) noexcept {
  char b[4]{};
  return GetEnvironmentVariableA(name,b,sizeof(b))==1 && b[0]=='1';
}
bool moduleOwns(void* symbol,HMODULE h) noexcept {
  MEMORY_BASIC_INFORMATION mbi{};
  return VirtualQuery(symbol,&mbi,sizeof(mbi))==sizeof(mbi)
      && mbi.AllocationBase==static_cast<const void*>(h);
}
bool moduleName(HMODULE h) noexcept {
  wchar_t name[1024]{};
  const DWORD len=GetModuleFileNameW(h,name,1024);
  if(!len || len>=1024)return false;
  const wchar_t* last=std::wcsrchr(name,L'\\');
  if(!last)last=name;
  else ++last;
  return _wcsicmp(last,L"d3d9.dll")==0 ||\n    _wcsicmp(last,L"d3d9vk_x64.dll")==0;
}
bool read(const Session& s,ldb_s3_261::Snapshot& v,
          ldb_s3_up261::Snapshot& u) noexcept {
  v={};u={};
  if(!s.readStaging||!s.readUp)return false;
  if(s.readStaging(&v,sizeof(v))!=1 ||
     s.readUp(&u,sizeof(u))!=1)return false;
  return v.size==sizeof(v)&&v.version==ldb_s3_261::Schema
    && v.frequency>0 && u.size==sizeof(u)
    && u.version==ldb_s3_up261::Schema;
}
bool sub(uint64_t end,uint64_t start,uint64_t& output) noexcept {
  if(end<start)return false;
  output=end-start;return true;
}
bool subtract(const ldb_s3_261::Snapshot& b,
              const ldb_s3_261::Snapshot& a,
              ldb_s3_261::Snapshot& out) noexcept {
  out={};out.frequency=b.frequency;
#define S3_DELTA(field) if(!sub(b.field,a.field,out.field))return false
  S3_DELTA(original_discard_map_calls);
  S3_DELTA(original_discard_desc_bytes);
  S3_DELTA(original_staging_alloc_requests);
  S3_DELTA(original_staging_requested_bytes);
  S3_DELTA(wait_staging_checks);
  S3_DELTA(soft_flush_requests);
  S3_DELTA(explicit_flush_requests);
  S3_DELTA(original_fence_wait_calls);
  S3_DELTA(original_fence_wait_qpc);
  // Maxima are absolute high-water marks, not additive deltas.
  out.max_reported_staging_allocated_bytes=
      b.max_reported_staging_allocated_bytes;
  out.max_observed_discard_desc_bytes=b.max_observed_discard_desc_bytes;
  for(unsigned i=0;i<ldb_s3_261::OriginCount;++i) {
    if(!sub(b.checks_by_origin[i],a.checks_by_origin[i],
            out.checks_by_origin[i]) ||
       !sub(b.fence_calls_by_origin[i],a.fence_calls_by_origin[i],
            out.fence_calls_by_origin[i]) ||
       !sub(b.fence_qpc_by_origin[i],a.fence_qpc_by_origin[i],
            out.fence_qpc_by_origin[i]))return false;
  }
#undef S3_DELTA
  return out.wait_staging_checks ==
      out.checks_by_origin[0]+out.checks_by_origin[1]+out.checks_by_origin[2]
    && out.original_fence_wait_calls ==
      out.fence_calls_by_origin[0]+out.fence_calls_by_origin[1]+out.fence_calls_by_origin[2]
    && out.original_fence_wait_qpc ==
      out.fence_qpc_by_origin[0]+out.fence_qpc_by_origin[1]+out.fence_qpc_by_origin[2];
}
bool subtract(const ldb_s3_up261::Snapshot& b,
              const ldb_s3_up261::Snapshot& a,
              ldb_s3_up261::Snapshot& out) noexcept {
  out={};
#define S3_UP(field) if(!sub(b.field,a.field,out.field))return false
  S3_UP(original_bound_up_draws);
  S3_UP(original_bound_up_requested_bytes);
  S3_UP(original_bound_vb_requested_bytes);
  S3_UP(original_bound_ib_requested_bytes);
  S3_UP(original_swvp_bound_up_draws);
  S3_UP(original_vb_present_up_draws);
  S3_UP(original_ib_present_up_draws);
#undef S3_UP
  // Original maxima are high-water marks since process start, not
  // per-epoch additive counters; report as absolute.
  out.original_max_one_draw_up_request_bytes=
      b.original_max_one_draw_up_request_bytes;
  return out.original_bound_up_requested_bytes ==
      out.original_bound_vb_requested_bytes+out.original_bound_ib_requested_bytes
    && out.original_swvp_bound_up_draws<=out.original_bound_up_draws;
}
} // namespace

Result Attach(Session* session,HMODULE actualDxvk,uint64_t hostSession,
              uint64_t deviceEpoch,const char* expectedC62DeviceSha,
              const char* expectedM79ManifestSha) noexcept {
  if(!session||!actualDxvk||!expectedC62DeviceSha||!expectedM79ManifestSha||
      std::strlen(expectedC62DeviceSha)!=64||
      std::strlen(expectedM79ManifestSha)!=64||!hostSession)
    return Result::BadArgument;
  *session={};
  if(!moduleName(actualDxvk))return Result::WrongModule;
  const auto build=reinterpret_cast<ReadBuild>(
    GetProcAddress(actualDxvk,"LdbDxvkS3Integrated261IdentityV1"));
  const auto stage=reinterpret_cast<ReadStaging>(
    GetProcAddress(actualDxvk,"LdbDxvkS3StagingV261StatsV1"));
  const auto up=reinterpret_cast<ReadUp>(
    GetProcAddress(actualDxvk,"LdbDxvkS3UPPerDraw261StatsV1"));
  if(!build||!stage||!up)return Result::MissingExport;
  if(!moduleOwns(reinterpret_cast<void*>(build),actualDxvk)||
     !moduleOwns(reinterpret_cast<void*>(stage),actualDxvk)||
     !moduleOwns(reinterpret_cast<void*>(up),actualDxvk))
    return Result::WrongModule;
  ldb_s3_integrated261::Identity identity{};
  if(build(&identity,sizeof(identity))!=1 ||
     identity.size!=sizeof(identity) ||
     identity.version!=ldb_s3_integrated261::Schema ||
     identity.features!=ldb_s3_integrated261::RequiredFeatures ||
     identity.reserved!=0)
    return Result::WrongAbi;
  if(std::strcmp(identity.upstream,Pin) ||
     std::strcmp(identity.s1_c62_device_sha256,expectedC62DeviceSha) ||
     std::strcmp(identity.s1_m79_manifest_sha256,expectedM79ManifestSha))
    return Result::WrongIdentity;
  session->loadedDxvk=actualDxvk;
  session->readBuild=build;
  session->readStaging=stage;
  session->readUp=up;
  session->identity=identity;
  session->hostSession=hostSession;
  session->deviceEpoch=deviceEpoch;
  session->hostPid=GetCurrentProcessId();
  session->enabledStaging=flag("LDB_S3_DXVK261_OBSERVER");
  session->enabledUp=flag("LDB_S3_DXVK261_UPDRAW");
  if(!read(*session,session->baseStaging,session->baseUp)) {
    *session={};return Result::ReadFailed;
  }
  session->attached=true;
  return (session->enabledStaging||session->enabledUp)
        ? Result::Ok:Result::Disabled;
}

Result Rebase(Session* session,uint64_t newEpoch) noexcept {
  if(!session||!session->attached)return Result::BadArgument;
  if(newEpoch<=session->deviceEpoch)return Result::WrongEpoch;
  ldb_s3_261::Snapshot stage{};
  ldb_s3_up261::Snapshot up{};
  if(!read(*session,stage,up))return Result::ReadFailed;
  session->deviceEpoch=newEpoch;
  session->baseStaging=stage;
  session->baseUp=up;
  return (session->enabledStaging||session->enabledUp)?
          Result::Ok:Result::Disabled;
}

Result Capture(const Session* s,uint64_t actualEpoch,Delta* out) noexcept {
  if(!s||!out||!s->attached)return Result::BadArgument;
  if(s->deviceEpoch!=actualEpoch)return Result::WrongEpoch;
  if(!s->enabledStaging&&!s->enabledUp)return Result::Disabled;
  ldb_s3_261::Snapshot nowStage{};
  ldb_s3_up261::Snapshot nowUp{};
  if(!read(*s,nowStage,nowUp))return Result::ReadFailed;
  if(nowStage.frequency!=s->baseStaging.frequency)
    return Result::WrongAbi;
  Delta result{};
  if(!subtract(nowStage,s->baseStaging,result.staging)||
     !subtract(nowUp,s->baseUp,result.up))return Result::CounterReset;
  *out=result;
  return Result::Ok;
}

Result Emit(const Session* s,uint64_t epoch,
            WriteLine writer,void* ctx) noexcept {
  if(!writer)return Result::BadArgument;
  Delta d{};
  const auto status=Capture(s,epoch,&d);
  if(status!=Result::Ok)return status;
  char line[4096]{};
#define U(x) static_cast<unsigned long long>(x)
  const int n=std::snprintf(line,sizeof(line),
    "{\"schema\":\"ldb.s3.dxvk261.host.v1\",\"source\":\"actual_loaded_d3d9.dll\","
    "\"upstream\":\"%s\",\"s1_c62_sha256\":\"%s\","
    "\"s1_m79_manifest_sha256\":\"%s\","
    "\"pid\":%lu,\"host_session\":%llu,\"device_epoch\":%llu,"
    "\"observer_stage_on\":%u,\"observer_up_on\":%u,"
    "\"discard_map_calls\":%llu,\"discard_descriptor_bytes\":%llu,"
    "\"staging_alloc_requests\":%llu,\"staging_requested_bytes\":%llu,"
    "\"staging_checks\":%llu,\"staging_texture_checks\":%llu,"
    "\"staging_buffer_checks\":%llu,\"staging_other_checks\":%llu,"
    "\"soft_flush_requests\":%llu,\"explicit_flush_requests\":%llu,"
    "\"fence_wait_calls\":%llu,\"fence_wait_qpc_ticks\":%llu,"
    "\"qpc_frequency\":%llu,\"up_draw_calls\":%llu,"
    "\"up_requested_bytes\":%llu,\"up_vb_bytes\":%llu,"
    "\"up_ib_bytes\":%llu,\"swvp_up_calls\":%llu,"
    "\"max_staging_allocated_bytes_absolute\":%llu,"
    "\"max_up_per_draw_bytes_absolute\":%llu}\n",
    s->identity.upstream,s->identity.s1_c62_device_sha256,
    s->identity.s1_m79_manifest_sha256,
    static_cast<unsigned long>(s->hostPid),
    U(s->hostSession),U(s->deviceEpoch),
    s->enabledStaging?1u:0u,s->enabledUp?1u:0u,
    U(d.staging.original_discard_map_calls),
    U(d.staging.original_discard_desc_bytes),
    U(d.staging.original_staging_alloc_requests),
    U(d.staging.original_staging_requested_bytes),
    U(d.staging.wait_staging_checks),
    U(d.staging.checks_by_origin[ldb_s3_261::Texture]),
    U(d.staging.checks_by_origin[ldb_s3_261::Buffer]),
    U(d.staging.checks_by_origin[ldb_s3_261::Other]),
    U(d.staging.soft_flush_requests),
    U(d.staging.explicit_flush_requests),
    U(d.staging.original_fence_wait_calls),
    U(d.staging.original_fence_wait_qpc),
    U(d.staging.frequency),
    U(d.up.original_bound_up_draws),
    U(d.up.original_bound_up_requested_bytes),
    U(d.up.original_bound_vb_requested_bytes),
    U(d.up.original_bound_ib_requested_bytes),
    U(d.up.original_swvp_bound_up_draws),
    U(d.staging.max_reported_staging_allocated_bytes),
    U(d.up.original_max_one_draw_up_request_bytes));
#undef U
  if(n<0||static_cast<size_t>(n)>=sizeof(line))
    return Result::BufferTooSmall;
  writer(ctx,line,static_cast<size_t>(n));
  return Result::Ok;
}
void Close(Session* s) noexcept {
  if(s)*s={};
}
} // namespace ldb_s3_host261
