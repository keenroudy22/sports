#!/usr/bin/env python3
"""Today's short list on Games > Favorite lines (owner, Dec 30: "start the site cleanup").

A line gets on the list only for a reason a reader can check:
  * "gap"  - DraftKings and FanDuel hang different numbers for the same player, and the better number is named;
  * "out"  - a rotation teammate who was playing until this week is listed Out, and the player's own games without him
             this season sit clear of the line.
Our projection is never a reason: its leans have landed about half the time. One line a player, two a game, eight in all,
nobody who is already on a posted play or ticket, and nobody on a held or questionable listing. Stored data only.
"""
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
import json

import boxscores
import book_gaps
import football_pick_check as football

ROOT = Path(__file__).resolve().parents[1]
BOOKS = ('DraftKings', 'FanDuel')
STATS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'fg3m': 'threes',
         'pra': 'points + rebounds + assists', 'pr': 'points + rebounds', 'pa': 'points + assists', 'ra': 'rebounds + assists'}
LIMIT, A_GAME = 8, 2
FRESH = timedelta(hours=4)
STAR = 20               # minutes a game: a teammate whose absence changes the work
WITHOUT, WITH = 3, 5    # games needed on each side of the comparison
PRICE = (-160, 150)     # outside this the "main" line is really an alternate
FAIR = -130             # a better number you pay extra juice for is not a better number


def mean(values):
    return sum(values) / len(values) if values else None


def short(value):
    return f'{value:.1f}'.removesuffix('.0')


def history(boxes, season):
    """({player: games oldest first}, {team: [(start, {ids who played}), ...]}) for this season's finals."""
    players, teams = defaultdict(list), defaultdict(list)
    for box in sorted(boxes, key=lambda b: b['kickoff']):
        if box.get('season') != season or box.get('seasonType') not in (2, 3):
            continue
        played = defaultdict(set)
        for row in box.get('players') or []:
            stats = row.get('stats') or {}
            if row.get('dnp') or not stats.get('min'):
                continue
            played[str(row['team'])].add(str(row['id']))
            players[str(row['id'])].append({'event': box['eventId'], 'team': str(row['team']), 'date': box['kickoff'][:10],
                                            'at': box['kickoff'], 'name': row.get('name'), 'stats': stats})
        for team, ids in played.items():
            teams[team].append((box['eventId'], ids))
    return players, teams


def split(games, team, teammate, team_games, stat):
    """A player's (values with a teammate, values without him), same team, this season."""
    there = {event for event, ids in team_games if teammate in ids}
    rows = [g for g in games if g['team'] == team and isinstance(g['stats'].get(stat), (int, float))]
    return [g['stats'][stat] for g in rows if g['event'] in there], [g['stats'][stat] for g in rows if g['event'] not in there]


def absent(game, team, players, team_games):
    """Teammates listed Out tonight who play 20+ minutes: [(id, name, played in one of the last three)]."""
    names = {row['name']: row for row in (game.get('out') or {}).get(team, []) if row.get('status') == 'Out'
             and not row.get('lastSeason') and (row.get('minutes') or 0) >= STAR}
    out = []
    for pid, games in players.items():
        if games[-1]['name'] in names and games[-1]['team'] == team:
            out.append((pid, games[-1]['name'], any(pid in ids for _, ids in team_games[-3:])))
    return sorted(out, key=lambda row: row[1])


def without_table(game, players, teams):
    """For the game page: who has done more or less with a listed-Out teammate missing. {team: [...]}"""
    out = {}
    for side in ('away', 'home'):
        team = str(game['teams'][side]['id'])
        groups = []
        for pid, name, _ in absent(game, team, players, teams[team]):
            rows = []
            for mate, games in players.items():
                if mate == pid or games[-1]['team'] != team:
                    continue
                points = split(games, team, pid, teams[team], 'pts')
                minutes = split(games, team, pid, teams[team], 'min')
                if len(points[0]) < WITH or len(points[1]) < WITHOUT or not minutes[0] or not minutes[1] or mean(minutes[1]) < 15:
                    continue
                rows.append({'id': mate, 'name': games[-1]['name'], 'games': len(points[1]),
                             'with': round(mean(points[0]), 1), 'without': round(mean(points[1]), 1),
                             'minWith': round(mean(minutes[0])), 'minWithout': round(mean(minutes[1]))})
            if rows:
                rows.sort(key=lambda r: (-r['without'], r['name']))
                groups.append({'name': name, 'players': rows[:6]})
        if groups:
            out[team] = groups
    return out


