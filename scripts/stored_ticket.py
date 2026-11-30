"""The daily fun ticket from the desk's own stored leg prices (owner rulebook, Nov 29).

The desk names two to four NFL/CFB player legs from different games at one
book. Every leg is priced from the latest stored DraftKings or FanDuel capture
at that exact line and side, main line or alternate; the spec never supplies a
price. The ticket price is the cross-game parlay arithmetic (decimal odds
multiplied) and the card says so ("Combined from leg prices"). The ordinary
release worker rechecks every leg against the latest capture before each send,
and legs grade automatically from the official box score. Never a wager.

Usage (through the standard wrapper, from the production checkout):
    scripts/stored_ticket.py --spec PATH            # preview, no writes
    scripts/stored_ticket.py --spec PATH --queue    # admit to the private release queue

Spec JSON:
    {"book": "FanDuel",
     "why": "one sentence for the ticket", "risk": "the strongest way it loses",
     "legs": [{"gameId": "NFL-...", "athleteId": "...", "market": "rec",
               "line": 1.5, "direction": "over", "reason": "why this leg"}, ...]}
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
import pricing

METHOD = 'stored-price-ticket-v1'
EFFECTIVE = datetime(2026, 11, 30, 4, 0, tzinfo=timezone.utc)
LEAGUES = ('NFL', 'CFB')
BOOKS = {'DraftKings': 'draftkings', 'FanDuel': 'fanduel'}
MARKETS = ('rec', 'recYds', 'rushYds', 'car', 'passYds', 'att', 'cmp')
LEGS = (2, 4)
PRICE_RANGE = (250, 1200)        # the rulebook's "about +300 to +1000"
LEG_PRICE_RANGE = (-600, 250)
CAPTURE_AGE = timedelta(hours=6)
HOLD = timedelta(hours=2)
RELEASE_MARGIN = timedelta(minutes=15)
STAKE = .25
MIN_TEXT = 20


def decimal(odds):
    return 1 + odds / 100 if odds > 0 else 1 + 100 / abs(odds)


def american(value):
    return int(round((value - 1) * 100)) if value >= 2 else -int(round(100 / (value - 1)))


def combined(odds):
    value = 1.0
    for price in odds:
        value *= decimal(price)
    return american(value)


def text(value):
    return isinstance(value, str) and len(value.strip()) >= MIN_TEXT


def leg_quote(record, book, name, market, line, direction):
    """(odds, alternate) at this exact line and side in one stored capture, or (None, None)."""
    offer = (((record or {}).get('books') or {}).get(BOOKS.get(book)) or {}).get('markets', {}) \
        .get(market, {}).get(name)
    if not isinstance(offer, dict):
        return None, None
    if offer.get('line') == line and isinstance(offer.get(direction), (int, float)) \
            and isinstance(offer.get('over' if direction == 'under' else 'under'), (int, float)):
        return int(offer[direction]), False
    for rung in offer.get('alternates') or []:
        if isinstance(rung, dict) and rung.get('line') == line and isinstance(rung.get(direction), (int, float)):
            return int(rung[direction]), True
    return None, None


def title(name, market, line, direction):
    words = pricing.WORDS.get(market, market)
    if direction == 'over' and float(line) == int(line) + 0.5:
        return f'{name} {int(line + 0.5)}+ {words}'
    return f'{name} {direction} {float(line):g} {words}'


def price_legs(legs, book, ctx, now):
    """Priced legs from the latest stored capture, or (None, reason)."""
    priced = []
    for index, leg in enumerate(legs, 1):
        game = ctx.games.get(leg.get('gameId')) or {}
        if game.get('league') not in LEAGUES:
            return None, f'Leg {index}: unknown NFL or CFB game'
        athlete = str(leg.get('athleteId') or '')
        name = ctx.names.get(athlete) or leg.get('player')
        if not name or (leg.get('player') and leg['player'] != name):
            return None, f'Leg {index}: player identity does not match the roster ({name or "unknown"})'
        if leg.get('market') not in MARKETS or leg.get('direction') not in ('over', 'under'):
            return None, f'Leg {index}: unsupported market or side'
        try:
            line = float(leg['line'])
        except (KeyError, TypeError, ValueError):
            return None, f'Leg {index}: line is missing'
        if line != int(line) + 0.5:
            return None, f'Leg {index}: use a half-point line so the leg cannot push'
        record = ctx.prop_odds.get(game['id'])
        try:
            seen = gates.when((record or {}).get('retrievedAt'))
        except (TypeError, ValueError):
            seen = None
        if not seen or not timedelta(minutes=-1) <= now - seen <= CAPTURE_AGE:
            return None, f'Leg {index}: no {book} capture within six hours for this game'
        odds, alternate = leg_quote(record, book, name, leg['market'], line, leg['direction'])
        if odds is None:
            return None, (f"Leg {index}: {book} has no stored price for {name} {leg['direction']} "
                          f"{line:g} {pricing.WORDS.get(leg['market'], leg['market'])}; pick a listed line")
        if not LEG_PRICE_RANGE[0] <= odds <= LEG_PRICE_RANGE[1]:
            return None, f'Leg {index}: {odds:+d} is outside the {LEG_PRICE_RANGE[0]} to +{LEG_PRICE_RANGE[1]} leg range'
        if leg.get('odds') is not None and int(leg['odds']) != odds:
            return None, f"Leg {index}: price moved from {int(leg['odds']):+d} to {odds:+d}; re-rank"
        if not text(leg.get('reason')):
            return None, f'Leg {index}: a specific reason (role, opponent or price) is required'
        priced.append({'id': f"stored-{game['id']}-{athlete}-{leg['market']}-{line:g}-{leg['direction']}",
                       'title': title(name, leg['market'], line, leg['direction']),
                       'gameId': game['id'], 'athleteId': athlete, 'player': name, 'market': leg['market'],
                       'direction': leg['direction'], 'line': line, 'odds': odds, 'book': book,
                       'kickoff': game['kickoff'], 'observedAt': gates.stamp(seen),
                       'marketWindow': 'Full game', 'alternate': alternate, 'reason': leg['reason'].strip()})
    return priced, None


def refusal(pick, ctx, now=None, *, send_recheck=False):
    """Route-specific holds: shape, timing, one league's football legs and current leg prices."""
    now = now or ctx.now
    if now < EFFECTIVE:
        return 'Stored-price fun tickets are not effective at this clock'
    legs = pick.get('legs') or []
    if not LEGS[0] <= len(legs) <= LEGS[1]:
        return 'A fun ticket has two to four legs'
    if len({leg.get('gameId') for leg in legs}) != len(legs):
        return 'Every leg must come from a different game'
    if pick.get('book') not in BOOKS or any(leg.get('book') != pick['book'] for leg in legs):
        return 'One book, DraftKings or FanDuel, for every leg'
    if pick.get('riskUnits') != STAKE or pick.get('parlayType') != 'longshot':
        return 'A fun ticket is a 0.25u longshot'
    if not text(pick.get('why')) or not text(pick.get('risk')):
        return 'A specific ticket reason and countercase are required'
    starts = []
    for leg in legs:
        game = ctx.games.get(leg.get('gameId')) or {}
        try:
            kickoff = gates.when(game.get('kickoff'))
        except (TypeError, ValueError):
            return 'Leg kickoff is missing'
        if game.get('state') not in (None, 'pre') or kickoff <= now + RELEASE_MARGIN:
            return 'A leg has started or is inside its release cutoff'
        starts.append(kickoff)
    if not send_recheck and gates.eastern_date(min(starts)) != gates.eastern_date(now):
        return 'Fun tickets are admitted on game day'
    current, held = price_legs([dict(leg, odds=None) for leg in legs], pick['book'], ctx, now)
    if held:
        return held
    for leg, now_leg in zip(legs, current):
        if now_leg['odds'] < leg['odds']:
            return f"{leg['title']} moved from {leg['odds']:+d} to {now_leg['odds']:+d}; the ticket price no longer holds"
    if combined([leg['odds'] for leg in legs]) != pick.get('odds'):
        return 'Ticket price must be the product of its leg prices'
    if not PRICE_RANGE[0] <= pick['odds'] <= PRICE_RANGE[1]:
        return f'A fun ticket prices +{PRICE_RANGE[0]} to +{PRICE_RANGE[1]}'
    return None


