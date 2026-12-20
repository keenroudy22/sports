"""Daily tickets from the desk's own stored leg prices (owner standard, Nov 30).

Four styles, each at most once a day and 0.25u:
  fun           the daily parlay: three to six favorites, every leg -115 or shorter (and up to two college
                rushing or passing unders at their main price), +300 to +560
  daily-double  two legs (or three) as close to even money as the slate allows, -140 to +140
  double-dip    three safe legs, each about -300 to -500, that together about double the money, -130 to +130
  lotto         the long shot, any day (owner, Dec 3): five or more legs, one per game, +1000 to +3000

The desk names two to four player legs from different games at one book, all
NFL, all CFB or all NBA; a ticket may also mix NBA legs with football ones
(owner, Dec 3) and is then an NBA ticket in the NBA ledger. Football legs are priced from the latest stored DraftKings
or FanDuel capture at that exact line and side, main line or alternate. NBA
legs use that book's stored main line or, from Dec 1, a stored alternate over on
that main line's ladder (both books' NBA settlement rules are on file), and keep
the NBA hard holds. "book": "best" prices every leg at both books and takes the
one that pays more for the whole ticket (owner, Dec 1: shop the line); a ticket
stays at one book. A lotto's spec may carry a "name" ("Trophy Case"), which its post says. The spec never supplies a price. The ticket price is the cross-game parlay arithmetic (decimal odds
multiplied) and the card says so ("Combined from leg prices"). The ordinary
release worker rechecks every leg against the latest capture before each send,
and legs grade automatically from the official box score. Never a wager.

Usage (through the standard wrapper, from the production checkout):
    scripts/stored_ticket.py --spec PATH            # preview, no writes
    scripts/stored_ticket.py --spec PATH --queue    # admit to the private release queue
    scripts/stored_ticket.py --style daily-double --spec PATH [--queue]
    scripts/stored_ticket.py --style double-dip --spec PATH [--queue]
    scripts/stored_ticket.py --style lotto --spec PATH [--queue]
    scripts/stored_ticket.py --climb --spec PATH [--queue]   # the next Climb step instead

A Climb step uses the same spec: one or two NFL/CFB alternate-line legs (more
while the 80/20 format is active), priced in the Climb's current band. The
Climb's dollars, step and format come from its own ledger. Low & Slow (run 7,
owner Dec 11) takes one or two legs from different games, main lines or
alternates (team moneylines and spreads welcome), -450 to -250 combined.

Spec JSON ("book": "DraftKings", "FanDuel" or "best"):
    {"book": "best",
     "why": "one sentence for the ticket", "risk": "the strongest way it loses",
     "legs": [{"gameId": "NFL-...", "athleteId": "...", "market": "rec",
               "line": 1.5, "direction": "over", "reason": "why this leg"}, ...]}
NBA legs: gameId "NBA-<event>", athleteId, market pts|reb|ast, direction, reason;
line is optional: the book's current main line, or a lower (or higher) over that the
book lists as an alternate in the store (pick_check shows both books' rungs; FanDuel's
arrive when scripts/nba_alt_shop.py reads the legs' games).

A leg can also be a team (owner, Dec 2: "you can take game spreads and ml for parlays too ...
you can mixmatch them"), one leg per game like any other:
    {"gameId": "NBA-...", "team": "LAL", "market": "moneyline", "reason": "why this team"}
    {"gameId": "NFL-...", "team": "DAL", "market": "spread", "reason": "why this team"}
    {"gameId": "NBA-...", "team": "OKC", "market": "spread", "line": -5.5, "reason": "why this team"}
Without "line" a spread is the book's main one. With it, a different number is the book's own stored
alternate ("I feel like thunder alt spread would be better"). Football captures store alternates at
both books; for NBA run scripts/nba_alt_shop.py --events <id> --spreads first, which prints every
rung. Football moneylines are stored at both books (FanDuel's since Dec 4); NBA moneylines and main
spreads are DraftKings. Alternates and football spreads need a half point, so the leg cannot push.
"""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
import pricing

METHOD = 'stored-price-ticket-v1'
SANTA = Path(__file__).resolve().parents[1] / 'data' / 'secret-santa.json'
EFFECTIVE = datetime(2026, 11, 30, 4, 0, tzinfo=timezone.utc)
LEAGUES = ('NFL', 'CFB')
NBA_MARKETS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists'}
NBA_HARD_HOLDS = ('Availability: ', 'Availability sources disagree', 'Current roster verification needed',
                  'Schedule update needed', 'Books disagree sharply')
