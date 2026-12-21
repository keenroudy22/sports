#!/usr/bin/env python3
"""10 for 10: the lines that have hit in ten straight games and can be bet tonight (owner, Dec 21).

"Data post like I see people doing ... for every line thats hit 100% on the season ... that you can actually bet on ...
long post with tons of player names itll pull in views because people search for them." It is data, not a play: nothing
here is graded, and a streak is still never our reason for a pick (props that had hit five straight lost money at real
prices, 351-286 for -20.1u from Nov 14 to Dec 20).

  run.sh py scripts/data_drop.py --league NBA               the list, its words and its card in work/data-drops
  run.sh py scripts/data_drop.py --league NFL --quotes PATH first quarter and full game, from a saved SharpAPI read
  ... then scripts/event_post.py --key 10-for-10:DATE --text-file TXT --image PNG --channel recaps [--go]

A line makes the list only when every one of his last ten games cleared it, its price is a stored capture read in the last
few hours, he has not been ruled out or listed doubtful or questionable, and he is not in one of today's plays (one player,
one place a day). Read-only apart from the text and the picture it writes."""
import argparse
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
RUN = 10                         # straight games
SHORTEST, FRESH = -650, timedelta(hours=4)
MOST_ROWS = 8
NAME = '10 FOR 10'
WORDS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'recYds': 'receiving yards', 'rushYds': 'rushing yards',
         'rec': 'catches', 'passYds': 'passing yards', 'cmp': 'completions', 'att': 'pass attempts', 'car': 'carries'}
SHORT = {'pts': 'pts', 'reb': 'reb', 'ast': 'ast', 'recYds': 'rec yds', 'rushYds': 'rush yds', 'rec': 'catches',
         'passYds': 'pass yds', 'cmp': 'completions', 'att': 'pass attempts', 'car': 'carries'}
MARKETS = {'player_receiving_yards': 'recYds', 'player_rushing_yards': 'rushYds', 'player_receptions': 'rec',
           'player_passing_yards': 'passYds', 'player_passing_completions': 'cmp', 'player_rushing_attempts': 'car'}
SIT = ('out', 'doubtful', 'questionable', 'day-to-day')


def _lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()] if path.exists() else []


def streak(values, line):
    """(cleared it in every one of the last ten, season clears, season games) for an over."""
    recent = values[-RUN:]
    return len(recent) == RUN and min(recent) > line, sum(v > line for v in values), len(values)


def at_least(line):
    return f'{int(line) + 1}+'


def pick_rows(found, skip=()):
    """One line a player, the best price first, never a player in ``skip``."""
    best = {}
    for row in found:
        if row['player'] in skip or not SHORTEST <= row['odds'] <= 200:
            continue
        old = best.get(row['player'])
        if old is None or _pay(row['odds']) > _pay(old['odds']):
            best[row['player']] = row
    return sorted(best.values(), key=lambda r: (r['hits'] != r['games'], -_pay(r['odds'])))[:MOST_ROWS]


def _pay(odds):
    return odds / 100 if odds > 0 else 100 / -odds


