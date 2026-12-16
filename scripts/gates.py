"""The publishing rules as code. A candidate pick passes every gate or it is not published.

PROMPT.md and RESEARCH.md describe the rules in English. This module is the same rules as
functions, one per rule, each taking a candidate pick and the current board and returning a
Decision: pass, or a refusal with the rule's name and the reason in words. The research run
(scripts/run.py) admits nothing these refuse; scripts/replay_gates.py runs every published pick
back through them as of its publication.

A candidate is the pick as it would be written to a report (RESEARCH.md fields), plus three
private keys the run attaches and the report never carries:

  _desk      the verbatim output of pricing.price() for the pick's line and price
  _quotes    every book's quote for the pick's side: [(book, line, odds)] (else read from the stores)
  _evidence  sourced facts: {kind, direction ('for'|'against'|'neutral'), claim, source, retrievedAt, verified}

Two gates are switches, on by default (FLAGS): QB_GATE refuses a total when either starting
quarterback is doubtful or worse, because the team number has no quarterback input yet;
MARKET_GATE refuses a prop lean in a market where the book's line has been closer to the result
than our projection, read live from site/data/scoreboard.json so it reopens on its own.

Usage: python scripts/gates.py CANDIDATE.json      evaluate one candidate against the live stores
Stdlib only.
"""
import argparse
import staking
import json
import math
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site
import direction
import features
import integrity
import learning
import pricing
import role_sanity
import spot
from desk import current as current_snapshot
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
EASTERN = ZoneInfo('America/New_York')
PUBLIC_PLAYS_STAND_FROM = datetime(2026, 11, 28, 13, 28, tzinfo=timezone.utc)
# (hour, minute, weekdays or None for every day); Monday is 0, Sunday is 6. PROMPT.md's table.
SCHEDULE = ((6, 45, None), (7, 30, (6,)), (8, 30, None), (11, 45, None), (14, 45, (6,)), (17, 30, None),
            (18, 50, (0, 3, 6)), (21, 0, None), (23, 30, None))
FLAGS = {'QB_GATE': True, 'MARKET_GATE': True}
# Books available in Indiana; a college pick must quote one of them. Pregame college player props are legal there: the
# Indiana Gaming Commission voted on 2026-09-24 to keep them and bars only in-game college props, which the desk never
# publishes (https://www.covers.com/industry/indiana-college-player-prop-ban-rejected-sports-betting-regulators-ncaa-september-2026).
INDIANA_BOOKS = {'DraftKings', 'FanDuel', 'BetMGM', 'Caesars', 'BetRivers', 'ESPN BET', 'Fanatics', 'bet365',
                 'Hard Rock Bet'}
LISTED = {'questionable', 'doubtful', 'out', 'injured reserve', 'suspension', 'game-time decision', 'inactive'}
INJURY_STALE = timedelta(hours=12)       # an injury report older than this is not a current read
INJURY_RETRY = timedelta(hours=6)        # after a failed read, the last good one counts until about one missed refresh
QB_OUT = {'doubtful', 'out', 'injured reserve', 'suspension'}
QUOTE_TYPES = {'capture', 'feed', 'page', 'sportsbook'}
STARTED_MARGIN = timedelta(minutes=5)      # a game this close to kickoff cannot be published in time
ONE_BOOK_EXCEPTION = timedelta(hours=3)    # inside this, one book is all there will be
LEAN_EDGE, LEAN_STRONG = 1.0, 2.0          # model lean: points clear of break-even; confidence 3 at 2+
# The day's card (the owner, 2026-09-28: "post like 5 plays you like when there are multiple games like a Sunday.
# Monday and Thursday you can just do one play. I want a good mix of game lines and player props"): five straight plays
# on a Saturday or a Sunday, three of a kind at most; one on any other day, the NFL game's on a night with one. The
# runs judge the strongest first (run.rank_card), so the card is the best each run sees.
CARD = {'weekend': 5, 'weekday': 2, 'large': 10, 'largeGames': 8}
CARD_KIND_MAX = 3
CARD_MARKET_MAX = 2
PROP_RAW, PROP_EDGE, PROP_FLOOR = 0.60, 5.0, -200
# Leagues whose player chances publish only once learning has calibrated them against that league's own graded lines:
# college player numbers were never graded against a line before 2026-09-26, and the NFL's k (0.13) says raw player
# chances run far too confident.
OWN_CALIBRATION = build_site.PROP_OWN_CALIBRATION
LEANS_PER_DAY, PROPS_PER_WINDOW, LONGSHOTS_PER_DAY = 4, 3, 1
MARKET_GATE_MIN = 30                       # graded player markets before the scoreboard can close one
PERFORMANCE_PROP_EDGE = 5.0                # underperforming markets may post, but only with a stronger priced edge
PERFORMANCE_GAME_EDGE = 3.0
TOTAL_RANGE, SPREAD_MAX = (20.0, 100.0), 70.0
BOOK_NAMES = build_site.BOOK_NAMES


@dataclass
class Decision:
    ok: bool
    rule: str
    reason: str
    data: dict = field(default_factory=dict)

    def __str__(self):
        return f"{'pass' if self.ok else 'REFUSED'} {self.rule}: {self.reason}"


@dataclass
class Context:
    """Everything the gates read, as of `now`. Built by context(); tests build it by hand."""
    now: datetime
    games: dict = field(default_factory=dict)          # gameId -> slate game
    odds: dict = field(default_factory=dict)           # gameId -> latest data/odds record at or before now
    odds_history: dict = field(default_factory=dict)   # gameId -> captured history, for adverse movement checks
    prop_odds: dict = field(default_factory=dict)      # gameId -> latest data/prop-odds record at or before now
    prop_odds_history: dict = field(default_factory=dict)  # gameId -> captured player-price history
    snapshots: dict = field(default_factory=dict)      # gameId -> v2 snapshots, oldest first
    injuries: dict = field(default_factory=dict)       # teamId -> {athleteId: {'status', 'position', 'name'}}
    injury_health: dict = None                         # league -> {'status', 'checkedAt', 'unidentified'}; None when not tracked
    scoreboard: dict = field(default_factory=dict)     # site/data/scoreboard.json
    first: dict = field(default_factory=dict)          # pick id -> first publication (published at or before now)
    latest: dict = field(default_factory=dict)         # pick id -> merged latest fields
    appearances: dict = field(default_factory=lambda: defaultdict(int))   # athleteId -> games this season
    established: set = field(default_factory=set)     # (athleteId, teamId) with 8+ games last season
    names: dict = field(default_factory=dict)          # athleteId -> name
    player_team: dict = field(default_factory=dict)    # athleteId -> teamId in the latest stored game
    player_logs: dict = field(default_factory=dict)    # athleteId -> stored game logs, never a live lookup
    records: list = field(default_factory=list)        # append-only stored box scores for reason calculations
    starters: dict = field(default_factory=dict)       # "LEAGUE-teamId" -> usual starting quarterback (most starts of the last four)
    passers: dict = field(default_factory=dict)        # "LEAGUE-teamId" -> this season's starting passers, game by game
    flags: dict = field(default_factory=lambda: dict(FLAGS))
    policy: dict = field(default_factory=learning.default_policy)   # learned thresholds; the defaults are the written rules
    root: Path = ROOT                              # private run evidence stays inside this checkout/rehearsal copy
    risk_external: dict = field(default_factory=dict)
    risk_games: dict = field(default_factory=dict)

    def snapshot(self, game_id):
        game = self.games.get(game_id)
        if not game:
            return None
        return current_snapshot(self.snapshots.get(game_id, []), game['kickoff'], self.now)


# ------------------------------------------------------------------ time

def when(value):
    return features.when(value)


