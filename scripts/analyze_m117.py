# SPDX-License-Identifier: MIT
"""python scripts/analyze_m117.py SESSION.zip > windows.json

Match both ends of each Present interval. Never add nested wall times.
"""
import argparse
import json
import re
import zipfile
from pathlib import PurePosixPath

SAMPLED={'device_lock','draw','state','binding','constants'}
COMMON={'credit','pool','present'}
CLIENT=COMMON|SAMPLED|{'query_wait','query_api','reply','publish'}
HOST=COMMON|{'query_backend','empty','typed','legacy'}


def parse(text,side):
    rows={}
    for line in text.splitlines():
        if 'M117_WINDOW ' not in line:
            continue
        raw=line.split('M117_WINDOW ',1)[1]
        fields=dict(re.findall(r'(\w+)=([^\s]+)',raw))
        if fields.get('side')!=side:
            continue
        frame=int(fields['frame'])
        if frame in rows:
            raise ValueError(f'{side} repeated frame {frame}. Provide a single session.')
        row={k:int(fields[k]) for k in ('uid','stamp_ns','elapsed_ns','flush','pending')}
        for key in sorted(CLIENT if side=='client' else HOST):
            n,ns,peak=map(int,fields.get(key,'0,0,0').split(','))
            if min(n,ns,peak)<0:
                raise ValueError(f'invalid {key}')
            if n or ns:
                row[key]=(n,ns,peak)
        rows[frame]=row
    if not rows:
        raise ValueError(f'No {side} M117_WINDOW lines. Check AUDIT config and log selection.')
    return rows


def metrics(row,frames):
    values={}
    for k,v in row.items():
        if not isinstance(v,tuple):
            continue
        n,ns,peak=v
        # Each hot call is selected with probability 1/512. Show the actual
        # sample count as well as the estimate, never impute absent samples.
        scale=512 if k in SAMPLED else 1
        values[k]={'observations':n,'scale':scale,
                   'wall_ms_per_present_est' if scale>1 else 'wall_ms_per_present':round(ns*scale/frames/1e6,5),
                   'mean_ns':round(ns/n,1) if n else None,'observed_max_us':round(peak/1e3,2)}
    return values


def analyze(client,host):
    c=parse(client,'client')
    h=parse(host,'host')
    out={'notes':['Rates use Present calls, not displayed FPS. Lag is one UID sample per interval.',
                  'query_wait overlaps reply and query_api. Locks overlap hot API samples.',
                  'Host legacy includes backend work. Do not sum concurrent or nested intervals.',
                  'Client Present scope ends after its mark. Counter boundaries may differ by one call.',
                  'Missing sampled metrics have no observations. First interval has 119 Presents.'],
         'rejected':[],'windows':[]}
    for frame in sorted((c.keys()|h.keys())-{1}):
        prev=1 if frame==120 else frame-120
        n=frame-prev
        if any(i not in c or i not in h or c[i]['uid']!=h[i]['uid'] for i in (prev,frame)):
            out['rejected'].append([frame,'unmatched boundary UID or missing window'])
            continue
        if any(r[frame]['elapsed_ns']<=0 or
               r[frame]['stamp_ns']-r[prev]['stamp_ns']!=r[frame]['elapsed_ns'] for r in (c,h)):
            out['rejected'].append([frame,'clock or sequence gap'])
            continue
        a,b=c[frame],h[frame]
        lag=b['stamp_ns']-a['stamp_ns']
        if lag<0:
            out['rejected'].append([frame,'negative Present lag'])
            continue
        out['windows'].append({'end_frame':frame,'uid':a['uid'],'presents':n,
            'client_present_rate':round(n*1e9/a['elapsed_ns'],2),
            'host_present_rate':round(n*1e9/b['elapsed_ns'],2),
            'query_flush_calls':a['flush'],'query_s_false':a['pending'],
            'present_handoff_sample_ms':round(lag/1e6,4),
            'client':metrics(a,n),'host':metrics(b,n)})
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('session')
    args=parser.parse_args()
    with zipfile.ZipFile(args.session) as z:
        def read(name):
            files=[i for i in z.infolist() if PurePosixPath(i.filename).name==name]
            if len(files)!=1:
                parser.error(f'Expected exactly one {name}')
            return z.read(files[0]).decode('utf8','replace')
        report=analyze(read('bridge-client.log'),read('bridge-host-x64.log'))
    print(json.dumps(report,indent=2))
    if not report['windows']:
        raise SystemExit('No complete matched Present windows')


if __name__=='__main__':
    main()
