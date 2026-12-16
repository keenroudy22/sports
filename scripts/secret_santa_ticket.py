"""Secret Santa's next step from the desk's stored prices (owner, Nov 30). Private and website-only.

The owner's private paper challenge: roll a simulated $20 toward $10,000 by Christmas with one leg, or two from
different games, priced -270 or better. A leg is a player prop or a team to win. This command prices every leg from the
stored DraftKings or FanDuel capture (football: the main line or a listed alternate; NBA: the DraftKings main line; a
team's moneyline: DraftKings only), multiplies a two-leg
ticket the way the books price a cross-game ticket, writes the entry in the shape scripts/secret_santa.py validates,
and with --publish appends it to data/secret-santa.json only after the full site build accepts it. It never posts to
X or Discord and is never a wager.

Usage (through the standard wrapper, from the production checkout):
    scripts/secret_santa_ticket.py --spec PATH             # preview
    scripts/secret_santa_ticket.py --spec PATH --publish   # append, rebuild the site, commit and push
    scripts/secret_santa_ticket.py --spec PATH --swap "why" [--publish]
                                                           # replace the open step before its first leg starts;
                                                           # the original stays in the history as withdrawn
    scripts/secret_santa_ticket.py --spec PATH --restart [--publish]
                                                           # owner's go-ahead only: a fresh simulated $20 run whose
                                                           # first step is this one, after a graded loss ended the last
    scripts/secret_santa_ticket.py --spec PATH --cashout "WHY" [--publish]
                                                           # owner's go-ahead only: the losing step shows as cashed
                                                           # out and the run goes on with the balance it rode with

Spec JSON:
    {"book": "DraftKings", "reason": "two or three sentences in Kook'n's voice",
     "legs": [{"gameId": "NFL-401873084", "athleteId": "4430807", "stat": "rushYds", "side": "over", "line": 59.5,
               "review": {"workload": "...", "availability": "...", "matchup": "...", "countercase": "...",
                          "roleSource": "https://...", "matchupSource": "https://...",
                          "availabilitySource": "https://..."}}]}
stat: rec, recYds, rushYds, passYds (NFL/CFB) or pts, reb, ast (NBA). One leg is a single; two legs come from two
different games. A team to win is {"gameId": "NFL-401873084", "team": "ATL", "market": "moneyline", "review": {...}}.
"""
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
import secret_santa
import stored_ticket

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'secret-santa.json'
BUILT = ROOT / 'site' / 'data' / 'app' / 'secret-santa.json'
SINGLE = 'single-player-rollover-v1'
BOOK_PAGES = {('DraftKings', 'NFL'): 'https://sportsbook.draftkings.com/leagues/football/nfl',
              ('DraftKings', 'CFB'): 'https://sportsbook.draftkings.com/leagues/football/ncaaf',
              ('DraftKings', 'NBA'): 'https://sportsbook.draftkings.com/leagues/basketball/nba',
              ('FanDuel', 'NFL'): 'https://sportsbook.fanduel.com/navigation/nfl',
              ('FanDuel', 'CFB'): 'https://sportsbook.fanduel.com/navigation/ncaaf',
              ('FanDuel', 'NBA'): 'https://sportsbook.fanduel.com/navigation/nba'}
LEG_RANGE = (-3000, 400)


def stamp(value):
    return value.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def team_of(leg, game, ctx):
    if game.get('league') == 'NBA':
        row = next((r for r in stored_ticket.nba_rows(ctx, ctx.now)
                    if str(r.get('athleteId')) == str(leg['athleteId'])
                    and str(r.get('eventId')).removeprefix('NBA-') == str(game['id']).removeprefix('NBA-')), None)
        return str(row.get('team')) if row else None
    return ctx.player_team.get(str(leg['athleteId']))