def stamp(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def scheduled(day):
    """The run times on an Eastern date, as aware datetimes."""
    for hour, minute, days in SCHEDULE:
        if days is None or day.weekday() in days:
            yield datetime(day.year, day.month, day.day, hour, minute, tzinfo=EASTERN)


def next_slot(now):
    """The first scheduled run strictly after now."""
    local = now.astimezone(EASTERN)
    for offset in range(0, 3):
        day = (local + timedelta(days=offset)).date()
        for moment in scheduled(day):
            if moment > local:
                return moment.astimezone(timezone.utc)
    raise RuntimeError('no scheduled run inside three days')


def window(kickoff):
    """early (before 3:30 PM ET), late (before 7 PM) or night."""
    local = when(kickoff).astimezone(EASTERN)
    minutes = local.hour * 60 + local.minute
    return 'early' if minutes < 15 * 60 + 30 else 'late' if minutes < 19 * 60 else 'night'


def same_day(a, b):
    return eastern_date(when(a) if isinstance(a, str) else a) == eastern_date(when(b) if isinstance(b, str) else b)


# ------------------------------------------------------------------ candidate helpers

def kind_of(pick):
    """favorite, modelLean, propLean, longshot, ladder, researched or revision."""
    if pick.get('result') or pick.get('status') in ('settled', 'expired', 'withdrawn') or pick.get('entryNote'):
        return 'revision'
    if pick.get('parlayType') == 'ladder':
        return 'ladder'
    if pick.get('legs') or pick.get('parlayType'):
        return 'longshot'
    if pick.get('selectionMethod') == 'sourced-football-prop-v1':
        return 'sourcedProp'
    if pick.get('favorite') is True:
        return 'favorite'
    if pick.get('modelLean'):
        return 'propLean' if pick.get('athleteId') else 'modelLean'
    return 'researched'


def game_of(candidate, ctx):
    return ctx.games.get((candidate.get('gameIds') or [None])[0])


def kickoffs(candidate, ctx):
    return [when(ctx.games[g]['kickoff']) for g in candidate.get('gameIds') or [] if g in ctx.games]


def market_key(candidate):
    """spread, total, moneyline, or the prop market key."""
    if candidate.get('marketType') in ('spread', 'total', 'moneyline') and not candidate.get('athleteId'):
        return candidate['marketType']
    return pricing.market_of(candidate)


def side_of(candidate):
    return str(candidate.get('direction') or '').lower()


def player_name(candidate, ctx):
    name = ctx.names.get(str(candidate.get('athleteId') or ''))
    if name:
        return name
    title = candidate.get('title') or ''
    for word in (' OVER ', ' UNDER ', ' over ', ' under '):
        if word in title:
            return title.split(word)[0].strip()
    return title


NOW_FRESH = timedelta(hours=12)      # a capture older than this says nothing about "now"


def best_now(pick, ctx, fresh=NOW_FRESH):
    """(book, line, odds) the best number and price for the pick's own side in the latest capture, or None when the
    capture is missing or stale. Best means the better number first (lower for an over, higher for an under or a
    side), then the better price."""
    if pick.get('legs') or pick.get('parlayType'):
        return None                       # a parlay's price is its legs multiplied, not one book's line
    game_id = (pick.get('gameIds') or [None])[0]
    record = (ctx.prop_odds if pick.get('athleteId') else ctx.odds).get(game_id)
    if not record or not record.get('retrievedAt') or ctx.now - when(record['retrievedAt']) > fresh:
        return None
    rows = [r for r in quotes_for(dict(pick, _quotes=None), ctx, priced_only=True) if isinstance(r[1], (int, float))]
    if not rows:
        return None
    side = side_of(pick)
    return max(rows, key=lambda r: (-float(r[1]) if side == 'over' else float(r[1]), int(r[2])))


def quotes_for(candidate, ctx, priced_only=False):
    """[(book, line, odds)] for the candidate's side across the latest capture. odds may be None."""
    if candidate.get('_quotes') is not None:
        rows = [tuple(q) if isinstance(q, (list, tuple)) else (q['book'], q['line'], q.get('odds'))
                for q in candidate['_quotes']]
    else:
        rows = []
        game_id = (candidate.get('gameIds') or [None])[0]
        market, side = market_key(candidate), side_of(candidate)
        if candidate.get('athleteId'):
            record = ctx.prop_odds.get(game_id)
            for book, line, over, under in build_site.price_quotes(record, market, player_name(candidate, ctx),
                                                                   candidate.get('line')):
                rows.append((BOOK_NAMES.get(book, book), line, over if side == 'over' else under))
        else:
            if market == 'moneyline':
                pair = feed_moneyline_pair(candidate, ctx)
                if pair:
                    rows.append((pair['book'], 0, pair['side']))
            record = ctx.odds.get(game_id) or {}
            for book, entry in (record.get('books') or {}).items():
                if market == 'spread' and entry.get('spread'):
                    s = entry['spread']
                    line = s['home'] if side == 'home' else -s['home']
                    rows.append((BOOK_NAMES.get(book, book), line, s.get('homePrice') if side == 'home' else s.get('awayPrice')))
                elif market == 'total' and entry.get('total'):
                    t = entry['total']
                    rows.append((BOOK_NAMES.get(book, book), t['line'], t.get('over') if side == 'over' else t.get('under')))
    if priced_only:
        rows = [r for r in rows if isinstance(r[2], (int, float)) and abs(r[2]) >= 100]
    return rows


def official_quote_book(book):
    """Whether a quote may be used for an official pick, not just comparison research."""
    key = role_sanity.book_key(book)
    return key not in {role_sanity.book_key(name) for name in build_site.COMPARISON_ONLY_BOOKS}


def feed_moneyline_pair(candidate, ctx):
    """Rebuild a saved moneyline's pair from the actual fresh game feed.

    The multi-book store has spreads/totals only. Private saves deliberately
    strip ephemeral _pair, so release must reload both sides, not trust the
    admission's old probability or silently reject every persisted moneyline.
    """
    if market_key(candidate) != 'moneyline' or candidate.get('line') != 0:
        return None
    game = game_of(candidate, ctx) or {}
    if not (game.get('market') or {}).get('provider'):
        return None
    try:
        age = ctx.now - when(game.get('marketRetrievedAt'))
    except (TypeError, ValueError):
        return None
    if not timedelta(0) <= age <= timedelta(hours=2):
        return None
    quote = build_site.market(game) or {}
    book, side = quote.get('book'), side_of(candidate)
    if not book or not official_quote_book(book) or side not in ('home', 'away'):
        return None
    selected, other = ((quote.get('homeML'), quote.get('awayML')) if side == 'home'
                       else (quote.get('awayML'), quote.get('homeML')))
    if not all(isinstance(v, (int, float)) and abs(v) >= 100 for v in (selected, other)):
        return None
    return {'book': book, 'side': int(selected), 'other': int(other),
            'impliedSum': pricing.break_even(selected) + pricing.break_even(other),
            'fairChance': pricing.fair_chance(selected, other)}


def exact_price_pairs(candidate, ctx):
    """Exact-line two-sided prices, normalized to the candidate's side."""
    game_id = (candidate.get('gameIds') or [None])[0]
    market, side, line = market_key(candidate), side_of(candidate), candidate.get('line')
    rows = []
    if candidate.get('_pair'):
        if not official_quote_book(candidate.get('book')):
            return rows
        selected, other = candidate['_pair']
        if all(isinstance(v, (int, float)) and abs(v) >= 100 for v in (selected, other)):
            implied_sum = pricing.break_even(selected) + pricing.break_even(other)
            rows.append({'book': candidate.get('book'), 'side': int(selected), 'other': int(other),
                         'impliedSum': implied_sum, 'fairChance': pricing.fair_chance(selected, other)})
        return rows
    if market == 'moneyline':
        pair = feed_moneyline_pair(candidate, ctx)
        return [pair] if pair else []
    if candidate.get('athleteId'):
        record = ctx.prop_odds.get(game_id)
        for book, quoted_line, over, under in build_site.price_quotes(
                record, market, player_name(candidate, ctx), line):
            if not official_quote_book(book):
                continue
            if quoted_line != line or side not in ('over', 'under'):
                continue
            selected, other = (over, under) if side == 'over' else (under, over)
            if not all(isinstance(v, (int, float)) and abs(v) >= 100 for v in (selected, other)):
                continue
            implied_sum = pricing.break_even(selected) + pricing.break_even(other)
            rows.append({'book': BOOK_NAMES.get(book, book), 'side': int(selected), 'other': int(other),
                         'impliedSum': implied_sum, 'fairChance': pricing.fair_chance(selected, other)})
    else:
        record = ctx.odds.get(game_id) or {}
        for book, entry in (record.get('books') or {}).items():
            if not official_quote_book(book):
                continue
            offer = entry.get('total' if market == 'total' else 'spread') or {}
            if market == 'total' and offer.get('line') == line and side in ('over', 'under'):
                selected, other = ((offer.get('over'), offer.get('under')) if side == 'over'
                                   else (offer.get('under'), offer.get('over')))
            elif market == 'spread' and side in ('home', 'away'):
                home_line = offer.get('home')
                if not isinstance(home_line, (int, float)) or line != (home_line if side == 'home' else -home_line):
                    continue
                selected, other = ((offer.get('homePrice'), offer.get('awayPrice')) if side == 'home'
                                   else (offer.get('awayPrice'), offer.get('homePrice')))
            else:
                continue
            if not all(isinstance(v, (int, float)) and abs(v) >= 100 for v in (selected, other)):
                continue
            implied_sum = pricing.break_even(selected) + pricing.break_even(other)
            rows.append({'book': BOOK_NAMES.get(book, book), 'side': int(selected), 'other': int(other),
                         'impliedSum': implied_sum, 'fairChance': pricing.fair_chance(selected, other)})
    return rows


def selection_numbers(candidate, ctx):
    """Exact-book price context with the same fitted chance as Research."""
    desk = desk_for(candidate, ctx)
    if not desk or not isinstance(desk.get('rawChance'), (int, float)):
        return None
    own = role_sanity.book_key(candidate.get('book'))
    pair = next((row for row in exact_price_pairs(candidate, ctx)
                 if role_sanity.book_key(row['book']) == own and row['side'] == candidate.get('odds')), None)
    if not pair:
        return None
    raw, fair = float(desk['rawChance']), float(pair['fairChance'])
    league = candidate.get('league') or candidate.get('_league') or (game_of(candidate, ctx) or {}).get('league')
    market = market_key(candidate)
    family = 'prop' if candidate.get('athleteId') else market
    learned = ((ctx.policy.get('calibration') or {}).get(f'{league}/{family}') or {}).get('k')
    fitted = pricing.CALIBRATION.get((league, market))
    k = learned if isinstance(learned, (int, float)) and 0 <= learned <= 1 else fitted
    if not isinstance(k, (int, float)) or not 0 <= k <= 1:
        k = .35
    anchored = pricing.market_anchored(raw, fair, k, int(candidate['odds']), float(desk.get('push') or 0))
    if market in ('spread', 'total') and desk.get('calibrated'):
        # calibrate.py fits around .5, not around the current book price.
        # Do not reinterpret its coefficient when ranking a candidate.
        chance = pricing.neutral_chance(raw, desk['calibration'])
        anchored.update(chance=round(chance, 3), edgePoints=desk['edgePoints'],
                        evPerUnit=desk['evPerUnit'], marketGap=round(100*(chance-fair), 1),
                        calibration=desk['calibration'], calibrationMethod='neutral-centered-fitted')
    if candidate.get('athleteId') and isinstance(learned, (int, float)) and 0 <= learned <= 1:
        # This coefficient was fitted to 0.5 + k*(raw-0.5), not to a
        # market-centred residual. Use the tested family unchanged; the exact
        # two-sided book still supplies fair price and the actual EV hurdle.
        chance = pricing.neutral_chance(raw, learned)
        push = float(desk.get('push') or 0)
        anchored.update(chance=round(chance, 3),
                        edgePoints=round(100 * (chance - pricing.break_even(candidate['odds'])), 1),
                        evPerUnit=round(chance * pricing.payout(candidate['odds']) - max(0, 1-chance-push), 3),
                        marketGap=round(100 * (chance-fair), 1),
                        calibrationMethod='neutral-centered-held-out')
    return {**anchored, 'rawChance': raw, 'anchoredChance': anchored['chance'],
            'gap': anchored['marketGap'], 'impliedSum': pair['impliedSum'],
            'otherOdds': pair['other'], 'calibrationFamily': f'{league}/{family}'}


def desk_for(candidate, ctx):
    """pricing.price() for the candidate at its own line and price, or None when v2 has no number."""
    if candidate.get('_desk') is not None:
        return calibrated_desk(candidate['_desk'], candidate, ctx)
    snapshot = ctx.snapshot((candidate.get('gameIds') or [None])[0])
    market, side = market_key(candidate), side_of(candidate)
    if not snapshot or not market or not isinstance(candidate.get('line'), (int, float)) \
            or not isinstance(candidate.get('odds'), (int, float)):
        return None
    try:
        return calibrated_desk(pricing.price(snapshot, market, side, float(candidate['line']), int(candidate['odds']),
                             candidate.get('athleteId')), candidate, ctx)
    except (ValueError, KeyError):
        return None


def player_projection_sanity(candidate, ctx):
    """A suspect current-team role or main price is never an official candidate."""
    athlete = str(candidate.get('athleteId') or '')
    if not athlete:
        return Decision(True, 'player_projection_sanity', 'game market')
    game = game_of(candidate, ctx) or {}
    snapshot = ctx.snapshot(game.get('id')) if game else None
    side, forecast = pricing.player_line(snapshot, athlete) if snapshot else (None, None)
    team = (game.get(side) or {}).get('id') if side else None
    caution = role_sanity.assess(forecast, ctx.player_logs.get(athlete), team,
                                 market_key(candidate), game.get('season'))
    if caution:
        return Decision(False, 'player_projection_sanity',
                        f"projected {caution['projected']:g} {caution['volume']} below 70% of "
                        f"{caution['recentFullAverage']:g} in the last three full current-team games")
    players = (((snapshot or {}).get('players') or {}).get(side) or {}).get('players') or []
    qb_change = role_sanity.quarterback_change(players, ctx.player_logs, team, game.get('season'), game.get('league'), game.get('kickoff'))
    if forecast and role_sanity.affected_by_qb_change(athlete, forecast.get('pos'), market_key(candidate), qb_change):
        return Decision(False, 'player_projection_sanity', f"QB-change role under review: {qb_change['reason']}")
    numbers = candidate.get('_selection') or selection_numbers(candidate, ctx)
    if role_sanity.price_suspect(candidate.get('odds'), numbers.get('rawChance') if numbers else None,
                                 fair=numbers.get('fairChance') if numbers else None):
        return Decision(False, 'player_projection_sanity', 'main player price is under review')
    return Decision(True, 'player_projection_sanity', 'role and main price pass')


def stingy_over(candidate, ctx):
    """Rulebook (Dec 5, section 2 item 3): no player over into a defense pick_check ranks among the 8 stingiest
    for that stat. Unders, team markets, an unknown team or an unreadable ranking pass; a published play stands."""
    athlete = str(candidate.get('athleteId') or '')
    if not athlete or side_of(candidate) != 'over':
        return Decision(True, 'stingy_over', 'not a player over')
    original = (getattr(ctx, 'first', None) or {}).get(candidate.get('id'))
    if (original or {}).get('publishedAt') and when(original['publishedAt']) <= ctx.now:
        return Decision(True, 'stingy_over', 'already published; it stands as written')
    import pick_check
    game = game_of(candidate, ctx) or {}
    opponent = pick_check.opponent_of(game, (getattr(ctx, 'player_team', None) or {}).get(athlete))
    held = opponent and pick_check.stingy_over_refusal(game.get('league'), opponent, market_key(candidate), 'over',
                                                       ctx.now, root=getattr(ctx, 'root', None) or pick_check.ROOT,
                                                       reason=candidate.get('stingyReason'))
    if not held and str(candidate.get('stingyReason') or '').strip():
        return Decision(True, 'stingy_over', f"stingy defense, with the written reason: {candidate['stingyReason'].strip()}")
    return Decision(not held, 'stingy_over', held or 'the defense is not among the 8 stingiest for this stat')


def calibrated_desk(value, candidate, ctx):
    league = candidate.get('league') or (game_of(candidate, ctx) or {}).get('league') or str(candidate.get('id', '')).split('-')[0]
    value = pricing.calibrated_prop(value, (ctx.policy.get('calibration') or {}).get(f'{league}/prop') or {})
    return pricing.calibrated_game(value, (ctx.policy.get('calibration') or {}).get(f'{league}/{market_key(candidate)}') or {})


def fresh_quote(candidate, ctx):
    """A future expiry never makes an old captured price fresh again."""
    seen = candidate.get('quotedAt')
    if not seen:
        return Decision(False, 'fresh_quote', 'missing quote timestamp')
    try:
        age = ctx.now - when(seen)
    except (TypeError, ValueError):
        return Decision(False, 'fresh_quote', 'invalid quote timestamp')
    ok = timedelta(minutes=-1) <= age <= build_site.ODDS_FRESH
    return Decision(ok, 'fresh_quote', 'quote is within the 12-hour capture limit' if ok else 'quote is stale or in the future')


def straight_value(candidate, ctx):
    """No favorite/researched label can bypass calibrated price eligibility."""
    if candidate.get('athleteId'):
        return prop_calibrated_value(candidate, ctx)
    desk = desk_for(candidate, ctx)
    segment = learning.segment_of(candidate)
    cautious = kind_of(candidate) != 'modelLean' and learning.paused(ctx.policy, segment)
    lift = direction.edge_raise(ctx.policy, segment, ctx.now)
    need = (PERFORMANCE_GAME_EDGE if cautious else 0.0) + lift
    edge = desk.get('edgePoints', 0) if desk else 0
    ok = bool(desk and desk.get('calibrated') and edge > 0 and edge >= need)
    why = 'recent performance' if cautious else 'the direction rules'
    reason = (f'adjusted chance clears the price by {edge:+.1f} points' +
              (f'; {why} raised the bar to {need:+.0f}' if cautious or lift else '')) if ok else \
             (f"{edge:+.1f} points against the price; {why} {'requires' if cautious else 'require'} {need:+.0f}"
              if cautious or lift else 'no positive calibrated edge at this price')
    return Decision(ok, 'straight_value', reason)


MIN_EDGE_BEST = 4.0
MIN_EDGE_CFB_TOTAL = 5.0


def bar_4(candidate, ctx):
    """An official straight needs a calibrated edge at its actual posted price."""
    desk = desk_for(candidate, ctx)
    league = candidate.get('league') or (game_of(candidate, ctx) or {}).get('league')
    need = MIN_EDGE_CFB_TOTAL if league == 'CFB' and market_key(candidate) == 'total' else MIN_EDGE_BEST
    edge = desk.get('edgePoints') if desk and desk.get('calibrated') else None
    ok = isinstance(edge, (int, float)) and edge >= need
    return Decision(ok, 'bar-4', f'calibrated edge {edge if edge is not None else "unavailable"} points; needs {need:g}')


PASSING_GAME_MARKETS = frozenset(('passYds', 'att', 'cmp', 'recYds', 'rec', 'targets'))


def qb_change_recent(candidate, ctx):
    """A passing-game prop waits until the same QB has started three straight games."""
    if not candidate.get('athleteId') or market_key(candidate) not in PASSING_GAME_MARKETS:
        return Decision(True, 'qb-change-recent', 'not a passing-game prop')
    game = game_of(candidate, ctx) or {}
    team = team_of(candidate, ctx)
    recent = (ctx.passers.get(team_key(game.get('league'), team)) or [])[-3:] if team is not None else []
    ok = len(recent) == 3 and len(set(recent)) == 1
    return Decision(ok, 'qb-change-recent', 'same starter in the last three games' if ok else
                    'starting-QB change or insufficient current-team history in the last two games')


def totals_policy(candidate, ctx):
    """Keep totals bounded without reviving the retired weekday veto.

    The October 9 plan replaced the old CFB-weekday ban with a daily mix
    fence: no more than one CFB total on a weekday and two on a weekend day.
    Selection still requires positive value and a real total-specific reason.
    """
    if market_key(candidate) != 'total':
        return Decision(True, 'totals_policy', 'not a total')
    league = candidate.get('league') or (game_of(candidate, ctx) or {}).get('league')
    if league == 'NFL':
        # learned_pause enforces the dated owner pause and records its refused rows as
        # forward shadows, so the direction rules can restore only on 30 graded near misses.
        return Decision(True, 'totals_policy', 'NFL total eligibility follows the dated direction pause')
    if league != 'CFB':
        return Decision(True, 'totals_policy', 'not a football total')
    day = slate_day(candidate, ctx)
    if day is None:
        return Decision(False, 'totals_policy', 'the Eastern game day is unknown')
    limit = 2 if day.weekday() in (5, 6) else 1
    used = 0
    for key, pick in ctx.first.items():
        if key != candidate.get('id') and not pick.get('historicalImport') and not pick.get('legs') \
                and (pick.get('league') or str(pick.get('id', '')).split('-')[0]) == 'CFB' \
                and market_key(pick) == 'total' and slate_day(pick, ctx) == day and not pulled_before_post(key, ctx):
            used += 1
    return Decision(used < limit, 'totals_policy',
                    f'{used} of {limit} CFB total places used on {day}')


def published_today(ctx, exclude=None):
    """First publications on the Eastern date of ctx.now, at or before ctx.now, other than `exclude`."""
    for key, pick in ctx.first.items():
        if key == exclude or pick.get('historicalImport'):
            continue
        published = pick.get('publishedAt')
        if published and when(published) <= ctx.now and same_day(published, ctx.now):
            yield key, pick


def is_open(key, ctx):
    recent = ctx.latest.get(key, {})
    return not recent.get('result') and recent.get('status', ctx.first[key].get('status')) == 'active'


def team_of(candidate, ctx):
    return ctx.player_team.get(str(candidate.get('athleteId') or ''))


def listed_status(athlete, team, ctx):
    """The injury report's status for an athlete (athlete ids are unique across leagues, so the team only narrows it)."""
    entry = None
    for key, block in ctx.injuries.items():
        if str(athlete) in block and (team is None or key.endswith(f'-{team}') or key == str(team)):
            entry = block[str(athlete)]
            break
    if entry is None:
        entry = next((block[str(athlete)] for block in ctx.injuries.values() if str(athlete) in block), None)
    return str((entry or {}).get('status') or '').lower()


# ------------------------------------------------------------------ rules: every pick

def not_started(candidate, ctx):
    """Never publish on a game that has started, or will before the report lands."""
    ids = candidate.get('gameIds') or []
    missing = [g for g in ids if g not in ctx.games]
    if not ids or missing:
        return Decision(False, 'not_started', f"game not in the slate: {', '.join(missing) or 'no gameIds'}")
    soonest = min(kickoffs(candidate, ctx))
    if soonest <= ctx.now + STARTED_MARGIN:
        return Decision(False, 'not_started', f'kickoff {stamp(soonest)} is not after {stamp(ctx.now)} plus '
                                              f'{int(STARTED_MARGIN.total_seconds() // 60)} minutes')
    return Decision(True, 'not_started', f'kickoff {stamp(soonest)}')


def expiry_ok(candidate, ctx):
    """expiresAt is the next scheduled run or kickoff, whichever comes first; quotedAt is not in the future."""
    if not candidate.get('expiresAt') or not candidate.get('quotedAt'):
        return Decision(False, 'expiry_ok', 'missing expiresAt or quotedAt')
    expires, quoted = when(candidate['expiresAt']), when(candidate['quotedAt'])
    if quoted > ctx.now + timedelta(minutes=1):
        return Decision(False, 'expiry_ok', f"quotedAt {candidate['quotedAt']} is after now {stamp(ctx.now)}")
    if expires <= ctx.now:
        return Decision(False, 'expiry_ok', f"expiresAt {candidate['expiresAt']} is not after now")
    starts = kickoffs(candidate, ctx)
    limit = min([next_slot(ctx.now)] + starts)
    if candidate.get('selectionMethod') == 'sourced-prop-ticket-v1':
        # Attended ticket evidence has its own stricter age and kickoff limit.
        limit = min([quoted + timedelta(hours=1)] + [start - timedelta(minutes=30) for start in starts])
    if candidate.get('selectionMethod') == 'sourced-climb-review-v1':
        import climb_review
        refusal = climb_review.refusal(candidate, ctx)
        if refusal:
            return Decision(False, 'expiry_ok', refusal)
        # Explicit ticket verification lasts at most two hours and is checked
        # again at release. A scan boundary alone must not expire fresh art.
        limit = min([quoted+timedelta(hours=2)] +
                    [start-timedelta(minutes=15) for start in starts])
    if candidate.get('selectionMethod') == 'sourced-football-prop-v1':
        # A desk-reviewed prop lasts two hours from admission, inside its capture's six-hour life (owner, Dec 16,
        # the same as the stored-price tickets), or until 15 minutes before kickoff; a desk run boundary must not
        # expire it.
        import football_reviewed_props
        limit = min([quoted + football_reviewed_props.QUOTE_HOLD] + [start - timedelta(minutes=15) for start in starts])
    if candidate.get('selectionMethod') == 'stored-price-ticket-v1' and candidate.get('admittedAt'):
        # The fun ticket holds two hours from admission; every leg is repriced at release.
        limit = min([when(candidate['admittedAt']) + timedelta(hours=2)]
                    + [start - timedelta(minutes=15) for start in starts])
    if expires > limit + timedelta(minutes=1):
        return Decision(False, 'expiry_ok', f"expiresAt {candidate['expiresAt']} is past the next run or kickoff "
                                            f'{stamp(limit)}', {'limit': stamp(limit)})
    return Decision(True, 'expiry_ok', f'expires {stamp(expires)}, limit {stamp(limit)}')


def x_window(candidate, ctx):
    """Do not publish a new play that cannot reach its X deadline."""
    import post_windows
    starts = kickoffs(candidate, ctx)
    if not starts:
        return Decision(False, 'x_window', 'has no X window: missing kickoff')
    kickoff = min(starts)
    league = candidate.get('league') or (ctx.games.get((candidate.get('gameIds') or [None])[0]) or {}).get('league')
    occupied = 0
    if post_windows.international(league, kickoff):
        for key, pick in getattr(ctx, 'first', {}).items():
            if key == candidate.get('id') or pick.get('historicalImport'):
                continue
            current = dict(pick, **getattr(ctx, 'latest', {}).get(key, {}))
            other = kickoffs(current, ctx)
            if other and min(other) == kickoff and not current.get('result') and not current.get('entryNote') \
                    and (current.get('status') or 'active') == 'active':
                occupied += 1
    ok = post_windows.reachable(league, kickoff, ctx.now, occupied, bool(candidate.get('replacementOf')))
    return Decision(ok, 'x_window', 'reachable X window' if ok else 'has no X window before kickoff')


def price_present(candidate, ctx):
    """A named book, American odds and a quote time; nothing is published without a price."""
    odds = candidate.get('odds')
    if not candidate.get('book'):
        return Decision(False, 'price_present', 'no book named')
    if not isinstance(odds, (int, float)) or abs(odds) < 100:
        return Decision(False, 'price_present', f'odds {odds!r} are not American odds')
    if not candidate.get('quotedAt'):
        return Decision(False, 'price_present', 'no quotedAt')
    if candidate.get('quoteType') not in QUOTE_TYPES:
        return Decision(False, 'price_present', f"quoteType {candidate.get('quoteType')!r} is not one of {sorted(QUOTE_TYPES)}")
    return Decision(True, 'price_present', f"{candidate['book']} {odds:+d}")


def two_sided_straight(candidate, ctx):
    """A new straight needs both actual prices at its book and exact line."""
    own = role_sanity.book_key(candidate.get('book'))
    pair = next((row for row in exact_price_pairs(candidate, ctx)
                 if role_sanity.book_key(row['book']) == own and row['side'] == candidate.get('odds')), None)
    issue = None if pair and .99 <= pair['impliedSum'] <= 1.15 else 'no valid two-sided exact line at the listed book'
    return Decision(not issue, 'two_sided_straight', issue or 'both prices verified at the listed book and line')


def data_sanity(candidate, ctx):
    """A line the game cannot produce is a data error, not an edge."""
    line, market = candidate.get('line'), market_key(candidate)
    if candidate.get('legs'):
        return Decision(True, 'data_sanity', 'parlay legs are checked one by one')
    if not isinstance(line, (int, float)):
        return Decision(False, 'data_sanity', f'line {line!r} is not a number')
    if market == 'total' and not TOTAL_RANGE[0] <= line <= TOTAL_RANGE[1]:
        return Decision(False, 'data_sanity', f'total {line:g} is outside {TOTAL_RANGE[0]:g} to {TOTAL_RANGE[1]:g}')
    if market == 'spread' and abs(line) > SPREAD_MAX:
        return Decision(False, 'data_sanity', f'spread {line:+g} is beyond {SPREAD_MAX:g} points')
    if candidate.get('athleteId'):
        if line < 0:
            return Decision(False, 'data_sanity', f'player line {line:g} is negative')
        if market == 'cmp':
            attempts = quotes_for(dict(candidate, market='att', title=candidate.get('title'), _quotes=None), ctx)
            same = [l for b, l, _ in attempts if b == candidate.get('book')]
            if same and line >= same[0]:
                return Decision(False, 'data_sanity', f"completions line {line:g} is not below the attempts line {same[0]:g} at {candidate['book']}")
    return Decision(True, 'data_sanity', 'line is possible')


def sources_https(candidate, ctx):
    sources = candidate.get('sources') or []
    bad = [s for s in sources if not str(s).startswith('https://')]
    if not sources:
        return Decision(False, 'sources_https', 'no sources')
    if bad:
        return Decision(False, 'sources_https', f'not https: {bad[0]}')
    return Decision(True, 'sources_https', f'{len(sources)} https sources')


def not_duplicate(candidate, ctx):
    """One pick per bet: per game, market and side, or per game, player and market; open or closed. A pick closed to
    new entries is not published again at another number (2026-09-26: the 5:30 PM run closed an under 54 whose line had
    moved and published the under 53.5 at another book)."""
    market, side = market_key(candidate), side_of(candidate)
    game_id, athlete = (candidate.get('gameIds') or [None])[0], str(candidate.get('athleteId') or '')
    for key, pick in ctx.first.items():
        if key == candidate.get('id') or pick.get('historicalImport') or pick.get('legs'):
            continue
        if when(pick.get('publishedAt') or '1970-01-01T00:00Z') > ctx.now or (pick.get('gameIds') or [None])[0] != game_id:
            continue
        state = 'open' if is_open(key, ctx) else 'published'
        if athlete:
            if str(pick.get('athleteId') or '') == athlete and market_key(pick) == market:
                return Decision(False, 'not_duplicate', f'{key} is already {state} on this player and market')
        elif market_key(pick) == market and side_of(pick) == side and not pick.get('athleteId'):
            return Decision(False, 'not_duplicate', f'{key} is already {state} on this game, market and side')
    return Decision(True, 'not_duplicate', 'no pick on this bet yet')


def not_republished(candidate, ctx):
    """A pick id is published once. A later run that forms the same ticket or line again (a day's parlay id is fixed
    by its date and book) leaves the published one alone; a replay of the publication itself carries its own
    publishedAt and is not a second write."""
    original = ctx.first.get(candidate.get('id'))
    published = (original or {}).get('publishedAt')
    if not original or original.get('historicalImport') or not published or when(published) > ctx.now \
            or candidate.get('publishedAt') == published:
        return Decision(True, 'not_republished', 'not published before')
    return Decision(False, 'not_republished', f"{candidate['id']} was already published at {published}; it stands as written")


def cfb_jurisdiction(candidate, ctx):
    """A college pick quotes a book available in Indiana. Pregame college player props are legal there (see
    INDIANA_BOOKS); every pick the desk publishes is pregame."""
    league = candidate.get('league') or ((game_of(candidate, ctx) or {}).get('league'))
    college_leg = any(((getattr(ctx, 'games', {}) or {}).get(leg.get('gameId')) or {}).get('league') == 'CFB'
                      for leg in candidate.get('legs') or [] if isinstance(leg, dict))
    if league != 'CFB' and not college_leg:
        return Decision(True, 'cfb_jurisdiction', 'not a college pick')
    book = candidate.get('book')
    if book not in INDIANA_BOOKS:
        return Decision(False, 'cfb_jurisdiction', f'{book} is not a book available in Indiana')
    candidate['jurisdictionVerified'] = True
    return Decision(True, 'cfb_jurisdiction', f'{book} is available in Indiana', {'jurisdictionVerified': True})


# ------------------------------------------------------------------ rules: shopping the quote

def one_book(candidate, ctx):
    """One book is usable only under the owner's narrow game-day exception."""
    pairs = exact_price_pairs(candidate, ctx)
    books = sorted({row['book'] for row in pairs})
    numbers = candidate.get('_selection') or selection_numbers(candidate, ctx)
    if len(books) >= 2:
        if numbers and numbers['gap'] > 15:
            own = next((row for row in pairs if role_sanity.book_key(row['book']) ==
                        role_sanity.book_key(candidate.get('book'))), None)
            corroborated = own and any(row is not own and abs(row['fairChance'] - own['fairChance']) <= .10
                                       for row in pairs)
            if not corroborated:
                return Decision(False, 'one_book', 'gap above 15 needs a second exact-line book within 10 fair points')
        return Decision(True, 'one_book', f"{len(books)} books quote the exact market: {', '.join(books)}")
    starts = kickoffs(candidate, ctx)
    game_day = bool(starts and eastern_date(min(starts)) == eastern_date(ctx.now))
    try:
        age = ctx.now - when(candidate.get('quotedAt'))
    except (TypeError, ValueError):
        age = ONE_BOOK_EXCEPTION + timedelta(days=1)
    pair = pairs[0] if pairs else None
    checks = {
        'game day': game_day,
        'quote no older than two hours': timedelta(minutes=-1) <= age <= timedelta(hours=2),
        'pair sum 1.03 to 1.09': bool(pair and 1.03 <= pair['impliedSum'] <= 1.09),
        'gap 15 or less': bool(numbers and numbers['gap'] <= 15),
    }
    failed = [name for name, ok in checks.items() if not ok]
    if not failed:
        return Decision(True, 'one_book', f"single-book game-day exception at {books[0]}",
                        {'quoteNoteRequired': True, 'books': books})
    return Decision(False, 'one_book', 'single-book exception failed: ' + ', '.join(failed), {'books': books})


def best_quote_by_ev(candidate, ctx):
    """Shop with the same market-anchored chance used to select and display a play."""
    snapshot = ctx.snapshot((candidate.get('gameIds') or [None])[0])
    market, side = market_key(candidate), side_of(candidate)
    quotes = [quote for quote in quotes_for(candidate, ctx, priced_only=True)
              if official_quote_book(quote[0])]
    if not snapshot or not market or not quotes:
        return Decision(True, 'best_quote_by_ev', 'no priced alternatives to compare')
    priced = []
    for book, line, odds in quotes:
        try:
            p = calibrated_desk(pricing.price(snapshot, market, side, float(line), int(odds), candidate.get('athleteId')), candidate, ctx)
        except (ValueError, KeyError):
            continue
        probe = dict(candidate, book=book, line=float(line), odds=int(odds), _desk=p, _selection=None)
        numbers = selection_numbers(probe, ctx)
        priced.append(((numbers or p)['evPerUnit'], book, line, int(odds)))
    if not priced:
        return Decision(True, 'best_quote_by_ev', 'v2 cannot price the alternatives')
    best = max(priced)
    own = selection_numbers(candidate, ctx)
    own_ev = own.get('evPerUnit') if own else (desk_for(candidate, ctx) or {}).get('evPerUnit')
    if own_ev is None:
        return Decision(True, 'best_quote_by_ev', 'the candidate itself has no model number to compare')
    # The bettor's return is identical when the line and selected-side price
    # are identical.  A different book's opposing price may shift its no-vig
    # estimate slightly, but that is not a reason to refuse the usable quote.
    materially_different = (best[2], best[3]) != (candidate.get('line'), candidate.get('odds'))
    if best[0] > own_ev + 0.0005 and materially_different:
        return Decision(False, 'best_quote_by_ev', f"{best[1]} {best[2]:g} at {best[3]:+d} is worth {best[0]:+.3f}u against "
                                                   f"{candidate.get('book')} {candidate.get('line'):g} at {candidate.get('odds'):+d} "
                                                   f'at {own_ev:+.3f}u', {'best': {'book': best[1], 'line': best[2], 'odds': best[3], 'evPerUnit': best[0]}})
    return Decision(True, 'best_quote_by_ev', f'{own_ev:+.3f}u is the best expected value on the board')


# ------------------------------------------------------------------ rules: model leans

def lean_is_total(candidate, ctx):
    if candidate.get('marketType') != 'total':
        return Decision(False, 'lean_is_total', f"a model lean is a total, never a {candidate.get('marketType')}")
    return Decision(True, 'lean_is_total', 'total')


def lean_edge(candidate, ctx):
    desk = desk_for(candidate, ctx)
    if not desk:
        return Decision(False, 'lean_edge', 'v2 has no number for this line')
    if not desk.get('calibrated'):
        return Decision(False, 'lean_edge', 'the chance is uncalibrated; a model lean needs a calibrated chance')
    segment = learning.segment_of(candidate)
    need = max(LEAN_EDGE, learning.threshold(ctx.policy, 'lean.minEdge', segment),
               PERFORMANCE_GAME_EDGE if learning.paused(ctx.policy, segment) else 0) \
        + direction.edge_raise(ctx.policy, segment, ctx.now)
    if desk['edgePoints'] < need:
        return Decision(False, 'lean_edge', f"{desk['edgePoints']:+.1f} points against break-even; needs {need:+.1f}")
    return Decision(True, 'lean_edge', f"{desk['edgePoints']:+.1f} points clear of break-even", {'edgePoints': desk['edgePoints']})


def lean_confidence(candidate, ctx):
    desk = desk_for(candidate, ctx)
    if not desk:
        return Decision(False, 'lean_confidence', 'v2 has no number for this line')
    want = 3 if desk['edgePoints'] >= LEAN_STRONG else 2
    if candidate.get('confidence') != want:
        return Decision(False, 'lean_confidence', f"confidence {candidate.get('confidence')} at {desk['edgePoints']:+.1f} points; the rule says {want}")
    return Decision(True, 'lean_confidence', f'confidence {want}')


def slate_day(pick, ctx):
    """The Eastern date of a pick's first game, or None when its games are not in the slate."""
    starts = [when(ctx.games[g]['kickoff']) for g in pick.get('gameIds') or [] if g in ctx.games]
    return eastern_date(min(starts)) if starts else None


def pulled_before_post(key, ctx):
    """Was the pick closed before its post went out? It stays in the record; it never reached a follower."""
    recent = dict(ctx.first.get(key) or {}, **ctx.latest.get(key, {}))
    note = str(recent.get('entryNote') or '')
    return 'before its post went out' in note or note.startswith('Pulled before posting:')


STRAIGHT_PRICE_PAUSE_FROM = datetime(2026, 12, 8, 17, tzinfo=timezone.utc)


def straight_price_pause(candidate, ctx):
    """Owner, Dec 8: a straight posts at -101 or shorter. Checked on the final quote: run.price can move a play to
    another book after rank_card screened its board price (Josh Cameron under 2.5, +145 BetMGM, Dec 14)."""
    import line_shop
    if ctx.now < STRAIGHT_PRICE_PAUSE_FROM or candidate.get('legs'):
        return Decision(True, 'straight_price_pause', 'not a straight under the pause')
    refusal = line_shop.plus_money_refusal(candidate.get('odds'))
    return Decision(not refusal, 'straight_price_pause', refusal or 'the final price is -101 or shorter')


TIER_POLICY = '2026-10-19-1u-2u'
OFFICIAL_STRAIGHT_LANES = frozenset(('best_bet', 'chef_pick', 'hot_plate', 'gut_call', 'upset', 'safer_combo'))


def occupies_game(first, latest=None, now=None):
    """Whether a public straight play still occupies its game.

    Pending admissions are private until Discord release, and closed or
    withdrawn rows are history rather than live exposure.  Keep this one
    definition shared by the card cap, primetime coverage and player stacking
    so those three decisions cannot drift again.
    """
    if not isinstance(first, dict):
        return False
    pick = dict(first, **(latest or {}))
    if pick.get('historicalImport') or pick.get('legs') or pick.get('parlayType'):
        return False
    if pick.get('lane') not in OFFICIAL_STRAIGHT_LANES:
        return False
    if pick.get('_pendingRelease') or pick.get('posted') is False:
        return False
    if pick.get('result') or pick.get('entryNote') or (pick.get('status') or 'active') != 'active':
        return False
    if now is not None and when(pick.get('publishedAt') or '1970-01-01T00:00Z') > now:
        return False
    return True


def fresh_id(base, ctx):
    """An id for a lotto or easy parlay replacing one pulled earlier the same day. Ladder rungs are never replaced."""
    if base not in ctx.first:
        return base
    n = 2
    while f'{base}-{n}' in ctx.first:
        n += 1
    return f'{base}-{n}'


def contradictory_plays(candidate, existing):
    """Whether two straight plays on one game directly work against each other."""
    if not set(candidate.get('gameIds') or []).intersection(existing.get('gameIds') or []):
        return False
    mine, theirs = market_key(candidate), market_key(existing)
    mine_side, their_side = side_of(candidate), side_of(existing)
    if mine == theirs == 'total':
        return mine_side in ('over', 'under') and their_side in ('over', 'under') and mine_side != their_side
    if mine in ('spread', 'moneyline') and theirs in ('spread', 'moneyline'):
        return mine_side in ('home', 'away') and their_side in ('home', 'away') and mine_side != their_side
    # A game-under paired with a player over (or game-over with a player under)
    # tells followers two opposite stories about the same scoring environment.
    prop, total = ((candidate, existing) if candidate.get('athleteId') else
                   (existing, candidate) if existing.get('athleteId') else (None, None))
    if prop and market_key(total) == 'total':
        return side_of(prop) in ('over', 'under') and side_of(total) in ('over', 'under') \
            and side_of(prop) != side_of(total)
    return False


def card_cap(candidate, ctx):
    """Owner-plan daily ceilings and market/totals hard limits."""
    day = slate_day(candidate, ctx)
    if day is None:
        return Decision(False, 'card_cap', 'game not in the slate')
    weekend = day.weekday() in (5, 6)
    size = CARD['weekend'] if weekend else CARD['weekday']
    if staking.active(ctx.now):
        size = 8 if staking.limit(day, {**ctx.games, **ctx.risk_games}) == 5 else 5
    league = candidate.get('league')
    games_that_day = sum(1 for game in ctx.games.values()
                         if game.get('league') == league
                         and eastern_date(when(game.get('kickoff'))) == day
                         and game.get('state') != 'post')
    large_slate = games_that_day >= CARD['largeGames']
    if large_slate:
        size = 8 if staking.active(ctx.now) else CARD['large']
    if weekend and not large_slate:
        size = direction.weekend_cap(ctx.policy, ctx.now, size)
    plays = []
    for key, pick in ctx.first.items():
        if key == candidate.get('id') or not occupies_game(pick, ctx.latest.get(key), ctx.now):
            continue
        pick = dict(pick, **ctx.latest.get(key, {}))
        if slate_day(pick, ctx) != day:
            continue
        plays.append(pick)
    conflict = next((pick for pick in plays if contradictory_plays(candidate, pick)), None)
    if conflict:
        return Decision(False, 'card_cap', f"{conflict.get('id')} works against this play on the same game")
    if len(plays) >= size:
        return Decision(False, 'card_cap', f"{len(plays)} plays already on the {day} card; the ceiling is {size} and the card is {size}")
    family = 'prop' if candidate.get('athleteId') else market_key(candidate)
    family_count = sum(('prop' if pick.get('athleteId') else market_key(pick)) == family for pick in plays)
    family_limit = (size if family == 'prop' else 5) if large_slate else (5 if weekend and family == 'prop' else 3)
    if family_count >= family_limit:
        return Decision(False, 'card_cap',
                        f'{family_count} {family} plays already on the card; {family_limit} is the limit')
    if market_key(candidate) == 'total':
        day_totals = sum(market_key(pick) == 'total' for pick in plays)
        total_cap = 2 if weekend else 1
        if day_totals >= total_cap:
            return Decision(False, 'card_cap', f'{day_totals} totals already on the card; the limit is {total_cap}')
        start = day - timedelta(days=6)
        recent = [dict(pick, **ctx.latest.get(key, {})) for key, pick in ctx.first.items()
                  if key != candidate.get('id') and occupies_game(pick, ctx.latest.get(key), ctx.now)
                  and (d := slate_day(dict(pick, **ctx.latest.get(key, {})), ctx)) is not None and start <= d <= day]
        recent_totals = sum(market_key(pick) == 'total' for pick in recent)
        if recent and (recent_totals + 1) / (len(recent) + 1) > .40:
            return Decision(False, 'card_cap', 'a total would put the rolling seven-day card above 40% totals')
    risk = daily_exposure(candidate, ctx)
    return risk if not risk.ok else Decision(True, 'card_cap', f"{len(plays)} of {size} on the {day} card")


def daily_exposure(candidate, ctx):
    reason = staking.check(candidate, ctx)
    return Decision(not reason, 'daily_exposure', reason or 'inside shared daily exposure ceiling')


def lean_daily_cap(candidate, ctx):
    today = [k for k, p in published_today(ctx, candidate.get('id'))
             if p.get('modelLean') and not p.get('athleteId') and not p.get('legs')]
    if len(today) >= LEANS_PER_DAY:
        return Decision(False, 'lean_daily_cap', f'{len(today)} model leans already published today; the cap is {LEANS_PER_DAY}')
    return Decision(True, 'lean_daily_cap', f'{len(today)} of {LEANS_PER_DAY} model leans today')


def lean_nothing_against(candidate, ctx):
    against = [f for f in candidate.get('_evidence') or [] if f.get('direction') == 'against']
    if against:
        return Decision(False, 'lean_nothing_against', f"sourced evidence argues against it: {against[0].get('claim')}",
                        {'facts': [f.get('id') for f in against]})
    return Decision(True, 'lean_nothing_against', 'nothing sourced argues against it')


CLASS_A_REASONS = frozenset(('injury_role', 'qb_change', 'weather', 'line_move', 'news'))
STRONG_SIDE_REASONS = CLASS_A_REASONS | frozenset(('projection_edge',))
TOTAL_REASONS = frozenset(('weather', 'pace', 'injury_role', 'qb_change', 'line_move', 'news'))


def plan_reasons(candidate):
    """Normalized, directional reasons produced by game_context and research."""
    rows = list(candidate.get('_planReasons') or [])
    if not rows:
        for fact in [*(candidate.get('_evidence') or []), *(candidate.get('_research') or [])]:
            if fact.get('direction') != 'for':
                continue
            kind = fact.get('type') or fact.get('kind')
            rows.append({'type': kind, 'class': 'A' if kind in CLASS_A_REASONS else 'B',
                         'direction': 'for', 'text': fact.get('text') or fact.get('claim'),
                         'source': fact.get('source'), 'observedAt': fact.get('observedAt') or fact.get('retrievedAt')})
    return [row for row in rows if row.get('direction') == 'for' and row.get('text')]


STRAIGHT_PRICE_MARGIN_FROM = pricing.STRAIGHT_PRICE_MARGIN_FROM
MONEYLINE_ALIGNMENT_FROM = datetime(2026,10,27,17,tzinfo=timezone.utc)
PROP_FIRST_FROM = datetime(2026,11,26,13,8,tzinfo=timezone.utc)


def straight_context(reasons):
    """Directional, sourced context separate from a historical hit rate or model gap."""
    return [row for row in reasons if str(row.get('source') or '').startswith('https://')
            and (row.get('type') in ('injury_role', 'qb_change', 'weather')
                 or row.get('evidenceKind') in ('injury', 'role', 'weather'))]


def straight_market_priority(candidate, now):
    return int(now >= PROP_FIRST_FROM and not candidate.get('athleteId'))


def moneyline_projection_agreement(candidate, ctx, lane='best_bet'):
    """Owner Oct27: new official ML recommendations must pick the model winner.

    A cheaper losing side can be positive EV mathematically, but is research
    rather than a new Best Bet under this owner rule. Never rewrite history.
    Read the current shared snapshot, not a cached selection or caption claim.
    """
    if (ctx.now < MONEYLINE_ALIGNMENT_FROM or market_key(candidate) != 'moneyline'
            or lane not in ('best_bet','chef_pick','hot_plate')):
        return Decision(True,'moneyline_projection_agreement','not a new official moneyline')
    snapshot=ctx.snapshot((candidate.get('gameIds') or [None])[0]) or {}
    side=side_of(candidate);margin=snapshot.get('margin')
    home=snapshot.get('homeWinProb', (snapshot.get('home') or {}).get('winProb'))
    valid=lambda n:type(n) in (int,float) and math.isfinite(n)
    if side not in ('home','away') or not valid(margin) or not valid(home) or not 0<=home<=1:
        return Decision(False,'moneyline_projection_agreement','current model winner is unavailable')
    chance=home if side=='home' else 1-home
    signed=margin if side=='home' else -margin
    if signed<=0 or chance<=.5:
        return Decision(False,'moneyline_projection_agreement','moneyline side is not the current projected winner')
    return Decision(True,'moneyline_projection_agreement','moneyline agrees with current model winner')


def selection_verdict(candidate, ctx, lane='best_bet'):
    """Owner-plan tier decision using the shared market-anchored chance."""
    agreement=moneyline_projection_agreement(candidate,ctx,lane)
    if not agreement.ok:return agreement
    numbers = candidate.get('_selection') or selection_numbers(candidate, ctx)
    if not numbers:
        return Decision(False, 'plan_selection', 'no raw chance and exact two-sided fair price')
    raw, gap = numbers['rawChance'], numbers['gap']
    chance = numbers.get('anchoredChance')
    if not isinstance(chance, (int, float)):
        chance = float(numbers['fairChance']) + float(gap) / 100
        numbers = {**numbers, 'anchoredChance': chance, 'chance': chance,
                   'breakEven': pricing.break_even(candidate['odds'])}
    market = market_key(candidate)
    league = candidate.get('league') or (game_of(candidate, ctx) or {}).get('league')
    reasons = plan_reasons(candidate)
    import market_support
    reasons = [row for row in reasons if market_support.allowed(candidate, row['text'], ctx.now)]
    if market == 'total':
        reasons = [row for row in reasons if row.get('type') in TOTAL_REASONS]
    reasons = [row for row in reasons if row.get('type') not in ('hit_strip', 'usage_trend') or gap <= 12]
    odds = candidate.get('odds')
    price_ok = isinstance(odds, (int, float)) and ((-200 <= odds <= 250) if market == 'moneyline'
                                                   else (-160 <= odds <= 200))
    if not price_ok:
        return Decision(False, 'plan_selection', 'price is outside the lane band', numbers)
    if league == 'NFL' and market == 'total':
        return Decision(False, 'plan_selection', 'NFL totals are paused as public plays; they remain in shadow', numbers)
    regular = candidate.get('selectionPolicy') == TIER_POLICY and lane == 'best_bet'
    full_send_side = lane == 'gut_call' or regular
    if league == 'NFL' and market in ('spread', 'moneyline') and not full_send_side:
        return Decision(False, 'plan_selection', 'NFL sides remain in shadow until 30 forward grades clear the promotion rule', numbers)
    if ctx.now < PROP_FIRST_FROM and league == 'NFL' and market in ('spread', 'moneyline') and full_send_side \
            and not any(row.get('class') == 'A' or row.get('type') in STRONG_SIDE_REASONS for row in reasons):
        return Decision(False, 'plan_selection', 'an NFL side needs a strong current reason before it can be a Full Send', numbers)
    if league == 'CFB' and market in ('spread', 'moneyline'):
        # Private queue/public rows intentionally omit the selection cache.
        # Rebuild from the current snapshot at release instead of treating
        # an absent cache as an absent model projection.
        desk = desk_for(candidate, ctx) or {}
        margin = desk.get('projection')
        line = candidate.get('line')
        side = side_of(candidate)
        margin_gap = (margin + line if side == 'home' else -margin + line) \
            if isinstance(margin, (int, float)) and isinstance(line, (int, float)) and market == 'spread' else None
        if market == 'spread' and (margin_gap is None or margin_gap < 6):
            return Decision(False, 'plan_selection', 'a college side needs the model margin at least 6 points past the spread', numbers)
    if gap >= 25:
        return Decision(False, 'plan_selection', 'Price check failed: raw gap is 25 points or more', numbers)
    if chance <= numbers['breakEven']:
        return Decision(False, 'plan_selection',
                        f"anchored chance {chance:.1%} does not beat the {numbers['breakEven']:.1%} this price needs", numbers)
    if ctx.now >= STRAIGHT_PRICE_MARGIN_FROM and lane in ('best_bet', 'chef_pick'):
        # Use the exact offered odds. The stored break-even and market gap
        # are rounded reporting values, and the latter removes the vig.
        required_points = pricing.straight_margin_points(odds)
        offered_break_even = pricing.break_even(odds)
        edge_points = 100 * (chance - offered_break_even)
        if not pricing.clears_straight_price(chance, odds):
            return Decision(False, 'straight_price_margin',
                            f'{odds:+g} needs {offered_break_even:.2%} to break even; '
                            f'model {chance:.2%} clears it by {edge_points:.2f} points, '
                            f'{lane} requires {required_points}', numbers)
    lane_floor = 0 if lane == 'gut_call' or regular else 4
    if gap < lane_floor:
        return Decision(False, 'plan_selection',
                        f'anchored gap {gap:.1f}; {lane} needs {lane_floor} points', numbers)
    if ctx.now >= PROP_FIRST_FROM:
        current = straight_context(reasons)
        if market in ('spread', 'moneyline') and not current:
            return Decision(False, 'side_in_private_review',
                            'Side needs a sourced, current game-specific reason beyond the model and price', numbers)
        if candidate.get('athleteId') and not current:
            observed = {row.get('type') for row in reasons
                        if str(row.get('source') or '').startswith('https://')}
            if not {'usage_trend', 'matchup'} <= observed:
                return Decision(False, 'prop_context',
                                'Player prop needs current role evidence or both directional workload and matchup evidence', numbers)
    if not reasons:
        return Decision(False, 'plan_selection', 'no supporting reason points the same way as the bet', numbers)
    if lane == 'gut_call' or regular:
        tier = 'best_bet' if regular else 'gut_call'
        return Decision(True, 'plan_selection', f'{tier}: chance {chance:.1%}, gap {gap:.1f}',
                        {**numbers, 'tier': tier, 'reasons': reasons})
    if gap >= 20:
        if not any(row.get('class') == 'A' or row.get('type') in CLASS_A_REASONS for row in reasons):
            return Decision(False, 'plan_selection', 'a 20-25 point gap needs a class A reason', numbers)
        if len({row['book'] for row in exact_price_pairs(candidate, ctx)}) < 2:
            return Decision(False, 'plan_selection', 'a 20-25 point gap needs two exact-line books', numbers)
    # Live board candidates carry the league internally as ``_league`` until
    # publication.  The observed-spot lookup groups by the public ``league``
    # key, so pass the resolved value explicitly instead of silently turning
    # every otherwise-qualified Best bet into a Gut call.
    sample = spot.for_candidate(dict(candidate, gap=gap, league=league))
    if not sample:
        return Decision(False, 'plan_selection', 'no 30-play spot segment; eligible only as a Gut call', numbers)
    if sample['spotHit'] < pricing.break_even(odds) - .01:
        return Decision(False, 'plan_selection', 'the observed spot record is below the price gate',
                        {**numbers, 'spot': sample})
    chef_evidence = None
    if lane == 'chef_pick':
        import chef_picks
        original = ctx.first.get(candidate.get('id')) or {}
        published = chef_picks.instant(original.get('publishedAt'))
        if ctx.now >= chef_picks.FROM and not (published and published < chef_picks.FROM and not original.get('_pendingRelease')):
            # Never trust private cached approval on a later release attempt.
            try:
                chef_evidence = chef_picks.evidence(candidate, ctx, numbers)
            except (OSError, ValueError, TypeError, KeyError):
                chef_evidence = dict(ok=False,reason='Chef forward evidence unavailable',policy=chef_picks.VERSION)
            if not chef_evidence['ok']:
                return Decision(False, 'chef_forward_ev', chef_evidence['reason'], chef_evidence)
    tier = 'chef_pick' if lane == 'chef_pick' else 'big_gap' if gap >= 20 else 'best_bet'
    return Decision(True, 'plan_selection', f'{tier}: anchored {chance:.1%}, gap {gap:.1f}, spot {sample["spotHit"]:.1%}',
                    {**numbers, 'tier': tier, 'spot': sample, 'reasons': reasons,
                     **({'chefEvidence': chef_evidence} if chef_evidence else {})})


TRUST = {('NFL', 'recYds'): 1.2, ('NFL', 'car'): 1.15, ('NFL', 'rec'): .8,
         ('NFL', 'rushYds'): .75, ('CFB', 'recYds'): 1.0, ('CFB', 'rushYds'): 1.0,
         ('CFB', 'rec'): .75, ('CFB', 'passYds'): .75, ('CFB', 'total'): .8,
         ('NFL', 'spread'): .9, ('CFB', 'spread'): .9, ('NFL', 'moneyline'): .9,
         ('CFB', 'moneyline'): .9}


def kitchen_score(candidate, ctx, verdict):
    """Deterministic score and every logged component from the owner plan."""
    reasons = verdict.get('reasons') or plan_reasons(candidate)
    weights = (ctx.policy or {}).get('reasonWeights') or {}
    class_a = min(8.0, sum(4 * min(1.5, max(0, float(weights.get(row['type'], 1))))
                           for row in reasons if row.get('class') == 'A'))
    class_b_types = sorted({row['type'] for row in reasons if row.get('class') == 'B'})[:2]
    class_b = sum(2 * min(1.5, max(0, float(weights.get(kind, 1)))) for kind in class_b_types)
    league = candidate.get('league') or (game_of(candidate, ctx) or {}).get('league')
    market = market_key(candidate)
    import direction
    trust = TRUST.get((league, market), 1.0) * direction.trust(ctx.policy, learning.segment_of(candidate))
    gap_part = .5 * min(float(verdict.get('gap') or 0), 12) * trust
    spot_edge = float((verdict.get('spot') or {}).get('spotEdge') or 0)
    plus = 1 if candidate.get('odds', -1) > 0 else 0
    day = slate_day(candidate, ctx)
    today = [pick for key, pick in ctx.first.items() if not pick.get('historicalImport') and not pick.get('legs')
             and key != candidate.get('id') and slate_day(pick, ctx) == day and not pulled_before_post(key, ctx)]
    family = 'prop' if candidate.get('athleteId') else market
    duplicate_market = -4 if any(('prop' if pick.get('athleteId') else market_key(pick)) == family for pick in today) else 0
    repeat = 0
    if not any(row.get('class') == 'A' for row in reasons):
        game = game_of(candidate, ctx) or {}
        subject = str(candidate.get('athleteId') or '') or str((game.get(side_of(candidate)) or {}).get('id') or '')
        for pick in ctx.first.values():
            other_day = slate_day(pick, ctx)
            other_game = game_of(pick, ctx) or {}
            other = str(pick.get('athleteId') or '') or str((other_game.get(side_of(pick)) or {}).get('id') or '')
            if day and other_day and 0 <= (day - other_day).days <= 3 and subject and subject == other:
                repeat = -2
                break
    parts = {'spotEdge': round(spot_edge, 3), 'classA': round(class_a, 3), 'classB': round(class_b, 3),
             'gapTrust': round(gap_part, 3), 'plusMoney': plus, 'marketRepeat': duplicate_market,
             'recentRepeat': repeat, 'trust': trust}
    parts['total'] = round(sum(value for key, value in parts.items() if key != 'trust'), 3)
    return parts


def qb_available(candidate, ctx):
    """No total when either starting quarterback is doubtful or worse: the team number cannot see it."""
    if not ctx.flags.get('QB_GATE', True):
        return Decision(True, 'qb_available', 'gate off by flag')
    if market_key(candidate) != 'total' or candidate.get('athleteId'):
        return Decision(True, 'qb_available', 'not a total')
    game = game_of(candidate, ctx)
    if not game:
        return Decision(False, 'qb_available', 'game not in the slate')
    checked = False
    for side in ('home', 'away'):
        team = str(game[side]['id'])
        key = team_key(game['league'], team)
        if key not in ctx.injuries:
            continue
        checked = True
        starter = ctx.starters.get(key)
        status = listed_status(starter, team, ctx) if starter else ''
        if status in QB_OUT:
            return Decision(False, 'qb_available', f"{game[side]['abbreviation']} starting quarterback "
                                                   f"{ctx.names.get(starter, starter)} is {status}", {'team': team, 'athleteId': starter})
    return Decision(True, 'qb_available', 'both listed starters clear' if checked else 'no injury report for these teams',
                    {'checked': checked})


# ------------------------------------------------------------------ rules: prop leans

def prop_raw_edge(candidate, ctx):
    desk = desk_for(candidate, ctx)
    if not desk:
        return Decision(False, 'prop_raw_edge', 'v2 has no projection for this player and market')
    segment = learning.segment_of(candidate)
    raw_need = max(PROP_RAW, learning.threshold(ctx.policy, 'prop.minRaw', segment))
    edge_need = max(PROP_EDGE, learning.threshold(ctx.policy, 'prop.minEdge', segment))
    if desk['rawChance'] < raw_need:
        return Decision(False, 'prop_raw_edge', f"raw chance {100 * desk['rawChance']:.1f}% is under {100 * raw_need:.0f}%")
    raw_edge = 100 * (desk['rawChance'] - pricing.break_even(candidate['odds']))
    if raw_edge < edge_need:
        return Decision(False, 'prop_raw_edge', f"{raw_edge:+.1f} raw points against the price; needs {edge_need:+.0f}")
    return Decision(True, 'prop_raw_edge', f"raw {100 * desk['rawChance']:.1f}%, {raw_edge:+.1f} points")


def learned_pause(candidate, ctx):
    """Past underperformance is a caution and higher threshold, never a veto by itself. The one exception is the
    owner's direction rules (2026-10-07): a segment they paused as a best bet stays on the board as research and
    keeps running in shadow, but publishes no official play until its shadow record restores it."""
    segment = learning.segment_of(candidate)
    since = direction.pause_since(ctx.policy, segment, ctx.now)
    if since:
        return Decision(False, 'learned_pause', f'{segment} is paused as a best bet since {since} by the direction rules; '
                        f'it stays on the board as research', {'directionPause': True})
    if learning.paused(ctx.policy, segment):
        since = ((ctx.policy.get('segments') or {}).get(segment) or {}).get('since')
        return Decision(True, 'learned_pause', f'{segment} has a performance caution since {since}; a stronger edge is required',
                        {'performanceCaution': True})
    return Decision(True, 'learned_pause', f'{segment} has no performance caution')


def trailing_prop_market(candidate, ctx):
    """The relevant NFL market row when the book's line has recently beaten our projection."""
    if not candidate.get('athleteId') or not ctx.flags.get('MARKET_GATE', True):
        return None
    league = candidate.get('league') or str(candidate.get('id', '')).split('-')[0]
    if league != 'NFL':
        return None
    market = market_key(candidate)
    rows = {m.get('market'): m for m in ((ctx.scoreboard.get('props') or {}).get('markets') or [])}
    row = rows.get(market)
    if not row or (row.get('graded') or 0) < MARKET_GATE_MIN:
        return None
    ours, theirs = row['closerThanLine']
    return row if ours < theirs else None


def prop_calibrated_value(candidate, ctx):
    """A prop needs its league's learned probability and must clear the actual price after adjustment."""
    league = candidate.get('league') or str(candidate.get('id', '')).split('-')[0]
    cal = ((ctx.policy.get('calibration') or {}).get(f'{league}/prop') or {})
    k = cal.get('k')
    if not isinstance(k, (int, float)) or not 0 <= k <= 1:
        return Decision(False, 'prop_calibrated_value', f'{league} player chances wait for their own calibration: learning grades '
                                                        f'every projection against the line and ships one after enough games')
    desk = desk_for(candidate, ctx)
    if not desk:
        return Decision(False, 'prop_calibrated_value', 'v2 has no projection for this player and market')
    chance = pricing.neutral_chance(desk['rawChance'], k)
    edge = 100 * (chance - pricing.break_even(candidate['odds']))
    segment = learning.segment_of(candidate)
    cautious = learning.paused(ctx.policy, segment) or trailing_prop_market(candidate, ctx) is not None
    lift = direction.edge_raise(ctx.policy, segment, ctx.now)
    need = max(learning.threshold(ctx.policy, 'prop.minCalibratedEdge', segment),
               PERFORMANCE_PROP_EDGE if cautious else 0) + lift
    if edge <= 0 or edge < need:
        return Decision(False, 'prop_calibrated_value',
                        f"calibrated {100 * chance:.1f}% (raw {100 * desk['rawChance']:.1f}% shrunk by k {k:g}, learned from "
                        f"{cal.get('n')} graded projections) is {edge:+.1f} points against the price; needs {need:+.0f}")
    return Decision(True, 'prop_calibrated_value', f'calibrated {100 * chance:.1f}%, {edge:+.1f} points'
                    + (f'; recent performance raised the bar to {need:+.0f}' if cautious else
                       f'; the direction rules raised the bar to {need:+.0f}' if lift else ''),
                    {'calibratedChance': round(chance, 3), 'performanceCaution': cautious})


def prop_settled_role(candidate, ctx):
    athlete, team = str(candidate.get('athleteId') or ''), team_of(candidate, ctx)
    if build_site.settled_role(athlete, team, ctx.appearances, ctx.established):
        return Decision(True, 'prop_settled_role', f'{ctx.appearances[athlete]} games this season'
                        + ('' if ctx.appearances[athlete] >= 3 else ', settled by last season'))
    return Decision(False, 'prop_settled_role', f'{ctx.appearances[athlete]} games this season and not eight for the same team last season')


def prop_price_floor(candidate, ctx):
    odds = candidate.get('odds')
    if isinstance(odds, (int, float)) and odds < PROP_FLOOR:
        return Decision(False, 'prop_price_floor', f'{odds:+d} is worse than {PROP_FLOOR:+d}')
    return Decision(True, 'prop_price_floor', f'{odds:+d}' if isinstance(odds, (int, float)) else 'no odds')


def prop_window_cap(candidate, ctx):
    game = game_of(candidate, ctx)
    if not game:
        return Decision(False, 'prop_window_cap', 'game not in the slate')
    slot = window(game['kickoff'])
    same = []
    for key, pick in published_today(ctx, candidate.get('id')):
        other = ctx.games.get((pick.get('gameIds') or [None])[0])
        if pick.get('modelLean') and pick.get('athleteId') and other and window(other['kickoff']) == slot \
                and same_day(other['kickoff'], game['kickoff']):
            same.append(key)
    if len(same) >= PROPS_PER_WINDOW:
        return Decision(False, 'prop_window_cap', f'{len(same)} prop leans already in the {slot} window; the cap is {PROPS_PER_WINDOW}')
    return Decision(True, 'prop_window_cap', f'{len(same)} of {PROPS_PER_WINDOW} in the {slot} window')


def prop_one_per_player(candidate, ctx):
    athlete = str(candidate.get('athleteId') or '')
    for key, pick in published_today(ctx, candidate.get('id')):
        if str(pick.get('athleteId') or '') == athlete and pick.get('modelLean'):
            return Decision(False, 'prop_one_per_player', f'{key} is already a lean on this player today')
    return Decision(True, 'prop_one_per_player', 'first lean on this player today')


def prop_not_in_longshot(candidate, ctx):
    result = player_overlap(candidate, ctx)
    return Decision(result.ok, 'prop_not_in_longshot', result.reason)


def player_exposure(row):
    """Same player/game even across markets, directions, alternate lines and books."""
    if not isinstance(row, dict):
        return None                    # legacy text-only tickets predate structured player IDs
    game = row.get('gameId') or (row.get('gameIds') or [None])[0]
    athlete = row.get('athleteId')
    match = re.match(r'^(?:prop|alt)-(NFL|CFB)-([^-]+)-([^-]+)-', str(row.get('id') or ''))
    if match:
        game = game or f'{match[1]}-{match[2]}'
        athlete = athlete or match[3]
    return (str(game), str(athlete)) if game and athlete else None


def uses_player(key, first, latest, ctx):
    """Whether a row still counts as the day's use of its players (rulebook: never the same player twice a day).

    Queued, posted and closed-but-public straights and ticket legs all count, settled or not; a play pulled
    before X still stands in the public record. A row withdrawn before release leaves the private queue and never
    reaches ctx.first; a withdrawn record row, a never-posted row and a historical import do not count.
    """
    if not isinstance(first, dict):
        return False
    pick = dict(first, **(latest or {}))
    if pick.get('historicalImport') or pick.get('posted') is False:
        return False
    if pick.get('withdrawn') or pick.get('status') == 'withdrawn':
        return False
    return when(pick.get('publishedAt') or '1970-01-01T00:00Z') <= ctx.now


def player_overlap(candidate, ctx):
    exposures = {player_exposure(r) for r in candidate.get('legs') or [candidate]} - {None}
    if not exposures:
        return Decision(True, 'player_overlap', 'no player exposure')
    external = getattr(ctx, 'risk_external', {})
    for key, pick in {**external, **getattr(ctx, 'first', {})}.items():
        if key == candidate.get('id') or not isinstance(pick, dict):
            continue
        latest = getattr(ctx, 'latest', {}).get(key, {})
        if key in external and pick.get('personalTicket') is True:
            # The owner's own placed tickets count while they are live, as before.
            if not (pick.get('status', 'active') == 'active' and not pick.get('result')):
                continue
        elif not uses_player(key, pick, latest, ctx):
            continue
        pick = dict(pick, **latest)
        existing = {player_exposure(r) for r in pick.get('legs') or [pick]} - {None}
        if exposures & existing:
            return Decision(False, 'player_overlap', f'{key} already uses this player in the same game; no repeated exposure across plays or tickets')
    return Decision(True, 'player_overlap', 'no player exposure repeated across published plays or tickets')


def without_straight_players(rows, ctx):
    return [row for row in rows if player_overlap({'legs': [row]}, ctx).ok]


def alternate_parlay_frequency(candidate, ctx):
    """Keep legacy alternates weekly and apply daily limits to reviewed tickets."""
    if candidate.get('parlayType') == 'ladder' or not (candidate.get('parlayType') == 'easyProps' or
            any(isinstance(l, dict) and l.get('alternate') for l in candidate.get('legs') or [])):
        return Decision(True, 'alternate_parlay_frequency', 'main-line ticket or separate ladder')
    if candidate.get('selectionMethod') == 'stored-price-ticket-v1':
        return Decision(True, 'alternate_parlay_frequency', 'the daily fun ticket uses its own one-a-day limit')
    import prop_ticket_review
    family = candidate.get('family')
    expected_league = prop_ticket_review.FAMILIES.get(family, (None, None))[0]
    style = candidate.get('parlayStyle')
    league = candidate.get('league') or candidate.get('_league') or str(candidate.get('id') or '').split('-')[0]
    if (candidate.get('selectionMethod') == 'sourced-fun-ticket-review-v1'
            and candidate.get('parlayType') == 'longshot' and candidate.get('riskUnits') == .25
            and longshot_shape(candidate, ctx).ok):
        policy_day = eastern_date(when(candidate['publishedAt']) if candidate.get('publishedAt')
                                 else ctx.now).isoformat()
        if style == 'daily-double' and policy_day >= '2026-11-19':
            return Decision(True, 'alternate_parlay_frequency', 'reviewed Daily Double uses its own daily limit')
        if style in ('short', 'lotto') and league in ('NFL', 'CFB') and policy_day >= '2026-11-21':
            return Decision(True, 'alternate_parlay_frequency', 'reviewed football parlay uses its per-style daily limit')
    if (candidate.get('selectionMethod') == prop_ticket_review.METHOD
            and expected_league is not None and candidate.get('league') == expected_league
            and candidate.get('parlayType') == 'longshot' and candidate.get('riskUnits') == .25
            and eastern_date(when(candidate['publishedAt']) if candidate.get('publishedAt')
                             else ctx.now).isoformat() >= '2026-11-17'):
        return Decision(True, 'alternate_parlay_frequency',
                        'reviewed prop ticket uses per-style daily limits; evidence and exposure checks still required')
    external = getattr(ctx, 'risk_external', {})
    for key, pick in {**external, **getattr(ctx, 'first', {})}.items():
        if key == candidate.get('id') or pick.get('historicalImport') or pick.get('parlayType') == 'ladder':
            continue
        if (pick.get('league') or key.split('-')[0]) != league:
            continue
        if not (pick.get('parlayType') == 'easyProps' or any(isinstance(l, dict) and l.get('alternate') for l in pick.get('legs') or [])):
            continue
        published = when(pick.get('publishedAt') or (pick.get('quotedAt') if pick.get('personalTicket') else None) or '1970-01-01T00:00Z')
        if ctx.now - timedelta(days=7) < published <= ctx.now and not pulled_before_post(key, ctx):
            return Decision(False, 'alternate_parlay_frequency', f'{key} used the alternate-ticket exception within seven days; main lines only')
    return Decision(True, 'alternate_parlay_frequency', 'occasional alternate-ticket exception available')


def prop_injury_clear(candidate, ctx):
    athlete = candidate.get('athleteId')
    if not athlete:
        return Decision(True, 'prop_injury_clear', 'no player')
    team = team_of(candidate, ctx)
    league = candidate.get('league') or str(candidate.get('id', '')).split('-')[0]
    if ctx.injury_health is not None and league in ('NFL', 'CFB'):
        # Audit Dec 14: a failed or stale injury read kept yesterday's list and the player passed as unlisted.
        # Only the leagues whose report is tracked here (NFL, CFB); NBA availability has its own official-report checks.
        health = ctx.injury_health.get(league) or {}
        try:
            checked = when(health.get('checkedAt'))
        except (TypeError, ValueError):
            checked = None
        allowed = INJURY_STALE if health.get('status') == 'ok' else INJURY_RETRY
        if checked is None or ctx.now - checked > allowed:
            return Decision(False, 'prop_injury_clear', f'no current {league} injury report'
                                                        f"{' (last good read ' + stamp(checked) + ')' if checked else ''}")
        if team is not None and str(team) in health.get('unidentified', ()):
            return Decision(False, 'prop_injury_clear', "the team's injury report lists a player it could not identify")
    status = listed_status(athlete, team, ctx)
    if status in LISTED:
        return Decision(False, 'prop_injury_clear', f'the injury report lists the player {status}')
    return Decision(True, 'prop_injury_clear', 'not listed questionable or worse' if not status else f'listed {status}')


def prop_market_not_trailing(candidate, ctx):
    """Record market performance as a caution; calibrated value enforces its stronger threshold."""
    if not candidate.get('athleteId'):
        return Decision(True, 'prop_market_not_trailing', 'not a player market')
    if not ctx.flags.get('MARKET_GATE', True):
        return Decision(True, 'prop_market_not_trailing', 'gate off by flag')
    league = candidate.get('league') or str(candidate.get('id', '')).split('-')[0]
    if league != 'NFL':          # the scoreboard grades DraftKings' NFL lines only; college has its own calibration gate
        return Decision(True, 'prop_market_not_trailing', f'no graded {league} player markets on the scoreboard')
    market = market_key(candidate)
    rows = {m.get('market'): m for m in ((ctx.scoreboard.get('props') or {}).get('markets') or [])}
    row = rows.get(market)
    if not row or (row.get('graded') or 0) < MARKET_GATE_MIN:
        return Decision(True, 'prop_market_not_trailing', f'{market}: under {MARKET_GATE_MIN} graded markets, nothing to go on')
    ours, theirs = row['closerThanLine']
    if ours < theirs:
        return Decision(True, 'prop_market_not_trailing', f"{market}: performance caution—the line was closer than our projection in "
                                                          f"{theirs} of {row['graded']} graded games; requires a "
                                                          f"{PERFORMANCE_PROP_EDGE:+.0f}-point calibrated edge",
                        {'closerThanLine': [ours, theirs], 'performanceCaution': True})
    return Decision(True, 'prop_market_not_trailing', f"{market}: our projection closer in {ours} of {row['graded']}")


# ------------------------------------------------------------------ rules: favorites, longshots, revisions

def favorite_needs_reason(candidate, ctx):
    """A favorite carries a verified, sourced reason the price is wrong; nothing else is a favorite."""
    if candidate.get('favorite') is not True:
        return Decision(True, 'favorite_needs_reason', 'not a favorite')
    for fact in candidate.get('_evidence') or []:
        if fact.get('direction') == 'for' and fact.get('kind') in ('injury', 'role', 'weather', 'stats') \
                and str(fact.get('source') or '').startswith('https://') and fact.get('retrievedAt') \
                and when(fact['retrievedAt']) <= ctx.now and fact.get('verified') is True:
            return Decision(True, 'favorite_needs_reason', f"{fact['kind']}: {fact.get('claim')}", {'fact': fact.get('id')})
    return Decision(False, 'favorite_needs_reason', 'no verified, sourced reason for the pick')


def sunday_nfl_short_window(ticket):
    """Return the kickoff group for an exact reviewed Sunday NFL short ticket."""
    legs = ticket.get('legs') or []
    if (ticket.get('parlayStyle') != 'short'
            or ticket.get('selectionMethod') != 'sourced-fun-ticket-review-v1'
            or not legs or not all(isinstance(leg, dict)
                                   and str(leg.get('gameId', '')).startswith('NFL-') for leg in legs)):
        return None
    try:
        kickoffs = [when(leg.get('kickoff')).astimezone(EASTERN) for leg in legs]
    except (TypeError, ValueError):
        return None
    day = kickoffs[0].date()
    if day.isoformat() < '2026-11-22' or day.weekday() != 6:
        return None
    if not all(k.date() == day and k.hour == kickoffs[0].hour for k in kickoffs):
        return None
    return {13: 'early', 16: 'late'}.get(kickoffs[0].hour)


def weekend_parlay_window(ticket):
    """'early', 'midday' or 'late' for a Saturday or Sunday daily parlay, from its first kickoff.

    Owner, Dec 1: "Saturdays and Sundays I love early, midday and late slate parlays." Early is
    before 2 PM Eastern, midday 2 to 6 PM, late from 6 PM. A midday ticket may finish with a night
    game, since championship weekend has too few 2 to 6 PM games to fill one. A weekday ticket has no
    window and stays the day's single parlay.
    """
    legs = ticket.get('legs') or []
    if ticket.get('parlayStyle') != 'stored-fun' or not legs:
        return None
    try:
        kickoffs = [when(leg.get('kickoff')).astimezone(EASTERN) for leg in legs]
    except (AttributeError, TypeError, ValueError):
        return None
    day = kickoffs[0].date()
    if day.weekday() not in (5, 6) or any(k.date() != day for k in kickoffs):
        return None
    first = min(kickoffs).hour
    return 'early' if first < 14 else 'midday' if first < 18 else 'late'


def longshot_one_per_day(candidate, ctx):
    """One per style, with separate reviewed Sunday early and late NFL shorts."""
    kind = candidate.get('parlayType') or 'longshot'
    style = candidate.get('parlayStyle') or kind
    publications = dict(published_today(ctx, candidate.get('id')))
    for key, row in getattr(ctx, 'risk_external', {}).items():
        if key == candidate.get('id') or row.get('family') != 'NBA-alts' or not row.get('publishedAt'):
            continue
        published = when(row['publishedAt'])
        if published <= ctx.now and same_day(published, ctx.now):
            publications[key] = row
    today = [k for k, p in publications.items()
             if (p.get('parlayStyle') or p.get('parlayType') or ('longshot' if p.get('legs') else None)) == style
             and (style == 'daily-double' or not pulled_before_post(k, ctx))]
    # Owner, Nov 30: a ticket built from players already on the day's straights breaks "one
    # player, one place". It stays public as posted, but it does not use up the day's slot.
    import stored_ticket
    today = [k for k in today if not stored_ticket.overlap_refusal(dict(publications[k], id=k), ctx)]
    word = {'easyProps': 'easy parlay', 'short': 'short parlay', 'lotto': 'lotto', 'daily-double': 'Daily Double',
            'stored-fun': 'fun ticket', 'stored-lotto': 'lotto',
            'first-quarter': 'first-quarter parlay'}.get(style, 'longshot')
    window = sunday_nfl_short_window(candidate)
    if window:
        today = [key for key in today if sunday_nfl_short_window(publications[key]) in (None, window)]
        word = f'Sunday {window} NFL parlay'
    slate = weekend_parlay_window(candidate)
    if slate:
        # One daily parlay per weekend slate window.
        today = [key for key in today if weekend_parlay_window(publications[key]) in (None, slate)]
        word = f'{slate}-slate parlay'
    limit = LONGSHOTS_PER_DAY + (1 if slate and stored_ticket.redo_day(candidate) else 0)
    if len(today) >= limit:
        return Decision(False, 'longshot_one_per_day', f"{today[0]} is already today's {word}")
    return Decision(True, 'longshot_one_per_day', f'first {word} today')


def longshot_shape(candidate, ctx):
    """Prospective lotto envelope; never reinterpret historical tickets or the Climb."""
    if ctx.now.date().isoformat() < '2026-10-23' or candidate.get('parlayType') not in (None, 'longshot'):
        return Decision(True, 'longshot_shape', 'historical or separate ticket category')
    legs, odds = candidate.get('legs') or [], candidate.get('odds')
    style = candidate.get('parlayStyle')
    import stored_ticket
    stored = stored_ticket.BY_PARLAY_STYLE.get(style) if candidate.get('selectionMethod') == stored_ticket.METHOD else None
    if stored:
        # Owner standard, Nov 30: a stored-price fun parlay, Daily Double or lotto.
        shape = stored_ticket.STYLES[stored]
        (low_legs, high_legs), (low, high) = shape['legs'], shape['price']
        ok = (low_legs <= len(legs) <= high_legs and type(odds) in (int, float)
              and low <= odds <= high and int(odds) == odds)
        reason = (f"{shape['word']} needs {low_legs}-{high_legs} legs priced {low:+d} to {high:+d}"
                  if stored != 'lotto' else f'lotto needs {low_legs}+ legs priced {low:+d} or longer')
    elif style == 'daily-double':
        reviewed = candidate.get('selectionMethod') in ('sourced-prop-ticket-v1', 'sourced-fun-ticket-review-v1')
        ticket_day = eastern_date(when(candidate['publishedAt']) if candidate.get('publishedAt') else ctx.now)
        three_game_ticket = (ticket_day.isoformat() >= '2026-11-27' and len(legs) == 3
                             and all(isinstance(leg, dict) and leg.get('gameId') for leg in legs)
                             and len({leg['gameId'] for leg in legs}) == 3)
        ok = (reviewed and (len(legs) == 2 or three_game_ticket)
              and all(isinstance(leg, dict) and leg.get('alternate') is True for leg in legs)
              and type(odds) in (float, int) and 100 <= abs(odds) <= 115 and int(odds) == odds)
        reason = 'Daily Double needs two reviewed alternates or three from distinct games and an exact combined price from -115 to +115'
    elif style == 'first-quarter':
        ok = (candidate.get('selectionMethod') == 'sourced-prop-ticket-v1'
              and candidate.get('family') in ('MNF', 'TNF') and 2 <= len(legs) <= 4
              and all(isinstance(leg, dict) and leg.get('period') == 'first_quarter' for leg in legs)
              and type(odds) in (int, float) and 500 <= odds <= 20000 and int(odds) == odds)
        reason = 'First-quarter parlay needs two to four reviewed MNF/TNF legs and exact unboosted odds of +500 or better'
    elif style in ('stored-fun', 'stored-lotto'):
        ok, reason = False, 'stored-price tickets use the stored-price route'
    elif style == 'short':
        ok = 3 <= len(legs) <= 4 and isinstance(odds, (int, float)) and 200 <= odds <= 1500
        reason = 'short parlay needs 3–4 legs and +200 to +1500; no forced ticket'
    elif style == 'lotto':
        # The owner waived the +1500 floor for the November 19 TNF ticket.
        nov19_tnf = (candidate.get('family') == 'TNF'
                     and candidate.get('selectionMethod') == 'sourced-prop-ticket-v1'
                     and eastern_date(ctx.now).isoformat() == '2026-11-19'
                     and all(isinstance(leg, dict) and leg.get('gameId') == 'NFL-401873066'
                             for leg in legs))
        college_alts = (candidate.get('family') == 'CFB-alts' and candidate.get('league') == 'CFB'
                        and candidate.get('selectionMethod') == 'sourced-prop-ticket-v1'
                        and eastern_date(when(candidate['publishedAt']) if candidate.get('publishedAt')
                                         else ctx.now).isoformat() >= '2026-11-27')
        minimum = 500 if college_alts else 100 if nov19_tnf else 1500
        ok = 6 <= len(legs) <= 8 and isinstance(odds, (int, float)) and minimum <= odds <= 20000
        reason = f'lotto needs 6–8 legs and +{minimum} to +20000; no forced ticket'
    else:
        ok = 4 <= len(legs) <= 8 and isinstance(odds, (int, float)) and 400 <= odds <= 1000
        reason = 'legacy fun ticket needs 4–8 legs and +400 to +1000; no forced ticket'
    return Decision(ok, 'longshot_shape', reason)


def longshot_exact_ticket(candidate, ctx):
    """A multiplied leg estimate may prepare a lotto, but may not become a public sportsbook ticket."""
    if ctx.now.date().isoformat() < '2026-11-13' or candidate.get('publishedAt'):
        return Decision(True, 'longshot_exact_ticket', 'historical ticket or publication replay')
    if (candidate.get('selectionMethod') == 'stored-price-ticket-v1' and candidate.get('priceEstimated') is True
            and candidate.get('quoteType') == 'capture'):
        # Owner rulebook, Nov 29: a cross-game ticket is priced from its stored
        # leg prices, labeled "Combined from leg prices"; each leg is rechecked.
        return Decision(True, 'longshot_exact_ticket', 'combined from stored leg prices, labeled as such')
    exact = (candidate.get('priceEstimated') is False and candidate.get('quoteType') == 'sportsbook'
             and bool(candidate.get('ticketReceipt') or candidate.get('receipt')))
    return Decision(exact, 'longshot_exact_ticket',
                    'exact sportsbook combined price and private ticket receipt required before release')


def reviewed_prop_ticket(candidate, ctx):
    import prop_ticket_release
    reason = prop_ticket_release.refusal(candidate, ctx, phase='admit')
    return Decision(not reason, 'reviewed_prop_ticket', reason or 'reviewed ticket identity retained')


def ladder_one_rung(candidate, ctx):
    """The ladder climbs one rung at a time: no new rung while one is ungraded, including a rung pulled before its
    post. Once a rung settles, the next scheduled scan may advance or restart it the same day. A pulled rung counts
    and is never replaced."""
    import ladder
    first, latest = ladder.with_nba(ctx)
    for key, pick in first.items():
        if key == candidate.get('id') or pick.get('parlayType') != 'ladder' or when(pick['publishedAt']) > ctx.now:
            continue
        recent = dict(pick, **latest.get(key, {}))
        if not recent.get('result'):
            if ladder.played(recent):
                return Decision(False, 'ladder_one_rung', f'{key} is still open; the next rung waits for its result')
            continue
    return Decision(True, 'ladder_one_rung', 'no rung is open')


def ladder_selective(candidate, ctx):
    """Prospective shape/cadence boundary, including manually supplied tickets."""
    import ladder
    if eastern_date(ctx.now) < ladder.SELECTIVE_FROM:
        return Decision(True, 'ladder_selective', 'before selective-policy cutover')
    first, latest = ladder.with_nba(ctx)
    info = candidate.get('ladder') or {}
    full = ladder.full_rollover(candidate)
    if full or ctx.now >= ladder.FULL_ROLLOVER_FROM:
        if not candidate.get('publishedAt') or full:
            before = {key: pick for key, pick in first.items() if key != candidate.get('id')}
            where = ladder.state(before, latest, ctx.now)
            if full != where['fullRollover']:
                return Decision(False, 'ladder_selective', 'Climb format must match the settled run')
            if full:
                odds = candidate.get('odds')
                if (candidate.get('selectionMethod') not in ('sourced-climb-review-v1', 'stored-price-ticket-v1')
                        or not isinstance(odds, (int, float))
                        or not ladder.rollover_target(where['run'])[0] <= odds <= ladder.rollover_target(where['run'])[1]):
                    return Decision(False, 'ladder_selective', 'Full-rollover Climb needs its sourced sportsbook price')
                payout = ladder.payout(where['stake'], odds, True)
                expected = {'run': where['run'], 'step': where['step'], 'stake': where['stake'],
                            'payout': payout, 'nextStake': payout, 'totalAfter': payout, 'banked': 0,
                            'bankThisWin': 0, 'bankedAfter': 0, 'bankPercent': 0, 'ridePercent': 100}
                if any(info.get(key) != value for key, value in expected.items()) or info.get('stakeAdjustment') is not None:
                    return Decision(False, 'ladder_selective', 'Full-rollover Climb dollars must match the settled balance')
    legs = candidate.get('legs') or []
    refusal = ladder.shape_refusal(candidate, ctx.now)
    if refusal:
        return Decision(False, 'ladder_selective', refusal)
    if any(not isinstance(leg, dict) for leg in legs):
        return Decision(False, 'ladder_selective', 'invalid Climb leg')
    game_ids = [leg.get('gameId') for leg in legs]
    if not all(game_ids) or len(set(game_ids)) != len(legs):
        return Decision(False, 'ladder_selective', 'a Climb ticket uses one leg per game')
    if set(game_ids) != set(candidate.get('gameIds') or []):
        return Decision(False, 'ladder_selective', 'Climb games do not match its legs')
    if candidate.get('book') not in ladder.SLUGS or any(leg.get('book') != candidate['book'] for leg in legs):
        return Decision(False, 'ladder_selective', 'all Climb legs need the same supported book')
    leagues = {((getattr(ctx, 'games', {}) or {}).get(gid) or {}).get('league') for gid in game_ids}
    reviewed_mix = (leagues == {'NFL', 'CFB'} and ctx.now >= ladder.MIXED_REVIEW_FROM
                    and candidate.get('selectionMethod') == 'sourced-climb-review-v1')
    stored_nba = leagues == {'NBA'} and candidate.get('selectionMethod') == 'stored-price-ticket-v1'
    if not (stored_nba or reviewed_mix or leagues in ({'NFL'}, {'CFB'})):
        return Decision(False, 'ladder_selective', 'Climb needs eligible games; NBA courses require stored NBA alternates')
    # Low & Slow (run 7) is a daily challenge: one cook a day and no weekly cap (owner, Dec 11).
    if ladder.reviewed_daily(candidate, ctx.now) or ladder.low_slow(info.get('run')):
        held = ladder.reviewed_day_refusal(ctx, exclude=candidate.get('id'))
        return Decision(not held, 'ladder_selective', held or f'{len(legs)} legs in today’s reviewed Climb slot')
    week = ladder.weekly_status(first, ctx.now, exclude=candidate.get('id'))
    if week['posted'] >= ladder.MAX_WEEKLY_STEPS:
        return Decision(False, 'ladder_selective', f"weekly Climb limit reached: {week['posted']}/{ladder.MAX_WEEKLY_STEPS}; restarts do not reset it", week)
    return Decision(True, 'ladder_selective', f"{len(legs)} legs; step {week['posted']+1}/{ladder.MAX_WEEKLY_STEPS} this Eastern week", week)


def ladder_supported(candidate, ctx, *, send_recheck=False):
    import ladder
    if eastern_date(ctx.now) < ladder.SELECTIVE_FROM:
        return Decision(True, 'ladder_supported', 'before selective-policy cutover')
    reason = ladder.support_refusal(candidate, ctx, send_recheck=send_recheck)
    success = ('sourced desk review and exact ticket verification retained; no validated EV claim'
               if candidate.get('selectionMethod') == 'sourced-climb-review-v1' else
               'all legs retain conservative price and proven-segment support')
    return Decision(not reason, 'ladder_supported', reason or success)


FROZEN = tuple(dict.fromkeys(integrity.PICK_FIELDS + ('legs', 'riskUnits', 'parlayType', 'ladder', 'lane', 'selectionPolicy', 'stakingPolicy', 'selectionMethod', 'researchReview', 'family', 'propTicketFingerprint')))


def revision_frozen(candidate, ctx):
    """A revision adds fields; it never rewrites what was published."""
    original = ctx.first.get(candidate.get('id'))
    if original is None:
        return Decision(False, 'revision_frozen', f"{candidate.get('id')} was never published; a revision needs an original")
    for key in FROZEN:
        if key == 'publishedAt':
            continue
        before, after = original.get(key), candidate.get(key)
        if before is not None and after is not None and before != after:
            return Decision(False, 'revision_frozen', f'{key} changed from {before!r} to {after!r}; publish a new pick id instead')
    return Decision(True, 'revision_frozen', 'frozen fields unchanged')


# ------------------------------------------------------------------ running the rules

def reviewed_football_prop(candidate, ctx):
    import football_reviewed_props
    return football_reviewed_props.rule(candidate, ctx)


COMMON = (not_started, x_window, expiry_ok, fresh_quote, price_present, straight_price_pause, two_sided_straight, data_sanity,
          sources_https, not_duplicate, not_republished, cfb_jurisdiction, totals_policy, player_overlap,
          player_projection_sanity, qb_change_recent)
SHOP = (one_book, best_quote_by_ev)
RULES = {
    # Admission keeps honesty, price, role and capacity checks. The owner-plan
    # raw/fair tier is applied after sourced reasons are assembled in run.py.
    'modelLean': COMMON + SHOP + (learned_pause, card_cap, lean_nothing_against, qb_available),
    'propLean': COMMON + SHOP + (learned_pause, prop_market_not_trailing, prop_settled_role,
                                 prop_not_in_longshot, prop_injury_clear, card_cap, lean_nothing_against, stingy_over),
    'favorite': COMMON + SHOP + (learned_pause, prop_market_not_trailing, card_cap, lean_nothing_against, qb_available, prop_injury_clear,
                                 stingy_over),
    'researched': COMMON + SHOP + (learned_pause, prop_market_not_trailing, card_cap, lean_nothing_against, qb_available, prop_injury_clear,
                                   stingy_over),
    # Owner rulebook, Nov 29: a desk-reviewed prop keeps the honesty, price,
    # timing, card and the player's own injury holds. Model value, projection
    # sanity, teammate news and recent QB changes are context, not holds.
    'sourcedProp': tuple(rule for rule in COMMON if rule not in (player_projection_sanity, qb_change_recent))
                   + (one_book, learned_pause, prop_injury_clear, card_cap, reviewed_football_prop),
    'longshot': (not_started, x_window, expiry_ok, fresh_quote, price_present, sources_https, not_republished, cfb_jurisdiction, longshot_shape, longshot_exact_ticket, reviewed_prop_ticket, longshot_one_per_day, player_overlap, alternate_parlay_frequency),
    'ladder': (not_started, x_window, expiry_ok, fresh_quote, price_present, sources_https, not_republished, cfb_jurisdiction, ladder_one_rung, ladder_selective, ladder_supported, player_overlap),
    'revision': (revision_frozen,),
}


def evaluate(candidate, ctx, kind=None):
    """Every applicable rule's decision, in order. Nothing short-circuits, so a report can name every problem."""
    kind = kind or kind_of(candidate)
    rules = RULES[kind] + ((daily_exposure,) if kind != 'revision' else ())
    return [rule(candidate, ctx) for rule in rules]


def admit(candidate, ctx, kind=None):
    """(admitted, decisions). Admitted only when every rule passed."""
    decisions = evaluate(candidate, ctx, kind)
    return all(d.ok for d in decisions), decisions


def refusals(decisions):
    return [d for d in decisions if not d.ok]


# ------------------------------------------------------------------ loading the stores

class Stores:
    """Everything on disk the gates read, loaded once; context() slices it as of any instant."""

    def __init__(self, root=ROOT, records=None):
        self.root = Path(root)
        data = root / 'site' / 'data'
        self.slate = build_site.read(data / 'slate.json', {'games': []})
        self.reports = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((root / 'research').glob('*.json'))]
        self.context_file = build_site.read(data / 'research-context.json', {})
        self.scoreboard = build_site.read(data / 'scoreboard.json', {})
        self.odds = build_site.load_store('odds') if root == ROOT else {}
        self.prop_odds = build_site.load_store('prop-odds') if root == ROOT else {}
        self.snapshots = build_site.load_store('forecasts') if root == ROOT else {}
        self.records = records if records is not None else features.load()

    def as_of(self, now, flags=None):
        return context(now, self, flags)