BOOKS = {'DraftKings': 'draftkings', 'FanDuel': 'fanduel'}
BEST = 'best'          # shop both books and keep the better combined price (owner, Dec 1)
GAME_LINES = ('moneyline', 'spread')
MARKETS = ('rec', 'recYds', 'rushYds', 'car', 'passYds', 'att', 'cmp')
STYLES = {
    # Owner standard, Nov 30: "Daily 500-1000 parlay (shoot for higher if you can)".
    # Owner, Nov 30 (later): "less risky, alt lines or moneylines": favorites only, +300 and up.
    # Owner, Dec 1: "the parlays I've been hitting, 50->300 and 100->500... those have been the big winners."
    # The daily parlay is +300 to +500 every day; long prices belong to the lotto.
    # Owner's slips, Nov 27-30: every winner was built from legs of -195 or shorter; every loser carried a
    # coin-flip leg (ECU -137, SMU -136) or too many legs (7 of 8). Legs are -200 or shorter, except one
    # conviction leg down to -130 (owner, Dec 1: "if you have full confidence in a spread or money line
    # then we can make that a leg. It makes a 3 leg parlay safer and better odds").
    # Owner, Dec 5, re-sending the +561, +314 and +337 slips: "Here's what I meant for parlays early mid late."
    # Three or four team legs, each about -115 to -275, the ticket +300 to +560. Every leg -115 or shorter
    # replaces the one-conviction-leg rule; the two college unders at their main price stay.
    # Audit Dec 14: the code allowed 6 legs and -600 legs; the rulebook says 3 or 4 legs, each about -115 to -275.
    'fun': {'parlayStyle': 'stored-fun', 'legs': (3, 4), 'price': (300, 560), 'legPrice': (-300, -115),
            'heavy': -115, 'convictionLegs': 0, 'spotLegs': 2,
            'word': 'fun ticket', 'slug': 'fun'},
    # Two favorites near even money. Stored NBA prices are main lines only, so the
    # window is a little wider than the old reviewed -115..+115.
    # Owner, Dec 5, after Tatum 6+ rebounds at -450 rode with a -108 coin flip: "I'd much rather be two solid bets."
    # Two legs that each carry weight, about -150 to -350 apiece; no near-lock padding a coin flip.
    'daily-double': {'parlayStyle': 'daily-double', 'legs': (2, 2), 'price': (-140, 140), 'legPrice': (-350, -150),
                     'word': 'Daily Double', 'slug': 'dd'},
    # Owner, Dec 19: "3 -400 ish to where we get double back." Three stored legs of -340 to -450 at random hit about
    # 44% of the time and the ticket needs about 51%. December's NBA alternates at that price: spreads 83% (43 games),
    # points 79%, assists 75%, rebounds 72%, against 80% needed. So team lines and points only until 20 are graded.
    'double-dip': {'parlayStyle': 'double-dip', 'legs': (3, 3), 'price': (-130, 130), 'legPrice': (-500, -300),
                   'markets': ('moneyline', 'spread', 'pts'), 'word': 'Double Dip', 'slug': 'dip'},
    # Owner, Dec 3: "I LOVE lottos like 1-3k odds randomly. And especially on big slate football days."
    # Before that: Saturday/Sunday football only, 8+ legs, +1500 or longer.
    # Rulebook (Dec 5): a lotto is +1000 to +3000 with five or more legs (audit Dec 14: the cap was +1,000,000).
    # Owner, Dec 16: the player-alt lotto they bet carried KAT 9+ rebounds at about -630, so a lotto leg may go to -650.
    'lotto': {'parlayStyle': 'stored-lotto', 'legs': (5, 16), 'price': (1000, 3000), 'legPrice': (-650, 400),
              'word': 'lotto', 'slug': 'lotto'},
}
BY_PARLAY_STYLE = {value['parlayStyle']: key for key, value in STYLES.items()}
LEGS = STYLES['fun']['legs']
PRICE_RANGE = STYLES['fun']['price']
# Dec 4: at this season's stored prices the cheap alternate overs lost 6 to 12% a leg, while college rushing and
# passing unders against a stingy defense made about 10% at -114 (prop_spots.py). Two of those and a favorite is a
# better +300 ticket than four alternates, so the daily parlay takes up to two of them.
SPOT_MARKETS = ('rushYds', 'passYds')
SPOT_PRICE = 110
LEG_PRICE_RANGE = (-600, 250)      # what a stored leg may be priced at all; each style narrows it
CAPTURE_AGE = timedelta(hours=6)
HOLD = timedelta(hours=2)
RELEASE_MARGIN = timedelta(minutes=15)
STAKE = .25
MIN_TEXT = 20
ESPN = {'NFL': 'nfl', 'CFB': 'college-football', 'NBA': 'nba'}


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


def player_record(ctx, game_id, book, now, name, market, line, direction):
    """The newest read that prices this exact player line, falling back past a newer read that lists only main lines.

    Dec 13: a 12:04 read carried Lions and Bears main player lines but no alternates and hid the 10:04 ladders.
    An older read counts only while its main line for this player matches the newest one, so a moved market
    never revives a stale alternate. The newest read that carries this market at this book must still list the
    player's main line: a player missing from it (props pulled, say) never revives an older quote (audit Dec 14).
    """
    newest = book_record(ctx, game_id, book, now)
    key = BOOKS.get(book, book)
    def offers(row):
        return ((((row or {}).get('books') or {}).get(key) or {}).get('markets') or {}).get(market) or {}
    def main(row):
        offer = offers(row).get(name)
        return offer.get('line') if isinstance(offer, dict) else None
    if leg_quote(newest, book, name, market, line, direction)[0] is not None:
        return newest
    rows = []
    for row in (getattr(ctx, 'prop_odds_history', None) or {}).get(game_id) or []:
        try:
            at = gates.when(row['retrievedAt'])
        except (KeyError, TypeError, ValueError):
            continue
        if now is None or at <= now:
            rows.append((at, row))
    rows.sort(key=lambda pair: pair[0], reverse=True)
    # The current market is the newest read that lists this market at this book at all; a read of other markets
    # or of game lines only says nothing about it.
    carrying = next((row for _, row in rows if offers(row)), newest)
    current = main(carrying)
    if current is None:
        return newest
    for _, row in rows:
        if leg_quote(row, book, name, market, line, direction)[0] is None:
            continue
        if main(row) != current:
            return newest
        return row
    return newest


def title(name, market, line, direction):
    words = NBA_MARKETS.get(market) or pricing.WORDS.get(market, market)
    if direction == 'over' and float(line) == int(line) + 0.5:
        return f'{name} {int(line + 0.5)}+ {words}'
    return f'{name} {direction} {float(line):g} {words}'


def nba_rows(ctx, now):
    """The stored NBA price rows, read once per context."""
    rows = getattr(ctx, 'nba_rows', None)
    if rows is None:
        import nba_capture
        import nba_player_props
        rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
        ctx.nba_rows = rows
    return rows


def nba_alternates(ctx, now):
    """The stored alternate ladders at both books, read once per context."""
    ladders = getattr(ctx, 'nba_alternates', None)
    if ladders is None:
        import nba_capture
        import nba_player_props
        ladders = nba_player_props.alternates(nba_capture.STORE, now)
        ctx.nba_alternates = ladders
    return ladders


def price_nba_alternate(index, leg, row, line, ctx, now, book='DraftKings'):
    """An NBA leg at a stored alternate on that book's current main-line ladder (owner, Dec 1)."""
    import nba_player_props
    import sharp_odds
    if leg['direction'] != 'over':
        return None, f"Leg {index}: {book} lists NBA alternates as overs only; the main line is {row['line']:g}"
    key = (str(row['eventId']).removeprefix('NBA-'), str(row['athleteId']), leg['market'], book)
    ladder = [r for r in nba_alternates(ctx, now).get(key) or [] if r.get('side') == 'over']
    rung = next((r for r in ladder if r.get('line') == line), None)
    if not rung:
        offered = ', '.join(f"{r['line']:g} {int(r['odds']):+d}" for r in ladder)
        missing = ('no alternates captured for this game yet' + ('; scripts/nba_alt_shop.py reads them'
                                                                  if book == 'FanDuel' else '') + ')')
        return None, (f"Leg {index}: no stored {book} alternate at {line:g} (main line {row['line']:g}; "
                      + (f'alternates {offered})' if offered else missing))
    if not (nba_player_props.fresh(rung.get('sourceAt'), now, 4) and nba_player_props.fresh(rung.get('retrievedAt'), now, 4)):
        return None, f"Leg {index}: the stored {book} alternate at {line:g} needs renewal (read {rung.get('retrievedAt')})"
    kept = sharp_odds.consistent({'line': row['line'], 'over': row.get('over'),
                                  'alternates': [{'line': r['line'], 'over': int(r['odds'])} for r in ladder]})
    if line not in [r['line'] for r in kept]:
        return None, (f"Leg {index}: the {line:g} alternate at {int(rung['odds']):+d} does not fit the current "
                      f"main line {row['line']:g} at {row.get('over')}; re-rank")
    return {'line': float(line), 'odds': int(rung['odds']), 'player': row['name'], 'team': row.get('team'),
            'observedAt': rung['sourceAt'], 'alternate': True}, None


