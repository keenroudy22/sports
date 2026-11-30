"""Today's story leads for the X editor (owner, Nov 30: "posting data that people want"). Read-only.

Everything here comes from the desk's own stores, so every number a post uses is real and has a source:
  - streaks: starters who cleared (or stayed under) tonight's exact line in N straight games, with the season rate
  - moves: lines and prices that moved since the first capture today
  - out: today's official NBA Out list, so the editor can tell the "who gains" story
  - slate: today's games
Usage: scripts/story_digest.py [--json]
"""
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
NBA_STATS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'fg3m': 'threes', 'pra': 'pts+reb+ast'}
MIN_STREAK = 6
MIN_MINUTES = 24
TOP = 12


def numbers_of(*values):
    """The exact number strings a post may print for this lead."""
    out = set()
    for value in values:
        if isinstance(value, datetime):
            hour = value.hour % 12 or 12
            out |= {str(hour), f'{hour}:{value.minute:02d}', f'{value.minute:02d}'}
        elif isinstance(value, bool) or value is None:
            continue
        elif isinstance(value, (int, float)):
            out |= {f'{value:g}', f'{value:+g}', f'{abs(value):g}'}
    return sorted(out)


def leads(report):
    return {item['id']: item for key in ('streaks', 'moves', 'out') for item in report.get(key, [])}


def streak(values, line, side):
    """Consecutive most-recent games on this side of the line (values are oldest first)."""
    count = 0
    for value in reversed(values):
        if (value > line) if side == 'over' else (value < line):
            count += 1
        else:
            break
    return count


def nba_streaks(rows, now, day):
    out = []
    for row in rows:
        if row.get('book') not in ('DraftKings', 'FanDuel') or row.get('stat') not in NBA_STATS:
            continue
        try:
            kickoff = gates.when(row.get('kickoff'))
        except (TypeError, ValueError):
            continue
        role = row.get('currentRole') or {}
        if eastern_date(kickoff) != day or kickoff <= now or (role.get('medianMinutes') or 0) < MIN_MINUTES:
            continue
        values = list((row.get('seasonHistory') or {}).get('values') or [])
        line = row.get('line')
        if len(values) < 8 or not isinstance(line, (int, float)):
            continue
        for side in ('over', 'under'):
            run = streak(values, line, side)
            if run < MIN_STREAK or type(row.get(side)) is not int:
                continue
            hits = sum((v > line) if side == 'over' else (v < line) for v in values)
            tip = gates.when(row['kickoff']).astimezone(gates.EASTERN)
            out.append({'id': f"streak:{row.get('athleteId')}:{row['stat']}:{side}:{row['book']}",
                        'numbers': numbers_of(run, line, hits, len(values), *values[-5:], row[side], tip),
                        'league': 'NBA', 'player': row.get('name'), 'team': row.get('teamAbbr'), 'stat': NBA_STATS[row['stat']],
                        'line': line, 'side': side, 'streak': run, 'season': f'{hits}/{len(values)}',
                        'recent': values[-5:], 'odds': row[side], 'book': row['book'], 'tip': row.get('kickoff'),
                        'source': f"https://www.espn.com/nba/player/gamelog/_/id/{row.get('athleteId')}"})
    best = {}
    for item in out:                                  # one entry per player and stat, the better book price
        key = (item['player'], item['stat'], item['side'])
        if key not in best or item['odds'] > best[key]['odds']:
            best[key] = item
    return sorted(best.values(), key=lambda i: (-i['streak'], i['player']))[:TOP]


