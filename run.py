"""velodrome: load the timing feed and build the race dashboard.

    python run.py seed                 # riders, sessions and transponder passes from data/*.csv, then the laps
    python run.py laps                 # add a Laps row for every new crossing (idempotent)
    python run.py report               # print the dashboard and write report/index.html + report/report.md
    python run.py second 55            # crossings whose whole-second field is 55 (a SQL filter on Timestamp.second)

Every command takes --dir (default `velodrome`), which may also be a hosted path such as `pxt://<your-org>:<your-db>/velodrome`.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
from pathlib import Path

import pixeltable as pxt
import pixeltable.functions as pxtf

import app
from app import Laps, Passes, Riders, Sessions

ROOT = Path(__file__).parent
DATA = ROOT / 'data'
OUT = ROOT / 'report'


def read_csv(name: str) -> list[dict]:
    with open(DATA / name, newline='') as f:
        return list(csv.DictReader(f))


def cmd_seed(args: argparse.Namespace) -> None:
    riders = [{**r, 'team': r['team'] or None} for r in read_csv('riders.csv')]
    sessions = [
        {**s, 'track_m': int(s['track_m']), 'gun_at': dt.datetime.fromisoformat(s['gun_at'])}
        for s in read_csv('sessions.csv')
    ]
    passes = [
        {**p, 'lap': int(p['lap']), 'crossed_at': dt.datetime.fromisoformat(p['crossed_at'])}
        for p in read_csv('passes.csv')
    ]
    for model, rows in ((Riders, riders), (Sessions, sessions), (Passes, passes)):
        status = model.insert(rows, if_exists='ignore')
        print(f'{model.__name__}: inserted {status.row_count_stats.inserted_rows}, skipped {status.row_count_stats.skipped_rows}')
    cmd_laps(args)


def cmd_laps(args: argparse.Namespace) -> None:
    # One Laps row per crossing after the first; its computed columns find both crossings.
    # Insert the collected rows rather than the query itself, so the computed columns run on every new row.
    done = set(Laps.select(Laps.lap_id).collect()['lap_id'])
    new = [
        {'lap_id': r['pass_id'], 'session_id': r['session_id'], 'rider_id': r['rider_id'], 'lap': r['lap']}
        for r in Passes.where(Passes.lap >= 1).select(Passes.pass_id, Passes.session_id, Passes.rider_id, Passes.lap).collect()
        if r['pass_id'] not in done
    ]
    if not new:
        print('Laps: nothing new')
        return
    status = Laps.insert(new, on_error='ignore')
    print(f'Laps: inserted {status.row_count_stats.inserted_rows}, {status.num_excs} errors')


def dashboard() -> dict[str, list[dict]]:
    names = {r['rider_id']: r['name'] for r in Riders.select(Riders.rider_id, Riders.name).collect()}
    sessions = {r['session_id']: r['name'] for r in Sessions.select(Sessions.session_id, Sessions.name).collect()}
    timed = Laps.where(Laps.lap_s != None)  # noqa: E711

    board = (
        timed.group_by(Laps.session_id, Laps.rider_id)
        .select(
            Laps.session_id,
            Laps.rider_id,
            best_s=pxtf.min(Laps.lap_s),
            mean_s=pxtf.mean(Laps.lap_s),
            top_kmh=pxtf.max(Laps.kmh),
            laps=pxtf.count(Laps.lap_id),
        )
        .order_by(Laps.session_id)
        .collect()
    )
    leaderboard = sorted(
        ({**r, 'name': names.get(r['rider_id'], r['rider_id']), 'session': sessions[r['session_id']]} for r in board),
        key=lambda r: (r['session_id'], r['best_s']),
    )

    teams = (
        timed.group_by(Laps.team)
        .select(Laps.team, riders=pxtf.count(Laps.rider_id), mean_s=pxtf.mean(Laps.lap_s), total_s=pxtf.sum(Laps.lap_s))
        .order_by(Laps.team)
        .collect()
    )

    # Personal-best progression: a running minimum per rider, in lap order (a window function).
    pb = (
        Laps.where((Laps.lap_s != None) & (Laps.session_id == 'S2'))  # noqa: E711
        .select(Laps.rider_id, Laps.lap, Laps.board, pb_s=pxtf.min(Laps.lap_s, group_by=Laps.rider_id, order_by=Laps.lap))
        .order_by(Laps.rider_id, Laps.lap)
        .collect()
    )

    missing = list(
        Laps.where(Laps.lap_s == None)  # noqa: E711
        .select(Laps.lap_id, Laps.rider_id, Laps.lap, Laps.start_at, Laps.end_at)
        .order_by(Laps.lap_id)
        .collect()
    )

    by_minute = (
        Passes.group_by(Passes.session_id, Passes.crossed_at.hour, Passes.crossed_at.minute)
        .select(Passes.session_id, hour=Passes.crossed_at.hour, minute=Passes.crossed_at.minute, crossings=pxtf.count(Passes.pass_id))
        .order_by(Passes.session_id, Passes.crossed_at.hour, Passes.crossed_at.minute)
        .collect()
    )

    # Photo finishes: riders on the same lap who share a whole second (Timestamp.second in SQL),
    # told apart by the milliseconds.
    same_second = (
        Passes.group_by(
            Passes.session_id, Passes.lap, Passes.crossed_at.hour, Passes.crossed_at.minute, Passes.crossed_at.second
        )
        .select(
            Passes.session_id,
            Passes.lap,
            clock=pxtf.min(Passes.clock),
            n=pxtf.count(Passes.pass_id),
            first_ms=pxtf.min(Passes.millis),
            last_ms=pxtf.max(Passes.millis),
        )
        .collect()
    )
    photo = sorted((r for r in same_second if r['n'] > 1), key=lambda r: (r['session_id'], r['clock'], r['lap']))
    return {
        'leaderboard': leaderboard,
        'teams': list(teams),
        'pb': list(pb),
        'missing': missing,
        'by_minute': list(by_minute),
        'photo': photo,
    }


def fmt(v: object) -> str:
    if isinstance(v, float):
        return f'{v:.3f}'
    if isinstance(v, dt.datetime):
        return v.isoformat(timespec='milliseconds')
    return '' if v is None else str(v)


SECTIONS = [
    ('Leaderboard (best lap per rider)', 'leaderboard', ['session', 'name', 'best_s', 'mean_s', 'top_kmh', 'laps']),
    ('Teams', 'teams', ['team', 'riders', 'mean_s', 'total_s']),
    ('Personal-best progression (time trial)', 'pb', ['rider_id', 'lap', 'board', 'pb_s']),
    ('Laps without a time (missed transponder read)', 'missing', ['lap_id', 'rider_id', 'lap', 'start_at', 'end_at']),
    ('Crossings per minute', 'by_minute', ['session_id', 'hour', 'minute', 'crossings']),
    ('Photo finishes (same lap, same whole second)', 'photo', ['session_id', 'lap', 'clock', 'n', 'first_ms', 'last_ms']),
]


def cmd_report(args: argparse.Namespace) -> None:
    data = dashboard()
    OUT.mkdir(exist_ok=True)
    md, body = ['# Velodrome race dashboard', ''], ['<h1>Velodrome race dashboard</h1>']
    for title, key, cols in SECTIONS:
        rows = data[key]
        print(f'\n== {title} ({len(rows)})')
        md += [f'## {title}', '', '| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
        body += [f'<h2>{html.escape(title)}</h2>', '<table><tr>' + ''.join(f'<th>{c}</th>' for c in cols) + '</tr>']
        for r in rows:
            cells = [fmt(r.get(c)) for c in cols]
            print('  ' + '  '.join(cells))
            md.append('| ' + ' | '.join(cells) + ' |')
            body.append('<tr>' + ''.join(f'<td>{html.escape(c)}</td>' for c in cells) + '</tr>')
        md.append('')
        body.append('</table>')
    (OUT / 'report.md').write_text('\n'.join(md))
    style = 'body{font-family:sans-serif;margin:2em}table{border-collapse:collapse;margin-bottom:1.5em}td,th{border:1px solid #ccc;padding:4px 8px;text-align:right}'
    (OUT / 'index.html').write_text(
        f'<!doctype html><html><head><meta charset="utf-8"><title>Velodrome race dashboard</title><style>{style}</style></head><body>'
        + '\n'.join(body)
        + '</body></html>'
    )
    print(f'\nwrote {OUT / "index.html"} and {OUT / "report.md"}')


def cmd_second(args: argparse.Namespace) -> None:
    rows = (
        Passes.where(Passes.crossed_at.second == args.value)
        .select(Passes.pass_id, Passes.crossed_at, Passes.second, Passes.millis)
        .order_by(Passes.crossed_at)
        .collect()
    )
    for r in rows:
        print(f"{r['pass_id']:<12} {fmt(r['crossed_at'])}  second={r['second']} millis={r['millis']}")
    print(f'{len(rows)} crossings in second {args.value}')


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dir', default='velodrome', help='catalog directory, local or pxt://<your-org>:<your-db>/dir')
    sub = p.add_subparsers(dest='cmd', required=True)
    for name in ('seed', 'laps', 'report'):
        sub.add_parser(name)
    sp = sub.add_parser('second')
    sp.add_argument('value', type=int)
    args = p.parse_args()
    app.TableModel.bind_all(args.dir)
    globals()[f'cmd_{args.cmd}'](args)


if __name__ == '__main__':
    main()
