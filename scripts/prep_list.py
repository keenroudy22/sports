"""Prep List: tonight's NBA role changes, the real reasons a line can be soft (owner, Dec 1).

The owner: "I want smart calculated plays with real reasons not just because they've been hot
the last few games. That will never work long term." A season of stored prices agrees: last-10
hit rates are already in the price. What moves a number is a role change, so this post lists,
for tonight's games, the player who gains when a rotation teammate is out and whose minutes have
already jumped: his last three games against his season average, with tonight's main line.
Names in the words so people searching the player or team find it. Research, never a play.

Every number comes from stored box scores, the official injury report and captured DraftKings /
FanDuel main lines. It replaces the every-game hit-rate list from FROM; nothing is invented.
"""
import json
from datetime import date, timedelta
from pathlib import Path

import gates
from sports_refresh import eastern_date

FROM = date(2026, 12, 2)
OPEN, DUE, LATEST = (10, 0), (12, 0), (18, 0)       # Eastern, as the list it replaces
PREFIX = 'prep:NBA:'
STATS = ('pts', 'reb', 'ast')
WORDS = {'pts': 'pts', 'reb': 'reb', 'ast': 'ast'}
BOOKS = ('DraftKings', 'FanDuel')
JUMP = 4.0               # minutes above his season average across the last three
MIN_SEASON_GAMES = 5
MIN_ROWS = 2
OUT = ('out', 'doubtful')
HARD_HOLDS = ('Availability: ', 'Availability sources disagree', 'Current roster verification needed',
              'Schedule update needed')


def at(day, hm):
    from every_game import at as every_at
    return every_at(day, hm)


def season_minutes(boxes, athlete, before):
    """His average minutes in this season's games before ``before`` (a kickoff string), or None."""
    minutes = []
    for box in boxes:
        if box.get('kickoff', '') >= before:
            continue
        for player in box.get('players') or []:
            if str(player.get('id')) == athlete and not player.get('dnp'):
                value = (player.get('stats') or {}).get('min')
                if isinstance(value, (int, float)) and value > 0:
                    minutes.append(value)
    return (sum(minutes) / len(minutes), len(minutes)) if minutes else (None, 0)


def candidates(rows, injuries, rotation, boxes, games, now, day):
    """One entry per team tonight: the teammate whose minutes jumped while a rotation player is out."""
    availability = injuries.get('gameAvailability') or {}
    by_team = {}
    for row in rows:
        try:
            kickoff = gates.when(row.get('kickoff'))
        except (TypeError, ValueError):
            continue
        if eastern_date(kickoff) != day or kickoff <= now or row.get('book') not in BOOKS or row.get('stat') not in STATS:
            continue
        if row.get('hold') and str(row['hold']).startswith(HARD_HOLDS):
            continue
        event, team, athlete = str(row.get('eventId')).removeprefix('NBA-'), str(row.get('team')), str(row.get('athleteId'))
        absent = [a for a in (availability.get(event) or {}).get('rows') or []
                  if str(a.get('team')) == team and str(a.get('status', '')).lower() in OUT
                  and str(a.get('athleteId')) in rotation and str(a.get('athleteId')) != athlete]
        if not absent or any(str(a.get('athleteId')) == athlete for a in (availability.get(event) or {}).get('rows') or []):
            continue
        recent = [m for m in (row.get('currentRole') or {}).get('minutes') or [] if isinstance(m, (int, float))][-3:]
        if len(recent) < 3:
            continue
        played = sorted(b['kickoff'] for b in boxes if b.get('kickoff') and any(
            str(p.get('id')) == athlete and not p.get('dnp') for p in b.get('players') or []))
        if len(played) < 3:
            continue
        average, count = season_minutes(boxes, athlete, played[-3])     # the season before his last three
        if average is None or count < MIN_SEASON_GAMES:
            continue
        jump = sum(recent) / 3 - average
        if jump < JUMP:
            continue
        key = (event, team)
        entry = {'event': event, 'team': team, 'athleteId': athlete, 'name': row.get('name'),
                 'absent': [a.get('name') for a in absent], 'minutes': recent, 'season': round(average),
                 'jump': jump, 'stat': row['stat'], 'line': row.get('line'), 'book': row['book'],
                 'nickname': nickname(games, event, team) or row.get('teamAbbr')}
        best = by_team.get(key)
        # One player per team; for him, points first, then the stat order.
        if (best is None or jump > best['jump'] + 1e-9
                or (best['athleteId'] == athlete and STATS.index(row['stat']) < STATS.index(best['stat']))):
            by_team[key] = entry
    return sorted(by_team.values(), key=lambda e: -e['jump'])


