"""Sourced discretionary Climb admission, separate from probability validation.

An operator review is evidence of a decision, not proof of positive EV. This
route accepts exact, visibly verified cross-game sportsbook tickets and keeps
the ordinary one-open-step, exposure, jurisdiction and delivery checks.
"""
import math
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import gates
import parlay
import pricing

METHOD = 'sourced-climb-review-v1'
EFFECTIVE = datetime(2026, 10, 31, 12, 10, tzinfo=timezone.utc)


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def https(value, book=None):
    try:
        parsed = urlparse(value)
        host = parsed.hostname or ''
        if parsed.scheme != 'https' or not host or parsed.username or parsed.password:
            return False
        domain = {'DraftKings': 'draftkings.com', 'FanDuel': 'fanduel.com'}.get(book)
        return not book or bool(domain and (host == domain or host.endswith('.' + domain)))
    except (TypeError, ValueError):
        return False


def refusal(ticket, ctx):
    """Recheck the immutable review at admission and every private release."""
    import ladder
    now = ctx.now
    if now < EFFECTIVE:
        return 'Sourced Climb review is not effective at this historical clock'
    review = ticket.get('researchReview')
    if not isinstance(review, dict) or review.get('method') != METHOD or review.get('reviewer') != 'kookn-desk':
        return 'Climb needs its explicit sourced desk review'
    try:
        at = gates.when(review.get('reviewedAt'))
        quote = gates.when(ticket.get('quotedAt'))
    except (TypeError, ValueError):
        return 'Climb review and quote clocks are required'
    if not timedelta(0) <= now-at <= timedelta(hours=2) or not quote <= at <= now or now-quote > timedelta(hours=2):
        return 'Climb review or exact ticket quote needs refresh'
    if review.get('ticketVerified') is not True or not https(review.get('ticketSource'), ticket.get('book')):
        return 'Climb needs a visibly verified combined sportsbook ticket'
    if not isinstance(review.get('receipt'), str) or not review['receipt'].strip():
        return 'Climb needs its saved ticket verification receipt'
    full = ladder.full_rollover(ticket)
    slow = full and ladder.low_slow(ladder.ticket_run(ticket))
    if full:
        if review.get('unboosted') is not True:
            return 'The full-rollover Climb needs an unboosted sportsbook price'
        shape = ladder.shape_refusal(ticket, now)
        if shape:
            return shape
    if any(ticket.get(key) is not None for key in ('chance', 'rawChance', 'fairOdds', 'expectedValue')):
        return 'Discretionary Climb cannot claim a validated probability or EV'
    legs = ticket.get('legs') or []
    if not full and len(legs) not in (2, 3):
        return 'Reviewed Climb needs two or three legs'
    product = 1.0
    ids = set()
    for leg in legs:
        if any(leg.get(key) is not None for key in ('chance', 'rawChance', 'fairOdds', 'expectedValue')):
            return 'Discretionary Climb legs cannot claim a validated probability or EV'
        game = ctx.games.get(leg.get('gameId')) or {}
        if not game or game.get('league') not in ('NFL', 'CFB') or game.get('state') != 'pre':
            return 'Reviewed Climb needs an eligible upcoming football game'
        try:
            kickoff = gates.when(game.get('kickoff'))
        except (TypeError, ValueError):
            return 'Climb game kickoff is missing'
        if kickoff <= now+timedelta(minutes=15) or gates.eastern_date(kickoff) != gates.eastern_date(now):
            return 'Climb needs current-day games with a real pregame release window'
        if leg['gameId'] in ids:
            return 'Reviewed Climb uses one leg per game'
        ids.add(leg['gameId'])
        price, line = leg.get('odds'), leg.get('line')
        if not number(price) or not -900 <= price <= -180 or int(price) != price:
            return 'Climb leg needs an exact supported American price'
        # Low & Slow (owner, Dec 11) also takes the main line; every other Climb needs a real alternate.
        if leg.get('book') != ticket.get('book') or (leg.get('alternate') is not True and not slow):
            return 'Climb legs must be real alternates at the same book'
        market = leg.get('marketType')
        side = leg.get('direction')
        if market not in ('spread', 'total') or side not in (('home', 'away') if market == 'spread' else ('over', 'under')):
            return 'Reviewed Climb currently supports full-game spreads and totals'
        if not number(line) or not float(line*2).is_integer() or int(line*2) % 2 == 0:
            return 'Reviewed game alternates need half-point lines'
        def team(which):
            row = game.get(which) or {}
            return row.get('school') or row.get('short') or row.get('name')
        title = (f'{team(side)} {pricing.signed(float(line))}' if market == 'spread' else
                 f'{team("away")} at {team("home")} {side} {pricing.fmt(float(line))}')
        if leg.get('title') != title or leg.get('kickoff') != game.get('kickoff'):
            return f'Climb display must match the exact game, side, line and kickoff: {title}'
        main = leg.get('mainLine')
        if slow and leg.get('alternate') is not True:
            if not number(main) or line != main:
                return 'A Low & Slow main-line leg must be the observed main line'
        elif not number(main) or not (line < main if market == 'total' and side == 'over' else line > main):
            return 'Reviewed Climb needs a genuinely cushioned alternate versus the observed main line'
        if leg.get('marketWindow') != 'Full game' or not https(leg.get('source'), ticket.get('book')):
            return 'Climb leg needs its exact full-game sportsbook source'
        try:
            observed = gates.when(leg.get('observedAt'))
        except (TypeError, ValueError):
            return 'Climb leg quote clock is missing'
        if not quote <= observed <= at:
            return 'Climb leg quote does not match its ticket verification window'
        case = leg.get('researchCase') or {}
        if any(not isinstance(case.get(key), str) or not case[key].strip() for key in ('why', 'risk', 'availability')):
            return 'Each Climb leg needs reasoning, countercase and current availability review'
        evidence = case.get('sources')
        if not isinstance(evidence, list) or not evidence:
            return 'Each Climb leg needs sourced matchup evidence'
        for fact in evidence:
            if not isinstance(fact, dict) or not https(fact.get('url')) or not fact.get('fact'):
                return 'Climb matchup evidence needs an HTTPS source and factual summary'
            try:
                checked = gates.when(fact.get('checkedAt'))
            except (TypeError, ValueError):
                return 'Climb evidence check clock is missing'
            if not at-timedelta(hours=24) <= checked <= at:
                return 'Climb evidence must be checked before the decision and within one day'
        product *= parlay.decimal(price)
    if ids != set(ticket.get('gameIds') or []):
        return 'Reviewed Climb games do not match its legs'
    odds = ticket.get('odds')
    # The visibly quoted ticket is authoritative. Books may round/reprice a
    # cross-game combo slightly; reject material mismatches, not that rounding.
    low, high = ladder.rollover_target(ladder.ticket_run(ticket)) if full else ladder.TARGET
    if (not number(odds) or not low <= odds <= high or int(odds) != odds
            or (full and len(legs) == 1 and odds != legs[0]['odds'])
            or abs(parlay.decimal(odds)-product) > .03):
        return 'Exact combined Climb price must match its same-book legs and target band'
    return None