def price_nba_leg(index, leg, book, game, ctx, now):
    """One NBA leg at that book's stored main line or alternate, with the NBA hard holds."""
    import nba_player_props
    if book not in BOOKS:
        return None, 'NBA tickets use DraftKings or FanDuel, the books whose settlement rules are on file'
    if leg.get('market') not in NBA_MARKETS or leg.get('direction') not in ('over', 'under'):
        return None, f'Leg {index}: NBA legs are points, rebounds or assists, over or under'
    event, athlete = str(game['id']).removeprefix('NBA-'), str(leg.get('athleteId') or '')
    row = next((r for r in nba_rows(ctx, now) if str(r.get('eventId')).removeprefix('NBA-') == event
                and str(r.get('athleteId')) == athlete and r.get('stat') == leg['market']
                and r.get('book') == book), None)
    if not row:
        return None, f'Leg {index}: no stored {book} line for that player and stat'
    if leg.get('player') and nba_player_props.normal(leg['player']) != nba_player_props.normal(row.get('name') or ''):
        return None, f"Leg {index}: player identity does not match the stored line ({row.get('name')})"
    try:
        line = float(leg['line']) if leg.get('line') is not None else float(row['line'])
    except (TypeError, ValueError):
        return None, f'Leg {index}: the line must be a number'
    if row.get('hold') and str(row['hold']).startswith(NBA_HARD_HOLDS):
        return None, f"Leg {index}: hard hold: {row['hold']}"
    role = row.get('currentRole') or {}
    if role.get('games', 0) < 3 or type(role.get('medianMinutes')) not in (int, float) or role['medianMinutes'] < 15:
        return None, f'Leg {index}: three current role observations and meaningful minutes required'
    if not nba_player_props.fresh(row.get('sourceAt'), now, 4):
        return None, f'Leg {index}: stored {book} price needs renewal'
    import nba_reviewed_props
    if nba_reviewed_props.against_projection(leg['direction'], line,
                                             (row.get('projection') or {}).get('value'), leg['market']):
        return None, f"Leg {index}: our projection ({row['projection']['value']:g}) is on the other side of {line:g}"
    if line != row.get('line'):
        return price_nba_alternate(index, leg, row, line, ctx, now, book)
    side, other = leg['direction'], 'under' if leg['direction'] == 'over' else 'over'
    if not all(type(row.get(key)) in (int, float) for key in (side, other)):
        return None, f'Leg {index}: no two-sided {book} price at this line'
    return {'line': float(row['line']), 'odds': int(row[side]), 'player': row['name'], 'team': row.get('team'),
            'observedAt': row['sourceAt'], 'alternate': False}, None


def team_side(game, leg):
    """'home' or 'away' for the team a leg names by abbreviation, name, school or team id, else None."""
    if leg.get('direction') in ('home', 'away'):
        return leg['direction']
    wanted = str(leg.get('team') or '').strip().lower()
    if not wanted:
        return None
    found = [side for side in ('home', 'away')
             if wanted in {str((game.get(side) or {}).get(key) or '').strip().lower() for key in
                           ('id', 'abbreviation', 'name', 'short', 'shortName', 'displayName', 'school')}]
    return found[0] if len(found) == 1 else None


def team_name(game, side):
    """The team as a post and a card say it: "Lakers", "Rams", "Ohio State"."""
    import pick_card
    team = game.get(side) or {}
    if game.get('league') == 'NBA':
        return team.get('shortName') or team.get('name') or team.get('abbreviation') or ''
    return pick_card.team_label(team, game.get('league'))


def nba_game_lines(ctx):
    """The newest stored game line per (event, book), read once per context."""
    lines = getattr(ctx, 'nba_game_lines', None)
    if lines is None:
        import nba_capture
        lines = nba_capture.latest_quotes(nba_capture.STORE / 'quotes', lambda row: (str(row['eventId']), row['book']))
        ctx.nba_game_lines = lines
    return lines


def read_later(first, second):
    """Whether read time `first` is after `second`; an unreadable `second` loses, an unreadable `first` never wins."""
    try:
        mine = gates.when(first)
    except (TypeError, ValueError):
        return False
    try:
        return mine > gates.when(second)
    except (TypeError, ValueError):
        return True


def book_record(ctx, game_id, book, now=None, game_markets=False):
    """The latest stored prop capture that has this book's prices for the game, read at or before now.

    With game_markets, only a read that holds this book's game lines (moneyline, spreads and their alternates)
    counts. Dec 13: a 12:04 player-prop-only read hid the 9:59 DraftKings alternate spreads for every 1 PM game.

    A later read of the other book alone must not hide them (Dec 5: an 11:00 FanDuel-only read hid DraftKings'
    9:22 Wake Forest-Miami prices, and a queued DraftKings ticket would have failed its release recheck). The
    record keeps its own retrievedAt, so the six-hour age check still reads the real time of that book's prices.
    """
    now = now or getattr(ctx, 'now', None)
    key = BOOKS.get(book, book)
    best, best_at = None, None
    for row in (getattr(ctx, 'prop_odds_history', None) or {}).get(game_id) or []:
        entry = (row.get('books') or {}).get(key) or {}
        if not (entry.get('markets') or entry.get('gameMarkets')):
            continue
        if game_markets and (entry.get('gameMarkets') or {}).get('schemaVersion') != 1:
            continue
        try:
            at = gates.when(row['retrievedAt'])
        except (KeyError, TypeError, ValueError):
            continue
        if (now is None or at <= now) and (best_at is None or at > best_at):
            best, best_at = row, at
    return best or ctx.prop_odds.get(game_id) or {}


