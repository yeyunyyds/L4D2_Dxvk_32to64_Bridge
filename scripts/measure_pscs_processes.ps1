# SPDX-License-Identifier: MIT
# Experimental external sampler; no modifications to Bridge or game state.
[CmdletBinding()]
param(
  [Parameter(Mandatory=$true)][ValidateRange(1,2147483647)][int]$ClientProcessId,
  [Parameter(Mandatory=$true)][ValidateRange(1,2147483647)][int]$HostProcessId,
  [ValidateRange(500,5000)][int]$IntervalMs = 1000,
  [ValidateRange(5,600)][int]$DurationSeconds = 40,
  [ValidateRange(0,30)][int]$StartDelaySeconds = 0,
  [string]$OutputPath = ''
)
$ErrorActionPreference = 'Stop'
if ($ClientProcessId -eq $HostProcessId) { throw 'Client and Host PIDs must differ' }
if (-not ('PscsExternalClock' -as [type])) {
  Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class PscsExternalClock {
  [DllImport("kernel32.dll", ExactSpelling=true)]
  public static extern UInt64 GetTickCount64();
  [DllImport("user32.dll", ExactSpelling=true)]
  public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll", ExactSpelling=true)]
  public static extern UInt32 GetWindowThreadProcessId(IntPtr hWnd, out UInt32 processId);
}
'@
}
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$processes = @(
  [pscustomobject]@{ Role = 'client'; Pid = $ClientProcessId },
  [pscustomobject]@{ Role = 'host'; Pid = $HostProcessId }
)
$start = @{}; $cpuLast = @{}; $tickLast = @{}
foreach ($item in $processes) {
  $p = Get-Process -Id $item.Pid -ErrorAction Stop
  $start[$item.Role] = $p.StartTime.ToUniversalTime().Ticks
}
if ([string]::IsNullOrWhiteSpace($OutputPath)) {
  $tag = [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss', $culture)
  $OutputPath = Join-Path (Get-Location).Path "pscs-process-$tag-$ClientProcessId-$HostProcessId.csv"
}
$dest = [IO.Path]::GetFullPath($OutputPath)
$directory = [IO.Path]::GetDirectoryName($dest)
[IO.Directory]::CreateDirectory($directory) | Out-Null
$writer = [System.IO.StreamWriter]::new($dest, $false, [System.Text.UTF8Encoding]::new($false))
$writer.AutoFlush = $true
# Allow the operator to return the game to foreground before sampling starts.
if ($StartDelaySeconds -gt 0) { Start-Sleep -Seconds $StartDelaySeconds }
$started = [PscsExternalClock]::GetTickCount64()
$exited = $false
$count = 0
try {
  $writer.WriteLine('sample,tick_ms,utc,role,pid,status,cpu_seconds,cpu_cores,working_set_bytes,private_bytes,handle_count,thread_count,foreground_pid,foreground_role')
  do {
    $tick = [PscsExternalClock]::GetTickCount64()
    $utc = [DateTime]::UtcNow.ToString('o', $culture)
    # Sample foreground ownership once per timestamp, not per process.
    $foregroundPid = 0
    try {
      $window = [PscsExternalClock]::GetForegroundWindow()
      if ($window -ne [IntPtr]::Zero) {
        $ownerPid = [uint32]0
        [void][PscsExternalClock]::GetWindowThreadProcessId($window, [ref]$ownerPid)
        $foregroundPid = [int]$ownerPid
      }
    } catch { $foregroundPid = 0 }
    $foregroundRole = if ($foregroundPid -eq $ClientProcessId) {
      'client'
    } elseif ($foregroundPid -eq $HostProcessId) {
      'host'
    } elseif ($foregroundPid -eq 0) {
      'unknown'
    } else {
      'other'
    }
    foreach ($item in $processes) {
      $status = 'ok'
      $cpuText = ''; $cores = ''; $working = ''; $private = ''; $handles = ''; $threads = ''
      try {
        $p = Get-Process -Id $item.Pid -ErrorAction Stop
        if ($p.HasExited -or $p.StartTime.ToUniversalTime().Ticks -ne $start[$item.Role]) { throw 'PID reused or exited' }
        $cpu = $p.TotalProcessorTime.TotalSeconds
        $cpuText = $cpu.ToString('F6', $culture)
        if ($tickLast.ContainsKey($item.Role)) {
          $dt = ([double]$tick - [double]$tickLast[$item.Role]) / 1000
          $dc = $cpu - [double]$cpuLast[$item.Role]
          if ($dt -gt 0 -and $dc -ge 0) { $cores = ($dc/$dt).ToString('F5', $culture) }
          else { $status = 'invalid_delta' }
        }
        $cpuLast[$item.Role] = $cpu; $tickLast[$item.Role] = $tick
        $working = $p.WorkingSet64
        $private = $p.PrivateMemorySize64
        $handles = $p.HandleCount
        $threads = $p.Threads.Count
      } catch {
        $status = 'exited_or_unavailable'
        $exited = $true
      }
      $writer.WriteLine((@($count,$tick,$utc,$item.Role,$item.Pid,$status,
        $cpuText,$cores,$working,$private,$handles,$threads,$foregroundPid,$foregroundRole) -join ','))
    }
    $count++
    $elapsed = [double]([PscsExternalClock]::GetTickCount64() - $started)
    if ($exited -or $elapsed -ge $DurationSeconds*1000) { break }
    Start-Sleep -Milliseconds ([Math]::Min($IntervalMs,[Math]::Max(1,[int]($DurationSeconds*1000 - $elapsed))))
  } while ($true)
} finally { $writer.Dispose() }
Write-Output "PSCS_PROCESS_SAMPLE_COMPLETE path=$dest samples=$count"
if ($exited) { Write-Warning 'A process exited/restarted. Retain partial CSV and status rows.' }
