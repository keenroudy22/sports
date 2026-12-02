"""Prep List: one NBA player whose job just changed, told as a story with a read (owner, Dec 1 and 2).

The owner, Dec 1: "I want smart calculated plays with real reasons not just because they've been hot the last few
games." Dec 2, about the first version: "I dont love the 'not a bet' like lets be more reasoning based and show true
value in them ... yes im here I see the data I see the direction the changes."

So each post takes one player and says what changed, who is out if that is really why, what he has done with the
minutes, where his line was and where it is now, and what Kook'n makes of it: lean over, or the book caught up and here
is the number worth waiting for. Every number is from stored box scores, the official injury report and captured main
lines. A teammate is only named as the reason when he has missed every game since the change started. (The first
version credited Zach Edey for Kris Murray's minutes while Edey was still playing.) A read is a lean, never a play on
the record, and it never touches a player already on a straight, ticket or Secret Santa step.
"""
import json
import math
from datetime import date, timedelta
from pathlib import Path

import gates
from sports_refresh import eastern_date

FROM = date(2026, 12, 2)
PREFIX = 'prep:NBA:'
# (suffix, opens, due, latest) Eastern. The second one only goes out with a lean, about a different player.
SLOTS = (('', (10, 0), (12, 0), (16, 0)), (':2', (14, 30), (16, 30), (18, 0)))
STATS = ('pts', 'reb', 'ast')
WORDS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists'}
BOOKS = ('DraftKings', 'FanDuel')
JUMP = 4.0               # every game since the change is this many minutes above his earlier average
RUN, LONGEST = 3, 10     # games since the change, and how far back to look for it
NEW = 6                  # older than this many games is his normal job, not news
MIN_SEASON_GAMES = 5     # games before it, for the old average
ROTATION = 15.0          # a teammate who matters averages this many minutes
TOO_FAR = 0.30           # a gap this big against the book means we are missing something
BEFORE = 10              # days back to look for his line from before the change
OUT = ('out', 'doubtful')
HARD_HOLDS = ('Availability: ', 'Availability sources disagree', 'Current roster verification needed',
              'Schedule update needed')