def candidate(ctx, games, now, spec):
    import ladder
    where = ladder.state(*ladder.with_nba(ctx), now)
    if where['open']:
        return None, 'An existing Climb is still open'
    held = (ladder.reviewed_day_refusal(ctx) if ladder.reviewed_daily(spec, now) or ladder.low_slow(where['run'])
            else ladder.weekly_refusal(ctx, now))
    if held:
        return None, held
    ticket = dict(spec, selectionMethod=METHOD, fullRollover=where['fullRollover'], climbRun=where['run'])
    ticket.pop('ladder', None)
    legs = ticket.get('legs')
    if not isinstance(legs, list) or any(not isinstance(leg, dict) for leg in legs):
        return None, 'Reviewed Climb needs valid leg rows'
    ticket['gameIds'] = [leg.get('gameId') for leg in legs]
    held = refusal(ticket, ctx)
    if held:
        return None, held
    try:
        # Validate the optional owner-directed split before the ticket can pass
        # any admission or queue boundary.  ticket_pick stores it on the new
        # rung; it never mutates prior ladder history.
        ladder.prospective_stake(where, ticket)
    except ValueError as error:
        return None, str(error)
    ticket.update(odds=int(ticket['odds']), firstKickoff=min(games[g]['kickoff'] for g in ticket['gameIds']),
                  decimal=parlay.decimal(ticket['odds']), quoteType='sportsbook', priceEstimated=False,
                  sources=sorted({ticket['researchReview']['ticketSource']} |
                      {fact['url'] for leg in ticket['legs'] for fact in leg['researchCase']['sources']}))
    pick = ladder.ticket_pick(ticket, games[ticket['gameIds'][0]]['league'], where, now, games)
    pick.update(selectionMethod=METHOD, researchReview=ticket['researchReview'],
                expiresAt=gates.stamp(min(gates.when(ticket['quotedAt'])+timedelta(hours=2),
                                          gates.when(ticket['firstKickoff'])-timedelta(minutes=15))),
                edge='Desk-researched alternate ticket. No validated win probability or positive-EV claim.',
                why=[leg['researchCase']['why'] for leg in ticket['legs']],
                risks=[leg['researchCase']['risk'] for leg in ticket['legs']])
    return pick, None