def nba(root, now):
    logs = defaultdict(list)
    boxes = {}
    for box in _lines(root / 'data/sport-box/nba-2027.jsonl'):
        boxes[box['eventId']] = box
    for box in sorted(boxes.values(), key=lambda b: b['kickoff']):
        if box.get('seasonType') != 1:
            for player in box['players']:
                if (player.get('stats') or {}).get('min'):
                    logs[str(player['id'])].append(player['stats'])
    injuries = json.loads((root / 'data/nba-capture/injuries-current.json').read_text(encoding='utf-8'))
    if not injuries.get('retrievedAt') or now - gates.when(injuries['retrievedAt']) > FRESH:
        raise SystemExit('The stored NBA injury report is missing or old; run this after the next capture')
    covered = {str(event) for event, game in (injuries.get('gameAvailability') or {}).items()    # games on the official report
               if isinstance(game.get('rows'), list)}
    listed = {str(r['athleteId']) for r in injuries.get('rows') or [] if str(r.get('status')).lower() in SIT}
    for game in (injuries.get('gameAvailability') or {}).values():
        listed |= {str(r['athleteId']) for r in game.get('rows') or [] if str(r.get('status')).lower() in SIT}
    latest = {}
    for quote in _lines(root / f'data/nba-capture/alt-quotes/nba-2027-{eastern_date(now).isoformat()}.jsonl'):
        if quote.get('side') != 'over' or gates.when(quote['kickoff']) <= now or eastern_date(gates.when(quote['kickoff'])) != eastern_date(now):
            continue
        if str(quote['eventId']).split('-')[-1] not in covered:
            continue
        key = quote['athleteId'], quote['stat'], quote['line'], quote['book']
        if key not in latest or quote['retrievedAt'] > latest[key]['retrievedAt']:
            latest[key] = quote
    newest = {}                       # a line or player missing from the newest read of that game's market is off the board
    for (_, stat, _, book), quote in latest.items():
        newest[quote['eventId'], stat, book] = max(newest.get((quote['eventId'], stat, book), ''), quote['retrievedAt'])
    out = []
    for (who, stat, _, book), quote in latest.items():
        if quote['retrievedAt'] != newest[quote['eventId'], stat, book]:
            continue
        if now - gates.when(quote['retrievedAt']) > FRESH or str(quote['athleteId']) in listed or quote['stat'] not in WORDS:
            continue
        values = [s[quote['stat']] for s in logs[str(quote['athleteId'])] if isinstance(s.get(quote['stat']), (int, float))]
        every, hits, games = streak(values, quote['line'])
        if every:
            out.append({'player': quote['name'], 'athleteId': str(quote['athleteId']), 'stat': quote['stat'], 'line': quote['line'],
                        'odds': int(quote['odds']), 'book': quote['book'], 'hits': hits, 'games': games, 'league': 'NBA',
                        'quarter': False, 'team': quote.get('teamAbbr'), 'readAt': quote['retrievedAt']})
    return out


def nfl(root, now, quotes, status):
    """Full game and first quarter, from one saved SharpAPI read of a game ([rows]). ``status`` gives a player's injury status."""
    boxes, names, logs = {}, defaultdict(set), {'full': defaultdict(list), 'first': defaultdict(list)}
    for box in _lines(root / 'data/boxscores/nfl-2026.jsonl'):
        if box['eventId'] not in boxes or box.get('revision', 0) >= boxes[box['eventId']].get('revision', 0):
            boxes[box['eventId']] = box
    unknown = set()                                   # a game without first-quarter stats breaks his first-quarter count
    for box in sorted(boxes.values(), key=lambda b: b['kickoff']):
        if box.get('seasonType') == 1:
            continue
        for player in box['players']:
            who = str(player['id'])
            names[_plain(player['name'])].add(who)
            logs['full'][who].append(player)
            first = (box.get('firstQuarter') or {}).get(who)
            if first is None:
                unknown.add(who)
            else:
                logs['first'][who].append(first)
    out = []
    for quote in quotes:
        market = quote.get('market_type') or ''
        quarter = market.startswith('1st_quarter_')
        stat = MARKETS.get(market.removeprefix('1st_quarter_'))
        ids = names.get(_plain(quote.get('player_name') or ''), set())
        if (not stat or quote.get('selection_type') != 'over' or not isinstance(quote.get('line'), (int, float)) or len(ids) != 1
                or not quote.get('is_active', True) or gates.when(quote['event_start_time']) <= now
                or now - gates.when(quote['timestamp'][:19] + 'Z') > FRESH):
            continue
        who = next(iter(ids))
        if quarter and who in unknown or str(status(who) or '').lower() in gates.LISTED:
            continue
        values = [g.get(stat) or 0 for g in logs['first' if quarter else 'full'][who]]
        every, hits, games = streak(values, quote['line'])
        if every:
            out.append({'player': quote['player_name'], 'athleteId': who, 'stat': stat, 'line': quote['line'],
                        'odds': int(quote['odds_american']), 'book': {'draftkings': 'DraftKings', 'fanduel': 'FanDuel'}[quote['sportsbook']],
                        'hits': hits, 'games': games, 'league': 'NFL', 'quarter': quarter, 'team': None, 'readAt': quote['timestamp']})
    return out


def statuses(now):
    """Who is on the football injury report. Refuses when the report is not a current read."""
    ctx = gates.Stores().as_of(now)
    health = (ctx.injury_health or {}).get('NFL') or {}
    checked = health.get('checkedAt')
    if (not ctx.injuries or health.get('status') != 'ok' or health.get('unidentified') or not checked
            or now - gates.when(checked) > gates.INJURY_STALE):
        raise SystemExit('The stored NFL injury report is missing or old; run this after the next capture')
    listed = {str(who): row.get('status') for team in ctx.injuries.values() for who, row in team.items()}
    return listed.get