COUNT = {3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten'}


def at(day, hm):
    from every_game import at as every_at
    return every_at(day, hm)


def played(boxes, athlete):
    """His games so far this season in order: [(kickoff, team, starter, stats)]."""
    out = []
    for box in boxes:
        for player in box.get('players') or []:
            stats = player.get('stats') or {}
            if str(player.get('id')) == athlete and not player.get('dnp') and (stats.get('min') or 0) > 0:
                out.append((box['kickoff'], str(player.get('team')), bool(player.get('starter')), stats))
    return sorted(out, key=lambda g: g[0])


def mean(values):
    return sum(values) / len(values)


def change(games):
    """(games before, games since) at the longest run where every game sits JUMP minutes above what came before."""
    for size in range(min(LONGEST, len(games) - MIN_SEASON_GAMES), RUN - 1, -1):
        before, since = games[:-size], games[-size:]
        usual = mean([g[3]['min'] for g in before])
        if all(g[3]['min'] >= usual + JUMP for g in since):
            return (before, since) if size <= NEW else None
    return None


def teammates(boxes, team, athlete, since, rows):
    """(out because, questionable, coming back) among rotation teammates, by tonight's official report.

    Only a teammate at his own position who has missed every game since the change is the reason for it. One who has
    been missing lately and is not on the report at all is expected back, which puts the new job in doubt.
    """
    first = since[0][0]
    names, minutes, groups, missed = {}, {}, {}, {}
    ours = [b for b in boxes if team in (b.get('teams') or {}) or any(str(p.get('team')) == team for p in b.get('players') or [])]
    window = [b for b in ours if b['kickoff'] >= first]
    for box in ours:
        for player in box.get('players') or []:
            if str(player.get('team')) != team:
                continue
            groups[str(player.get('id'))] = player.get('group')
            if str(player.get('id')) == athlete:
                continue
            mins = (player.get('stats') or {}).get('min') or 0
            if not player.get('dnp') and mins > 0:
                names[str(player['id'])] = player.get('name')
                minutes.setdefault(str(player['id']), []).append((box['kickoff'], mins))
    status = {str(r.get('athleteId')): str(r.get('status', '')).lower() for r in rows if str(r.get('team')) == team}
    because, maybe, back = [], [], []
    for other, log in minutes.items():
        earlier = [m for k, m in log if k < first]
        if len(earlier) < MIN_SEASON_GAMES or mean(earlier) < ROTATION:
            continue
        there = {k for k, _ in log}
        missed[other] = sum(b['kickoff'] not in there for b in window)
        entry = (mean(earlier), names[other])
        if status.get(other) in OUT:
            if missed[other] == len(window) and groups.get(other) == groups.get(athlete):
                because.append(entry)
        elif window[-1]['kickoff'] not in there and missed[other] * 2 >= len(window):
            (maybe if status.get(other) else back).append(entry)
    return tuple([n for _, n in sorted(found, reverse=True)] for found in (because, maybe, back))


def line_then(quotes, athlete, stat, book, since, kickoff):
    """(date, line) his main line closed at before the change, or at the first game of it, or None."""
    closes, first = {}, since[0][0][:16]
    floor = (gates.when(since[0][0]) - timedelta(days=BEFORE)).isoformat()[:16]
    for q in quotes:
        when = str(q.get('kickoff'))[:16]
        if (str(q.get('athleteId')) == athlete and q.get('stat') == stat and q.get('book') == book
                and floor <= when < str(kickoff)[:16] and str(q.get('retrievedAt')) < str(q.get('kickoff'))
                and (when not in closes or q['retrievedAt'] > closes[when]['retrievedAt'])):
            closes[when] = q
    earlier = [k for k in closes if k < first]
    if not closes:
        return None
    key = max(earlier) if earlier else min(closes)
    return eastern_date(gates.when(closes[key]['kickoff'])), closes[key]['line']


def margin(line):
    return max(0.5, 0.07 * line)


def read(games, since, stat, line):
    """('over', None), ('wait', better number) or None: his season rate at the new minutes against tonight's line."""
    total = sum(g[3].get(stat) or 0 for g in games)
    expect = total / sum(g[3]['min'] for g in games) * mean([g[3]['min'] for g in since])
    lately = mean([g[3].get(stat) or 0 for g in since])
    if expect - line > TOO_FAR * line:
        return None
    if expect - line >= margin(line) and lately > line:
        return 'over', None, expect
    if lately <= line:
        return None
    want = math.floor(line) - 0.5
    while want > 0 and expect - want < margin(want):
        want -= 1
    return ('wait', want, expect) if want >= max(0.5, line - 3) else None


def candidates(rows, injuries, boxes, games, quotes, taken, now, day):
    """Tonight's players whose job changed, leans first, then the biggest change in minutes."""
    availability = injuries.get('gameAvailability') or {}
    found = {}
    for row in rows:
        try:
            kickoff = gates.when(row.get('kickoff'))
        except (TypeError, ValueError):
            continue
        if eastern_date(kickoff) != day or kickoff <= now or row.get('book') not in BOOKS or row.get('stat') not in STATS:
            continue
        if not isinstance(row.get('line'), (int, float)) or str(row.get('hold') or '').startswith(HARD_HOLDS):
            continue
        event, team, athlete = str(row.get('eventId')).removeprefix('NBA-'), str(row.get('team')), str(row.get('athleteId'))
        report = (availability.get(event) or {}).get('rows') or []
        if (event, athlete) in taken or any(str(a.get('athleteId')) == athlete for a in report):
            continue
        log = played(boxes, athlete)
        split = change(log)
        if not split or any(g[1] != team for g in split[1]):
            continue
        before, since = split
        view = read(log, since, row['stat'], row['line'])
        if not view:
            continue
        because, could, back = teammates(boxes, team, athlete, since, report)
        if back:
            continue
        then = line_then(quotes, athlete, row['stat'], row['book'], since, row['kickoff'])
        entry = {'event': event, 'team': team, 'athleteId': athlete, 'name': row.get('name'), 'stat': row['stat'],
                 'line': row['line'], 'book': row['book'], 'price': row.get('over'), 'nickname': nickname(games, event, team) or row.get('teamAbbr'),
                 'old': round(mean([g[3]['min'] for g in before])), 'new': round(mean([g[3]['min'] for g in since])),
                 'run': len(since), 'starts': all(g[2] for g in since),
                 'values': [g[3].get(row['stat']) or 0 for g in since], 'because': because, 'could': could,
                 'then': then, 'read': view[0], 'want': view[1], 'room': (view[2] - row['line']) / row['line'],
                 'jump': mean([g[3]['min'] for g in since]) - mean([g[3]['min'] for g in before])}
        rank = (entry['read'] == 'over', -STATS.index(entry['stat']), entry['book'] == 'DraftKings')
        best = found.get(athlete)
        if best is None or rank > best[0]:
            found[athlete] = (rank, entry)
    return sorted((e for _, e in found.values()), key=lambda e: (e['read'] != 'over', bool(e['could']), -e['jump']))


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


def joined(names):
    return names[0] if len(names) == 1 else f'{names[0]} and {names[1]}'


def ago(then, day):
    days = (day - then).days
    return f'on {then:%A}' if days < 7 else 'a week ago' if days == 7 else f'on {then:%b} {then.day}'


def paragraphs(e, day):
    """The post in order: the change, the reason and results, the line, the read. Shorter versions come after."""
    team, word = e['nickname'], WORDS[e['stat']]
    hook = f"{e['name']} went from {e['old']} minutes a night to {e['new']} 🍳"
    count = COUNT[e['run']]
    role = (f'The {team} have started him {count} straight' if e['starts']
            else f"He's held it {count} straight for the {team}")
    values = e['values'][-5:]
    results = (f"{word.capitalize()} in those: " if len(values) == len(e['values']) else f'{word.capitalize()} in his last five: ') \
        + ', '.join(f'{v:g}' for v in values) + '.'
    why = []
    if e['because']:
        for names in (e['because'][:2], [last_name(n) for n in e['because'][:2]]):
            verb = 'is' if len(names) == 1 else 'are'
            why.append(f'{joined(names)} {verb} out. {role}. {results}')
    why += [f'{role}. {results}', results]
    if e['then'] and e['then'][1] != e['line']:
        line = f"His line was {e['then'][1]:g} {ago(e['then'][0], day)}. Tonight it's {e['line']:g}"
    elif e['then']:
        line = f"His line was {e['line']:g} {ago(e['then'][0], day)}. It's still {e['line']:g}"
    else:
        line = f"Tonight's line is {e['line']:g} {word}"
    price = f", {e['price']:+d} at {e['book']}." if isinstance(e.get('price'), int) else '.'
    lines = [line + price, line + '.']
    moved = bool(e['then'] and e['line'] > e['then'][1])
    if e['read'] == 'over' and e['could']:
        sits = last_name(e['could'][0])
        take = [f"If {sits} sits again, I lean over. If he's back, I'm off it."]
    elif e['read'] == 'over':
        take = (["The number's chasing him and I don't think it's caught up. I lean over.", "It's still short. I lean over."]
                if moved else ["The minutes moved and the number didn't. I lean over.", "More minutes, same number. I lean over."])
    else:
        take = ([f"The book caught up. I'd want {e['want']:g} before I took the over."] if moved
                else [f"That's about right for these minutes. I'd want {e['want']:g} before I took the over."])
    return hook, why, lines, take


def text(entry, day):
    """The caption, the fullest version that fits, or None."""
    from x_post import LIMIT, tweet_length
    hook, whys, lines, takes = paragraphs(entry, day)
    for why in whys:
        for line in lines:
            for take in takes:
                body = '\n\n'.join((hook, why, line, take, '21+ only'))
                if tweet_length(body) <= LIMIT:
                    return body
    return None


def taken_players(now):
    """(event, athlete) already on a straight, ticket or Secret Santa step: one player, one place."""
    import release_queue
    import run
    import stored_ticket
    ctx = gates.Stores().as_of(now)
    release_queue.merge_context(ctx, run.CONF)
    out = set()
    for row in {**getattr(ctx, 'risk_external', {}), **getattr(ctx, 'first', {})}.values():
        if isinstance(row, dict):
            out |= {(game.rsplit('-', 1)[-1], athlete) for game, athlete in stored_ticket.exposures(row)}
    try:
        santa = json.loads(stored_ticket.SANTA.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        santa = []
    for entry in santa:
        for leg in (entry.get('legs') or [entry]) if isinstance(entry, dict) else []:
            if isinstance(leg, dict):
                out.add((str(leg.get('eventId')), str(leg.get('athleteId'))))
    return out


def stored_quotes(day, days=21):
    """Captured main lines from the last three weeks."""
    import nba_capture
    out = []
    for path in sorted((Path(nba_capture.STORE) / 'player-quotes').glob('nba-*-*-*-*.jsonl')):
        try:
            stamp = date.fromisoformat(path.stem[-10:])
        except ValueError:
            continue
        if stamp >= day - timedelta(days=days):
            out += [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    return out


def post(log_book, now, rows=None, injuries=None, boxes=None, games=None, quotes=None, taken=None):
    """The next Prep List due today as an X house post, or None."""
    day = eastern_date(now)
    if day < FROM:
        return None
    live = {e.get('id'): e for e in log_book.get('posts', []) if not e.get('cancelledAt') and not e.get('deletedAt')}
    key = f'{PREFIX}{day.isoformat()}'
    slot = next((s for s in SLOTS if key + s[0] not in live and at(day, s[1]) <= now < at(day, s[3])), None)
    if not slot:
        return None
    suffix, _, due, latest = slot
    import nba_capture
    if games is None:
        try:
            games = {g['id']: g for g in json.loads((Path(nba_capture.STORE) / 'slate.json').read_text()).get('games', [])}
        except (OSError, ValueError, KeyError):
            games = {}
    starts = [gates.when(g['kickoff']) for g in games.values()
              if g.get('kickoff') and eastern_date(gates.when(g['kickoff'])) == day and gates.when(g['kickoff']) > now]
    if not starts:
        return None
    stale = min(at(day, latest), min(starts) - timedelta(minutes=30))
    if stale <= now:
        return None
    if rows is None:
        import nba_player_props
        rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
    if injuries is None:
        try:
            injuries = json.loads((Path(nba_capture.STORE) / 'injuries-current.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
    if boxes is None:
        import boxscores
        import nba_roles
        root = Path(__file__).resolve().parents[1] / 'data' / 'sport-box'
        stored = [r for p in root.glob('nba-*.jsonl') for r in boxscores.read_store(p)]
        newest = max((r.get('season') or 0 for r in stored), default=0)
        boxes = [r for r in nba_roles.available_boxes(stored, now) if r.get('season') == newest]
    if quotes is None:
        quotes = stored_quotes(day)
    if taken is None:
        taken = taken_players(now)
    told = ' '.join(str(e.get('queuedText')) for k, e in live.items() if str(k).startswith(key))
    for entry in candidates(rows, injuries, boxes, games, quotes, taken, now, day):
        if f"{entry['name']} went from" in told or (suffix and entry['read'] != 'over'):
            continue
        body = text(entry, day)
        if body:
            return {'key': key + suffix, 'kind': 'list', 'card': None, 'text': body,
                    'due': max(at(day, due), now + timedelta(minutes=10)), 'stale': stale,
                    'title': 'Prep List', 'label': 'LIST', 'entries': [entry]}
    return None
