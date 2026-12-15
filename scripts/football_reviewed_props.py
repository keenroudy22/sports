"""Desk-reviewed NFL/CFB player prop straights under the owner's Nov 29 rulebook.

The desk ranks the slate and chooses the play; the model projection is context,
not a gate. This route keeps the owner's hard holds only: the player's own
injury status, a current exact two-sided price at the named book, game timing,
card conflicts and repeated players. The ordinary release worker rechecks them.
It never places a wager and never presents a model probability as the reason.

Usage (through the standard wrapper, from the production checkout):
    scripts/football_reviewed_props.py --spec PATH            # preview, no writes
    scripts/football_reviewed_props.py --spec PATH --queue    # admit to the private release queue

Spec JSON: gameId, athleteId, player, market, line, direction, book, optional
odds, position and chef (true for the day's 2u Chef's Pick), and review {reviewer: "kookn-desk", reviewedAt, why, risk,
role, sources: [{kind, url, fact, checkedAt}]}.
"""
import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import gates
import public_copy

METHOD = 'sourced-football-prop-v1'
EFFECTIVE = datetime(2026, 11, 29, 19, 0, tzinfo=timezone.utc)
LEAGUES = ('NFL', 'CFB')
BOOKS = ('DraftKings', 'FanDuel')
MARKETS = ('rec', 'recYds', 'rushYds', 'car', 'passYds', 'att', 'cmp')
REVIEW_AGE = timedelta(hours=2)
# A reviewed play keeps its captured number for two hours from that capture's own read (gates.expiry_ok), so a
# capture older than that is no longer a current price (audit Dec 14: stale reads were stamped as fresh).
QUOTE_HOLD = timedelta(hours=2)
SOURCE_AGE = timedelta(hours=48)
RELEASE_MARGIN = timedelta(minutes=15)
MIN_TEXT = 20
# The desk's own review, or the deadline backstop's automated, fact-only review.
REVIEWERS = ('kookn-desk', 'kookn-backstop')


def https(url):
    try:
        parts = urlsplit(url)
        return parts.scheme == 'https' and bool(parts.hostname) and not parts.username and not parts.password
    except (TypeError, ValueError):
        return False


def text(value):
    return isinstance(value, str) and len(value.strip()) >= MIN_TEXT


def review_refusal(review, now, *, published=None):
    """The desk's explicit review. Initial admission needs it fresh; a delayed send keeps the original."""
    if not isinstance(review, dict) or review.get('method') != METHOD or review.get('reviewer') not in REVIEWERS:
        return 'Reviewed football prop needs the explicit desk review'
    if review.get('reviewer') == 'kookn-backstop' and review.get('automated') is not True:
        return 'Backstop reviews must be marked automated'
    try:
        reviewed = gates.when(review.get('reviewedAt'))
    except (TypeError, ValueError):
        return 'Desk review clock is missing'
    if published is None:
        if not timedelta(0) <= now - reviewed <= REVIEW_AGE:
            return 'Desk review is older than two hours; review it again'
    elif reviewed > gates.when(published):
        return 'Desk review must precede the original publication'
    for field in ('why', 'risk', 'role'):
        if not text(review.get(field)):
            return 'Desk review needs a specific reason, countercase and current role'
    sources = review.get('sources')
    if not isinstance(sources, list) or not sources:
        return 'Desk review needs at least one sourced fact'
    for fact in sources:
        if not isinstance(fact, dict) or not https(fact.get('url')) or not text(fact.get('fact')):
            return 'Every reviewed fact needs an HTTPS source and a specific summary'
        try:
            checked = gates.when(fact.get('checkedAt'))
        except (TypeError, ValueError):
            return 'Every reviewed fact needs its check time'
        if not timedelta(0) <= reviewed - checked <= SOURCE_AGE:
            return 'Reviewed facts must be checked within two days before the review'
    return None


