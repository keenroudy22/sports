"""One NFL or CFB player's real games beside every stored price for today's game. Read-only.

scripts/pick_check.py opens this when the name is a football player. It exists because of Dec 3: Kyren Williams 25+
rushing yards looked safe at 42% of his average, but he had 12 of his backfield's last 44 carries, and Travis Kelce over
4.5 catches had cleared in 3 of 11 games. Both were in the box scores before kickoff.

What the stored prices say (44,576 real DraftKings and FanDuel prices, September to December 2026):
  - low player overs lost 6 to 12% a leg whatever the streak, and lines at 85% or more of the average lost the most;
  - a back with under 35% of his team's carries over two games returned -17% on low rushing lines;
  - favorites' moneylines lost 0.5% (NFL) and 2.8% (college), so a ticket starts with teams.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import boxscores
import gates
import why_facts
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
STATS = {'passYds': 'passing yards', 'rushYds': 'rushing yards', 'car': 'carries', 'rec': 'catches',
         'recYds': 'receiving yards', 'cmp': 'completions', 'att': 'pass attempts'}
BOOKS = {'draftkings': 'DraftKings', 'fanduel': 'FanDuel'}
SHARE_FLOOR = 35      # percent of the backs' carries over two games; below it a rushing over is a bad price
CLOSE = 85            # percent of his average; a line this close is a coin flip at a favorite's price
SHOWN = (-900, 200)   # alternate prices worth printing


def plain(name):
    return re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', str(name or '').lower()))


def needs(odds):
    return 100 * (-odds / (100 - odds) if odds < 0 else 100 / (100 + odds))


def finals(league, season, root=ROOT):
    path = Path(root) / 'data/boxscores' / f'{league}-{season}.jsonl'
    latest = {row['eventId']: row for row in boxscores.read_store(path)} if path.exists() else {}
    return sorted(latest.values(), key=lambda row: row['kickoff'])


def season_of(now):
    return now.year if now.month > 2 else now.year - 1


def played_events(league, athlete, season):
    """ESPN's list of the games he appeared in, by event id; None when it cannot be read.

    The box score leaves out a receiver nobody threw to, so Devaughn Vele's zero on Dec 20 looked like a game he never
    played and 12 of 14 read as 12 of 13 (Dec 27)."""
    sport = 'nfl' if league == 'nfl' else 'college-football'
    try:
        found = boxscores.fetch_json('https://site.api.espn.com/apis/common/v3/sports/football/'
                                     f'{sport}/athletes/{athlete}/gamelog?season={season}', attempts=1)
        events = {str(event['eventId']) for kind in found['seasonTypes'] for group in kind['categories']
                  for event in group.get('events') or []
                  if not event.get('didNotPlay') and not event.get('didNotDress')}
        return events or None   # he has box lines, so an empty answer is a failed one
    except Exception:   # any bad answer means "not checked", which text() says out loud
        return None


def log(games, who, played=()):
    """His games this season, oldest first: the box line, the opponent and his share of the backs' carries.

    `played` holds event ids he appeared in; one with no box line of his own counts as a game of zeros."""
    out = []
    his = [p for g in games for p in g['players'] if str(p.get('id')) == who] if played else []
    for game in games:
        # A number is an ID. Letters only: a player the box score left unnamed must not answer to every number.
        me = next((p for p in game['players'] if str(p.get('id')) == who
                   or (plain(who) and plain(p.get('name')) == plain(who))), None)
        blank = me is None and str(game['eventId']) in played
        if blank:
            # The side he was on: a team he has a box line for this season. Neither or both (a trade) means no guess.
            teams = {str(side['id']) for side in (game['home'], game['away'])}
            mine = {str(p.get('team')): p for p in his if str(p.get('team')) in teams}
            if len(mine) != 1:
                continue
            known = next(iter(mine.values()))
            me = {'id': known.get('id'), 'name': known.get('name'), 'team': known.get('team')}
        if me is None:
            continue
        sides = [game['home'], game['away']]
        other = next((side for side in sides if str(side['id']) != str(me.get('team'))), {})
        backs = sum(p.get('car') or 0 for p in game['players']
                    if str(p.get('team')) == str(me.get('team')) and (p.get('att') or 0) < 5)
        out.append({'kickoff': game['kickoff'], 'against': other.get('abbreviation'), 'againstId': str(other.get('id')),
                    'stats': me, 'id': str(me.get('id')), 'name': me.get('name'), 'team': str(me.get('team')),
                    'backCarries': backs, 'blank': blank})
    return out


def prices(league, season, name, now, root=ROOT):
    """The last stored price of every rung for his next game, at both books."""
    latest = None
    for path in boxscores.parts(Path(root) / 'data/prop-odds', f'{league}-{season}'):
        for text in path.read_text(encoding='utf-8').splitlines():
            if not text.strip():
                continue
            row = json.loads(text)
            if gates.when(row['kickoff']) <= now:
                continue
            mine = any(plain(player) == plain(name) for book in BOOKS
                       for players in ((row['books'].get(book) or {}).get('markets') or {}).values() for player in players)
            if mine and (latest is None or (row['kickoff'], latest['retrievedAt']) <= (latest['kickoff'], row['retrievedAt'])):
                latest = row
    rungs = []
    for book, title in BOOKS.items():
        markets = ((latest or {}).get('books', {}).get(book) or {}).get('markets') or {}
        for stat in STATS:
            for player, quote in (markets.get(stat) or {}).items():
                if plain(player) != plain(name):
                    continue
                if quote.get('line') is not None:
                    rungs.append({'book': title, 'stat': stat, 'line': quote['line'], 'over': quote.get('over'),
                                  'under': quote.get('under'), 'main': True})
                rungs += [{'book': title, 'stat': stat, 'line': rung['line'], 'over': rung.get('over'),
                           'under': None, 'main': False} for rung in quote.get('alternates') or []
                          if rung.get('line') is not None and rung.get('over') is not None]
    return latest, rungs


def read(values, rung):
    """What his games say about one price: how often it won, what it needs and where the line sits."""
    average = sum(values) / len(values)
    over = sum(value > rung['line'] for value in values)
    under = sum(value < rung['line'] for value in values)
    return {'games': len(values), 'over': over, 'under': under,
            'share': round(100 * (rung['line'] + .5) / average) if average > 0 else None}


def warnings(report):
    """The two facts that cost Dec 3's tickets, in words, before anyone falls for a low number."""
    out = []
    share = report.get('carryShare')
    if share is not None and share < SHARE_FLOOR:
        out.append(f"He has {share}% of his team's running back carries over the last two games. "
                   'Leave his rushing overs off every ticket, however low the number is.')
    return out


