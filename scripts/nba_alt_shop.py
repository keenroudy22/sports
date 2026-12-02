"""Read FanDuel's NBA alternate overs for the games a ticket needs (owner, Dec 1: shop the line).

The scheduled captures read DraftKings alternates only. Before building an NBA ticket, run this
for the legs' games: it makes at most four free SharpAPI reads at the capture's pace, asked for by
event, and appends the rungs to data/nba-capture/alt-quotes under the same checks (identity,
-1000..+200, on that book's main-line ladder). The ticket is still priced only from the store;
stored_ticket.py with "book": "best" then takes whichever book pays more for the whole ticket.
Never a wager.

Usage (through the standard wrapper, from the production checkout):
    scripts/nba_alt_shop.py --events 401910071,401910072
    scripts/nba_alt_shop.py --players "Kris Murray,Jalen Brunson"
    scripts/nba_alt_shop.py --events 401910071 --stats pts,reb       # fewer markets, more games per read
    scripts/nba_alt_shop.py --events 401910071 --book draftkings     # a game the captures have not reached
    scripts/nba_alt_shop.py --events 401910071 --spreads             # alternate spreads, both books (Dec 2)
"""
import argparse
import json
from datetime import datetime, timezone

import nba_alt_spreads
import nba_capture
import nba_player_props


def events_for(players, rows):
    """ESPN event ids for player names or athlete ids, from the stored NBA board ({who: event})."""
    found = {}
    for who in players:
        match = [r for r in rows if who in (str(r.get('athleteId')), r.get('name'))
                 or nba_player_props.normal(who) == nba_player_props.normal(r.get('name') or '')]
        events = {str(r['eventId']).removeprefix('NBA-') for r in match}
        found[who] = events.pop() if len(events) == 1 else None
    return found


def main(argv=None):
    import run
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--events', default='', help='ESPN event ids, comma-separated')
    parser.add_argument('--players', default='', help='player names or ESPN athlete ids, comma-separated')
    parser.add_argument('--book', choices=sorted(nba_player_props.BOOKS), default='fanduel')
    parser.add_argument('--stats', default=','.join(nba_player_props.ALT_STATS))
    parser.add_argument('--spreads', action='store_true', help="the games' alternate spreads at both books, not player rungs")
    args = parser.parse_args(argv)
    events = [e.strip() for e in args.events.split(',') if e.strip()]
    players = [p.strip() for p in args.players.split(',') if p.strip()]
    stats = [s.strip() for s in args.stats.split(',') if s.strip()]
    unknown = {}
    if players:
        rows = nba_player_props.build(datetime.now(timezone.utc), nba_capture.STORE, limit=None)['rows']
        for who, event in events_for(players, rows).items():
            if event:
                events.append(event)
            else:
                unknown[who] = 'no single upcoming game with a stored line for this player'
    if not events:
        print(json.dumps({'state': 'nothing-to-read', 'unknownPlayers': unknown}))
        return 1
    with run.Lock(run.CONF / 'run.lock', wait=run.RUN_LOCK_WAIT):
        run.sync()
        if args.spreads:
            result = nba_alt_spreads.shop(events)
            if result.get('captured'):
                result['commit'] = run.commit_log(datetime.now(timezone.utc), paths=('data/nba-capture/alt-spreads/',))
        else:
            result = nba_player_props.shop(events, book=args.book, stats=stats)
            if result.get('alternatesCaptured'):
                result['commit'] = run.commit_log(datetime.now(timezone.utc), paths=('data/nba-capture/alt-quotes/',))
    if unknown:
        result['unknownPlayers'] = unknown
    print(json.dumps(dict({'state': 'read'}, **result)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
