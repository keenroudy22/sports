"""Ready-made real reasons for one NBA, NFL or CFB player, worked out from our own box scores. Read-only.

The owner, Dec 4: reasons must be "actually good reasons not just common sense BS", and from Dec 5 a straight with only a
hot streak behind it is refused (play_case.real). These are the four facts worth a sentence that the stored games can
answer: what he did when these teams already met, what the opponent gives up, how his share of the work has moved, and
(NBA) what he does when a listed teammate sits. pick_check.py and football_pick_check.py print them.

A true fact is not an edge: the book has these numbers too. It is the least a play needs to say, not proof it wins.
"""
from statistics import mean

import boxscores

NAMES = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'fg3m': 'threes', 'pra': 'points, rebounds and assists',
         'min': 'minutes', 'fga': 'shots', 'passYds': 'passing yards', 'rushYds': 'rushing yards', 'car': 'carries',
         'rec': 'catches', 'recYds': 'receiving yards', 'tgt': 'targets', 'cmp': 'completions', 'att': 'pass attempts'}
SHARE = {'pts': 'fga', 'reb': 'reb', 'ast': 'ast', 'rushYds': 'car', 'car': 'car', 'rec': 'tgt', 'recYds': 'tgt'}
GROUPS = {'G': 'guards', 'F': 'forwards', 'C': 'centers'}
ENOUGH = 3      # games needed on each side of any comparison
RECENT = 3      # football games that count as lately; NBA uses five
MOVED = 4       # percentage points his share has to move before it is worth printing


def ordinal(number):
    return f"{number}{'th' if 10 <= number % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th')}"


def number(value):
    return f'{value:.1f}'.removesuffix('.0')


def finals(records, now=None):
    """Both stores as one shape, oldest first: the two team ids with their short names, and every player who took part."""
    stamp = now.strftime('%Y-%m-%dT%H:%MZ') if now else '9'
    out = []
    for game in boxscores.latest(records).values():
        if game.get('seasonType') == 1 or game['kickoff'] >= stamp:
            continue
        basketball = game.get('league') == 'NBA'
        teams = ({str(key): side['abbr'] for key, side in game['teams'].items()} if basketball
                 else {str(game[side]['id']): game[side].get('abbreviation') for side in ('home', 'away')})
        players = [{'id': str(p.get('id')), 'team': str(p.get('team')), 'group': p.get('group') or '',
                    'stats': p['stats'] if basketball else p} for p in game['players']
                   if not basketball or (p.get('stats') or {}).get('min')]
        out.append({'kickoff': game['kickoff'], 'season': game.get('season'), 'teams': teams, 'players': players})
    season = max((g['season'] for g in out if g['season']), default=None)
    return sorted((g for g in out if g['season'] == season), key=lambda g: g['kickoff'])


def total(game, stat, keep):
    return sum(p['stats'].get(stat) or 0 for p in game['players'] if keep(p))


def played(games, athlete):
    """[(game, his row)] for every game he took part in."""
    return [(g, p) for g in games for p in g['players'] if p['id'] == str(athlete)]


def met(games, athlete, opponent, stat):
    return [(g['kickoff'], p['stats'].get(stat) or 0) for g, p in played(games, athlete)
            if str(opponent) in g['teams'] and str(opponent) != p['team']]


def allowed(games, opponent, stat, group=''):
    """What the opponent gives up a game and where that ranks, 1 being the most. Only teams with a full schedule rank."""
    given = {}
    for game in games:
        for team in game['teams']:
            given.setdefault(team, []).append(
                total(game, stat, lambda p: p['team'] != team and (not group or group in p['group'])))
    full = max(map(len, given.values()), default=0)
    ranked = sorted(((mean(v), team) for team, v in given.items() if len(v) >= max(ENOUGH, full * .6)), reverse=True)
    place = next((i for i, (_, team) in enumerate(ranked, 1) if team == str(opponent)), None)
    return place and {'average': ranked[place - 1][0], 'rank': place, 'of': len(ranked)}


def best(games, opponent, stat):
    """The most any one player has had against the opponent, game by game."""
    return [max((p['stats'].get(stat) or 0 for p in g['players'] if p['team'] != str(opponent)), default=0)
            for g in games if str(opponent) in g['teams']]


def share(games, athlete, stat, recent=RECENT):
    """His percent of his team's shots, carries, targets, rebounds or assists: lately, and before that."""
    rows = [(p['stats'].get(stat) or 0, total(g, stat, lambda q: q['team'] == p['team'])) for g, p in played(games, athlete)]
    def percent(part):
        team = sum(t for _, t in part)
        return round(100 * sum(mine for mine, _ in part) / team) if team else None
    if len(rows) < recent + ENOUGH:
        return None
    lately, before = percent(rows[-recent:]), percent(rows[:-recent])
    return None if lately is None or before is None else {'lately': lately, 'before': before, 'games': recent}


def without(games, athlete, teammate, stat):
    """His average when a teammate sat and when he played, only over games he played for that teammate's team."""
    theirs = {p['team'] for _, p in played(games, teammate)}
    sat, there = [], []
    for game, me in played(games, athlete):
        if me['team'] in theirs:
            (there if any(p['id'] == str(teammate) for p in game['players']) else sat).append(me['stats'].get(stat) or 0)
    if min(len(sat), len(there)) < ENOUGH:
        return None
    return {'sat': mean(sat), 'satGames': len(sat), 'there': mean(there), 'thereGames': len(there)}


def lines(games, athlete, opponent, stat, line=None, short='the opponent', out=(), recent=RECENT):
    """The facts for one market, each a sentence a play can use after the desk checks it."""
    name, found = NAMES.get(stat, stat), []
    before = met(games, athlete, opponent, stat)
    if before:
        found.append(f"Already played {short} this season: {', '.join(number(v) for _, v in before)} {name}")
    mine = played(games, athlete)
    group = next((k for k in GROUPS if mine and k in mine[-1][1]['group']), '')
    given = allowed(games, opponent, stat)
    if given:
        found.append(f"{short} gives up {number(given['average'])} {name} a game, {ordinal(given['rank'])} most of {given['of']}")
    spot = allowed(games, opponent, stat, group) if group else None
    if spot and given and abs(spot['rank'] - given['rank']) >= 5:
        found.append(f"  to {GROUPS[group]} it is {number(spot['average'])}, {ordinal(spot['rank'])} most")
    tops = best(games, opponent, stat)
    if line is not None and len(tops) >= ENOUGH and min(tops) <= line:      # every game clearing it says nothing
        found.append(f"Somebody has gone over {line:g} against {short} in {sum(v > line for v in tops)} of {len(tops)} games")
    work = SHARE.get(stat)
    moved = share(games, athlete, work, recent) if work else None
    if moved and abs(moved['lately'] - moved['before']) >= MOVED:
        found.append(f"His share of the team's {NAMES[work]}: {moved['lately']}% over the last {moved['games']}, "
                     f"{moved['before']}% before that")
    for mate in out:
        split = without(games, athlete, mate['id'], stat)
        if split:
            found.append(f"Without {mate['name']}: {number(split['sat'])} {name} in {split['satGames']} games, "
                         f"against {number(split['there'])} in {split['thereGames']} with {mate['name']}")
    return found
