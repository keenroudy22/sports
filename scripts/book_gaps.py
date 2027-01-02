"""NFL and CFB players whose main receiving line is 15% or more apart at DraftKings and FanDuel. Read-only.

    ~/.config/keenroudy/run.sh py scripts/book_gaps.py

Why it exists (Dec 4, this season's stored captures): when both books hang a true main receiving line that far apart,
one of them has usually not caught up with the news. At prices taken near kickoff, the over at the LOWER number won about
65% of 176 bets. 8 to 16 hours out it was smaller (about +9% on 58 bets) and a day ahead it was gone, so run this after
the last capture before a window. The under at the HIGHER number lost in the same spots; never take that side. Rushing
and passing lines that far apart were about break-even, so they are not listed here.

This is one season and the split was found by looking, so treat a gap as a lead, not a pick: find out what the slow book
missed (a player back to full health, a teammate out) and check he is expected to play.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import football_pick_check as players
import boxscores
import gates

ROOT = Path(__file__).resolve().parents[1]
STATS = ('recYds',)
LEAST = .15
WITHIN = timedelta(hours=16)
MAIN = (-160, 140)      # an over priced outside this is an alternate listed as the main line


def apart(one, two):
    """How far apart two main lines are, as a share of their middle."""
    return abs(one - two) / ((one + two) / 2) if one and two else 0


def true_main(quote):
    # Both sides priced: DraftKings' college numbers come with no under and can be an alternate (Jan 2: Aiden Flora's 120+
    # was stored as his main line while the real one was 102+), so a one-sided number is never half of a gap.
    return (bool(quote) and bool(quote.get('line')) and quote.get('over') is not None and quote.get('under') is not None
            and MAIN[0] <= quote['over'] <= MAIN[1])


def compare(books):
    """Every big gap in one game's books: {'draftkings': markets, 'fanduel': markets}."""
    out = []
    for stat in STATS:
        fanduel = {players.plain(name): quote for name, quote in (books.get('fanduel', {}).get(stat) or {}).items()}
        for name, mine in (books.get('draftkings', {}).get(stat) or {}).items():
            theirs = fanduel.get(players.plain(name))
            if not true_main(mine) or not true_main(theirs) or apart(mine['line'], theirs['line']) < LEAST:
                continue
            low, high = (('DraftKings', mine), ('FanDuel', theirs))[::1 if mine['line'] < theirs['line'] else -1]
            out.append({'player': name, 'stat': stat, 'book': low[0], 'line': low[1]['line'], 'odds': low[1]['over'],
                        'other': high[0], 'otherLine': high[1]['line'], 'otherOdds': high[1]['over'],
                        'gap': apart(mine['line'], theirs['line'])})
    return out


def upcoming(now, root=ROOT, within=WITHIN):
    """The newest stored capture of each game that kicks off soon (16 hours unless asked)."""
    latest = {}
    for league in ('nfl', 'cfb'):
        for path in boxscores.parts(Path(root) / 'data/prop-odds', f'{league}-{players.season_of(now)}'):
            with path.open(encoding='utf-8') as lines:
                for text in lines:
                    if not text.strip():
                        continue
                    row = json.loads(text)
                    if timedelta() < gates.when(row['kickoff']) - now <= within and gates.when(row['retrievedAt']) <= now:
                        latest[row['gameId']] = row
    return latest


def board(now=None, root=ROOT):
    now = now or datetime.now(timezone.utc)
    out = []
    for game, row in upcoming(now, root).items():
        books = {book: (row['books'].get(book) or {}).get('markets') or {} for book in players.BOOKS}
        out += [dict(found, gameId=game, kickoff=row['kickoff'], readAt=row['retrievedAt']) for found in compare(books)]
    return sorted(out, key=lambda found: -found['gap'])


def text(found, games=()):
    values = [g['stats'].get(found['stat']) or 0 for g in games]
    kick, read = (gates.when(found[key]).astimezone(gates.EASTERN) for key in ('kickoff', 'readAt'))
    history = f"\n  season in order {values}, average {sum(values) / len(values):.0f}" if values else ''
    return (f"{found['player']} over {found['line']:g} {players.STATS[found['stat']]}, {found['book']} {int(found['odds']):+d} "
            f"({found['other']} has {found['otherLine']:g} at {int(found['otherOdds']):+d}, {100 * found['gap']:.0f}% apart)"
            f"\n  {found['gameId']}, {kick:%a %-I:%M %p} ET, prices read {read:%-I:%M %p}{history}")


def main(now=None, root=ROOT):
    now = now or datetime.now(timezone.utc)
    found = board(now, root)
    if not found:
        print('No NFL or CFB receiving line is 15% apart at DraftKings and FanDuel in the next 16 hours.')
        return 0
    print('Receiving lines 15% or more apart. Near kickoff the over at the lower number won about 65% this season; a day ahead')
    print('it had no edge. Find what the slow book missed and check he plays, then run pick_check.py on him.\n')
    season = {league: players.finals(league, players.season_of(now), root)
              for league in {row['gameId'].split('-')[0].lower() for row in found}}
    for row in found:
        print(text(row, players.log(season[row['gameId'].split('-')[0].lower()], row['player'])))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