def gap(report, stat):
    """A line for two books 15% apart on his main receiving number. book_gaps.py has the season's results."""
    import book_gaps
    found = book_gaps.compare({book: {stat: {report['player']: rung}} for book, title in BOOKS.items()
                               for rung in report['rungs'] if rung['stat'] == stat and rung['main'] and rung['book'] == title})
    return [f"  BOOKS FAR APART: {row['book']} {row['line']:g}, {row['other']} {row['otherLine']:g}. Near kickoff the over "
            'at the lower number won about 65% this season, so find out what the slow book missed.' for row in found]


def check(who, now=None, root=ROOT, played=None):
    """`played(league, athlete, season)` finds the games he played without a stat; left out, only box lines count."""
    now = now or datetime.now(timezone.utc)
    season = season_of(now)
    for league in ('nfl', 'cfb'):
        stored = finals(league, season, root)
        games = log(stored, str(who))
        if not games:
            continue
        events = played(league, games[-1]['id'], season) if played else ()
        if events:
            games = log(stored, games[-1]['id'], events)
        me = games[-1]
        name = next((g['name'] for g in reversed(games) if g['name']), who)
        quoted, rungs = prices(league, season, name, now, root)
        last = games[-2:]
        mine, backs = (sum(g[key] if key == 'backCarries' else g['stats'].get('car') or 0 for g in last)
                       for key in ('car', 'backCarries'))
        carries = sum(g['stats'].get('car') or 0 for g in games)
        report = {'player': name, 'athleteId': me['id'], 'league': league.upper(), 'games': games,
                  'kickoff': (quoted or {}).get('kickoff'), 'gameId': (quoted or {}).get('gameId'),
                  'readAt': (quoted or {}).get('retrievedAt'), 'rungs': rungs, 'zerosUnchecked': events is None,
                  # A quarterback's runs are not part of the backs' split, so he has no share to warn about.
                  'carryShare': (round(100 * mine / backs) if backs and carries >= 4 * len(games)
                                 and sum(g['stats'].get('att') or 0 for g in games) < 5 * len(games) else None)}
        report['warnings'] = warnings(report)
        return report
    return None