def latest_before(rows, now):
    usable = [r for r in rows if when(r['retrievedAt']) <= now]
    return usable[-1] if usable else None


def injuries_by_team(context_file):
    out = {}
    for league in ('NFL', 'CFB'):
        block = ((context_file.get('leagues') or {}).get(league) or {}).get('teams') or {}
        for team, data in block.items():
            out[team_key(league, team)] = {str(p['id']): {key: p.get(key) for key in
                                                          ('status', 'position', 'name', 'injury', 'reportedAt', 'source')}
                                           for p in data.get('players', []) if p.get('id')}
    return out


def injury_health(context_file):
    """Whether each league's injury report read on its latest try, when it last did, and teams it could not fully read."""
    out = {}
    for league in ('NFL', 'CFB'):
        block = (context_file.get('leagues') or {}).get(league) or {}
        out[league] = {'status': block.get('status'), 'checkedAt': block.get('checkedAt'),
                       'unidentified': {str(team) for team, data in (block.get('teams') or {}).items()
                                        if data.get('unidentified')}}
    return out


def team_key(league, team):
    """A team as the desk keys it: ESPN numbers teams separately in each league (5 is Cleveland and UAB)."""
    return f"{league}-{team}"


def roster_facts(records, now):
    """appearances, established, names, player_team and starters from the box-score store as of now."""
    current = {}
    for game in records:
        current[game['league']] = max(current.get(game['league'], 0), game['season'])
    appearances, last_season, names, player_team = defaultdict(int), defaultdict(int), {}, {}
    latest_game, passers, history = {}, {}, defaultdict(list)
    for game in sorted(records, key=lambda g: g['kickoff']):
        if when(game['kickoff']) > now:
            continue
        season = current[game['league']]
        for player in game['players']:
            pid = str(player['id'])
            if player.get('name'):
                names[pid] = player['name']
            if player.get('team') is not None:
                player_team[pid] = str(player['team'])
            if game['season'] == season:
                appearances[pid] += 1
            elif game['season'] == season - 1 and player.get('team') is not None:
                last_season[(pid, str(player['team']))] += 1
        for side in ('home', 'away'):
            team = str(game[side]['id'])
            key = team_key(game['league'], team)       # ESPN reuses team numbers across the NFL and college
            throwers = [p for p in game['players'] if str(p.get('team')) == team and (p.get('att') or 0) > 0]
            if throwers:
                latest_game[key] = game['kickoff']
                passers[key] = str(max(throwers, key=lambda p: p.get('att') or 0)['id'])
                if game['season'] == season:
                    history[key].append(passers[key])
    established = {key for key, n in last_season.items() if n >= build_site.ESTABLISHED_GAMES}
    import starters as _starters
    usual = {key: _starters.usual(seen[-_starters.RECENT:]) for key, seen in history.items()}
    return appearances, established, names, player_team, {k: v for k, v in usual.items() if v}, dict(history)


