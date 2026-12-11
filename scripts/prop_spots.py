"""NBA and college football props in the few spots that have paid at real prices this season. Read-only.

    ~/.config/keenroudy/run.sh py scripts/prop_spots.py

Found Dec 4 by testing the usual reasons against every stored DraftKings and FanDuel main line this season, at prices
from hours before the game (nba_reasons.py, nba_reb_matchup.py and fb_reasons.py in the studies folder):
  - NBA REBOUNDS FOLLOW THE MATCHUP. Against the five teams that give up the fewest rebounds to his position the under won
    58% of 419 and made about 9%. Against the ten that give up the most the over won 54% of 782 and made about 5%, and
    centers did best. Last season's games show the same gap.
  - NBA POINTS DO NOT. The over against the five teams that give up the most points to his position lost 8%: that reason is
    in the price. What paid was the under on a hot scorer (last five 15% or more over the line). Assists and threes showed
    nothing steady.
  - COLLEGE RUSHING AND PASSING UNDERS AGAINST A GOOD DEFENSE. When the opponent is in the stingiest 40% of the country at
    that stat, the rushing under won 58% of 509 (about +9%) and the passing under won 59% of 246 (about +11%). The overs
    lost more than 20%, so a college rushing or passing over there needs a very good reason. The rushing under was best with
    the line already below his season average (+11% on 402) and lost a little with it above.
  - Receiving yards and catches, and every NFL market, showed no matchup effect worth a bet. Role and news decide those.
  - NBA ASSISTS OVER A LOW LINE (added Dec 10 from every stored main line Nov 14 to Dec 9 at morning prices, both books,
    a broader search after the owner said the desk kept using the same people). When the assist line sits 15% or more
    under his season average and he has played 24 or more minutes a game over his last five, the over won 162 of 248
    (+10%); at -101 to -135 it went 48-32 (+10%), 25-15 and 23-17 in the two halves, across 45 different players.
    The same test found the rebound-under spot flat over those weeks (117-96, -3%), so it is no longer first.

They were found by looking, in part of one season, so a spot is a place to start and not a pick. Run pick_check.py on the
player, know who is out on both teams, and name the reason.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
import pick_check
import why_facts

ROOT = Path(__file__).resolve().parents[1]
MOST, FEWEST = 10, 5
PRICE = -135        # a favorite shorter than this pays too little for what these spots win
LINES = {'reb': 2.5, 'pts': 9.5, 'ast': 1.5}
CHEAP, MINUTES, ASSIST_TOP = .85, 24, 5   # assist line at most 85% of his season average, 24+ minutes lately, under 5
STINGY = .6         # a college defense past this share of the country, counted from the most given up
COLLEGE = {'rushYds': 24.5, 'passYds': 149.5}
AHEAD = timedelta(hours=36)


def side(spot, teams):
    """'over', 'under' or None for a rebound line, from where the opponent ranks in rebounds given to his position."""
    if not spot:
        return None
    return 'over' if spot['rank'] <= MOST else 'under' if spot['rank'] > teams - FEWEST else None


def rebound_spot(games, athlete, opponent):
    """What the opponent gives up to his position, and the side of a rebound line that has paid."""
    mine = why_facts.played(games, athlete)
    group = next((k for k in why_facts.GROUPS if mine and k in mine[-1][1]['group']), '')
    spot = why_facts.allowed(games, opponent, 'reb', group) if group else None
    return spot and side(spot, spot['of']) and dict(spot, side=side(spot, spot['of']), group=why_facts.GROUPS[group])


def best(quotes, wanted):
    """The easiest number for that side at either book, then the better price."""
    offered = [q for q in quotes if isinstance(q.get(wanted), (int, float)) and q[wanted] >= PRICE]
    easy = (lambda q: (q['line'], -q[wanted])) if wanted == 'over' else (lambda q: (-q['line'], -q[wanted]))
    return min(offered, key=easy) if offered else None


def board(rows, games, now):
    """Every spot still to tip, the most lopsided matchups first."""
    grouped, teams = {}, {}
    for row in rows:
        teams.setdefault(row['eventId'], {})[str(row['team'])] = row.get('teamAbbr')
        if row.get('stat') in LINES and isinstance(row.get('line'), (int, float)) and row['line'] >= LINES[row['stat']] \
                and gates.when(row['kickoff']) > now:
            grouped.setdefault((row['eventId'], str(row['athleteId']), row['stat']), []).append(row)
    out = []
    for (event, athlete, stat), quotes in grouped.items():
        first = quotes[0]
        other = next((t for t in teams[event] if t != str(first['team'])), None)
        values = [p['stats'].get(stat) or 0 for _, p in why_facts.played(games, athlete)]
        if len(values) < 8 or not other:
            continue
        if stat == 'reb':
            spot = rebound_spot(games, athlete, other)
            wanted = spot and spot['side']
            why = spot and (f"{teams[event][other]} gives up {why_facts.number(spot['average'])} rebounds a game to "
                            f"{spot['group']}, {why_facts.ordinal(spot['rank'])} most of {spot['of']}")
            strong = spot and min(spot['rank'], spot['of'] + 1 - spot['rank'])
        elif stat == 'ast':
            minutes = [p['stats'].get('min') or 0 for _, p in why_facts.played(games, athlete)][-5:]
            average = sum(values) / len(values)
            quote = best(quotes, 'over')
            wanted = quote and quote['line'] < ASSIST_TOP and quote['line'] <= CHEAP * average \
                and sum(minutes) / len(minutes) >= MINUTES and 'over'
            why = (f"line sits under his season average of {average:.1f} assists, {sum(minutes) / len(minutes):.0f} "
                   f"minutes a game over his last five")
            strong = MOST + 2
        else:
            wanted = 'under' if pick_check.hot_scorer({'stat': 'pts', 'line': first['line'], 'last10': values[-10:]}) else None
            why = f'hot scorer: last five average {sum(values[-5:]) / 5:g}'
            strong = MOST + 1
        quote = wanted and best(quotes, wanted)
        if quote:
            out.append({'player': first['name'], 'team': first.get('teamAbbr'), 'against': teams[event][other],
                        'tip': first['kickoff'], 'stat': stat, 'side': wanted, 'line': quote['line'], 'odds': quote[wanted],
                        'book': quote['book'], 'why': why, 'strong': strong, 'last10': values[-10:],
                        'average': sum(values) / len(values)})
    return sorted(out, key=lambda s: (s['stat'] != 'ast', s['stat'] != 'reb', s['strong'], s['tip'], s['player']))


def quiet(rows, spots, now):
    """NBA games still to tip with no spot, so the morning look covers the whole slate and not only the same few names."""
    games, seen = {}, {(s['tip'], s['team']) for s in spots} | {(s['tip'], s['against']) for s in spots}
    for row in rows:
        if gates.when(row['kickoff']) > now:
            games.setdefault((row['eventId'], row['kickoff']), set()).add(row.get('teamAbbr'))
    return sorted((tip, ' v '.join(sorted(t for t in teams if t))) for (_, tip), teams in games.items()
                  if not any((tip, t) in seen for t in teams))


def college_spot(games, opponent, stat):
    """Where a college defense ranks at this stat when it is good enough that the under has paid."""
    given = why_facts.allowed(games, opponent, stat) if stat in COLLEGE else None
    return given if given and given['rank'] / given['of'] > STINGY else None


def college_board(captures, games, slate, people):
    """Rushing and passing unders against the stingiest defenses, the best defense first.

    captures is book_gaps.upcoming(); people is {(plain name, team id): athlete id} from this season's box scores.
    """
    import football_pick_check as football
    out = []
    for game, row in captures.items():
        sides = {str((slate.get(game) or {}).get(side, {}).get('id')): (slate.get(game) or {}).get(side, {}).get('abbreviation')
                 for side in ('home', 'away')}
        if not game.startswith('CFB') or len(sides) != 2:
            continue
        for stat, least in COLLEGE.items():
            offered = {}
            for book, title in football.BOOKS.items():
                for name, quote in (((row['books'].get(book) or {}).get('markets') or {}).get(stat) or {}).items():
                    team = next((t for t in sides if (football.plain(name), t) in people), None)
                    if team and (quote.get('line') or 0) >= least:
                        who = people[football.plain(name), team]
                        offered.setdefault((who, team, name), []).append(dict(quote, book=title))
            for (who, team, name), quotes in offered.items():
                other = next(t for t in sides if t != team)
                spot, quote = college_spot(games, other, stat), best(quotes, 'under')
                values = [p['stats'].get(stat) or 0 for _, p in why_facts.played(games, who)]
                if spot and quote and len(values) >= 4:
                    out.append({'player': name, 'team': sides[team], 'against': sides[other], 'tip': row['kickoff'],
                                'stat': stat, 'side': 'under', 'line': quote['line'], 'odds': quote['under'],
                                'book': quote['book'], 'strong': -spot['rank'], 'last10': values[-10:],
                                'average': sum(values) / len(values),
                                'why': f"{sides[other]} gives up {why_facts.number(spot['average'])} {why_facts.NAMES[stat]} a game, "
                                       f"{why_facts.ordinal(spot['rank'])} most of {spot['of']}"})
    unique = {(s['player'], s['stat'], s['tip']): s for s in out}
    return sorted(unique.values(), key=lambda s: (s['strong'], s['tip'], s['player']))


def text(spots, unspotted=()):
    if not spots and not unspotted:
        return 'No NBA or college spots on the stored lines right now.'
    out = ['Spots that have paid this season (a place to start; run pick_check.py on the player and name the reason):']
    for s in spots:
        tip = gates.when(s['tip']).astimezone(gates.EASTERN)
        out.append(f"{s['player']} ({s['team']} v {s['against']}, {tip:%a %-I:%M %p}) {s['side']} {s['line']:g} {why_facts.NAMES[s['stat']]} "
                   f"{int(s['odds']):+d} {s['book']} · {s['why']} · season {s['average']:.1f}, last ten {s['last10']}")
    if unspotted:
        games = ', '.join(f"{who} {gates.when(tip).astimezone(gates.EASTERN):%-I:%M %p}" for tip, who in unspotted)
        out.append(f"No spot in {len(unspotted)} NBA games: {games}. Read their injury reports too: a regular who is out "
                   f"and the player who picks up his work is a cause the price may not have yet.")
    return '\n'.join(out)


def main(now=None, root=ROOT):
    import book_gaps
    import boxscores
    import football_pick_check as football
    import nba_capture
    import nba_player_props
    now = now or datetime.now(timezone.utc)
    boxes = [r for path in (root / 'data/sport-box').glob('nba-*.jsonl') for r in boxscores.read_store(path)]
    rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
    found = board(rows, why_facts.finals(boxes, now), now)
    unspotted = quiet(rows, found, now)
    raw = boxscores.read_store(root / 'data/boxscores' / f'cfb-{football.season_of(now)}.jsonl')
    people = {(football.plain(p['name']), str(p['team'])): str(p['id'])
              for game in boxscores.latest(raw).values() for p in game['players'] if p.get('name')}
    slate = {g['id']: g for g in json.loads((root / 'site/data/slate.json').read_text(encoding='utf-8'))['games']}
    found += college_board(book_gaps.upcoming(now, root, AHEAD), why_facts.finals(raw, now), slate, people)
    print(text(found, unspotted))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