def nba_moves(path, day):
    """First capture today against the latest, per player, stat and book."""
    if not path.is_file():
        return []
    seen = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get('kind') != 'main' or row.get('stat') not in NBA_STATS:
            continue
        key = (row.get('athleteId'), row.get('stat'), row.get('book'))
        first, last = seen.get(key, (row, row))
        if row['retrievedAt'] < first['retrievedAt']:
            first = row
        if row['retrievedAt'] >= last['retrievedAt']:
            last = row
        seen[key] = (first, last)
    out = []
    for (athlete, stat, book), (first, last) in seen.items():
        if first['retrievedAt'] == last['retrievedAt'] or not all(
                isinstance(r.get('line'), (int, float)) for r in (first, last)):
            continue
        jump = last['line'] - first['line']
        if abs(jump) < (1.5 if stat == 'pts' else 1.0):
            continue
        out.append({'athleteId': str(athlete), 'statKey': stat, 'id': f'move:{athlete}:{stat}:{book}',
                    'numbers': numbers_of(first['line'], last['line'], abs(jump), last.get('over'), last.get('under')),
                    'league': 'NBA', 'player': last.get('name'), 'team': last.get('teamAbbr'), 'stat': NBA_STATS[stat],
                    'book': book, 'from': first['line'], 'to': last['line'], 'move': jump,
                    'since': first['retrievedAt'], 'at': last['retrievedAt'],
                    'price': {'over': last.get('over'), 'under': last.get('under')}})
    return sorted(out, key=lambda i: -abs(i['move']))[:TOP]


def nba_out(path, day):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    out = []
    for event, game in (data.get('gameAvailability') or {}).items():
        try:
            if eastern_date(gates.when(game.get('kickoff'))) != day:
                continue
        except (TypeError, ValueError):
            continue
        for row in game.get('rows') or []:
            if row.get('status') == 'Out':
                out.append({'id': f"out:{row.get('athleteId')}:{event}", 'numbers': [], 'player': row.get('name'), 'teamId': row.get('team'), 'event': event,
                            'source': row.get('source')})
    return out


def enrich(moves, rows, injuries_path):
    """Give each line move its why: the player's last five games, season average and teammates out tonight."""
    try:
        games = json.loads(Path(injuries_path).read_text(encoding='utf-8')).get('gameAvailability') or {}
    except (OSError, ValueError):
        games = {}
    by = {}
    for row in rows:
        by.setdefault((str(row.get('athleteId')), row.get('stat')), row)
    for move in moves:
        row = by.get((move.get('athleteId'), move.get('statKey')))
        if not row:
            continue
        values = list((row.get('seasonHistory') or {}).get('values') or [])
        last5 = values[-5:]
        average = round(sum(values) / len(values), 1) if values else None
        event = str(row.get('eventId')).removeprefix('NBA-')
        mates = [a.get('name') for a in (games.get(event) or {}).get('rows') or []
                 if str(a.get('team')) == str(row.get('team')) and a.get('status') == 'Out' and a.get('name')]
        move.update(last5=last5, seasonAverage=average, teammatesOut=mates, opponentTip=row.get('kickoff'))
        move['numbers'] = sorted(set(move['numbers']) | set(numbers_of(*last5, average)))
    return moves


def digest(now=None):
    import nba_capture
    import nba_player_props
    now = now or datetime.now(timezone.utc)
    day = eastern_date(now)
    rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
    quotes = ROOT / 'data/nba-capture/player-quotes' / f'nba-2027-{day.isoformat()}.jsonl'
    return {'day': day.isoformat(), 'at': gates.stamp(now),
            'streaks': nba_streaks(rows, now, day),
            'moves': enrich(nba_moves(quotes, day), rows, ROOT / 'data/nba-capture/injuries-current.json'),
            'out': nba_out(ROOT / 'data/nba-capture/injuries-current.json', day)}


def text(report):
    lines = [f"Story leads · {report['day']}", '', 'Streaks at tonight\'s exact line:']
    for s in report['streaks']:
        lines.append(f"  [{s['id']}] {s['player']} ({s['team']}) {s['side']} {s['line']:g} {s['stat']}: {s['streak']} straight, "
                     f"{s['season']} this season, last five {s['recent']}, {s['odds']:+d} {s['book']}")
    lines += ['', 'Line moves today:']
    for m in report['moves']:
        why = ''
        if m.get('last5'):
            why += f" · last five {m['last5']}, season average {m['seasonAverage']}"
        if m.get('teammatesOut'):
            why += f" · teammates out: {', '.join(m['teammatesOut'])}"
        lines.append(f"  {m['player']} ({m['team']}) {m['stat']} {m['from']:g} to {m['to']:g} at {m['book']}{why} [{m['id']}]")
    lines += ['', f"Out tonight: {', '.join(o['player'] for o in report['out'][:30]) or 'none listed'}"]
    return '\n'.join(lines)


if __name__ == '__main__':
    report = digest()
    print(json.dumps(report, indent=1, default=str) if '--json' in sys.argv else text(report))