def game_line_offer(game, market, side, book, ctx, now):
    """(line, odds, other side's odds, observed at) at the book's stored main line, or None."""
    other = 'away' if side == 'home' else 'home'
    if game.get('league') == 'NBA':
        seen, row = nba_game_lines(ctx).get((str(game['id']).removeprefix('NBA-'), book), (None, {}))
        current = row.get('current') or {}
        mine, theirs = current.get(side) or {}, current.get(other) or {}
        if market == 'moneyline':
            return 0.0, mine.get('moneyline'), theirs.get('moneyline'), seen
        if not row:                         # the captures keep DraftKings; an alternate read stores FanDuel's main line too
            rungs, read = spread_ladder(game, side, book, ctx, now, alternates=False)
            return (*rungs[0], read) if rungs else None
        if type(mine.get('spreadLine')) not in (int, float) or theirs.get('spreadLine') != -mine['spreadLine']:
            return None
        return float(mine['spreadLine']), mine.get('spreadPrice'), theirs.get('spreadPrice'), seen
    if market == 'moneyline':
        import build_site
        quote = build_site.market(game) or {}
        if quote.get('book') == book and type(quote.get(f'{side}ML')) in (int, float):
            return 0.0, quote[f'{side}ML'], quote.get(f'{other}ML'), game.get('marketRetrievedAt')
        record = book_record(ctx, game['id'], book, now, game_markets=True)    # ESPN has DraftKings only; the prop captures read both books
        markets = ((record.get('books') or {}).get(BOOKS[book]) or {}).get('gameMarkets') or {}
        prices = markets.get('moneyline') or {}
        if markets.get('schemaVersion') != 1 or not prices:
            return None
        return 0.0, prices.get(f'{side}Price'), prices.get(f'{other}Price'), prices.get('observedAt')
    entry = ((ctx.odds.get(game['id']) or {}).get('books') or {}).get(BOOKS[book]) or {}
    offer, seen = entry.get('spread') or {}, entry.get('updatedAt')
    # FCS playoff games are only in the prop captures, and those read FBS main spreads too, often hours after the
    # last game-line capture (Dec 5: a 4 AM read sat unused behind a 4 PM one). Use whichever read is newer.
    record = book_record(ctx, game['id'], book, now, game_markets=True)
    markets = ((record.get('books') or {}).get(BOOKS[book]) or {}).get('gameMarkets') or {}
    captured = (markets.get('spread') or {}) if markets.get('schemaVersion') == 1 else {}
    if type(captured.get('home')) in (int, float) and (type(offer.get('home')) not in (int, float)
                                                      or read_later(captured.get('observedAt'), seen)):
        offer, seen = captured, captured.get('observedAt')
    if type(offer.get('home')) not in (int, float):
        return None
    line = float(offer['home']) if side == 'home' else -float(offer['home'])
    return line, offer.get(f'{side}Price'), offer.get(f'{other}Price'), seen


def spread_ladder(game, side, book, ctx, now, alternates=True):
    """(rungs, read at) for one team at one book: [(line, odds, other side's odds)], main line included, easiest first.

    Football captures carry both books' alternate spreads; scripts/nba_alt_shop.py --spreads reads the NBA ones.
    """
    import nba_alt_spreads
    if game.get('league') == 'NBA':
        stored = getattr(ctx, 'nba_alt_spreads', None)
        if stored is None:
            stored = ctx.nba_alt_spreads = nba_alt_spreads.latest(now=now)
        seen, row = stored.get((str(game['id']).removeprefix('NBA-'), book), (None, {}))
        spread = row.get('spread') or {}
    else:
        record = book_record(ctx, game['id'], book, now, game_markets=True)
        markets = ((record.get('books') or {}).get(BOOKS[book]) or {}).get('gameMarkets') or {}
        spread, seen = markets.get('spread') or {}, record.get('retrievedAt')
        if markets.get('schemaVersion') != 1:
            spread = {}
    if not spread:
        return [], None
    return nba_alt_spreads.rungs(spread if alternates else dict(spread, alternates=[]), side), seen


def alternate_offer(index, game, side, line, book, main, ctx, now):
    """An alternate spread at the book's own stored price: ((line, odds, other, read at), None) or (None, reason)."""
    rungs, seen = spread_ladder(game, side, book, ctx, now)
    usable = [rung for rung in rungs if rung[0] % 1 == .5]
    found = next((rung for rung in usable if rung[0] == line), None)
    if not found:
        offered = ', '.join(f'{at:+g} {int(odds):+d}' for at, odds, _ in usable if -600 <= odds <= 150)
        how = ('run scripts/nba_alt_shop.py --spreads for this game' if game.get('league') == 'NBA'
               else 'the football captures read them')
        return None, (f"Leg {index}: no stored {book} spread at {line:+g} (main {main[0]:+g}; "
                      + (f'alternates {offered})' if offered else f'no alternates stored yet, {how})'))
    # More points must cost more and fewer points less than the main line does right now; otherwise one of them is old.
    easier, now_price = line > main[0], pricing.break_even(main[1])
    if line != main[0] and (pricing.break_even(found[1]) > now_price) != easier:
        return None, (f"Leg {index}: {line:+g} at {int(found[1]):+d} does not fit the current main spread {main[0]:+g} at "
                      f"{int(main[1]):+d}; read the alternates again")
    return (*found, seen), None


def price_game_leg(index, leg, book, game, ctx, now):
    """A team's moneyline, main spread or alternate spread at that book's stored price (owner, Dec 2)."""
    market, side = leg['market'], team_side(game, leg)
    if book not in BOOKS:
        return None, 'Tickets use DraftKings or FanDuel'
    if side is None:
        return None, f"Leg {index}: name one of the two teams in that game"
    offer = game_line_offer(game, market, side, book, ctx, now)
    if not offer or any(type(price) not in (int, float) or abs(price) < 100 for price in offer[1:3]):
        return None, f'Leg {index}: no stored {book} {market} for that game'
    held = game_offer_hold(index, market, offer, book, game, now)
    if held:
        return None, held
    alternate = False
    if market == 'spread' and leg.get('line') is not None and float(leg['line']) != offer[0]:
        offer, held = alternate_offer(index, game, side, float(leg['line']), book, offer, ctx, now)
        held = held or game_offer_hold(index, 'alternate spread', offer, book, game, now)
        if held:
            return None, held
        alternate = True
    line, odds, other, seen = offer
    if market == 'spread' and game.get('league') != 'NBA' and line != int(line) + (0.5 if line > 0 else -0.5):
        return None, f'Leg {index}: use a half-point spread so the leg cannot push (it is {line:+g})'
    name = team_name(game, side)
    return {'id': f"stored-{game['id']}-{market}-{side}" + (f'-{line:g}' if market == 'spread' else ''),
            'title': f'{name} moneyline' if market == 'moneyline' else f'{name} {line:+g}',
            'gameId': game['id'], 'team': str((game.get(side) or {}).get('id') or ''), 'marketType': market,
            'market': market, 'direction': side, 'line': line, 'odds': int(odds), 'book': book,
            'kickoff': game['kickoff'], 'observedAt': gates.stamp(gates.when(seen)), 'marketWindow': 'Full game',
            'period': 'full_game', 'alternate': alternate}, None