def refusal(pick, ctx, now=None, *, send_recheck=False):
    """The owner's hard holds that this route adds to the shared gates; None when clear."""
    now = now or ctx.now
    if now < EFFECTIVE or pick.get('selectionMethod') != METHOD:
        return 'Reviewed football prop route is not effective'
    if pick.get('legs') or pick.get('parlayType'):
        return 'Reviewed football props are straights only'
    game = ctx.games.get((pick.get('gameIds') or [None])[0]) or {}
    if game.get('league') not in LEAGUES or len(pick.get('gameIds') or []) != 1:
        return 'Reviewed football props need one NFL or CFB game'
    if not pick.get('athleteId') or pick.get('market') not in MARKETS:
        return 'Reviewed football props support full-game receptions, yards, carries and passing'
    if pick.get('book') not in BOOKS or gates.side_of(pick) not in ('over', 'under'):
        return 'Reviewed football props need a DraftKings or FanDuel over or under'
    try:
        kickoff = gates.when(game.get('kickoff'))
    except (TypeError, ValueError):
        return 'Game kickoff is missing'
    if game.get('state') not in (None, 'pre') or kickoff <= now + RELEASE_MARGIN:
        return 'The release window for this game has closed'
    if not send_recheck and gates.eastern_date(kickoff) != gates.eastern_date(now):
        return 'Reviewed football props are admitted on game day'
    if not send_recheck:
        held = stingy_refusal(pick, game, ctx, now)
        if held:
            return held
    review = pick.get('sourceReview')
    held = review_refusal(review, now, published=pick.get('publishedAt') if send_recheck else None)
    if held:
        return held
    if pick.get('why') != review['why'] or pick.get('risk') != review['risk']:
        return 'The public reason and countercase must be the reviewed words'
    import social_style
    if social_style.issues(review['why']):
        return 'Reviewed reason fails the current caption policy'
    reviewed = gates.when(review['reviewedAt'])
    if not send_recheck and review.get('automated') is not True:
        import nba_reviewed_props
        import play_case
        if reviewed >= play_case.FROM:          # the NBA command's standard for a reason
            held = nba_reviewed_props.reason_side_refusal(pick, review) or nba_reviewed_props.thin_reason_refusal(pick, review)
            if held:
                return held
        return play_case.refusal(pick, review, reviewed)
    return None


def stingy_refusal(pick, game, ctx, now):
    """Rulebook: no over into a defense pick_check ranks among the 8 stingiest for that stat.

    Unders pass. An unknown team or ranking does not block (pick_check prints the ranking for the desk).
    """
    if gates.side_of(pick) != 'over':
        return None
    import pick_check
    team = (getattr(ctx, 'player_team', {}) or {}).get(str(pick.get('athleteId') or ''))
    opponent = pick_check.opponent_of(game, team)
    if not opponent:
        return None
    return pick_check.stingy_over_refusal(game.get('league'), opponent, pick.get('market'), 'over', now,
                                          root=getattr(ctx, 'root', None) or pick_check.ROOT)


def rule(candidate, ctx):
    """Shared-gate wrapper so admission and release name the same refusal."""
    held = refusal(candidate, ctx)
    return gates.Decision(held is None, 'reviewed_football_prop', held or 'desk review and hard holds clear')


def _price_at(candidate, ctx, now, book):
    """Price only the named book, so the desk's chosen number is the one admitted."""
    import role_sanity
    import run
    game_id = candidate['gameIds'][0]
    original = ctx.prop_odds.get(game_id)
    if not original:
        return None
    record = copy.deepcopy(original)
    record['books'] = {key: value for key, value in (record.get('books') or {}).items()
                       if role_sanity.book_key(value.get('title') or key) == role_sanity.book_key(book)}
    ctx.prop_odds[game_id] = record
    try:
        return run.price(candidate, ctx, now)
    finally:
        ctx.prop_odds[game_id] = original


def shop_refusal(candidate, ctx, name):
    """A clearly better captured number for this play at the other book, named (owner, Dec 1).

    Compares DraftKings and FanDuel main lines and their listed alternates for the same player,
    stat and side with line_shop. None when the chosen number is the best or cannot be compared.
    """
    import build_site
    import line_shop
    import role_sanity
    record = ctx.prop_odds.get(candidate['gameIds'][0]) or {}
    side, want = candidate['direction'], build_site.person(name)
    offers, chosen = [], None
    for key, entry in (record.get('books') or {}).items():
        book = next((b for b in BOOKS if role_sanity.book_key(b) == role_sanity.book_key(entry.get('title') or key)), None)
        players = ((entry.get('markets') or {}).get(candidate['market']) or {}) if book else {}
        quote = next((q for who, q in players.items() if build_site.person(who) == want), None)
        if not quote:
            continue
        for rung in [quote, *(quote.get('alternates') or [])]:
            price = rung.get(side)
            if (type(rung.get('line')) not in (int, float) or type(price) not in (int, float)
                    or not -400 <= price <= 400 or role_sanity.price_suspect(price, None)):
                continue
            row = dict(book=book, line=rung['line'], over=rung.get('over'), under=rung.get('under'))
            offers.append(row)
            if book == candidate.get('book') and row['line'] == candidate.get('line') and price == candidate.get('odds'):
                chosen = chosen or row
    beat = line_shop.better(chosen, offers, side) if chosen else None
    if not beat:
        return None
    return (f"{line_shop.describe(beat, side)} beats {line_shop.describe(chosen, side)}. "
            f'Use book "{beat["book"]}" and line {beat["line"]:g} (rewrite the reason for that number), or pick another play')