def context(now, stores, flags=None):
    """The gates' view of the world as of `now`, from loaded stores."""
    games = {g['id']: g for g in stores.slate.get('games', []) if g.get('league') in ('NFL', 'CFB')}
    reports = [r for r in stores.reports if r.get('publishedAt') and when(r['publishedAt']) <= now]
    first, latest = build_site.first_publications(reports)
    appearances, established, names, player_team, starters, passers = roster_facts(stores.records, now)
    risk_external, risk_games = staking.external(stores.root, now) if staking.active(now) else ({}, {})
    return Context(now=now, games=games,
                   odds={g: r for g, rows in stores.odds.items() if (r := latest_before(rows, now))},
                   odds_history=stores.odds,
                   prop_odds={g: r for g, rows in stores.prop_odds.items() if (r := latest_before(rows, now))},
                   prop_odds_history=stores.prop_odds,
                   snapshots=stores.snapshots, injuries=injuries_by_team(stores.context_file),
                   injury_health=injury_health(stores.context_file),
                   scoreboard=stores.scoreboard, first=first, latest=latest, appearances=appearances,
                   established=established, names=names, player_team=player_team, starters=starters, passers=passers,
                   player_logs=features.player_logs(stores.records, before=now),
                   records=stores.records, root=stores.root, risk_external=risk_external, risk_games=risk_games,
                   flags=dict(FLAGS, **(flags or {})), policy=learning.load_policy(stores.root / 'data' / 'learning' / 'policy.json'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('candidate', help='JSON file holding one candidate pick (RESEARCH.md fields)')
    parser.add_argument('--now', help='evaluate as of this UTC instant instead of the clock')
    parser.add_argument('--league', help="the candidate's league when the file does not say", choices=('NFL', 'CFB'))
    args = parser.parse_args(argv)
    candidate = json.loads(Path(args.candidate).read_text(encoding='utf-8'))
    if args.league:
        candidate.setdefault('league', args.league)
    now = when(args.now) if args.now else datetime.now(timezone.utc)
    ctx = Stores().as_of(now)
    ok, decisions = admit(candidate, ctx)
    for decision in decisions:
        print(decision)
    print('ADMITTED' if ok else f'REFUSED on {len(refusals(decisions))} rule(s)')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