def nickname(games, event, team):
    for game in games.values() if isinstance(games, dict) else games:
        if str(game.get('providerId') or game.get('id', '')).removeprefix('NBA-') == event:
            for side in (game.get('teams') or {}).values():
                if str(side.get('id')) == team:
                    return side.get('shortName') or side.get('abbreviation')
    return None


def last_name(name):
    parts = str(name or '').split()
    return ' '.join(parts[1:]) if len(parts) > 1 else str(name or '')


def line_text(entry):
    who = ', '.join(last_name(name) for name in entry['absent'][:2])
    minutes = '-'.join(f'{m:g}' for m in entry['minutes'])
    return (f"{entry['nickname']} w/o {who}: {entry['name']} {minutes} min ({entry['season']} avg)"
            f" · {entry['line']:g} {WORDS[entry['stat']]}")


def text(entries, day):
    from x_post import LIMIT, tweet_length
    head = '🍳 Prep List: who gets more run tonight'
    foot = ['', 'Last 3 games vs season minutes. Not a bet.', '', '21+ only']
    shown = list(entries)
    while len(shown) >= MIN_ROWS:
        body = '\n'.join([head, '', *map(line_text, shown), *foot])
        if tweet_length(body) <= LIMIT:
            return body, shown
        shown = shown[:-1]
    return None, []


def post(log_book, now, rows=None, injuries=None, rotation=None, boxes=None, games=None):
    """Today's Prep List as an X house post, or None."""
    day = eastern_date(now)
    if day < FROM or now < at(day, OPEN):
        return None
    key = f'{PREFIX}{day.isoformat()}'
    if any(e.get('id') == key and not e.get('cancelledAt') and not e.get('deletedAt')
           for e in log_book.get('posts', [])):
        return None
    import nba_capture
    if rows is None:
        import nba_player_props
        rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
    if injuries is None:
        try:
            injuries = json.loads((Path(nba_capture.STORE) / 'injuries-current.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
    if rotation is None:
        import nba_reviewed_props
        rotation = nba_reviewed_props.rotation_players(nba_capture.STORE, now)
    if boxes is None:
        import boxscores
        import nba_roles
        root = Path(__file__).resolve().parents[1] / 'data' / 'sport-box'
        stored = [r for p in root.glob('nba-*.jsonl') for r in boxscores.read_store(p)]
        latest = max((r.get('season') or 0 for r in stored), default=0)
        boxes = [r for r in nba_roles.available_boxes(stored, now) if r.get('season') == latest]
    if games is None:
        try:
            games = {g['id']: g for g in json.loads((Path(nba_capture.STORE) / 'slate.json').read_text()).get('games', [])}
        except (OSError, ValueError, KeyError):
            games = {}
    starts = [gates.when(g['kickoff']) for g in games.values()
              if g.get('kickoff') and eastern_date(gates.when(g['kickoff'])) == day and gates.when(g['kickoff']) > now]
    if not starts:
        return None
    stale = min(at(day, LATEST), min(starts) - timedelta(minutes=30))
    if stale <= now:
        return None
    entries = candidates(rows, injuries, rotation, boxes, games, now, day)
    body, shown = text(entries, day)
    if not body:
        return None
    return {'key': key, 'kind': 'list', 'card': None, 'text': body,
            'due': max(at(day, DUE), now + timedelta(minutes=10)), 'stale': stale,
            'title': 'Prep List', 'label': 'LIST', 'entries': shown}
