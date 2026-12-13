#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 P0: fail-closed ORIGINAL Client/Host Present chronology from local logs.

Read-only; no gameplay instrumentation, cross-process clock joining, or claim
that D3D9 Present success proves pixels reached the screen.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re

STAMP = re.compile(r"(?:^|\[)(?:(\d{4}-\d\d-\d\d)[ T])?(\d\d):(\d\d):(\d\d)[.,](\d{3,6})(?=\]|\s|$)")
CLIENT = re.compile(r"M105_GAME_CLIENT_SWAP_PRESENT_(ENTER|ENQUEUED|RETURN|SYNC_TIMEOUT)\b[^\n]*?\bcount=(\d+)\b")
HOST = re.compile(r"M105_GAME_HOST_PRESENT_(ENTER|RETURN)\s+path=(SWAPCHAIN|DEVICE)\s+count=(\d+)\b")
RESET = re.compile(r"M105_GAME_CLIENT_RESET_BLOCKED\s+method=(Reset|ResetEx)\b")


def milliseconds(line):
    """Return (local-ms, has-calendar-date). No time synchronization inferred."""
    m = STAMP.search(line)
    if not m:
        return None
    day, hour, minute, sec, fract = m.groups()
    h, mm, s = map(int, (hour, minute, sec))
    if h > 23 or mm > 59 or s > 59:
        return None
    value = ((h * 60 + mm) * 60 + s) * 1000 + int((fract + '000')[:3])
    if day:
        try:
            value += datetime.strptime(day, '%Y-%m-%d').date().toordinal() * 86400000
        except ValueError:
            return None
    return value, bool(day)


def collect(log, expression, source):
    events = []
    for line_no, line in enumerate(log.splitlines(), 1):
        hit = expression.search(line)
        if not hit:
            continue
        ts = milliseconds(line)
        if source == 'client':
            kind, count = hit.groups()
            path = 'SWAPCHAIN'
        else:
            kind, path, count = hit.groups()
        events.append({'kind': kind, 'path': path, 'count': int(count),
                       'ms': None if ts is None else ts[0],
                       'dated': False if ts is None else ts[1], 'line': line_no})
    return events


def delta(a, b):
    if a is None or b is None or a['ms'] is None or b['ms'] is None:
        return None
    if a['dated'] != b['dated']:
        return None
    diff = b['ms'] - a['ms']
    # Undated logs can cross midnight. Without a date, refuse to guess.
    if diff < 0 or (not a['dated'] and diff >= 12 * 3600 * 1000):
        return None
    return diff


def index_events(events):
    values = {}
    duplicates = 0
    for e in events:
        key = (e['path'], e['count'], e['kind'])
        if key in values:
            duplicates += 1
        else:
            values[key] = e
    return values, duplicates


def classify(client_log, host_log):
    client = collect(client_log, CLIENT, 'client')
    host = collect(host_log, HOST, 'host')
    ci, c_dupes = index_events(client)
    hi, h_dupes = index_events(host)
    reset_lines = [(n, milliseconds(line)) for n, line in enumerate(client_log.splitlines(), 1)
                   if RESET.search(line)]
    a = ci.get(('SWAPCHAIN', 1, 'RETURN'))
    b = ci.get(('SWAPCHAIN', 2, 'RETURN'))
    second = ci.get(('SWAPCHAIN', 2, 'ENTER'))
    gap = delta(a, b)
    between = delta(a, second)
    intrinsics = {
        str(num): delta(ci.get(('SWAPCHAIN', num, 'ENTER')),
                        ci.get(('SWAPCHAIN', num, 'RETURN')))
        for num in (1, 2)
    }
    host_spans = []
    for (path, count, kind), evt in hi.items():
        if kind == 'ENTER':
            finish = hi.get((path, count, 'RETURN'))
            host_spans.append({'path': path.lower(), 'count': count,
                               'enter_to_return_ms': delta(evt, finish),
                               'both_events_sampled': finish is not None})
    host_spans.sort(key=lambda e: (e['path'], e['count']))
    reset_after_two = None
    if b and reset_lines:
        reset_after_two = all(n > b['line'] for n, _ in reset_lines)
    if c_dupes or h_dupes:
        stage = 'AMBIGUOUS_DUPLICATE_EVENT_COUNTS'
    elif gap is None:
        stage = 'INSUFFICIENT_SAME_CLIENT_CLOCK_EVIDENCE'
    elif between is not None and intrinsics['1'] is not None and intrinsics['2'] is not None:
        stage = 'CLIENT_TWO_PRESENT_CALLS_LOCATED_NO_CAUSAL_ATTRIBUTION'
    else:
        stage = 'CLIENT_PRESENT_RETURNS_SEPARATED_INTERNAL_SPANS_UNKNOWN'
    return {
        'schema': 'ldb.s1.m105.p0.present-chronology.v1',
        'evidence_stage': stage,
        'client_swap_present_count1_to_count2_return_gap_ms': gap,
        'client_return1_to_enter2_gap_ms': between,
        'client_swap_present_enter_to_return_ms': intrinsics,
        'reset_blocked_count': len(reset_lines),
        'reset_blocked_after_second_client_return': reset_after_two,
        'client_event_count': len(client), 'host_event_count': len(host),
        'duplicate_sampled_events': c_dupes + h_dupes,
        'host_sampled_present_spans': host_spans,
        'cross_process_time_join_allowed': False,
        'host_session_device_authenticated': None,
        'displayed_pixels_updated_proven': False,
        'causal_root_cause_proven': False,
        'sampling_warning': '1/2/3/16/60/120/600 events are sparse: unlogged calls may exist.',
    }