def rule(candidate, ctx):
    held = refusal(candidate, ctx) if candidate.get('selectionMethod') == METHOD else None
    return gates.Decision(held is None, 'stored_price_ticket', held or 'stored leg prices and timing clear')


def build(spec, ctx, now):
    """(pick, None) when the route and every shared ticket gate clear, else (None, reason)."""
    book = spec.get('book')
    if book not in BOOKS:
        return None, 'Book must be DraftKings or FanDuel'
    legs, held = price_legs(spec.get('legs') or [], book, ctx, now)
    if held:
        return None, held
    legs.sort(key=lambda leg: (leg['kickoff'], leg['title']))
    leagues = {ctx.games[leg['gameId']]['league'] for leg in legs}
    if len(leagues) != 1:
        return None, 'Keep every leg in one league'
    league = leagues.pop()
    odds = combined([leg['odds'] for leg in legs])
    first_kickoff = min(gates.when(leg['kickoff']) for leg in legs)
    digest = hashlib.sha256(json.dumps([[l['id'], l['odds']] for l in legs]).encode()).hexdigest()[:12]
    day = gates.eastern_date(first_kickoff).isoformat()
    pick = {'id': f'{league}-{day}-fun-{digest}', 'title': f'{len(legs)}-leg fun ticket at {book}',
            'status': 'active', 'favorite': False, 'parlayType': 'longshot', 'parlayStyle': 'stored-fun',
            'selectionMethod': METHOD, 'riskUnits': STAKE, 'legs': legs, 'book': book, 'odds': odds,
            'gameIds': [leg['gameId'] for leg in legs], 'firstKickoff': gates.stamp(first_kickoff),
            'quotedAt': min(leg['observedAt'] for leg in legs), 'admittedAt': gates.stamp(now),
            'quoteType': 'capture', 'priceEstimated': True,
            'expiresAt': gates.stamp(min(now + HOLD, first_kickoff - RELEASE_MARGIN)),
            'confidence': 1, 'why': spec.get('why', '').strip(), 'risk': spec.get('risk', '').strip(),
            'correlation': 'One leg per game; the price multiplies the stored leg prices.',
            'edge': (f'For fun: {len(legs)} legs from different games at {book}, priced from the stored '
                     f'leg prices and multiplied to {odds:+d}. A 0.25u ticket, tracked apart from the straights.'),
            'cutoff': 'Each leg is checked against the latest capture before it posts.',
            'sources': sorted({f"https://www.espn.com/{'nfl' if league == 'NFL' else 'college-football'}/game/_/gameId/"
                               f"{leg['gameId'].split('-')[-1]}" for leg in legs})}
    held = refusal(pick, ctx, now)
    if held:
        return None, held
    ok, decisions = gates.admit(dict(pick, league=league), ctx)
    if not ok:
        return None, '; '.join(f'{d.rule}: {d.reason}' for d in decisions if not d.ok)
    pick['jurisdictionVerified'] = any(d.rule == 'cfb_jurisdiction' and (d.data or {}).get('jurisdictionVerified')
                                       for d in decisions)
    return pick, None


