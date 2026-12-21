#!/usr/bin/env python3
"""Hit rates for one game, counted with tonight's lineup (owner, Dec 21: "Its more a data reference for people").

A season count lies when the quarterback or the star changed, so --with and --without keep only the games that match
who plays tonight. Every line shown has a stored price from the last few hours. It is data for the hit-rates post and for
judging a leg, never a reason for a pick by itself.

  run.sh py scripts/hit_rates.py --game NFL-401873139 --team NE --with "Tommy DeVito"
  run.sh py scripts/hit_rates.py --game NBA-401910159 --team PHI --without "Joel Embiid" --json

--with a quarterback counts the games he led the team in pass attempts; anyone else, the games he played.
Read-only: it writes nothing and asks no feed."""
import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import data_drop
import gates

ROOT = data_drop.ROOT
FEWEST, SHARE = 3, .7               # games counted, and how often a line must have hit to be listed
STATS = {'football': ('rec', 'recYds', 'rushYds', 'passYds', 'cmp', 'att', 'car'), 'NBA': ('pts', 'reb', 'ast')}


def games(root, league):
    """This season's finished games, oldest first, newest revision of each."""
    name = {'NFL': 'boxscores/nfl-2026.jsonl', 'CFB': 'boxscores/cfb-2026.jsonl', 'NBA': 'sport-box/nba-2027.jsonl'}[league]
    boxes = {}
    for box in data_drop._lines(Path(root) / 'data' / name):
        old = boxes.get(box['eventId'])
        if old is None or box.get('revision', 0) >= old.get('revision', 0):
            boxes[box['eventId']] = box
    return sorted((b for b in boxes.values() if b.get('seasonType') != 1), key=lambda b: b['kickoff'])


def side(box, team):
    """The team's id in this game, or None when it did not play in it."""
    for key in ('home', 'away'):
        if (box.get(key) or {}).get('abbreviation') == team:
            return str(box[key]['id'])
    return next((str(who) for who, row in (box.get('teams') or {}).items() if row.get('abbr') == team), None)


def stats_of(player):
    return player['stats'] if isinstance(player.get('stats'), dict) else player


def played(player, league):
    return float(stats_of(player).get('min') or 0) > 0 if league == 'NBA' else True


def matches(roster, league, present, absent):
    """Does this game's lineup match tonight's?"""
    names = {data_drop._plain(p['name']): p for p in roster if played(p, league)}
    passer = max(roster, key=lambda p: stats_of(p).get('att') or 0, default=None) if league != 'NBA' else None
    for name in map(data_drop._plain, present):
        player = names.get(name)
        if player is None or player.get('pos') == 'QB' and player is not passer:
            return False
    return not any(data_drop._plain(name) in names for name in absent)


def logs(root, league, team, present=(), absent=()):
    """{plain name: {'name', 'values': [stats, ...]}} over the games that match, and how many there were."""
    out, count = defaultdict(lambda: {'name': '', 'values': []}), 0
    for box in games(root, league):
        me = side(box, team)
        roster = [p for p in box['players'] if str(p.get('teamId') or p.get('team')) == me] if me else []
        if not roster or not matches(roster, league, present, absent):
            continue
        count += 1
        for player in roster:
            if played(player, league):
                row = out[data_drop._plain(player['name'])]
                row['name'] = player['name']
                row['values'].append(stats_of(player))
    return dict(out), count


def prices(root, game, now):
    """[(player, stat, line, over price, book)] from the newest stored read of this game, a few hours old at most."""
    league, event = game.split('-', 1)
    root, out = Path(root), []
    if league == 'NBA':
        latest = {}
        for path in sorted((root / 'data/nba-capture/alt-quotes').glob('*.jsonl'))[-2:]:
            for q in data_drop._lines(path):
                if str(q['eventId']).split('-')[-1] == event and q.get('side') == 'over' and now - gates.when(q['retrievedAt']) <= data_drop.FRESH:
                    latest[q['name'], q['stat'], q['line'], q['book']] = q
        return [(q['name'], q['stat'], q['line'], int(q['odds']), q['book']) for q in latest.values()]
    reads = [row for path in (root / 'data/prop-odds').glob(f'{league.lower()}-*.jsonl') for row in data_drop._lines(path) if row['gameId'] == game]
    read = max(reads, key=lambda r: r['retrievedAt'], default=None)
    if not read or now - gates.when(read['retrievedAt']) > data_drop.FRESH:
        return []
    for key, book in (('draftkings', 'DraftKings'), ('fanduel', 'FanDuel')):
        for stat, players in ((read['books'].get(key) or {}).get('markets') or {}).items():
            for name, quote in players.items():
                for rung in [quote, *(quote.get('alternates') or [])]:
                    if isinstance(rung.get('over'), (int, float)) and isinstance(rung.get('line'), (int, float)):
                        out.append((name, stat, rung['line'], int(rung['over']), book))
    return out


def rates(log, quotes, league):
    """The best-paying line a player and stat that hit in at least 70% of the matching games, best rate first."""
    best = {}
    wanted = STATS['NBA' if league == 'NBA' else 'football']
    for name, stat, line, odds, book in quotes:
        row = log.get(data_drop._plain(name)) or log.get(data_drop._plain(name).removesuffix(' jr'))
        if not row or stat not in wanted or not data_drop.SHORTEST <= odds <= 200:
            continue
        values = [v.get(stat) or 0 for v in row['values']]
        hits = sum(v > line for v in values)
        if len(values) < FEWEST or hits / len(values) < SHARE:
            continue
        found = dict(player=row['name'], stat=stat, line=line, odds=odds, book=book, hits=hits, games=len(values), values=values)
        old = best.get((row['name'], stat))
        if old is None or data_drop._pay(odds) > data_drop._pay(old['odds']):
            best[row['name'], stat] = found
    return sorted(best.values(), key=lambda r: (-r['hits'] / r['games'], -r['games'], -data_drop._pay(r['odds'])))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--game', required=True)
    parser.add_argument('--team', required=True)
    parser.add_argument('--with', dest='present', action='append', default=[])
    parser.add_argument('--without', dest='absent', action='append', default=[])
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    league, now = args.game.split('-', 1)[0], datetime.now(timezone.utc)
    log, count = logs(ROOT, league, args.team, args.present, args.absent)
    quotes = prices(ROOT, args.game, now)
    if not quotes:
        print('No stored price for this game in the last four hours; run this after the next capture')
        return 1
    rows = rates(log, quotes, league)
    if args.json:
        print(json.dumps({'games': count, 'rows': rows}, indent=1))
        return 0
    print(f'{args.team}: {count} games match tonight\'s lineup')
    for r in rows:
        print(f"{r['player']} {data_drop.at_least(r['line'])} {data_drop.SHORT[r['stat']]} {r['hits']}/{r['games']} ({r['odds']:+d} {r['book']}) {r['values']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