def build(spec, ctx, now, swap=False, restart=False, cashout=False):
    """(entry, None) for a valid next step, else (None, reason). ``swap`` replaces the step that is open now;
    ``restart`` opens a fresh run (owner's go-ahead) after a graded loss ended the last one."""
    book, legs = spec.get('book'), spec.get('legs') or []
    if book not in stored_ticket.BOOKS:
        return None, 'Book must be DraftKings or FanDuel'
    if len(legs) not in (1, 2):
        return None, 'One leg, or two legs from different games'
    if len({leg.get('gameId') for leg in legs}) != len(legs):
        return None, 'Two legs must come from two different games'
    why = lambda leg: str((leg.get('review') or {}).get('workload') or '')
    shaped = [{'gameId': leg.get('gameId'), 'team': leg.get('team'), 'market': 'moneyline', 'reason': why(leg)}
              if secret_santa.team_leg(leg) else
              {'gameId': leg.get('gameId'), 'athleteId': str(leg.get('athleteId') or ''), 'market': leg.get('stat'),
               'line': leg.get('line'), 'direction': leg.get('side'), 'reason': why(leg)} for leg in legs]
    # Rulebook: no player over into one of the 8 stingiest defenses for that stat, Santa included.
    priced, held = stored_ticket.price_legs(shaped, book, ctx, now, LEG_RANGE, stingy=True)
    if held:
        return None, held
    out = []
    for leg, quote in zip(legs, priced):
        game = ctx.games[leg['gameId']]
        league = game['league']
        home, away = str(game['home']['id']), str(game['away']['id'])
        if secret_santa.team_leg(leg):
            bet = {'teamId': quote['team'], 'market': 'moneyline', 'side': quote['direction'], 'selection': quote['title']}
        else:
            bet = {'teamId': team_of(leg, game, ctx), 'athleteId': str(leg['athleteId']), 'stat': leg['stat'],
                   'side': leg['side'], 'line': quote['line'],
                   'selection': stored_ticket.title(quote['player'], leg['stat'], quote['line'], leg['side'])}
        if bet['teamId'] not in (home, away):
            return None, f"{quote['player']}: current team does not match this game"
        name = lambda side: game[side].get('name') or game[side].get('displayName') or game[side].get('abbreviation')
        out.append({'league': league, 'eventId': str(game['id']).split('-', 1)[1], 'awayId': away, 'homeId': home,
                    **bet, 'matchup': f"{name('away')} at {name('home')}",
                    'startsAt': stamp(gates.when(game['kickoff'])), 'book': book, 'odds': quote['odds'],
                    'quoteUrl': BOOK_PAGES[(book, league)],
                    'quoteSource': f"Stored {book} price from the {quote['observedAt']} capture",
                    'review': dict(leg.get('review') or {}, checkedAt=stamp(now))})
    odds = out[0]['odds'] if len(out) == 1 else stored_ticket.combined([leg['odds'] for leg in out])
    entry = {'checkedAt': stamp(now), 'book': book, 'odds': odds, 'quoteUrl': out[0]['quoteUrl'],
             'quoteVerified': True, 'unboosted': True,
             'quoteSource': ('Stored leg price' if len(out) == 1 else
                             'Two stored leg prices multiplied, the way the book prices a two-game ticket'),
             'legs': out, 'reason': str(spec.get('reason') or '').strip()}
    if len(out) == 1:
        entry = {'format': SINGLE, **entry}
    # One player, one place: the owner follows Secret Santa beside the daily card and never doubles down.
    for leg, quote in zip(legs, priced):
        team = secret_santa.team_leg(leg)
        mine = {'market': 'moneyline'} if team else {'athleteId': str(leg['athleteId'])}
        shared = stored_ticket.overlap_refusal({'legs': [{'gameId': leg['gameId'], **mine}]}, ctx, lines=True)
        if shared:
            return None, (f"{quote['title'] if team else quote['player']}: {shared.split(';')[0]}; "
                          f"pick a different {'game' if team else 'player'} for Secret Santa")
    state = json.loads(BUILT.read_text(encoding='utf-8')) if BUILT.is_file() else {}
    if restart or cashout:
        if swap or state.get('balance') or state.get('current') or not state.get('closed'):
            return None, 'Only a run that ended on a graded loss can start again'
        rode = lost_stake(state)
        state = (dict(state, balance=rode, closed=False) if cashout and rode else
                 dict(state, balance=secret_santa.START_CENTS, closed=False, run=(state.get('run') or 0) + 1))
    if odds < secret_santa.MIN_PAIR_ODDS and not secret_santa.finishes(state.get('balance') or 0, odds):
        return None, (f'Ticket prices {odds:+d}; Secret Santa needs {secret_santa.MIN_PAIR_ODDS:+d} or better '
                      '(only a step that finishes at $10,000 may be shorter)')
    if len(entry['reason']) < 40:
        return None, 'A two- or three-sentence reason is required'
    current = state.get('current')
    if current and not swap:
        return None, 'The current Secret Santa step is still open'
    if swap and (not current or gates.when(current['startsAt']) <= now):
        return None, 'Only an open step that has not started can be replaced'
    if state.get('closed'):
        return None, 'The Secret Santa run is closed'
    try:
        secret_santa.pair_ticket(entry, gates.eastern_date(now), state.get('balance') or 1,
                                 state.get('run') or 0, 0)
    except (KeyError, TypeError, ValueError) as error:
        return None, f'Secret Santa validation: {error}'
    return entry, None


def with_button(entry, link=None, twin=None):
    """The step with its one-tap DraftKings button, when the same line is there (owner, Dec 3). The page is the only
    place it shows; a missing link never holds the step."""
    import slip_links
    play = {'id': 'secret-santa', 'book': entry['book'], 'odds': entry['odds'], 'legs': [
        {'gameId': f"{leg['league']}-{leg['eventId']}", 'league': leg['league'], 'marketType': 'moneyline',
         'title': leg['selection'], 'direction': leg['side'], 'line': 0, 'book': entry['book'], 'kickoff': leg['startsAt']}
        if secret_santa.team_leg(leg) else
        {'gameId': f"{leg['league']}-{leg['eventId']}", 'league': leg['league'], 'athleteId': leg['athleteId'],
         'player': re.split(r'\s+(?:\d|over\s|under\s)', leg['selection'], maxsplit=1, flags=re.I)[0], 'stat': leg['stat'],
         'direction': leg['side'], 'line': leg['line'], 'book': entry['book'], 'kickoff': leg['startsAt']}
        for leg in entry['legs']]}
    url = (link or slip_links.link)(play) or (twin or slip_links.twin)(play)[0]
    return dict(entry, slipUrl=url) if url else entry


