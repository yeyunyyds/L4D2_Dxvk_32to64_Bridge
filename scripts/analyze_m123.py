# SPDX-License-Identifier: MIT
"""Analyze a single M123 AUDIT session. Optional --draws filters stable workloads."""
import argparse
import json
from pathlib import PurePosixPath
import re
import zipfile
import analyze_m117 as base

SCALES={512:'lease_in lease_emit lease_out lease_miss clock_pair texture_api shader_api geometry_api',
        16:'slow_enter slow_body vb_lock vb_unlock ib_lock ib_unlock',
        256:'host_enter dx_decode dx_uid dx_resolve dx_execute host_release'}
WORK='hits slow draws records vb_bytes ib_bytes'.split()


def detail(text,side):
    out={}
    for line in text.splitlines():
        if 'M123_DETAIL ' not in line:
            continue
        d=dict(re.findall(r'(\w+)=(\S+)',line.split('M123_DETAIL ',1)[1]))
        if d.get('side')!=side or d.get('complete')!='1':
            continue
        frame=int(d['frame'])
        if frame in out:
            raise ValueError('Duplicate audit frame. Select a single session.')
        out[frame]=d
    if not out:
        raise ValueError(f'No complete M123_DETAIL on {side}. Use M123-AUDIT.')
    return out


def expand(row,frames,side):
    result={}
    for scale,labels in SCALES.items():
        if (side=='host') != (scale==256):
            continue
        for name in labels.split():
            if name not in row:
                continue
            n,ns,peak=map(int,row[name].split(','))
            if n<=0 or not 0<=peak<=ns:
                raise ValueError('Invalid counter '+name)
            result[name]=dict(observations=n,scale=scale,mean_ns=round(ns/n,2),
                              observed_max_us=peak/1000,
                              wall_ms_per_present_est=round(ns*scale/frames/1e6,6))
    return result


def analyze(client,host,draws=None):
    report=base.analyze(client,host)
    c,h=detail(client,'client'),detail(host,'host')
    keep=[]
    for w in report['windows']:
        end=w['end_frame']
        n=w['presents']
        if n!=120:
            report['rejected'].append([end,'warm-up interval'])
            continue
        if any(end not in rows or int(rows[end]['uid'])!=w['uid'] for rows in (c,h)):
            report['rejected'].append([end,'missing detail or different UID'])
            continue
        if int(h[end]['invalid']):
            report['rejected'].append([end,'non-monotonic Host QPC'])
            continue
        work={k:int(c[end][k]) for k in WORK}
        if min(work.values())<0 or work['records']<work['hits']+work['slow'] or work['draws']>work['records']:
            report['rejected'].append([end,'inconsistent work counts'])
            continue
        if draws and not draws[0]*n<=work['draws']<=draws[1]*n:
            continue
        w['work_per_present']={k:round(v/n,4) for k,v in work.items()}
        for side,row in [('client',c[end]),('host',h[end])]:
            w[side].update(expand(row,n,side))
        keep.append(w)
    report['windows']=keep
    report['notes']+=['119-frame warm-up excluded. Counts refer to the same end UID.',
        'lease_in includes admission and time checks. lease_emit includes mapping and append. lease_out includes cursor and release.',
        'clock_pair is a timing floor, never added to wall time. Timings include probe overhead.',
        'Slow submission encloses publications. Unlock encloses uploads. Binding APIs enclose lease calls.',
        'Host 1/256 stage estimates overlap typed. dx_execute is CPU time in M107Consume, not GPU time.',
        'Per-frame bytes are writable Unlock payload sizes, not measured IPC bandwidth.']
    if keep:
        frames=sum(w['presents'] for w in keep)
        avg=lambda f:sum(f(w)*w['presents'] for w in keep)/frames
        summary=report['summary']={'presents':frames,'client_present_rate':round(1/avg(lambda w:1/w['client_present_rate']),3),
            'work_per_present':{k:round(avg(lambda w:w['work_per_present'][k]),3) for k in WORK}}
        for side in ('client','host'):
            summary[side]={}
            for name in sorted({key for w in keep for key in w[side]}):
                v=[w[side][name] for w in keep if name in w[side]]
                obs=sum(y['observations'] for y in v)
                key='wall_ms_per_present_est' if v[0]['scale']>1 else 'wall_ms_per_present'
                summary[side][name]={key:round(sum(y[key] for y in v)/len(keep),5),
                    'observations':obs,'mean_ns':round(sum(y['mean_ns']*y['observations'] for y in v)/obs,1) if obs else None}
    return report


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('session')
    cli.add_argument('--draws',type=int,nargs=2)
    args=cli.parse_args()
    with zipfile.ZipFile(args.session) as z:
        def read(name):
            paths=[p for p in z.infolist() if PurePosixPath(p.filename).name==name]
            if len(paths)!=1:
                cli.error('Expected one '+name)
            return z.read(paths[0]).decode('utf8','replace')
        out=analyze(read('bridge-client.log'),read('bridge-host-x64.log'),args.draws)
    print(json.dumps(out,indent=2))
    if not out['windows']:
        raise SystemExit('No complete windows in selected workload.')