def analyze_zip(path):
    """Parse a bounded original LDB session bundle without extracting files."""
    import zipfile
    from collections import defaultdict
    from pathlib import PurePosixPath

    grouped = defaultdict(dict)
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            name = PurePosixPath(entry.filename)
            # Refuse noncanonical private log paths and ambiguous duplicates.
            if name.is_absolute() or '..' in name.parts or '\\' in entry.filename:
                raise ValueError('noncanonical ZIP member path')
            if name.name not in ('bridge-client.log', 'bridge-host-x64.log'):
                continue
            if entry.is_dir() or entry.file_size > 16 * 1024 * 1024:
                raise ValueError('invalid or oversized original session log')
            folder = str(name.parent)
            kind = 'client' if name.name == 'bridge-client.log' else 'host'
            if kind in grouped[folder]:
                raise ValueError('duplicate original ' + kind + ' log in one session')
            with archive.open(entry) as stream:
                grouped[folder][kind] = stream.read(16 * 1024 * 1024 + 1).decode(
                    'utf-8-sig', errors='replace')
            if len(grouped[folder][kind]) > 16 * 1024 * 1024:
                raise ValueError('oversized decoded original session log')
    if not grouped:
        raise ValueError('no original LDB Client/Host logs in ZIP')
    sessions = []
    for n, (_, pair) in enumerate(sorted(grouped.items()), 1):
        if 'client' not in pair or 'host' not in pair:
            sessions.append({'session_index': n,
                             'evidence_stage': 'MISSING_PAIRED_CLIENT_OR_HOST_LOG',
                             'client_log_present': 'client' in pair,
                             'host_log_present': 'host' in pair,
                             'displayed_pixels_updated_proven': False})
            continue
        result = classify(pair['client'], pair['host'])
        result['session_index'] = n
        sessions.append(result)
    return {'schema': 'ldb.s1.m105.p0.original-bundle-chronology.v1',
            'session_count': len(sessions), 'sessions': sessions,
            'cross_session_event_join_allowed': False,
            'gameplay_freeze_fixed_proven': False,
            'player_logs_embedded_in_output': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bridge_client_log_or_zip', type=Path)
    parser.add_argument('bridge_host_log', type=Path, nargs='?')
    args = parser.parse_args()
    if args.bridge_client_log_or_zip.suffix.lower() == '.zip':
        if args.bridge_host_log is not None:
            parser.error('ZIP mode accepts one archive only; no cross-session pairing')
        result = analyze_zip(args.bridge_client_log_or_zip)
    else:
        if args.bridge_host_log is None:
            parser.error('two paired original Client/Host logs required')
        client = args.bridge_client_log_or_zip.read_text(
            encoding='utf-8-sig', errors='replace')
        host = args.bridge_host_log.read_text(
            encoding='utf-8-sig', errors='replace')
        result = classify(client, host)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