def withdrawal(entries, reason, now):
    """The entry that pulls the last step, one second before the step that replaces it."""
    last = entries[-1]
    if not last.get('legs') or not str(reason or '').strip():
        raise ValueError('Name why the open step is being replaced')
    return {'withdrawStep': last['checkedAt'], 'withdrawnAt': stamp(now - timedelta(seconds=1)), 'reason': reason.strip()}


def lost_stake(state):
    """The balance the losing step rode with, from the built page."""
    rows = [row for row in state.get('history') or [] if row.get('result') == 'loss' and row.get('run') == state.get('run')]
    return rows[-1].get('balance') if rows else None


def restarted(entries, now, carry=None, reason=None):
    """The entry that opens a fresh run (or carries a cash-out) one second before the next step."""
    last = next((e for e in reversed(secret_santa.standing(entries)) if e.get('legs')), None)
    if not last:
        raise ValueError('No graded step to restart after')
    out = {'restartAfterStep': last['checkedAt'], 'openedAt': stamp(now - timedelta(seconds=1))}
    if carry is not None:
        if not str(reason or '').strip():
            raise ValueError('Say why the cash-out is carried')
        out.update(carryCents=carry, reason=reason.strip())
    return out


def publish(entry, now, swap=None, restart=False, cashout=None):
    """Append, prove the site build accepts it, then commit and push. Restores the file on failure."""
    import run
    before = DATA.read_text(encoding='utf-8')
    entries = json.loads(before)
    if swap:
        entries.append(withdrawal(entries, swap, now))
    if restart or cashout:
        carry = lost_stake(json.loads(BUILT.read_text(encoding='utf-8'))) if cashout else None
        if cashout and not carry:
            raise RuntimeError('No losing step to carry a cash-out from')
        entries.append(restarted(entries, now, carry, cashout))
    entries.append(entry)
    DATA.write_text(json.dumps(entries, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    try:
        subprocess.run([sys.executable, str(ROOT / 'scripts' / 'build_site.py')], cwd=ROOT, check=True,
                       capture_output=True, text=True)
        view = json.loads(BUILT.read_text(encoding='utf-8'))
        if (not view.get('current') or view['current'].get('odds') != entry['odds']
                or restart and view['current'].get('step') != 1 or cashout and view.get('balance') != carry):
            raise RuntimeError('the rebuilt page does not show the new step')
    except (subprocess.CalledProcessError, RuntimeError, OSError, ValueError) as error:
        DATA.write_text(before, encoding='utf-8')
        detail = getattr(error, 'stderr', '') or str(error)
        raise RuntimeError(f'Secret Santa entry refused by the site build; nothing published: {detail[-600:]}')
    run.git('add', '--', 'data/secret-santa.json', cwd=ROOT)
    run.git('commit', '--quiet', '-m', f"Publish Secret Santa step {gates.eastern_date(now).isoformat()}", cwd=ROOT)
    run.push_with_retry(run.git, ROOT)
    return view['current']


def main():
    import argparse
    import release_queue
    import run
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--spec', required=True, type=Path)
    parser.add_argument('--publish', action='store_true', help='append to the private website ledger; never a wager')
    parser.add_argument('--swap', metavar='WHY', help='replace the open step before it starts; say why')
    parser.add_argument('--restart', action='store_true', help="owner's go-ahead: a fresh $20 run after a loss")
    parser.add_argument('--cashout', metavar='WHY', help="owner's go-ahead: the lost step was cashed out; go on from its stake")
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding='utf-8'))

    def attempt():
        now = datetime.now(timezone.utc)
        ctx = gates.Stores().as_of(now)
        release_queue.merge_context(ctx, run.CONF)
        import prop_ticket_review
        ctx.games.update(prop_ticket_review.nba_fixtures(ROOT))
        return now, *build(spec, ctx, now, bool(args.swap), args.restart, bool(args.cashout))

    if args.publish:
        with run.Lock(run.CONF / 'run.lock', wait=run.RUN_LOCK_WAIT):
            run.sync()
            now, entry, held = attempt()
            current = publish(with_button(entry), now, args.swap, args.restart, args.cashout) if entry else None
    else:
        now, entry, held = attempt()
        current = None
    print(json.dumps({'state': 'held' if held else 'published' if args.publish else 'preview',
                      'reason': held, 'odds': entry and entry['odds'],
                      'legs': entry and [(leg['selection'], leg['odds']) for leg in entry['legs']],
                      'page': current}, indent=1, default=str))


if __name__ == '__main__':
    main()