def game_offer_hold(index, market, offer, book, game, now):
    """Why a stored team price cannot be used: too old, or its two sides do not add up."""
    line, odds, other, seen = offer
    try:
        age = now - gates.when(seen)
    except (TypeError, ValueError):
        age = None
    limit = timedelta(hours=4) if game.get('league') == 'NBA' else CAPTURE_AGE
    if age is None or not timedelta(minutes=-1) <= age <= limit:
        return f'Leg {index}: the stored {book} {market} needs renewal (read {seen or "never"})'
    if not .99 <= pricing.break_even(odds) + pricing.break_even(other) <= 1.15:
        return f'Leg {index}: the stored {book} {market} pair does not add up'
    return None


def roster_id(name, game, ctx):
    """The one athlete ID with this exact name on either team in this game, or ''."""
    teams = {str(team) for team in ((game.get(side) or {}).get('id') for side in ('home', 'away')) if team}
    rosters = getattr(ctx, 'player_team', {}) or {}
    found = {str(aid) for aid, known in (getattr(ctx, 'names', {}) or {}).items()
             if name and known == name and rosters.get(str(aid)) is not None and str(rosters[str(aid)]) in teams}
    return found.pop() if len(found) == 1 else ''


def spot_leg(leg, ctx):
    """A college rushing or passing under: the one longer-priced leg that has made money this season."""
    return (leg.get('direction') == 'under' and leg.get('market') in SPOT_MARKETS
            and (ctx.games.get(leg.get('gameId')) or {}).get('league') == 'CFB')


def stingy_leg_refusal(index, game, team, market, direction, ctx, now, reason=None):
    """Rulebook: a player over into a defense pick_check ranks among the 8 stingiest for that stat needs the leg's
    written stingyReason (owner, Dec 16), which the priced leg keeps.

    Unders and team legs pass; an unknown team or ranking does not block.
    """
    if direction != 'over':
        return None
    import pick_check
    opponent = pick_check.opponent_of(game, team)
    if not opponent:
        return None
    held = pick_check.stingy_over_refusal(game.get('league'), opponent, market, 'over', now,
                                          root=getattr(ctx, 'root', None) or pick_check.ROOT, reason=reason)
    return f'Leg {index}: {held}' if held else None


def price_legs(legs, book, ctx, now, leg_range=LEG_PRICE_RANGE, spots=False, stingy=False):
    """Priced legs from the latest stored capture, or (None, reason).

    With stingy (the desk's own tickets: fun, Daily Double, lotto, Climb), a player over into one of the 8
    stingiest defenses for that stat is refused (rulebook). Secret Santa passes it too.
    """
    priced = []
    for index, leg in enumerate(legs, 1):
        game = ctx.games.get(leg.get('gameId')) or {}
        if leg.get('market') in GAME_LINES and game.get('league') in ESPN:
            quote, held = price_game_leg(index, leg, book, game, ctx, now)
            if held:
                return None, held
            if not leg_range[0] <= quote['odds'] <= leg_range[1]:
                return None, f"Leg {index}: {quote['odds']:+d} is outside the {leg_range[0]:+d} to {leg_range[1]:+d} leg range"
            if leg.get('odds') is not None and quote['odds'] < int(leg['odds']):     # a better price is taken (Dec 16)
                return None, f"Leg {index}: price moved from {int(leg['odds']):+d} to {quote['odds']:+d}; re-rank"
            if not text(leg.get('reason')):
                return None, f'Leg {index}: a specific reason (matchup, injuries or price) is required'
            priced.append(dict(quote, reason=leg['reason'].strip()))
            continue
        if game.get('league') == 'NBA':
            quote, held = price_nba_leg(index, leg, book, game, ctx, now)
            if held:
                return None, held
            if not leg_range[0] <= quote['odds'] <= leg_range[1]:
                return None, f"Leg {index}: {quote['odds']:+d} is outside the leg range"
            if leg.get('odds') is not None and quote['odds'] < int(leg['odds']):     # a better price is taken (Dec 16)
                return None, f"Leg {index}: price moved from {int(leg['odds']):+d} to {quote['odds']:+d}; re-rank"
            if not text(leg.get('reason')):
                return None, f'Leg {index}: a specific reason (role, opponent or price) is required'
            held = stingy and stingy_leg_refusal(index, game, quote.get('team'), leg['market'], leg['direction'], ctx, now,
                                                 leg.get('stingyReason'))
            if held:
                return None, held
            line = quote['line']
            priced.append({'id': f"stored-{game['id']}-{leg['athleteId']}-{leg['market']}-{line:g}-{leg['direction']}",
                           'title': title(quote['player'], leg['market'], line, leg['direction']),
                           'gameId': game['id'], 'athleteId': str(leg['athleteId']), 'player': quote['player'],
                           'market': leg['market'], 'direction': leg['direction'], 'line': line,
                           'odds': quote['odds'], 'book': book, 'kickoff': game['kickoff'],
                           'observedAt': quote['observedAt'], 'marketWindow': 'Full game', 'period': 'full_game',
                           'alternate': quote['alternate'], 'reason': leg['reason'].strip(), **stingy_note(leg)})
            continue
        if game.get('league') not in LEAGUES:
            return None, f'Leg {index}: unknown NFL, CFB or NBA game'
        athlete = str(leg.get('athleteId') or '') or roster_id(leg.get('player'), game, ctx)
        if not athlete:
            # Dec 13: a lotto saved with names only had no player IDs, so the news check read every
            # leg as a team bet (any quarterback news held it) and the grader could not find the player.
            return None, f"Leg {index}: give the athleteId; {leg.get('player') or 'the player'} is not one roster match in this game"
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
        record = player_record(ctx, game['id'], book, now, name, leg['market'], line, leg['direction'])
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
        top = max(leg_range[1], SPOT_PRICE) if spots and spot_leg(leg, ctx) else leg_range[1]
        if not leg_range[0] <= odds <= top:
            return None, f'Leg {index}: {odds:+d} is outside the {leg_range[0]:+d} to {leg_range[1]:+d} leg range'
        if leg.get('odds') is not None and odds < int(leg['odds']):              # a better price is taken (Dec 16)
            return None, f"Leg {index}: price moved from {int(leg['odds']):+d} to {odds:+d}; re-rank"
        if not text(leg.get('reason')):
            return None, f'Leg {index}: a specific reason (role, opponent or price) is required'
        held = stingy and stingy_leg_refusal(index, game, (getattr(ctx, 'player_team', {}) or {}).get(athlete),
                                             leg['market'], leg['direction'], ctx, now, leg.get('stingyReason'))
        if held:
            return None, held
        priced.append({'id': f"stored-{game['id']}-{athlete}-{leg['market']}-{line:g}-{leg['direction']}",
                       'title': title(name, leg['market'], line, leg['direction']),
                       'gameId': game['id'], 'athleteId': athlete, 'player': name, 'market': leg['market'],
                       'direction': leg['direction'], 'line': line, 'odds': odds, 'book': book,
                       'kickoff': game['kickoff'], 'observedAt': gates.stamp(seen),
                       'marketWindow': 'Full game', 'alternate': alternate, 'reason': leg['reason'].strip(),
                       **stingy_note(leg)})
    return priced, None


