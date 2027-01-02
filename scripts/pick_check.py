"""Everything worth knowing about one NBA, NFL or CFB player before a play or a ticket leg (owner, Nov 30). Read-only.

The owner caught a history-only under (Kel'el Ware: 8 of 10 under, but his starting center was out and his
last game ran 31 minutes and 30 points). Run this before every NBA play or leg and answer what it shows in the
role sentence: the minutes trend, who is out on both teams, how the line moved today and the recent games.

Usage: scripts/pick_check.py "Kel'el Ware"   (or an ESPN athlete id; football players use football_pick_check.py)
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import book_compare
import gates
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
STATS = ('pts', 'reb', 'ast', 'fg3m', 'pra')
BOOKS = ('DraftKings', 'FanDuel')
GONE = ('Out', 'Doubtful', 'Suspended')


def game_log(athlete, now, boxes=None):
    """{stat: [values, oldest first]} from this season's stored box scores.

    Read straight from the finals, never from the projection row: a held projection (an injury report not filed
    yet) used to hide the games too, and a leg was picked without them (Tyrese Maxey 25+ points, Dec 2).
    """
    import boxscores
    import nba_player_props
    if boxes is None:
        boxes = [r for path in (ROOT / 'data/sport-box').glob('nba-*.jsonl') for r in boxscores.read_store(path)]
    games = sorted(nba_player_props.history(boxes, str(athlete), now), key=lambda g: g['date'])
    season = max((g['season'] for g in games), default=None)
    games = [g for g in games if g['season'] == season and g['stats'].get('min')]
    return {stat: [g['stats'][stat] for g in games if isinstance(g['stats'].get(stat), (int, float))]
            for stat in (*STATS, 'min')}


def cleared(values, line):
    """How often he went over: 'over 4 of 10, 13 of 23 season'."""
    over = lambda sample: f'{sum(v > line for v in sample)} of {len(sample)}'
    return f'over {over(values[-10:])}, {over(values)} season' if values else 'no games stored this season'


def cushion(values, line):
    """An over line as a share of his season average: 'line is 72% of his average'.

    Dec 3 study of 3,942 thresholds a player had cleared in at least 85% of his season (two seasons of box scores):
    the next game cleared 90% when the line was under 60% of his average, 83% at 60-70%, and 76% at 70% or more.
    The hit rates going in looked the same (89-91%), so the streak cannot tell them apart and this can.
    """
    average = sum(values) / len(values) if values else 0
    return f'line is {round(100 * (line + .5) / average)}% of his average' if average else 'no average yet'


def needs(odds):
    return round(100 * (-odds / (100 - odds) if odds < 0 else 100 / (100 + odds)))


def check(who, now=None):
    import nba_capture
    import nba_player_props
    import nba_reviewed_props
    now = now or datetime.now(timezone.utc)
    board = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
    rows = [r for r in board if who in (str(r.get('athleteId')), r.get('name'))]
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
               else 'opponent', 'rotation': str(a.get('athleteId')) in rotation, 'id': str(a.get('athleteId'))}
              for a in game.get('rows') or []]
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
    log = game_log(first['athleteId'], now)
    lines = []
    for r in sorted(rows, key=lambda r: (STATS.index(r['stat']) if r['stat'] in STATS else 9, r['book'])):
        if r['stat'] not in STATS:
            continue
        open_ = opening.get((r['stat'], r['book'])) or {}
        lines.append({'stat': r['stat'], 'book': r['book'], 'line': r.get('line'), 'over': r.get('over'),
                      'under': r.get('under'), 'openedAt': open_.get('line'),
                      'last10': log[r['stat']][-10:], 'cleared': cleared(log[r['stat']], r['line']),
                      'hold': r.get('hold'), 'readAt': r.get('sourceAt')})
    fresh = [l for l in lines if l['readAt'] and book_compare.fresh(l, now)]
    compared = {stat: book_compare.warnings([l for l in fresh if l['stat'] == stat], stat) for stat in STATS}
    ladders = nba_player_props.alternates(nba_capture.STORE, now)
    alternates = []
    for stat in nba_player_props.ALT_STATS:
        for book in BOOKS:
            rungs = ladders.get((event, str(first['athleteId']), stat, book)) or []
            if rungs:
                alternates.append({'stat': stat, 'book': book, 'readAt': rungs[0]['retrievedAt'],
                                   'rungs': [(r['line'], int(r['odds'])) for r in rungs]})
    role = first.get('currentRole') or {}
    other = next((r for r in board if r['eventId'] == first['eventId'] and str(r.get('team')) != team), {})
    return {'player': first.get('name'), 'team': first.get('teamAbbr'), 'event': event,
            'tip': first.get('kickoff'), 'minutes': role.get('minutes'), 'starts': role.get('starts'),
            'medianMinutes': role.get('medianMinutes'), 'absent': absent, 'lines': lines, 'bookWarnings': compared,
            'alternates': alternates, 'games': log,
            'reasons': reasons(str(first['athleteId']), other, lines, absent, now)}


def reasons(athlete, other, lines, absent, now, boxes=None):
    """{stat: the facts a play can say}, for every market he has tonight."""
    import boxscores
    import prop_spots
    import why_facts
    if not other.get('team'):
        return {}
    if boxes is None:
        boxes = [r for path in (ROOT / 'data/sport-box').glob('nba-*.jsonl') for r in boxscores.read_store(path)]
    games = why_facts.finals(boxes, now)
    out = [a for a in absent if a['team'] == 'his team' and a['rotation'] and a['status'] in GONE]
    found = {l['stat']: why_facts.lines(games, athlete, other['team'], l['stat'], l['line'], other.get('teamAbbr'), out, 5)
             for l in reversed(lines)}
    spot = prop_spots.rebound_spot(games, athlete, other['team'])
    if spot and 'reb' in found:
        found['reb'].append(f"REBOUND SPOT: the {spot['side']} has paid this season when the opponent ranks "
                            f"{why_facts.ordinal(spot['rank'])} of {spot['of']} in rebounds given to {spot['group']}. "
                            "The other side lost money.")
    return found


STINGIEST = 8          # rulebook: no over into one of the 8 stingiest defenses for that stat (25th to 32nd most)
_FINALS = {}


def league_finals(league, now, root=ROOT):
    """This season's finals before now, in the shape why_facts reads; the same stores the printed checks use."""
    import boxscores
    import why_facts
    league = str(league or '').upper()
    root = Path(root)
    if league == 'NBA':
        paths = sorted((root / 'data/sport-box').glob('nba-*.jsonl'))
    elif league in ('NFL', 'CFB'):
        season = now.year if now.month > 2 else now.year - 1
        paths = [root / 'data/boxscores' / f'{league.lower()}-{season}.jsonl']
    else:
        return []
    key = (league, tuple((str(p), p.stat().st_mtime_ns) for p in paths if p.is_file()))
    if key not in _FINALS:
        if len(_FINALS) > 8:
            _FINALS.clear()
        _FINALS[key] = why_facts.finals([row for p in paths if p.is_file() for row in boxscores.read_store(p)])
    cut = now.strftime('%Y-%m-%dT%H:%MZ')
    return [game for game in _FINALS[key] if game['kickoff'] < cut]