def enqueue(pick, ctx, now, conf):
    """Draft, render and reserve through the ordinary private release queue."""
    import dossier
    import release_queue
    import run
    import x_post
    league = ctx.games[pick['gameIds'][0]]['league']
    run.write_prose(pick, ctx, [])
    pick['dossier'] = dossier.ticket(pick, now)
    folder = Path(conf) / 'x-drafts'
    folder.mkdir(parents=True, exist_ok=True)
    first = dict(ctx.first, **{pick['id']: dict(pick, league=league, publishedAt=gates.stamp(now), kind='parlays')})
    x_post.do_draft(pick['id'], now, first, ctx.latest, ctx.games, out=folder)
    target = folder / f"{pick['id']}.png"
    target.unlink(missing_ok=True)
    try:
        run.render_private_play_card(pick['id'], dict(pick, publishedAt=gates.stamp(now)),
                                     ctx.games[pick['gameIds'][0]], ctx.games, ctx, now, target)
    except (OSError, RuntimeError, run.ReleaseArtifactError) as error:
        run.log(f'Fun ticket card awaits normal artifact recovery ({type(error).__name__})')
    added = release_queue.enqueue(conf, [(league, 'parlays', pick)], {}, [], folder, now, games=ctx.games)
    if not added:
        return None, 'Already queued or public; no duplicate admission'
    return pick, None


def main():
    import argparse
    import release_queue
    import run
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--spec', required=True, type=Path)
    parser.add_argument('--queue', action='store_true', help='admit to the private release queue; never a wager')
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding='utf-8'))

    def attempt():
        now = datetime.now(timezone.utc)
        ctx = gates.Stores().as_of(now)
        release_queue.merge_context(ctx, run.CONF)
        pick, held = build(spec, ctx, now)
        if pick and args.queue:
            pick, held = enqueue(pick, ctx, now, run.CONF)
        return pick, held

    if args.queue:
        with run.Lock(run.CONF / 'run.lock', wait=run.RUN_LOCK_WAIT):
            run.sync()
            pick, held = attempt()
    else:
        pick, held = attempt()
    print(json.dumps({'state': 'held' if held else 'admitted-private' if args.queue else 'preview',
                      'id': pick.get('id') if pick else None,
                      'terms': ({key: pick.get(key) for key in ('title', 'book', 'odds', 'riskUnits')}
                                | {'legs': [f"{l['title']} ({l['odds']:+d})" for l in pick['legs']]}
                                if pick else None),
                      'reason': held}))
    return 1 if held else 0


if __name__ == '__main__':
    raise SystemExit(main())