def stingy_note(leg):
    """{'stingyReason': text} when the leg carries the written reason for an over into a stingy defense."""
    note = str(leg.get('stingyReason') or '').strip()
    return {'stingyReason': note} if note else {}


def exposures(row):
    """(game, athlete) pairs a straight or a ticket puts in play; a side or moneyline is (game, 'line')."""
    out = set()
    for leg in row.get('legs') or [row]:
        if not isinstance(leg, dict):
            continue
        game = (leg.get('gameId') or (leg.get('gameIds') or [None])[0] or leg.get('eventId')
                or (row.get('gameIds') or [None])[0])
        athlete = leg.get('athleteId')
        if game and athlete:
            out.add((str(game), str(athlete)))
        elif game and (leg.get('marketType') in GAME_LINES or leg.get('market') in GAME_LINES):
            out.add((str(game), 'line'))
    return out


# Owner, Dec 5 2026, after the day's first parlays were out: "Lets rebuild what you do. Do what i asked for"
# and "This is a one time thing for me." They wanted new team-line parlays early, midday and late on a
# slate the lotto and parlays had already used. For that Eastern day only, a fun ticket may repeat a game
# line already on another ticket, and each weekend window takes a second fun ticket. Players, straights
# and Secret Santa keep their rules.
REDO_DAYS = frozenset({'2026-12-05'})


def redo_day(ticket):
    """True for a stored fun ticket on one of the owner's one-time redo days."""
    if gates.weekend_parlay_window(ticket) is None:
        return False
    first = min(gates.when(leg['kickoff']) for leg in ticket['legs']).astimezone(gates.EASTERN)
    return first.date().isoformat() in REDO_DAYS


def overlap_refusal(candidate, ctx, lines=False):
    """One player, one place a day: never the same player on a straight and a ticket, or on two tickets.

    The owner found a parlay built from four of the day's straights confusing (Nov 30), and the
    October 4 rule already bars repeated player exposure. Pending and public rows both count.
    A team's game line may sit on two tickets, or on a straight and a ticket (owner, Dec 16: not a
    rulebook rule). Secret Santa passes lines=True: a Santa game never goes in a parlay.
    """
    mine = exposures(candidate)
    if not lines:
        mine = {pair for pair in mine if pair[1] != 'line'}
    if not mine:
        return None
    rows = {**getattr(ctx, 'risk_external', {}), **getattr(ctx, 'first', {})}
    for key, row in rows.items():
        if key == candidate.get('id') or not isinstance(row, dict):
            continue
        latest = dict(row, **(getattr(ctx, 'latest', {}).get(key) or {}))
        if latest.get('withdrawn') or latest.get('status') == 'withdrawn' or latest.get('historicalImport'):
            continue
        if not (candidate.get('legs') or latest.get('legs')):
            continue                      # two straights are the ordinary card's own rules
        shared = mine & exposures(latest)
        if shared and latest.get('legs') and all(who == 'line' for _, who in shared) and redo_day(candidate):
            continue                      # the owner's one-time redo of the day's parlays
        if shared:
            word = 'this game line' if all(who == 'line' for _, who in shared) else 'this player'
            return f"{key} already has {word} today; one {word.split(' ', 1)[1]} goes on a straight or a ticket, not both"
    return None


