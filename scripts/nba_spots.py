"""Tonight's NBA props in the few spots that have paid at real prices this season. Read-only.

    ~/.config/keenroudy/run.sh py scripts/nba_spots.py

Found Dec 4 by testing the usual reasons against every DraftKings and FanDuel main line since October, at the prices
offered six hours or more before tip (work/studies/nba_reasons.py and nba_reb_matchup.py in the studies folder):
  - REBOUNDS AND WHO HE PLAYS. Against the five teams that give up the fewest rebounds to his position the under won 58%
    of 419 and made about 9%, and all three thirds of the season were ahead. Against the ten that give up the most, the
    over won 54% of 782 and made about 5%, and centers did best. The gap between the two shows in last season's games too.
  - POINTS ARE THE OTHER WAY ROUND. A matchup is already in the price: the over against the five teams that give up the
    most points to his position lost 8%. What paid was the under on a hot scorer (last five 15% or more over the line).
  - Assists and threes showed nothing steady, either side.

It was found by looking, in part of one season, so a spot is a place to start and not a pick. Run pick_check.py on the
player, know who is out on both teams, and name the reason.
"""
from datetime import datetime, timezone
from pathlib import Path

import gates
import pick_check
import why_facts

ROOT = Path(__file__).resolve().parents[1]
MOST, FEWEST = 10, 5
PRICE = -135        # a favorite shorter than this pays too little for what these spots win
LINES = {'reb': 2.5, 'pts': 9.5}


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
    return sorted(out, key=lambda s: (s['stat'] != 'reb', s['strong'], s['tip'], s['player']))


def text(spots):
    if not spots:
        return 'No NBA spots on the stored lines right now.'
    out = ['NBA spots that have paid this season (a place to start; run pick_check.py on the player and name the reason):']
    for s in spots:
        tip = gates.when(s['tip']).astimezone(gates.EASTERN)
        out.append(f"{s['player']} ({s['team']} v {s['against']}, {tip:%-I:%M %p}) {s['side']} {s['line']:g} {why_facts.NAMES[s['stat']]} "
                   f"{int(s['odds']):+d} {s['book']} · {s['why']} · season {s['average']:.1f}, last ten {s['last10']}")
    return '\n'.join(out)


if __name__ == '__main__':
    import boxscores
    import nba_capture
    import nba_player_props
    now = datetime.now(timezone.utc)
    boxes = [r for path in (ROOT / 'data/sport-box').glob('nba-*.jsonl') for r in boxscores.read_store(path)]
    print(text(board(nba_player_props.build(now, nba_capture.STORE, limit=None)['rows'], why_facts.finals(boxes, now), now)))
