"""Job changes: NBA players whose minutes just moved and whose line may not have. The desk looks here first each day.

The owner, Dec 1: "I want smart calculated plays with real reasons not just because they've been hot the last few
games." Dec 2, about the first posts: "yes im here I see the data I see the direction the changes", and then about a
lean we were going to post without playing it: "I think this is a great reason to do a straight but if we arent taking
that bet then why would we post it?"

So these are never posts on their own. A change that holds up takes one of the day's five places and its story is the
play's reason; one we would not bet is not posted. Every number is from stored box scores, the official injury report and
captured main lines. A teammate is only named as the reason when he has missed every game since the change started (the
first version credited Zach Edey for Kris Murray's minutes while Edey was still playing), and a player already on a
straight, ticket or Secret Santa step is left out: one player, one place.

Usage: scripts/prep_list.py   (before ranking the day's NBA plays; read-only)
"""
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import gates
from sports_refresh import eastern_date

FROM = date(2026, 12, 2)         # the nightly NBA list on X ended here
STATS = ('pts', 'reb', 'ast')
WORDS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists'}
BOOKS = ('DraftKings', 'FanDuel')
JUMP = 4.0               # every game since the change is this many minutes above (or below) his earlier average
RUN, LONGEST = 3, 10     # games since the change, and how far back to look for it
NEW = 6                  # older than this many games is his normal job, not news
MIN_SEASON_GAMES = 5     # games before it, for the old average
ROTATION = 15.0          # a teammate who matters averages this many minutes
TOO_FAR = 0.30           # a gap this big against the book means we are missing something
BEFORE = 10              # days back to look for his line from before the change
OUT = ('out', 'doubtful')
HARD_HOLDS = ('Availability: ', 'Availability sources disagree', 'Current roster verification needed',
              'Schedule update needed')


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
    """(games before, games since, 1 for more minutes or -1 for fewer) at the longest run where every game sits JUMP
    minutes to the same side of what came before."""
    for size in range(min(LONGEST, len(games) - MIN_SEASON_GAMES), RUN - 1, -1):
        before, since = games[:-size], games[-size:]
        usual = mean([g[3]['min'] for g in before])
        for way in (1, -1):
            if all((g[3]['min'] - usual) * way >= JUMP for g in since):
                return (before, since, way) if size <= NEW else None
    return None


def teammates(boxes, team, athlete, since, rows):
    """(out because, questionable, coming back, newly out) among rotation teammates, by tonight's official report.

    Only a teammate at his own position who has missed every game since the change is the reason for it. One who has
    been missing lately and is not on the report at all is expected back, which puts a bigger job in doubt. One at his
    position who has been playing and is out tonight puts a smaller job in doubt.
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
    because, maybe, back, newly = [], [], [], []
    for other, log in minutes.items():
        earlier = [m for k, m in log if k < first]
        if len(earlier) < MIN_SEASON_GAMES or mean(earlier) < ROTATION:
            continue
        there = {k for k, _ in log}
        missed[other] = sum(b['kickoff'] not in there for b in window)
        entry = (mean(earlier), names[other])
        if status.get(other) in OUT:
            if groups.get(other) == groups.get(athlete):
                if missed[other] == len(window):
                    because.append(entry)
                elif missed[other] * 2 < len(window):
                    newly.append(entry)
        elif window[-1]['kickoff'] not in there and missed[other] * 2 >= len(window):
            (maybe if status.get(other) else back).append(entry)
    return tuple([n for _, n in sorted(found, reverse=True)] for found in (because, maybe, back, newly))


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


def read(games, since, stat, line, way=1):
    """(his usual rate at the new minutes, a better number to wait for or None), or None when there is no read.

    More minutes is only read as an over and fewer only as an under, and only when what he has done since agrees.
    """
    total = sum(g[3].get(stat) or 0 for g in games)
    expect = total / sum(g[3]['min'] for g in games) * mean([g[3]['min'] for g in since])
    lately = mean([g[3].get(stat) or 0 for g in since])
    if abs(expect - line) > TOO_FAR * line or (lately - line) * way <= 0:
        return None
    if (expect - line) * way >= margin(line):
        return expect, None
    want = math.floor(line) + 0.5 - way
    while want > 0 and (expect - want) * way < margin(want) and abs(want - line) <= 3:
        want -= way
    return (expect, want) if want >= 0.5 and abs(want - line) <= 3 else None


def candidates(rows, injuries, boxes, games, quotes, taken, now, day):
    """Tonight's players whose job changed: the ones worth a play now first, then the biggest change in minutes."""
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
        before, since, way = split
        view = read(log, since, row['stat'], row['line'], way)
        if not view:
            continue
        because, could, back, newly = teammates(boxes, team, athlete, since, report)
        if back if way > 0 else newly:
            continue
        then = line_then(quotes, athlete, row['stat'], row['book'], since, row['kickoff'])
        entry = {'event': event, 'team': team, 'athleteId': athlete, 'name': row.get('name'), 'stat': row['stat'],
                 'line': row['line'], 'book': row['book'], 'side': 'over' if way > 0 else 'under',
                 'price': row.get('over' if way > 0 else 'under'), 'nickname': nickname(games, event, team) or row.get('teamAbbr'),
                 'old': round(mean([g[3]['min'] for g in before])), 'new': round(mean([g[3]['min'] for g in since])),
                 'run': len(since), 'starts': all(g[2] for g in since),
                 'values': [g[3].get(row['stat']) or 0 for g in since], 'minutes': [round(g[3]['min']) for g in since],
                 'because': because if way > 0 else [], 'could': could if way > 0 else [], 'then': then, 'want': view[1],
                 'jump': abs(mean([g[3]['min'] for g in since]) - mean([g[3]['min'] for g in before]))}
        rank = (entry['want'] is None, -STATS.index(entry['stat']), entry['book'] == 'DraftKings')
        best = found.get(athlete)
        if best is None or rank > best[0]:
            found[athlete] = (rank, entry)
    return sorted((e for _, e in found.values()), key=lambda e: (e['want'] is not None, bool(e['could']), -e['jump']))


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