def _position(athlete, spec, records=()):
    import line_payload
    import build_site
    try:
        rows = line_payload.load(build_site.OUT / 'lines.json', strict=False)
    except (OSError, TypeError, ValueError, AttributeError):
        rows = []
    found = next((row.get('position') for row in rows
                  if str(row.get('athleteId')) == athlete and row.get('position')), None)
    if not found:
        # The latest official box score that lists the player.
        for game in sorted(records or (), key=lambda g: g.get('kickoff') or '', reverse=True):
            player = next((p for p in game.get('players') or [] if str(p.get('id')) == athlete), None)
            if player and player.get('pos'):
                found = player['pos']
                break
    return found or spec.get('position')


def build(spec, ctx, now, records, context_file):
    """(candidate, None) when every route and shared gate clears, else (None, reason)."""
    import dossier
    import run
    game = ctx.games.get(spec.get('gameId')) or {}
    if game.get('league') not in LEAGUES:
        return None, 'Unknown NFL or CFB game'
    athlete = str(spec.get('athleteId') or '')
    name = ctx.names.get(athlete)
    if not name or (spec.get('player') and spec['player'] != name):
        return None, f'Player identity does not match the current roster ({name or "unknown"})'
    if spec.get('market') not in MARKETS or spec.get('direction') not in ('over', 'under') \
            or spec.get('book') not in BOOKS:
        return None, 'Unsupported market, side or book'
    position = _position(athlete, spec, records)
    if not position:
        return None, 'Player position is unknown; add position to the spec'
    review = dict(spec.get('review') or {}, method=METHOD)
    wording = public_copy.review_issue(review)
    if wording:
        return None, wording
    candidate = {'status': 'active', 'favorite': False, 'modelLean': True, 'position': position,
                 'athleteId': athlete, 'market': spec['market'], 'line': float(spec['line']),
                 'direction': spec['direction'], 'gameIds': [game['id']], '_league': game['league'],
                 '_player': name, '_row': {'id': f"reviewed-{game['id']}-{athlete}-{spec['market']}"}}
    if not _price_at(candidate, ctx, now, spec['book']):
        return None, f"No current two-sided {spec['book']} price for this line; re-rank at the current number"
    try:
        read = gates.when(candidate.get('quotedAt'))
    except (TypeError, ValueError):
        return None, 'The stored price has no capture time'
    if not timedelta(minutes=-1) <= now - read <= QUOTE_HOLD:
        return None, (f"The stored {spec['book']} price was read at {gates.stamp(read)}, more than two hours ago; "
                      'wait for the next capture and re-rank at that number')
    if candidate.get('book') != spec['book'] or candidate.get('line') != float(spec['line']):
        return None, (f"Current {spec['book']} number is {candidate.get('line')}, not {spec['line']}; "
                      're-rank at the current number')
    if spec.get('odds') is not None and int(spec['odds']) != candidate.get('odds'):
        return None, f"Price moved from {int(spec['odds']):+d} to {candidate.get('odds'):+d}; re-rank at the new price"
    shopped = shop_refusal(candidate, ctx, name)
    if shopped:
        return None, shopped
    import line_shop
    paused = line_shop.plus_money_refusal(candidate.get('odds'))
    if paused:
        return None, paused
    # run.price ends the quote at the next desk run; a reviewed play keeps its
    # number for two hours or until 15 minutes before kickoff.
    kickoff = gates.when(game['kickoff'])
    candidate['expiresAt'] = gates.stamp(min(gates.when(candidate['quotedAt']) + timedelta(hours=2),
                                             kickoff - RELEASE_MARGIN))
    candidate['_team'] = ctx.player_team.get(athlete)
    candidate['_evidence'] = run.evidence(candidate, ctx, context_file)
    candidate['_research'] = [{'id': f'reviewed-{index}', 'kind': fact.get('kind') or 'stats',
                               'direction': fact.get('direction') or 'for', 'claim': fact['fact'],
                               'entities': [name], 'source': fact['url'], 'retrievedAt': fact['checkedAt'],
                               'verified': True, 'origin': 'desk review'}
                              for index, fact in enumerate(review.get('sources') or [])
                              if isinstance(fact, dict) and fact.get('url') and fact.get('fact')]
    candidate.update(selectionMethod=METHOD, sourceReview=review, lane='best_bet', riskUnits=1)
    if spec.get('chef') is True:
        # Owner, Nov 29: the day's Chef's Pick is 2u and named before it can post.
        import daily_potd
        if gates.eastern_date(gates.when(game['kickoff'])).isoformat() in daily_potd.entries(ctx.root):
            return None, "Today already has its Chef's Pick"
        candidate['dailyChef'] = True
    run.write_prose(candidate, ctx, records)
    candidate['sources'] = list(dict.fromkeys([*(candidate.get('sources') or []),
                                               *(fact['source'] for fact in candidate['_research'])]))
    gates.staking.apply(candidate, now)
    candidate['dossier'] = dossier.build(candidate, game, ctx, records, now,
                                         captures=[ctx.prop_odds.get(game['id'])] if ctx.prop_odds.get(game['id']) else (),
                                         headline_reason=review.get('why'))
    held = refusal(dict(candidate, league=game['league']), ctx, now)
    if held:
        return None, held
    import passed_today
    import stored_ticket
    held = (passed_today.refusal(candidate, now) or stored_ticket.overlap_refusal(candidate, ctx)
            or stored_ticket.santa_refusal(candidate))
    if held:
        return None, held
    ok, decisions = gates.admit(dict(candidate, league=game['league']), ctx)
    if not ok:
        return None, '; '.join(f'{d.rule}: {d.reason}' for d in decisions if not d.ok)
    candidate['jurisdictionVerified'] = any(d.rule == 'cfb_jurisdiction' and (d.data or {}).get('jurisdictionVerified')
                                            for d in decisions)
    return candidate, None