def opponent(report, root=ROOT):
    """The team he plays next, by short name and id, and his earlier games against it this season."""
    try:
        slate = json.loads((Path(root) / 'site/data/slate.json').read_text(encoding='utf-8'))['games']
    except (OSError, ValueError, KeyError):
        return None, None, []
    game = next((g for g in slate if g.get('id') == report.get('gameId')), None)
    team = report['games'][-1]['team']
    sides = [game.get('home') or {}, game.get('away') or {}] if game else []
    other = next((s for s in sides if str(s.get('id') or s.get('teamId')) != team), None) if len(sides) == 2 else None
    if not other:
        return None, None, []
    key = str(other.get('id') or other.get('teamId'))
    return other.get('abbreviation') or other.get('name'), key, [g for g in report['games'] if g['againstId'] == key]


def text(report, root=ROOT):
    games = report['games']
    against, key, before = opponent(report, root)
    import prop_spots
    league = []
    if key:
        path = Path(root) / 'data/boxscores' / f"{report['league'].lower()}-{season_of(gates.when(report['kickoff']))}.jsonl"
        league = why_facts.finals(boxscores.read_store(path))
    head = f"{report['player']} ({report['league']} {report['athleteId']})"
    if report['kickoff']:
        kick = gates.when(report['kickoff']).astimezone(gates.EASTERN)
        head += f" · {'vs ' + against + ', ' if against else ''}{kick:%a %-I:%M %p} ET · prices read " \
                f"{gates.when(report['readAt']).astimezone(gates.EASTERN):%a %-I:%M %p}"
    out = [head, *('WATCH OUT: ' + warning for warning in report['warnings'])]
    blanks = [f"{gates.when(g['kickoff']).astimezone(gates.EASTERN):%b %-d}" for g in games if g['blank']]
    if blanks:
        out.append(f"Played without a single stat on {', '.join(blanks)}. Those games count as zeros below.")
    if report['zerosUnchecked']:
        out.append('Could not check for games he played without a stat, so the counts below may be too kind.')
    if report['carryShare'] is not None:
        out.append(f"Share of his team's running back carries, last two games: {report['carryShare']}%")
    shown = [stat for stat in STATS if any(r['stat'] == stat for r in report['rungs'])
             or sum(g['stats'].get(stat) or 0 for g in games) >= 2 * len(games)]
    for stat in shown:
        values = [g['stats'].get(stat) or 0 for g in games]
        out.append(f"{STATS[stat]}: average {sum(values) / len(values):.1f}, season in order {values}")
        if before:
            out.append(f"  already played {against} this season: {[g['stats'].get(stat) or 0 for g in before]}")
        if league:
            main = next((r['line'] for r in report['rungs'] if r['stat'] == stat and r['main']), None)
            out += ['  ' + fact.strip() for fact in why_facts.lines(league, report['athleteId'], key, stat, main, against)
                    if not fact.startswith('Already played')]
            stingy = prop_spots.college_spot(league, key, stat) if report['league'] == 'CFB' else None
            if stingy:
                out.append(f"  GOOD DEFENSE: college {STATS[stat]} overs against teams this stingy have lost more than 20% this "
                           'season and the under made about 10%. An over here needs a very good reason.')
        out += gap(report, stat)
        for book in BOOKS.values():
            for rung in sorted((r for r in report['rungs'] if r['stat'] == stat and r['book'] == book
                                and (r['main'] or SHOWN[0] <= r['over'] <= SHOWN[1])),
                               key=lambda r: (not r['main'], r['line'])):
                seen = read(values, rung)
                sides = []
                for side in ('over', 'under'):
                    if rung[side] is not None:
                        sides.append(f"{side[0]}{rung['line']:g} {int(rung[side]):+d} "
                                     f"(needs {needs(rung[side]):.0f}%, won {seen[side]} of {seen['games']})")
                where = '' if seen['share'] is None else f" · line is {seen['share']}% of his average"
                flag = ' · too close for a ticket leg' if (not rung['main'] and seen['share'] or 0) >= CLOSE else ''
                out.append(f"  {book}{'' if rung['main'] else ' alt'}: {' · '.join(sides)}{where}{flag}")
    if not report['rungs']:
        out.append('No stored DraftKings or FanDuel price for his next game')
    out += ['Straight: name what is different this week, and check he has won this bet about as often as the price needs.',
            'Ticket: start with favorites\' moneylines. Low player overs have lost 6 to 12% a leg this season, so each one '
            'needs its own reason, not a streak.']
    return '\n'.join(out)