def why(e):
    """The play's reason as a person would say it: what changed, who is out if that is why, and what the number did."""
    last = last_name(e['name'])
    lead = f"{e['because'][0]}'s out and {last}" if e['because'] else last
    new, old = e['line'], (e['then'] or (None, None))[1]
    if old is None:
        number = f"The number's {new:g}."
    elif old == new:
        number = f"His number's still {new:g}."
    else:
        number = f"His number's only gone from {old:g} to {new:g}."
    return f"{lead} went from {e['old']} minutes a night to {e['new']}. {number}"


def describe(e):
    price = f" ({e['price']:+d} {e['book']})" if isinstance(e.get('price'), int) else f" ({e['book']})"
    take = f"{e['side']} {e['line']:g} {WORDS[e['stat']]}"
    out = [f"{e['name']} ({e['nickname']}) {take}{price}" if e['want'] is None else
           f"{e['name']} ({e['nickname']}): the book caught up at {e['line']:g}; {e['side']} {e['want']:g} {WORDS[e['stat']]} is the number to wait for",
           f"  minutes {e['old']} a night before, then {', '.join(map(str, e['minutes']))}"
           f"{' (starting)' if e['starts'] else ''}; {WORDS[e['stat']]} in those: {', '.join(f'{v:g}' for v in e['values'])}"]
    if e['because']:
        out.append(f"  out since it started: {', '.join(e['because'])}")
    if e['could']:
        out.append(f"  only if {' and '.join(e['could'])} sits again (questionable)")
    if e['then']:
        out.append(f"  line before it changed: {e['then'][1]:g} on {e['then'][0]:%b} {e['then'][0].day}")
    if e['want'] is None:
        out.append(f'  why: "{why(e)}"')
    return '\n'.join(out)


def taken_players(now):
    """(event, athlete) already on a straight, ticket or Secret Santa step: one player, one place."""
    import release_queue
    import run
    import secret_santa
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
    for entry in secret_santa.standing(santa):
        for leg in entry.get('legs') or [entry]:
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


def leads(now, rows=None, injuries=None, boxes=None, games=None, quotes=None, taken=None):
    """Tonight's job changes from the stored evidence."""
    import nba_capture
    day = eastern_date(now)
    read_json = lambda name: json.loads((Path(nba_capture.STORE) / name).read_text(encoding='utf-8'))
    if games is None:
        games = {g['id']: g for g in read_json('slate.json').get('games', [])}
    if injuries is None:
        injuries = read_json('injuries-current.json')
    if rows is None:
        import nba_player_props
        rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
    if boxes is None:
        import boxscores
        import nba_roles
        root = Path(__file__).resolve().parents[1] / 'data' / 'sport-box'
        stored = [r for p in root.glob('nba-*.jsonl') for r in boxscores.read_store(p)]
        newest = max((r.get('season') or 0 for r in stored), default=0)
        boxes = [r for r in nba_roles.available_boxes(stored, now) if r.get('season') == newest]
    return candidates(rows, injuries, boxes, games, stored_quotes(day) if quotes is None else quotes,
                      taken_players(now) if taken is None else taken, now, day)


if __name__ == '__main__':
    found = leads(datetime.now(timezone.utc))
    ready = [e for e in found if e['want'] is None]
    print(f"Job changes the line may not have caught ({len(ready)}). Check each with pick_check.py, then rank it with the rest.")
    print("If you would not bet it, it is not a post.\n")
    print('\n\n'.join(describe(e) for e in ready) or 'None tonight.')
    waiting = [e for e in found if e['want'] is not None]
    if waiting:
        print('\nChanged, but priced already:\n')
        print('\n'.join(describe(e).split('\n')[0] for e in waiting[:6]))