def moved(quotes, kept):
    """[[time, line], ...] for one player's number at one book, oldest first, only where it changed."""
    path = []
    for at, line in sorted(quotes):
        if not path or path[-1][1] != line:
            path.append([at, line])
    return path if len(path) > 1 and path[-1][1] == kept else []


def usable(price):
    return isinstance(price, (int, float)) and PRICE[0] <= price <= PRICE[1]


def basketball(rows, games, boxes, season, now, quotes=()):
    """Every NBA line with a reason, unranked."""
    players, teams = history(boxes, season)
    matchups = {str(game['id']).split('-')[-1]: game for game in games}
    books, lines = defaultdict(dict), defaultdict(list)
    for row in rows:
        if any(row.get(key) is None for key in ('sourceAt', 'kickoff', 'eventId', 'athleteId', 'line', 'name')):
            continue
        stamp, tip = boxscores.instant(row['sourceAt']), boxscores.instant(row['kickoff'])
        if (row.get('book') in BOOKS and row.get('stat') in STATS and not row.get('hold') and str(row['eventId']) in matchups
                and tip > now and timedelta() <= now - stamp <= FRESH):
            books[(str(row['eventId']), str(row['athleteId']), row['stat'])][row['book']] = row
    for quote in quotes:
        if quote.get('kind') == 'main' and quote.get('book') in BOOKS:
            lines[(str(quote['eventId']), str(quote['athleteId']), quote['stat'], quote['book'])].append((quote['sourceAt'], quote['line']))
    out = []
    for (event, pid, stat), pair in sorted(books.items()):
        games_played, game = players.get(pid, []), matchups[event]
        if len(games_played) < 10:
            continue
        team = games_played[-1]['team']
        last = [g for g in games_played if isinstance(g['stats'].get(stat), (int, float))][-10:]
        if len(last) < 10 or team not in {str(t['id']) for t in game['teams'].values()}:
            continue
        word, found = STATS[stat], []
        for direction in ('over', 'under'):
            best = sorted((row for row in pair.values() if usable(row.get(direction))),
                          key=lambda row: (row['line'] if direction == 'over' else -row['line'], -row[direction]))
            if not best:
                continue
            row, other = best[0], next((r for r in pair.values() if r is not best[0]), None)
            clears = sum((g['stats'][stat] > row['line']) if direction == 'over' else (g['stats'][stat] < row['line']) for g in last)
            for mate, name, recent in absent(game, team, players, teams[team]):
                there, gone = split(games_played, team, mate, teams[team], stat)
                if mate == pid or not recent or len(there) < WITH or len(gone) < WITHOUT:
                    continue
                change, room = mean(gone) - mean(there), mean(gone) - row['line']
                sign = 1 if direction == 'over' else -1
                if sign * change >= max(1, .15 * mean(there)) and sign * room >= max(1, .1 * row['line']) and clears >= 5:
                    found.append((2, sign * room / row['line'], row, other, direction, 'out',
                                  f'{name} is out. {row["name"]} averages {short(mean(gone))} {word} in {len(gone)} games without '
                                  f'{name.split(" ", 1)[-1]} this season and {short(mean(there))} with.'))
            sign = 1 if direction == 'over' else -1
            if other and sign * (other['line'] - row['line']) >= 1 and clears >= 6 and row[direction] >= FAIR:
                found.append((1, abs(other['line'] - row['line']) / row['line'], row, other, direction, 'gap',
                              f'{row["book"]} has {short(row["line"])} and {other["book"]} has {short(other["line"])}. '
                              + (f'You need {short(other["line"] - row["line"])} fewer at {row["book"]}.' if sign > 0 else
                                 f'You get {short(row["line"] - other["line"])} more room at {row["book"]}.')))
        if not found:
            continue
        weight, size, row, other, direction, kind, reason = max(found, key=lambda f: (f[0], f[1]))
        move = moved(lines[(event, pid, stat, row['book'])], row['line'])
        out.append({'league': 'NBA', 'gameId': game['id'], 'kickoff': row['kickoff'], 'athleteId': pid, 'name': row['name'],
                    'matchup': f"{game['teams']['away'].get('shortName') or game['teams']['away']['name']} at "
                               f"{game['teams']['home'].get('shortName') or game['teams']['home']['name']}",
                    'stat': stat, 'statName': word, 'direction': direction, 'line': row['line'], 'odds': row[direction],
                    'book': row['book'], 'checkedAt': row['sourceAt'], 'kind': kind, 'reason': reason,
                    'other': {'book': other['book'], 'line': other['line'], 'odds': other[direction]} if other else None,
                    'last10': [g['stats'][stat] for g in last], 'move': move, 'weight': [weight, round(size, 3)]})
    return out


