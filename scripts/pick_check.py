"""Everything worth knowing about one NBA player before a play or a ticket leg (owner, Nov 30). Read-only.

The owner caught a history-only under (Kel'el Ware: 8 of 10 under, but his starting center was out and his
last game ran 31 minutes and 30 points). Run this before every NBA play or leg and answer what it shows in the
role sentence: the minutes trend, who is out on both teams, how the line moved today and the recent games.

Usage: scripts/pick_check.py "Kel'el Ware"   (or an ESPN athlete id)
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import gates
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
STATS = ('pts', 'reb', 'ast', 'fg3m', 'pra')
BOOKS = ('DraftKings', 'FanDuel')


def check(who, now=None):
    import nba_capture
    import nba_player_props
    import nba_reviewed_props
    now = now or datetime.now(timezone.utc)
    rows = [r for r in nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
            if who in (str(r.get('athleteId')), r.get('name'))]
    if not rows:
        return None
    first = rows[0]
    event = str(first['eventId']).removeprefix('NBA-')
    try:
        injuries = json.loads((nba_capture.STORE / 'injuries-current.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        injuries = {}
    game = (injuries.get('gameAvailability') or {}).get(event) or {}
    rotation = nba_reviewed_props.rotation_players(nba_capture.STORE, now)
    team = str(first.get('team'))
    absent = [{'name': a.get('name'), 'status': a.get('status'), 'team': 'his team' if str(a.get('team')) == team
               else 'opponent', 'rotation': str(a.get('athleteId')) in rotation} for a in game.get('rows') or []]
    quotes = ROOT / 'data/nba-capture/player-quotes' / f'nba-2027-{eastern_date(now).isoformat()}.jsonl'
    opening = {}
    if quotes.is_file():
        for line in quotes.read_text(encoding='utf-8').splitlines():
            try:
                q = json.loads(line)
            except ValueError:
                continue
            if str(q.get('athleteId')) == str(first['athleteId']) and q.get('kind') == 'main':
                key = (q.get('stat'), q.get('book'))
                if key not in opening or q['retrievedAt'] < opening[key]['retrievedAt']:
                    opening[key] = q
    lines = []
    for r in sorted(rows, key=lambda r: (STATS.index(r['stat']) if r['stat'] in STATS else 9, r['book'])):
        if r['stat'] not in STATS:
            continue
        open_ = opening.get((r['stat'], r['book'])) or {}
        lines.append({'stat': r['stat'], 'book': r['book'], 'line': r.get('line'), 'over': r.get('over'),
                      'under': r.get('under'), 'openedAt': open_.get('line'),
                      'last10': (r.get('last10') or {}).get('values'), 'hold': r.get('hold')})
    ladders = nba_player_props.alternates(nba_capture.STORE, now)
    alternates = []
    for stat in nba_player_props.ALT_STATS:
        for book in BOOKS:
            rungs = ladders.get((event, str(first['athleteId']), stat, book)) or []
            if rungs:
                alternates.append({'stat': stat, 'book': book, 'readAt': rungs[0]['retrievedAt'],
                                   'rungs': [(r['line'], int(r['odds'])) for r in rungs]})
    role = first.get('currentRole') or {}
    return {'player': first.get('name'), 'team': first.get('teamAbbr'), 'event': event,
            'tip': first.get('kickoff'), 'minutes': role.get('minutes'), 'starts': role.get('starts'),
            'medianMinutes': role.get('medianMinutes'), 'absent': absent, 'lines': lines,
            'alternates': alternates}


def text(report):
    tip = gates.when(report['tip']).astimezone(gates.EASTERN)
    out = [f"{report['player']} ({report['team']}) · tip {tip:%-I:%M %p} ET",
           f"Minutes last games: {report['minutes']} (median {report['medianMinutes']}, starts {report['starts']})"]
    for side in ('his team', 'opponent'):
        names = [f"{a['name']} {a['status']}{' (rotation)' if a['rotation'] else ''}"
                 for a in report['absent'] if a['team'] == side]
        out.append(f"Out or listed, {side}: {', '.join(names) or 'none'}")
    out.append('Lines now (opened today):')
    for l in report['lines']:
        moved = f" (opened {l['openedAt']:g})" if isinstance(l['openedAt'], (int, float)) and l['openedAt'] != l['line'] else ''
        out.append(f"  {l['stat']} {l['book']}: {l['line']:g}{moved} o{l['over']} u{l['under']} · last 10 {l['last10']}"
                   + (f" · hold: {l['hold']}" if l['hold'] else ''))
    for book in BOOKS:
        ladders = [a for a in report.get('alternates') or [] if a.get('book', 'DraftKings') == book]
        if ladders:
            out.append(f'{book} alternate overs (use the line in a ticket leg):')
            for a in ladders:
                read = gates.when(a['readAt']).astimezone(gates.EASTERN)
                out.append(f"  {a['stat']}: " + ' · '.join(f'o{line:g} {odds:+d}' for line, odds in a['rungs'])
                           + f" (read {read:%-I:%M %p} ET)")
        elif book == 'FanDuel':
            out.append(f"FanDuel alternate overs: none stored yet; scripts/nba_alt_shop.py --events {report.get('event')} reads them")
        else:
            out.append(f'{book} alternate overs: none stored for this game yet')
    out.append('A ticket with "book": "best" takes whichever book pays more for the whole ticket.')
    out.append('Answer in the role sentence: the minutes trend, who is out and how the line moved.')
    return '\n'.join(out)


if __name__ == '__main__':
    found = check(sys.argv[1]) if len(sys.argv) > 1 else None
    print(text(found) if found else 'No current NBA line for that player')