def playing(now):
    """Every player already in one of today's plays or tickets."""
    import nba_trial_runtime
    ctx = gates.Stores().as_of(now)
    rows = [r for r in nba_trial_runtime.public_rows() if eastern_date(gates.when(r['kickoff'])) == eastern_date(now)]
    rows += [r for r in ctx.first.values() if any(g in ctx.games and eastern_date(gates.when(ctx.games[g]['kickoff'])) == eastern_date(now)
                                                  for g in r.get('gameIds') or [])]
    return {str(leg.get('player')) for row in rows for leg in [row, *(row.get('legs') or [])] if isinstance(leg, dict) and leg.get('player')}


def _plain(name):
    return name.lower().replace('.', '').replace('’', "'").strip()


def bet(row, words=SHORT):
    return f"{at_least(row['line'])} {'1Q ' if row['quarter'] else ''}{words[row['stat']]}"


def text(rows, league, limit=280):
    """As many names as fit, the season-perfect ones first."""
    import buffer_post
    import x_post
    head = f'🍳 10 FOR 10: {league} lines that hit 10 games in a row, up tonight\n\n'
    foot = f'\n\nStreaks end. #{league}'
    used = []
    for row in rows:
        every = f" ({row['hits']} for {row['games']})" if row['hits'] == row['games'] else ''
        trial = used + [f"{row['player']} {bet(row)}{every}"]
        if x_post.tweet_length(buffer_post.with_age_notice(head + '\n'.join(trial) + foot)) <= limit:
            used = trial
    return head + '\n'.join(used) + foot


def card(rows, now, photos):
    import series_card
    if not 3 <= len(rows) <= MOST_ROWS:
        raise ValueError(f'{len(rows)} lines; the card takes 3 to {MOST_ROWS}')
    return series_card.card({
        'title': NAME, 'line': 'Hit in 10 straight games, on the board tonight', 'tag': f"{rows[0]['league']} data",
        'heads': ['Player and line', 'This season'], 'foot': 'Streaks end. Data, not a pick.',
        'rows': [{'name': row['player'], 'detail': f"{bet(row, WORDS)} · {row['odds']:+d} {row['book']}", 'right': f"{row['hits']} of {row['games']}",
                  'good': row['hits'] == row['games'], 'photo': photos.get(row['athleteId']), 'badge': True} for row in rows]}, now)


def main(argv=None, now=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--league', choices=('NBA', 'NFL'), required=True)
    parser.add_argument('--quotes', help='NFL: a saved SharpAPI read of the game')
    parser.add_argument('--skip', default='', help="players in today's plays, comma-separated")
    parser.add_argument('--root', type=Path, default=ROOT, help='the checkout whose stored data to read')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    now = now or datetime.now(timezone.utc)
    if args.league == 'NFL' and not args.quotes:
        parser.error('--league NFL needs --quotes')
    found = nba(args.root, now) if args.league == 'NBA' else nfl(args.root, now, json.loads(Path(args.quotes).read_text(encoding='utf-8')), statuses(now))
    rows = pick_rows(found, playing(now) | {n.strip() for n in args.skip.split(',') if n.strip()})
    for row in rows:
        print(f"{row['player']} {bet(row)} {row['odds']:+d} {row['book']} · {row['hits']} of {row['games']} · read {row['readAt'][:16]}")
    if len(rows) < 3:
        print('Too few for a post today.')
        return 1
    import pick_card
    import swipe_cards
    sport = args.league.lower()
    photos = {r['athleteId']: pick_card.fetch_data_uri(pick_card.HEADSHOT.format(sport=sport, athlete=r['athleteId'])) for r in rows}
    folder = args.out or args.root / 'work/data-drops'
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder / f'10-for-10-{sport}-{eastern_date(now).isoformat()}'
    pick_card.render(card(rows, now, photos).svg(), stem.with_suffix('.png'), size=(swipe_cards.W, swipe_cards.H))
    stem.with_suffix('.txt').write_text(text(rows, args.league) + '\n', encoding='utf-8')
    print(f"\n{text(rows, args.league)}\n\n{stem.with_suffix('.png')}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