def stingy_defense(league, opponent, stat, now, root=ROOT, games=None):
    """why_facts.allowed for the opponent when it is among the 8 stingiest for this stat, else None.

    None too when the ranking cannot be read (no stored finals, an unranked team or too few ranked teams); the
    caller does not block on a missing ranking.
    """
    import why_facts
    if not opponent or not stat:
        return None
    try:
        games = league_finals(league, now, root) if games is None else games
        given = why_facts.allowed(games, str(opponent), stat)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not given or given['of'] < 2 * STINGIEST:
        return None
    return given if given['rank'] > given['of'] - STINGIEST else None


def stingy_over_refusal(league, opponent, stat, direction, now, root=ROOT, games=None, label='An over', reason=None):
    """A player over into one of the 8 stingiest defenses for that stat needs a written reason. Unders pass.

    Owner, Dec 16: a warning that needs a reason, not a hard stop. With a non-empty ``reason`` (``stingyReason`` in
    the spec: the cause the over still clears, like who is out) the play passes and the caller records the reason;
    without one this returns the refusal, which says to add it.
    """
    if direction != 'over':
        return None
    given = stingy_defense(league, opponent, stat, now, root, games)
    if not given:
        return None
    if isinstance(reason, str) and reason.strip():
        return None
    import why_facts
    return (f"{label} into a stingy defense: the opponent gives up {why_facts.number(given['average'])} "
            f"{why_facts.NAMES.get(stat, stat)} a game, {why_facts.ordinal(given['rank'])} most of {given['of']} "
            f"(one of the {STINGIEST} stingiest). Add \"stingyReason\" to the spec with the cause the over still "
            "clears (who is out, a new role), or pick another play")


