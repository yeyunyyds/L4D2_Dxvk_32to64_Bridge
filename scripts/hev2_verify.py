# SPDX-License-Identifier: MIT
"""Read-only checks for the published HEV2 x64 ZIP and a fresh pair of logs."""
import argparse
import hashlib
import json
import struct
import zipfile
from pathlib import Path

DIGEST = '1120ed6bbeedd93f3aec2d8a4709874d9019de91e98906a3c360ddd99beedd92'
BASE = 'bin/.l4d2bridge/'
PREFIX = BASE + 'HostPlugins/'
PLUGIN_ID = 0x4c44424601


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def verify_zip(path):
    with path.open('rb') as stream:
        require(hashlib.sha256(stream.read()).hexdigest() == DIGEST, 'wrong validation ZIP')
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            meta = json.loads(z.read('BUILD.json'))
            hashes = meta['sha256']
            require(len(z.namelist()) == len(hashes)+1 and
                    set(z.namelist()) == set(hashes) | {'BUILD.json'}, 'unexpected members')
            require(not z.testzip(), 'ZIP CRC')
            for name, digest in hashes.items():
                require(hashlib.sha256(z.read(name)).hexdigest() == digest, name)
            binaries = {'bin/dxvk_d3d9.dll': 332, BASE+'L4D2Bridge64.exe': 34404,
                        BASE+'d3d9vk_x64.dll': 34404, PREFIX+'Producer.dll': 34404,
                        PREFIX+'Observer.dll': 34404}
            require({n for n in hashes if n.lower().endswith(('.exe','.dll'))} == set(binaries), 'binary list')
            for name, machine in binaries.items():
                data = z.read(name)
                off = struct.unpack_from('<I', data, 60)[0]
                require(data[:2] == b'MZ' and struct.unpack_from('<4sH', data, off) ==
                        (b'PE\0\0', machine), name+' PE')
            conf = z.read(BASE+'bridge.conf').decode('utf-8-sig').splitlines()
            for key, val in [('server.plugins','False'), ('forceX64Server','True'),
                             ('client.testX86Server','False'), ('client.m125Raw','False')]:
                require([s.partition('=')[2].strip() for s in conf if s.partition('=')[0].strip()==key] == [val], key)
            require(z.read(PREFIX+'plugins.txt').decode().splitlines() ==
                    ['Producer.dll','Observer.dll @present'], 'manifest')
            return dict(zip_sha256=DIGEST, members=len(hashes)+1, binaries=len(binaries),
                        source=meta['commit'], bridge=meta['bridge_commit'])


def read_rows(path, observer):
    rows = []
    keys = set('event device gen frame vk callbacks shared timed failed native_ns plugin_ns'.split())
    if observer:
        keys.add('routed')
    for n, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        parts = line.split()
        values = dict(p.split('=',1) for p in parts)
        require(len(values)==len(parts) and set(values)==keys and
                all(v.isdecimal() for v in values.values()), f'{path}:{n}')
        rows.append({k:int(v) for k,v in values.items()})
    require(rows, str(path)+' empty')
    return rows


def verify_logs(folder):
    # Collect fresh files for a single launch. Reject stale, mixed and partial logs.
    a,b = (read_rows(folder/f'HEV2-{PLUGIN_ID+i}.log', i) for i in range(2))
    require(len(a)==len(b), 'unpaired snapshots')
    live = {}
    resetting = set()
    resets = 0
    previous = {}
    for i,(row,other) in enumerate(zip(a,b),1):
        tag = f'snapshot {i}'
        require(all(row[k]==other[k] for k in row), tag+' plugin mismatch')
        require(row['vk']==1 and not row['failed'], tag+' device or Present failure')
        require(row['callbacks']==row['shared']==other['routed'] and
                row['timed']<=row['callbacks'], tag+' resource or routing mismatch')
        for k in ('callbacks','timed','native_ns','plugin_ns'):
            require(row[k]>=previous.get(k,0), tag+' counters restarted')
        previous=row
        device, event, gen = row['device'], row['event'], row['gen']
        require(device and gen and row['frame'], tag+' invalid identity')
        if event==1:
            require(device not in live and (i>1 or not row['callbacks']), tag+' invalid creation')
            live[device]=gen
        elif event==6:
            require(device in resetting and gen>live[device], tag+' unsuccessful Reset')
            resetting.remove(device)
            live[device]=gen
            resets+=1
        else:
            require(live.get(device)==gen and device not in resetting, tag+' generation mismatch')
            if event==5:
                resetting.add(device)
            elif event==2:
                del live[device]
            else:
                require(event==4 and row['callbacks']==1, tag+' unexpected event')
    require(not live and not resetting and previous['callbacks'], 'incomplete capture')
    return dict(host_presents=previous['callbacks'], timings=previous['timed'],
                resets=resets, snapshots=len(a))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip',type=Path)
    parser.add_argument('--logs',type=Path)
    args=parser.parse_args()
    if not (args.zip or args.logs):
        parser.error('provide --zip or --logs')
    try:
        if args.zip:
            print(json.dumps(verify_zip(args.zip)))
        if args.logs:
            print(json.dumps(verify_logs(args.logs)))
    except (ValueError,OSError,zipfile.BadZipFile) as exc:
        parser.exit(1,f'HEV2 verification failed: {exc}\n')