def public_pick(pick, conf):
    """Retain the reviewed proof privately and export only the posted ticket."""
    review = pick['researchReview']
    private = {'researchReview': review, 'legs': pick['legs']}
    folder = Path(conf) / 'climb-reviews'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{pick['id']}.json"
    if target.is_file():
        if json.loads(target.read_text(encoding='utf-8')) != private:
            raise ValueError('Saved Climb review differs from the release candidate')
    else:
        # The release worker holds the desk lock. Replace only after a complete write.
        temp = target.with_suffix('.tmp')
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            json.dump(private, out, ensure_ascii=False)
        temp.replace(target)
    cleaned = {key: value for key, value in pick.items()
               if key not in ('researchReview', 'dossier')}
    cleaned['sources'] = sorted({fact['url'] for leg in pick['legs'] for fact in leg['researchCase']['sources']})
    terms = {'id', 'title', 'gameId', 'kickoff', 'marketType', 'marketWindow', 'direction',
             'line', 'odds', 'book', 'alternate', 'reason'}
    cleaned['legs'] = [{key: value for key, value in leg.items() if key in terms}
                       for leg in pick['legs']]
    return cleaned


def enqueue(spec, ctx, now, conf):
    """Queue one reviewed ticket without recapturing or rebuilding the board.

    Caller holds the ordinary writer lock. Public delivery still belongs to
    release_private, including its exact report, news, caption and risk checks.
    """
    from pathlib import Path
    import dossier
    import ladder
    import release_queue
    import run
    import x_post
    release_queue.reopen_expired(conf, now)
    release_queue.merge_context(ctx, conf)
    pick, held = ladder.manual_candidate(ctx, ctx.games, now, spec)
    if held:
        return None, held
    run.write_prose(pick, ctx, [])
    league = ctx.games[pick['gameIds'][0]]['league']
    ok, decisions = gates.admit(dict(pick, league=league), ctx)
    if not ok:
        return None, '; '.join(d.reason for d in decisions if not d.ok)
    pick['jurisdictionVerified'] = any(d.rule == 'cfb_jurisdiction' and
        (d.data or {}).get('jurisdictionVerified') for d in decisions)
    pick['dossier'] = dossier.ticket(pick, now)
    folder = Path(conf)/'x-drafts'
    folder.mkdir(parents=True, exist_ok=True)
    first = dict(ctx.first)
    first[pick['id']] = dict(pick, league=league, publishedAt=gates.stamp(now), kind='parlays')
    x_post.do_draft(pick['id'], now, first, ctx.latest, ctx.games, out=folder)
    # The renderer selects prospective social presentation by publication time.
    # This render-only clock is not the eventual public publication timestamp.
    art_pick = dict(pick, publishedAt=gates.stamp(now))
    target = folder/f"{pick['id']}.png"
    # An expired, never-public attempt may have left old-price art at this ID.
    # A renderer outage must not pair that old image with a new checked quote.
    target.unlink(missing_ok=True)
    try:
        run.render_private_play_card(pick['id'], art_pick, ctx.games[pick['gameIds'][0]],
                                    ctx.games, ctx, now, target)
    except (OSError, RuntimeError, run.ReleaseArtifactError) as error:
        run.log(f'Reviewed Climb card awaits normal artifact recovery ({type(error).__name__})')
    rows = [(league, 'parlays', pick)]
    added = release_queue.enqueue(conf, rows, {}, [], folder, now, games=ctx.games)
    if not added:
        return None, 'Reviewed ticket was already queued; no duplicate admission'
    ladder.record_shadow(ctx, now, ticket=pick)
    return pick, None


def main():
    import argparse
    import json
    from pathlib import Path
    import run
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--spec', required=True, help='exact sourced sportsbook ticket JSON')
    parser.add_argument('--queue', action='store_true', help='reserve private admission through ordinary gates; never place a wager')
    args = parser.parse_args()
    spec = json.loads(Path(args.spec).read_text())
    if not args.queue:
        now = datetime.now(timezone.utc)
        ctx = gates.Stores().as_of(now)
        pick, held = candidate(ctx, ctx.games, now, spec)
    else:
        with run.Lock(run.CONF/'run.lock', wait=run.RUN_LOCK_WAIT):
            run.sync()
            now = datetime.now(timezone.utc)
            ctx = gates.Stores().as_of(now)
            pick, held = enqueue(spec, ctx, now, run.CONF)
    print(json.dumps(dict(state='held' if held else 'admitted-private' if args.queue else 'reviewed-preview',
                          id=pick.get('id') if pick else None, reason=held)))
    return 1 if held else 0


if __name__ == '__main__':
    raise SystemExit(main())
