# SPDX-License-Identifier: MIT
"""Pair adjacent M119_RUN / M116_DELTA windows. No inferred FPS or lock savings."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import zipfile


def read_log(path):
    if not zipfile.is_zipfile(path):
        return path.read_text('utf8', errors='replace')
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.split('/')[-1] == 'bridge-client.log']
        if len(names) != 1:
            raise ValueError('Expected one bridge-client.log')
        return z.read(names[0]).decode('utf8', errors='replace')


def analyze(text):
    pending = None
    rejected = Counter()
    windows = []
    required = set(('frames gates handoffs calls records switches others breaks runs '
                    'shortCalls longCalls longest eligible reuse rollover external '
                    'uploads commands resets').split())
    for line in text.splitlines():
        match = re.search(r'\b(M119_RUN|M116_DELTA) (.*)', line)
        if not match:
            continue
        fields = {k: int(v) for k,v in re.findall(r'(\w+)=(\d+)', match[2])}
        if match[1] == 'M119_RUN':
            if pending is not None:
                rejected['missing_delta'] += 1
            pending = fields
            continue
        p, pending = pending, None
        if p is None:
            rejected['missing_run'] += 1
        elif not required <= p.keys() or not {'frames','draws','records','mode'} <= fields.keys():
            rejected['incomplete'] += 1
        elif fields['mode'] or p['resets'] or fields['frames'] != 120 or p['frames'] != 120:
            rejected['mode_reset_or_length'] += 1
        elif fields['records'] != p['records'] or not (0 < p['calls'] <= p['records']):
            rejected['unmatched_records'] += 1
        elif not (p['runs'] + p['reuse'] == p['eligible'] <= p['calls'] <= p['gates']
                  and p['shortCalls'] + p['longCalls'] <= p['eligible']):
            rejected['invalid_counts'] += 1
        else:
            windows.append(dict(p, draws=fields['draws'], end=line.split(']')[0].strip('[')))
    if pending is not None:
        rejected['missing_delta'] += 1
    return windows, rejected


def summarize(windows):
    if not windows:
        return {}
    c = Counter()
    for row in windows:
        c.update({k:v for k,v in row.items() if k != 'end'})
    return dict(windows=len(windows), frames=c['frames'],
                per_frame={k:round(c[k]/c['frames'],3) for k in
                           'draws calls records switches handoffs breaks rollover external uploads commands'.split()},
                mean_run=round(c['eligible']/c['runs'],2) if c['runs'] else None,
                max_run=max(w['longest'] for w in windows),
                pct_of_submits={k:round(100*c[k]/c['calls'],3) for k in
                                'eligible reuse shortCalls longCalls others'.split()})


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('log', type=Path)
    cli.add_argument('--draws', type=int, nargs=2, metavar=('LOW','HIGH'),
                     help='inclusive indexed draws per frame, averaged over each window')
    args = cli.parse_args()
    rows, rejected = analyze(read_log(args.log))
    if args.draws:
        low, high = args.draws
        rows = [r for r in rows if low*120 <= r['draws'] <= high*120]
    print(json.dumps(dict(summary=summarize(rows), rejected=rejected, windows=rows), indent=2))
    if not rows:
        raise SystemExit(1)