def gridiron(gaps, games, find, now, listed=lambda game, name: False):
    """The receiving lines book_gaps.py already measures (the over at the lower number, near kickoff).

    `listed(game, name)` is true when an injury report or bowl lineup check names him; he stays off the list."""
    cards, out = {game['id']: game for game in games}, []
    for gap in gaps:
        game, who = cards.get(gap['gameId']), find(gap['player'], gap['gameId'])
        if not game or not who or listed(game, gap['player']) or now - boxscores.instant(gap['readAt']) > FRESH or not usable(gap['odds']) or gap['odds'] < FAIR:
            continue
        pid, logs = who
        last = [g['stats'].get(gap['stat']) or 0 for g in logs][-10:]
        word = football.STATS[gap['stat']]
        if len(last) < 5:
            continue
        out.append({'league': gap['gameId'][:3], 'gameId': gap['gameId'], 'kickoff': gap['kickoff'], 'athleteId': str(pid),
                    'name': gap['player'], 'matchup': f"{game['away']['name']} at {game['home']['name']}", 'stat': gap['stat'],
                    'statName': word, 'direction': 'over', 'line': gap['line'], 'odds': int(gap['odds']), 'book': gap['book'],
                    'checkedAt': gap['readAt'], 'kind': 'gap',
                    'reason': f"{gap['book']} has {short(gap['line'])} and {gap['other']} has {short(gap['otherLine'])}, "
                              f"{round(100 * gap['gap'])}% apart. You need {short(gap['otherLine'] - gap['line'])} fewer at {gap['book']}.",
                    'other': {'book': gap['other'], 'line': gap['otherLine'], 'odds': int(gap['otherOdds'])},
                    'last10': last, 'move': [], 'weight': [3, round(gap['gap'], 3)]})
    return out


def taken(picks):
    """Players already on a posted play or a ticket that has not settled."""
    ids = set()
    for pick in picks:
        if pick.get('posted') is False or pick.get('status') == 'withdrawn' or pick.get('result'):
            continue
        ids |= {str(leg['athleteId']) for leg in [pick, *(pick.get('legs') or [])] if leg.get('athleteId')}
    return ids


def choose(rows, picks, now, day_of):
    """Best reasons first, for the first day that still has a game to play."""
    skip = taken(picks)
    rows = [row for row in rows if row['athleteId'] not in skip and boxscores.instant(row['kickoff']) > now]
    if not rows:
        return []
    today = min(day_of(row['kickoff']) for row in rows)
    kept, people, per_game = [], set(), defaultdict(int)
    for row in sorted(rows, key=lambda r: ([-w for w in r['weight']], r['kickoff'], r['name'])):
        if day_of(row['kickoff']) != today or row['athleteId'] in people or per_game[row['gameId']] >= A_GAME or len(kept) == LIMIT:
            continue
        people.add(row['athleteId'])
        per_game[row['gameId']] += 1
        kept.append({key: value for key, value in row.items() if key != 'weight'})
    return kept


def recent_quotes(now, events, root=ROOT):
    """The stored main lines for tonight's games, from the last three daily capture parts."""
    folder, out = Path(root) / 'data/nba-capture/player-quotes', []
    days = {(now - timedelta(days=back)).date().isoformat() for back in range(3)}
    for path in sorted(folder.glob('nba-*.jsonl')):
        if path.stem[-10:] not in days:
            continue
        with path.open(encoding='utf-8') as lines:
            for text in lines:
                row = json.loads(text) if text.strip() else {}
                if str(row.get('eventId')) in events:
                    out.append(row)
    return out


def line_history(quotes, book='DraftKings'):
    """One game's spread and total each time either changed: [[time, home spread, total], ...], oldest first."""
    path = []
    for row in sorted((q for q in quotes if q.get('book') == book), key=lambda q: q['retrievedAt']):
        current = row.get('current') or {}
        point = [(current.get('home') or {}).get('spreadLine'), (current.get('total') or {}).get('line')]
        if all(isinstance(v, (int, float)) for v in point) and (not path or path[-1][1:] != point):
            path.append([row['retrievedAt'], *point])
    return path if len(path) > 1 else []