def santa_refusal(candidate):
    """The same rule against Secret Santa's published steps (owner: never double down).

    Kept apart from overlap_refusal, which also decides whether an earlier ticket used up the
    day's slot; a Secret Santa step published after a Daily Double must not open a second one.
    """
    import secret_santa
    try:
        entries = json.loads(SANTA.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    taken = {(str(leg.get('eventId')), str(leg.get('athleteId') or 'line'))
             for entry in secret_santa.standing(entries)
             for leg in entry.get('legs') or [entry]
             if isinstance(leg, dict) and leg.get('eventId')
             and (leg.get('athleteId') or leg.get('market') in GAME_LINES)}
    shared = taken & {(game.rsplit('-', 1)[-1], athlete) for game, athlete in exposures(candidate)}
    if shared:
        return ('Secret Santa already has this game line today; pick a different game'
                if all(who == 'line' for _, who in shared)
                else 'Secret Santa already has this player today; pick a different player')
    return None


def refusal(pick, ctx, now=None, *, send_recheck=False):
    """Route-specific holds: shape, timing, each league's own leg checks and current leg prices."""
    now = now or ctx.now
    if now < EFFECTIVE:
        return 'Stored-price fun tickets are not effective at this clock'
    climb = pick.get('parlayType') == 'ladder'
    legs = pick.get('legs') or []
    style = None if climb else BY_PARLAY_STYLE.get(pick.get('parlayStyle'))
    if not climb and style is None:
        return 'Unknown stored ticket style'
    shape = None if climb else STYLES[style]
    if climb:
        import ladder
        shape = ladder.shape_refusal(pick, now)
        if shape:
            return shape
        import public_copy
        if any(public_copy.issues(leg.get('reason')) for leg in legs):
            return 'Rewrite the course leg reason in plain game words before release'
        if any((ctx.games.get(leg.get('gameId')) or {}).get('league') not in ESPN for leg in legs):
            return 'Climb legs are NFL, CFB or NBA'
    elif not shape['legs'][0] <= len(legs) <= shape['legs'][1]:
        low, high = shape['legs']
        return f"A {shape['word']} has {low} legs" if low == high else f"A {shape['word']} has {low} to {high} legs"
    if len({leg.get('gameId') for leg in legs}) != len(legs):
        return 'Every leg must come from a different game'
    if not climb and shape.get('markets') and any(leg.get('market') not in shape['markets'] for leg in legs):
        return f"A {shape['word']} leg is a moneyline, a spread or NBA points; rebounds and assists miss too often at this price"
    if not climb and shape.get('heavy') is not None:
        longer = [leg for leg in legs if type(leg.get('odds')) in (int, float) and leg['odds'] > shape['heavy']]
        spots = [leg for leg in longer if spot_leg(leg, ctx)]
        light = [leg for leg in longer if leg not in spots] + spots[shape['spotLegs']:]
        if len(light) > shape['convictionLegs']:
            prices = ', '.join(format(int(leg['odds']), '+d') for leg in light)
            if not shape['convictionLegs']:
                return (f"Every leg is {shape['heavy']} or shorter, apart from {shape['spotLegs']} college unders "
                        f"at their main price; {len(light)} are not ({prices})")
            return (f"Only {shape['convictionLegs']} conviction leg may be longer than {shape['heavy']}; "
                    f"{len(light)} are ({prices})")
    if pick.get('book') not in BOOKS or any(leg.get('book') != pick['book'] for leg in legs):
        return 'One book, DraftKings or FanDuel, for every leg'
    if not climb and (pick.get('riskUnits') != STAKE or pick.get('parlayType') != 'longshot'):
        return f"A {shape['word']} is a 0.25u ticket"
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
        return 'Tickets are admitted on game day'
    if not send_recheck:
        import passed_today
        held = passed_today.refusal(pick, now) or overlap_refusal(pick, ctx) or santa_refusal(pick)
        if held:
            return held
    leg_range = climb_leg_range() if climb else shape['legPrice']
    current, held = price_legs([dict(leg, odds=None) for leg in legs], pick['book'], ctx, now, leg_range,
                               spots=not climb and bool(shape.get('spotLegs')), stingy=not send_recheck)
    if held:
        return held
    for leg, now_leg in zip(legs, current):
        if now_leg['odds'] < leg['odds']:
            return f"{leg['title']} moved from {leg['odds']:+d} to {now_leg['odds']:+d}; the ticket price no longer holds"
    if combined([leg['odds'] for leg in legs]) != pick.get('odds'):
        return 'Ticket price must be the product of its leg prices'
    if not climb and not shape['price'][0] <= pick['odds'] <= shape['price'][1]:
        low, high = shape['price']
        return (f"A {shape['word']} prices {low:+d} to {high:+d}; this one multiplies to {pick['odds']:+d}"
                if style != 'lotto' else f"A lotto prices {low:+d} to {high:+d}")
    return None


def climb_leg_range():
    import ladder
    return ladder.LEG_PRICES


def rule(candidate, ctx):
    held = refusal(candidate, ctx) if candidate.get('selectionMethod') == METHOD else None
    return gates.Decision(held is None, 'stored_price_ticket', held or 'stored leg prices and timing clear')


def best_book(spec, make, ctx):
    """Build the ticket at each book and keep the one that pays more (owner, Dec 1: shop the line).

    Each book's ticket clears every gate on its own, so a book cannot win on price while failing a
    rule the other passes. A ticket stays at one book; a tie stays at DraftKings. ctx.book_shop keeps
    what each book offered (its combined price) or why it could not take the ticket.
    """
    shop, best = {}, None
    for book in BOOKS:
        pick, held = make(dict(spec, book=book))
        shop[book] = held or pick.get('odds')
        if pick and (best is None or decimal(pick['odds']) > decimal(best['odds'])):
            best = pick
    ctx.book_shop = shop
    if best:
        return best, None
    return None, ' | '.join(f'{book}: {held}' for book, held in shop.items())


def build(spec, ctx, now, style='fun'):
    """(pick, None) when the route and every shared ticket gate clear, else (None, reason)."""
    if style not in STYLES:
        return None, f"Style is one of {', '.join(STYLES)}"
    shape = STYLES[style]
    book = spec.get('book')
    if book == BEST:
        return best_book(spec, lambda one: build(one, ctx, now, style), ctx)
    if book not in BOOKS:
        return None, 'Book must be DraftKings, FanDuel or best'
    legs, held = price_legs(spec.get('legs') or [], book, ctx, now, shape['legPrice'], bool(shape.get('spotLegs')),
                              stingy=True)
    if held:
        return None, held
    legs.sort(key=lambda leg: (leg['kickoff'], leg['title']))
    leagues = {ctx.games[leg['gameId']]['league'] for leg in legs}
    mixed = len(leagues) > 1
    if mixed and 'NBA' not in leagues:
        return None, 'Keep every leg in one league, or mix NBA legs with football'
    league = 'NBA' if mixed else leagues.pop()      # a mixed ticket is kept and graded in the NBA ticket ledger
    if mixed:
        legs = [dict(leg, period='full_game') for leg in legs]
    odds = combined([leg['odds'] for leg in legs])
    first_kickoff = min(gates.when(leg['kickoff']) for leg in legs)
    digest = hashlib.sha256(json.dumps([[l['id'], l['odds']] for l in legs]).encode()).hexdigest()[:12]
    day = gates.eastern_date(first_kickoff).isoformat()
    heading = {'fun': f'{len(legs)}-leg fun ticket at {book}', 'daily-double': f'Daily Double at {book}',
               'double-dip': f'Double Dip at {book}',
               'lotto': f'{len(legs)}-leg lotto at {book}'}[style]
    pick = {'id': f"{league}-{day}-{shape['slug']}-{digest}", 'title': heading,
            'status': 'active', 'favorite': False, 'parlayType': 'longshot', 'parlayStyle': shape['parlayStyle'],
            'selectionMethod': METHOD, 'riskUnits': STAKE, 'legs': legs, 'book': book, 'odds': odds,
            'gameIds': [leg['gameId'] for leg in legs], 'firstKickoff': gates.stamp(first_kickoff),
            'quotedAt': min(leg['observedAt'] for leg in legs), 'admittedAt': gates.stamp(now),
            'quoteType': 'capture', 'priceEstimated': True,
            'expiresAt': gates.stamp(min(now + HOLD, first_kickoff - RELEASE_MARGIN)),
            'confidence': 1, 'why': spec.get('why', '').strip(), 'risk': spec.get('risk', '').strip(),
            'correlation': 'One leg per game; the price multiplies the stored leg prices.',
            'edge': (f"{'For fun: ' if style not in ('daily-double', 'double-dip') else ''}{len(legs)} legs from different games at {book}, "
                     f'priced from the stored leg prices and multiplied to {odds:+d}. A 0.25u ticket, tracked apart '
                     f'from the straights.'),
            'cutoff': 'Each leg is checked against the latest capture before it posts.',
            'sources': sorted({f"https://www.espn.com/{ESPN[ctx.games[leg['gameId']]['league']]}/game/_/gameId/"
                               f"{leg['gameId'].split('-')[-1]}" for leg in legs})}
    name = str(spec.get('name') or '').strip()
    if name:
        if style != 'lotto' or not re.fullmatch(r"[A-Z][A-Za-z' ]{2,23}", name):
            return None, 'Only a lotto takes a name: 3 to 24 letters, starting with a capital'
        pick['ticketName'] = name
    slate = gates.weekend_parlay_window(pick)
    if slate:
        # Owner, Dec 1: Saturday and Sunday get early, midday and late slate parlays, one each.
        pick.update(slateWindow=slate, title=f'{slate.title()}-slate parlay at {book}')
    if league == 'NBA':
        # The NBA ticket ledger (data/nba-fun) records these terms; its grader settles them.
        pick.update(league='NBA', kind='parlays', family='NBA-alts', propTicketFingerprint=None)
    held = refusal(pick, ctx, now)
    if held:
        return None, held
    ok, decisions = gates.admit(dict(pick, league=league), ctx)
    if not ok:
        return None, '; '.join(f'{d.rule}: {d.reason}' for d in decisions if not d.ok)
    pick['jurisdictionVerified'] = any(d.rule == 'cfb_jurisdiction' and (d.data or {}).get('jurisdictionVerified')
                                       for d in decisions)
    return pick, None


def build_climb(spec, ctx, now):
    """The next Climb step from stored leg prices, or (None, reason)."""
    import ladder
    where = ladder.state(*ladder.with_nba(ctx), now)
    if where['open']:
        return None, 'The current Climb step is still open; the next one waits for its result'
    held = ladder.reviewed_day_refusal(ctx)
    if held:
        return None, held
    book = spec.get('book')
    if book == BEST:
        return best_book(spec, lambda one: build_climb(one, ctx, now), ctx)
    if book not in BOOKS:
        return None, 'Book must be DraftKings, FanDuel or best'
    legs, held = price_legs(spec.get('legs') or [], book, ctx, now, climb_leg_range(), stingy=True)
    if held:
        return None, held
    legs.sort(key=lambda leg: (leg['kickoff'], leg['title']))
    leagues = {ctx.games[leg['gameId']]['league'] for leg in legs}
    if not leagues <= ESPN.keys() or len(leagues) != 1:
        return None, 'Climb legs come from one supported league'
    league = leagues.pop()
    odds = combined([leg['odds'] for leg in legs])
    first_kickoff = min(gates.when(leg['kickoff']) for leg in legs)
    ticket = {'legs': legs, 'book': book, 'odds': odds, 'gameIds': [leg['gameId'] for leg in legs],
              'quotedAt': min(leg['observedAt'] for leg in legs), 'firstKickoff': gates.stamp(first_kickoff),
              'quoteType': 'capture', 'priceEstimated': True, 'selectionMethod': METHOD,
              'fullRollover': where['fullRollover'], 'climbRun': where['run'],
              'sources': sorted({f"https://www.espn.com/{ESPN[league]}/game/_/gameId/{leg['gameId'].split('-')[-1]}"
                                 for leg in legs})}
    shape = ladder.shape_refusal(ticket, now)
    if shape:
        return None, shape
    try:
        ladder.prospective_stake(where, ticket)
    except ValueError as error:
        return None, str(error)
    pick = ladder.ticket_pick(ticket, league, where, now, ctx.games)
    if league == 'NBA':
        if pick['ladder'].get('course') in ('Dessert', 'Nightcap', 'Done'):
            pick['ladder']['regularCourse'] = ladder.course(where['run'], where['step'], where['stake'],
                                                            past=ladder.after_dinner_served(where))
        pick.update(league='NBA', kind='parlays', family='NBA-alts', parlayStyle='climb',
                    propTicketFingerprint=None, firstKickoff=ticket['firstKickoff'])
    info = pick['ladder']
    slow = ladder.low_slow(info['run'])
    pick.update(selectionMethod=METHOD, admittedAt=gates.stamp(now),
                expiresAt=gates.stamp(min(now + HOLD, first_kickoff - RELEASE_MARGIN)),
                why=spec.get('why', '').strip(), risk=spec.get('risk', '').strip(),
                edge=((f"{ladder.LOW_SLOW_NAME} hour {info['step']}: {len(legs)} "
                       f"{'leg' if len(legs) == 1 else 'legs'} at {book}, priced from the stored leg prices"
                       + (f" and multiplied to {odds:+d}." if len(legs) > 1 else f" at {odds:+d}.")
                       + f" ${info['stake']} rides; a win returns ${info['payout']}.") if slow else
                      f"Climb step {info['step']}: {len(legs)} legs at {book}, priced from the stored leg prices and "
                      f"multiplied to {odds:+d}. ${info['stake']} rides; a win returns ${info['payout']}."),
                cutoff='A Climb step is not re-entered. It stands or falls as posted.')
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
    league = pick.get('league') or ctx.games[pick['gameIds'][0]]['league']
    if league != 'NBA':
        # The NBA ticket ledger keeps the reviewed terms; football tickets keep the report prose.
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
    parser.add_argument('--climb', action='store_true', help='build the next Climb step instead of the fun ticket')
    parser.add_argument('--style', choices=sorted(STYLES), default='fun',
                        help='fun (daily parlay), daily-double, double-dip or lotto (+1000 to +3000)')
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding='utf-8'))

    def attempt():
        now = datetime.now(timezone.utc)
        ctx = gates.Stores().as_of(now)
        release_queue.merge_context(ctx, run.CONF)
        # The release check reads live DraftKings moneylines. Price from the same read: on Dec 20 a -171 saved at
        # 5:43 AM was admitted, met -173 at release and withdrew the ticket, and every retry found the old number.
        football = {key: game for key, game in ctx.games.items() if game.get('league') in ('NFL', 'CFB')}
        ctx.games.update(run.live_games(now, football))
        import prop_ticket_review
        ctx.games.update(prop_ticket_review.nba_fixtures(ctx.root))
        pick, held = build_climb(spec, ctx, now) if args.climb else build(spec, ctx, now, args.style)
        shop.update(getattr(ctx, 'book_shop', None) or {})
        if pick and args.queue:
            pick, held = enqueue(pick, ctx, now, run.CONF)
        return pick, held

    shop = {}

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
                      'reason': held} | ({'bookShop': {book: f'{offer:+d}' if isinstance(offer, int) else offer
                                                       for book, offer in shop.items()}} if shop else {})))
    return 1 if held else 0


if __name__ == '__main__':
    raise SystemExit(main())