def opponent_of(game, team):
    """The other team's id in this game for a player's team id, or None when his team is not in it."""
    sides = [str(((game or {}).get(side) or {}).get('id') or '') for side in ('home', 'away')]
    team = str(team or '')
    if not team or team not in sides:
        return None
    other = sides[1 - sides.index(team)]
    return other or None


def hot_scorer(line):
    """Points only: last five 15% or more above the book's number (work/studies/nba_pts_under.py, Dec 4)."""
    five = [v for v in (line.get('last10') or [])[-5:] if isinstance(v, (int, float))]
    return line.get('stat') == 'pts' and len(five) == 5 and bool(line.get('line')) and sum(five) / 5 >= 1.15 * line['line']


UNFILED = 'Official team report not submitted'
UNFILED_WORDS = 'team not filed yet; not a hold unless the case depends on an unresolved teammate'


def hold_words(hold):
    """How a board hold reads here. A team that has not filed its report yet holds nobody by itself (owner, Dec 16):
    only the player's own listing does, or a case that leans on a teammate whose status is still open."""
    return UNFILED_WORDS if str(hold).startswith(UNFILED) else f'hold: {hold}'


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
        out.append(f"  {l['stat']} {l['book']}: {l['line']:g}{moved} o{l['over']} u{l['under']} · last 10 {l['last10']} · {l['cleared']}"
                   + (f" · {hold_words(l['hold'])}" if l['hold'] else '')
                   + (f" · read {book_compare.clock(l['readAt'])}" if l.get('readAt') else ''))
        if hot_scorer(l):
            out.append(f'    HOT SCORER: his last five average {sum(l["last10"][-5:]) / 5:g} against {l["line"]:g}. This season the '
                       'under won 55% of 860 spots like this (61% at 18+ points) and the over lost 16% at real prices. '
                       'Take the under, or name what changed for an over.')
    out += [f'  {stat}: {words}' for stat in STATS for words in (report.get('bookWarnings') or {}).get(stat) or []]
    if any((report.get('reasons') or {}).values()):
        out.append('REAL REASONS, from the box scores (a straight needs one of these or real news, not a count of overs):')
        out += [f'  {stat}: {fact.strip()}' for stat in STATS for fact in (report['reasons'].get(stat) or [])]
    for book in BOOKS:
        ladders = [a for a in report.get('alternates') or [] if a.get('book', 'DraftKings') == book]
        if ladders:
            out.append(f'{book} alternate overs (use the line in a ticket leg):')
            for a in ladders:
                read = gates.when(a['readAt']).astimezone(gates.EASTERN)
                played = (report.get('games') or {}).get(a['stat'])
                out.append(f"  {a['stat']}: " + ' · '.join(
                    f'o{line:g} {odds:+d}' + (f' (needs {needs(odds)}%: {cleared(played, line)}, {cushion(played, line)})' if played else '')
                    for line, odds in a['rungs'])
                           + f" (read {read:%-I:%M %p} ET)")
        elif book == 'FanDuel':
            out.append(f"FanDuel alternate overs: none stored yet; scripts/nba_alt_shop.py --events {report.get('event')} reads them")
        else:
            out.append(f'{book} alternate overs: none stored for this game yet')
    out.append('A ticket with "book": "best" takes whichever book pays more for the whole ticket.')
    out.append('Answer in the role sentence: the minutes trend, who is out and how the line moved.')
    out.append('Ticket leg: if he cleared the line less often than the price needs, name what changed in his role or '
               'pick another leg. A streak alone is not a reason either.')
    out.append('Safe legs: look for a line under 60% of his average. Those cleared 90% of the time next game, and lines '
               'at 70% or more cleared 76%, even when both had hit about nine in ten before.')
    return '\n'.join(out)


if __name__ == '__main__':
    who = sys.argv[1] if len(sys.argv) > 1 else ''
    found = check(who) if who else None
    if found:
        print(text(found))
    else:
        import football_pick_check
        football = football_pick_check.check(who, played=football_pick_check.played_events) if who else None
        print(football_pick_check.text(football) if football else 'No current NBA, NFL or CFB line for that player')