def enqueue(candidate, ctx, now, conf):
    """Draft, render and reserve through the ordinary private release queue."""
    import release_queue
    import run
    import x_post
    league = ctx.games[candidate['gameIds'][0]]['league']
    folder = Path(conf) / 'x-drafts'
    folder.mkdir(parents=True, exist_ok=True)
    reason = candidate['sourceReview']['why']
    first = dict(ctx.first, **{candidate['id']: dict(candidate, league=league, publishedAt=gates.stamp(now))})
    caption, pick, _ = x_post.do_draft(candidate['id'], now, first, ctx.latest, ctx.games, out=folder, reason=reason)
    held = x_post.guard(caption, pick, x_post.reason_in(caption), now=now)
    if held:
        return None, f'caption guard: {held}'
    if candidate['sourceReview'].get('automated') is not True and reason not in caption:
        return None, (f'The post has no room for this reason ({len(reason)} characters), so it would say something else. '
                      'Shorten "why" and put the rest in "case"')
    target = folder / f"{candidate['id']}.png"
    try:
        run.render_private_play_card(candidate['id'], pick, ctx.games[candidate['gameIds'][0]], ctx.games,
                                     ctx, now, target)
    except (OSError, RuntimeError, run.ReleaseArtifactError) as error:
        run.log(f'Reviewed football prop card awaits normal artifact recovery ({type(error).__name__})')
    decision = run.decision_record(candidate, league, 'published', [], None, now, ctx)
    added = release_queue.enqueue(conf, [(league, 'props', candidate)], {candidate['id']: reason}, [decision],
                                  folder, now, games=ctx.games)
    if not added:
        return None, 'Already queued or public; no duplicate admission'
    if candidate.get('dailyChef'):
        name_chef(candidate, ctx, now, conf)
    return candidate, None


def name_chef(candidate, ctx, now, conf):
    """Reserve the Chef's Pick label before the first send and have its card and caption redrawn."""
    import daily_potd
    import release_queue
    import run
    game = ctx.games[candidate['gameIds'][0]]
    daily_potd.reserve_play(dict(candidate, kickoff=game['kickoff']), ctx.root, now)
    key = candidate['id']
    release_queue.update(conf, key, caption=None, card=str(release_queue.cards(conf) / (key + '-potd.png')))
    target = 'data/daily-chef-designations.json'
    if run.git('status', '--porcelain', '--', target, cwd=ctx.root).stdout.strip():
        run.git('add', '--', target, cwd=ctx.root)
        run.git('commit', '--only', '-m', "Name the day's Chef's Pick before its first send", '--', target, cwd=ctx.root)
        run.push_with_retry(cwd=ctx.root)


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
        records = run.features.load()
        stores = gates.Stores(records=records)
        ctx = stores.as_of(now)
        release_queue.merge_context(ctx, run.CONF)
        pick, held = build(spec, ctx, now, records, stores.context_file)
        if pick:
            import daily_checklist
            held = daily_checklist.cap_refusal(pick, now)
            pick = None if held else pick
        if pick and args.queue:
            pick, held = enqueue(pick, ctx, now, run.CONF)
        return pick, held

    if args.queue:
        with run.Lock(run.CONF / 'run.lock', wait=run.RUN_LOCK_WAIT):
            run.sync()
            pick, held = attempt()
    else:
        pick, held = attempt()
    print(json.dumps({'state': 'held' if held else 'admitted-private' if args.queue else 'reviewed-preview',
                      'id': pick.get('id') if pick else None,
                      'terms': ({key: pick.get(key) for key in ('title', 'book', 'line', 'odds', 'riskUnits')}
                                if pick else None),
                      'reason': held}))
    return 1 if held else 0


if __name__ == '__main__':
    raise SystemExit(main())
