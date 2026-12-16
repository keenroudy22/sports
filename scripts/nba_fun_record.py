"""Append-only record of delivered, reviewed NBA tickets. A stored-price one may mix in NFL and CFB legs (owner, Dec 3)."""
import re
from pathlib import Path

import boxscores
import gates
import pricing
import prop_ticket_release as release
import prop_ticket_review as review

PATH = Path('data/nba-fun/tickets.jsonl')
ORIGINAL_FIELDS = ('id', 'league', 'kind', 'family', 'title', 'selectionMethod',
                   'parlayType', 'parlayStyle', 'book', 'odds', 'riskUnits',
                   'gameIds', 'firstKickoff', 'quotedAt', 'expiresAt',
                   'propTicketFingerprint', 'publishedAt')
RESULT_FIELDS = ('result', 'actual', 'settledAt', 'resultSource', 'units',
                 'settledOdds', 'settlementLegResults', 'settlementLegActuals',
                 'settlementBasis', 'settlementReason', 'settlementReviewSources',
                 'injuryPlayers')


def delivery(ticket, posts, now):
    """Require an actual pregame send, even if a later X attempt was cancelled."""
    start = gates.when(ticket['firstKickoff'])
    quote = gates.when(ticket['quotedAt'])
    discord_at, x_at, url = None, None, None
    for post in posts:
        if post.get('id') != ticket['id'] or post.get('kind') != 'buffer:play':
            continue
        mirror = post.get('discord') or {}
        if (mirror.get('state') == 'sent' and mirror.get('sentAt')
                and re.fullmatch(r'\d{15,22}', str(mirror.get('messageId') or ''))
                and mirror.get('attachmentState') == 'attached' and mirror.get('attachmentReceipt')):
            at = gates.when(mirror['sentAt'])
            if quote <= at < start and at <= now and (discord_at is None or at < discord_at):
                discord_at = at
        link = post.get('link') or ''
        match = re.fullmatch(r'https://(?:x|twitter)\.com/(?:keenkooks|1753110091912413184)/status/(\d{15,22})/?', link)
        if (post.get('sentAt') and match and match[1] == str(post.get('tweetId'))
                and not post.get('cancelledAt') and not post.get('deletedAt')):
            at = gates.when(post['sentAt'])
            if quote <= at < start and at <= now and (x_at is None or at < x_at):
                x_at, url = at, link
    if discord_at or x_at:
        return {'discordAt': gates.stamp(discord_at) if discord_at else None,
                'xAt': gates.stamp(x_at) if x_at else None, 'originalX': url}
    return None


def rows(root, now):
    """Project original and latest as-of result without rewriting the original."""
    import nba_pick_policy
    originals, grades = {}, {}
    for entry in boxscores.read_store(Path(root) / PATH):
        key = entry['id']
        if key in nba_pick_policy.OWNER_WITHDRAWN:
            continue                  # the owner removed it from the record; the ledger row stays
        if entry['type'] == 'publish':
            if key in originals:
                raise ValueError(f'Duplicate NBA fun ticket: {key}')
            originals[key] = entry
        elif entry['type'] == 'settle' and key in originals:
            at = gates.when(entry['settledAt'])
            if at <= now and (key not in grades or at > gates.when(grades[key]['settledAt'])):
                grades[key] = entry
        else:
            raise ValueError(f'NBA fun revision without an original: {key}')
    return {key: {**{k: v for k, v in row.items() if k != 'type'},
                  **{k: v for k, v in grades.get(key, {}).items() if k not in ('id', 'type')},
                  'status': 'settled' if key in grades else 'active', 'kickoff': row['firstKickoff']}
            for key, row in originals.items() if gates.when(row['publishedAt']) <= now}


def public_rows(root, posts, now):
    import receipts
    result = []
    for ticket in rows(root, now).values():
        sent = delivery(ticket, posts, now)
        if not sent:
            continue
        kickoff = gates.when(ticket['kickoff']).astimezone(gates.EASTERN)
        card_key = ticket['id']
        if ticket.get('result'):
            card_key = (receipts.ladder_result_card_key(ticket['id'], ticket.get('correctedAt')) if ticket.get('parlayType') == 'ladder'
                        else receipts.result_card_key(ticket))
        result.append(dict(ticket, delivery=sent, posted=True,
                           gameId=ticket['gameIds'][0],
                           season=kickoff.year + (kickoff.month >= 10), seasonType=2,
                           card='data/cards/' + card_key + '.png'))
    return result


def risk_rows(root, posts, now):
    """Keep original exposure until every delivered copy of an owner cancellation is gone."""
    cancelled, sent = set(), set()
    for post in posts:
        if post.get('kind') != 'buffer:play':
            continue
        key = post.get('id')
        mirror = post.get('discord') or {}
        if post.get('sentAt') or mirror.get('state') == 'sent':
            sent.add(key)
        if (post.get('doNotRepost') is True and post.get('cancelledAt')
                and mirror.get('state') == 'deleted' and mirror.get('deletedAt')
                and max(gates.when(post['cancelledAt']), gates.when(mirror['deletedAt'])) <= now):
            cancelled.add(key)
    return {key: row for key, row in rows(root, now).items()
            if row.get('result') or key not in cancelled or key in sent}


STORED = 'stored-price-ticket-v1'
GAME_LINES = ('moneyline', 'spread')
GAME_LEG_FIELDS = ('gameId', 'team', 'marketType', 'market', 'direction', 'line',
                   'period', 'book', 'odds', 'alternate', 'kickoff')


def team_leg(leg):
    """Is this ticket leg a side or a moneyline, not a player?"""
    return leg.get('marketType') in GAME_LINES and not leg.get('athleteId')


def football_leg(leg, ticket):
    """Is this an NFL or CFB leg, which grades from the football desk's finals and stats?"""
    return pricing.leg_league(leg, ticket) in ('NFL', 'CFB')


def public_leg(leg):
    fields = GAME_LEG_FIELDS if team_leg(leg) else release.PUBLIC_LEG_FIELDS
    return {key: leg[key] for key in (*fields, 'id', 'title')}


def grade_team(leg, final):
    """(result, the team's winning margin) from the official final, or (None, None)."""
    teams = (final or {}).get('teams') or {}
    mine = teams.get(str(leg['team'])) or {}
    other = next((row for key, row in teams.items() if key != str(leg['team'])), None) or {}
    scores = [mine.get('score'), other.get('score')]
    if (len(teams) != 2 or any(type(score) is not int or score <= 0 for score in scores) or scores[0] == scores[1]
            or mine.get('home') is not (leg['direction'] == 'home')):
        return None, None
    margin = scores[0] - scores[1]
    cover = margin + (float(leg['line']) if leg['marketType'] == 'spread' else 0)
    return ('win' if cover > 0 else 'push' if cover == 0 else 'loss'), margin


def original_row(pick):
    """Validate and project the exact public fields before an external send."""
    stored = pick.get('selectionMethod') == STORED
    climb = stored and pick.get('parlayType') == 'ladder'
    if climb:
        import ladder
        info = pick.get('ladder') or {}
        if (not info.get('fullRollover') or ladder.shape_refusal(pick, gates.when(pick['publishedAt']))
                or not info.get('stake') or info.get('payout') != ladder.payout(info['stake'], pick['odds'], True)):
            raise ValueError('Stored NBA course requires its original Climb terms')
    if (pick.get('league') != 'NBA' or pick.get('family') != 'NBA-alts'
            or pick.get('selectionMethod') not in (release.METHOD, STORED) or pick.get('riskUnits') != .25
            or pick.get('kind') != 'parlays' or (not climb and pick.get('parlayType') != 'longshot')
            or not review.price(pick.get('odds')) or pick.get('book') not in ('DraftKings', 'FanDuel')
            or (stored and any(leg.get('book') != pick['book'] for leg in pick.get('legs') or []))
            or (not stored and review.fingerprint(pick) != pick.get('propTicketFingerprint'))):
        raise ValueError('Reviewed NBA alternate ticket with exact original terms required')
    legs = pick['legs']
    if (not legs or pick['gameIds'] != list(dict.fromkeys(leg['gameId'] for leg in legs))
            or gates.when(pick['firstKickoff']) != min(gates.when(leg['kickoff']) for leg in legs)
            or any((leg.get('alternate') is not True and not stored) or leg.get('period') != 'full_game'
                   or not (leg.get('market') in review.STATS['NFL' if stored and football_leg(leg, pick) else 'NBA']
                           and leg.get('athleteId') or stored and team_leg(leg))
                   for leg in legs)):
        raise ValueError('NBA alternate ticket requires its original full-game fixtures and markets')
    row = {k: pick[k] for k in ORIGINAL_FIELDS}
    if climb:
        row['ladder'] = pick['ladder']
    row.update(type='publish', legs=[public_leg(leg) for leg in legs])
    if climb:
        import public_copy
        for saved, leg in zip(row['legs'], legs):
            reason = leg.get('reason')
            if not isinstance(reason, str) or not reason.strip() or public_copy.issues(reason):
                raise ValueError('Each NBA course leg requires a publishable matchup reason')
            saved['reason'] = reason
    return row


def publish(root, pick, posts, now):
    """Save the exact original after the release worker records confirmation."""
    row = original_row(pick)
    sent = delivery(pick, posts, now)
    if not sent or pick.get('publishedAt') != min(at for at in (sent['discordAt'], sent['xAt']) if at):
        raise ValueError('Actual pregame NBA ticket delivery receipt required')
    target = Path(root) / PATH
    earlier = next((r for r in boxscores.read_store(target) if r['id'] == row['id'] and r['type'] == 'publish'), None)
    if earlier == row:
        return False
    if earlier:
        raise ValueError('Published NBA ticket terms are immutable')
    boxscores.append(target, [row])
    return True


def settle(root, key, posts, packet, now):
    """Use the exact private ticket review to append an initial grade or correction."""
    original = rows(root, now).get(key)
    if not original or not delivery(original, posts, now):
        raise ValueError('NBA ticket settlement requires a delivered original')
    revised, held = release.settlement_revision(original, now, packet=packet)
    if held:
        raise ValueError(held)
    row = {k: revised[k] for k in RESULT_FIELDS if k in revised}
    if original.get('settledAt'):
        if all(original.get(k) == row.get(k) for k in RESULT_FIELDS if k != 'settledAt'):
            return False
        if gates.when(original['settledAt']) >= gates.when(row['settledAt']):
            raise ValueError('NBA ticket correction must be later than the prior grade')
        row['correctedAt'] = row['settledAt']
    boxscores.append(Path(root) / PATH, [dict(row, type='settle', id=key)])
    return True


def decimal(odds):
    return 1 + odds / 100 if odds > 0 else 1 + 100 / abs(odds)


def american(value):
    return int(round((value - 1) * 100)) if value >= 2 else -int(round(100 / (value - 1)))


def final_game(final, leg):
    """The game a ticket leg's postgame injury check asks about, in the slate shape the straights carry
    (teams by side), from the official final's own teams."""
    teams = {}
    for team in ((final or {}).get('teams') or {}).values():
        abbr = team.get('abbr')
        teams['home' if team.get('home') else 'away'] = {'abbreviation': abbr, 'name': abbr}
    return {'id': leg['gameId'], 'league': 'NBA', 'kickoff': leg['kickoff'], 'teams': teams}


def stored_revision(ticket, finals, now, grade=None, football=None):
    """Grade a stored-price ticket leg by leg from official finals; None while any result is open.

    Each leg uses the same NBA settlement as the straights at the ticket's book (DraftKings or,
    from Dec 1, FanDuel). A football leg uses football(leg, ticket), the football desk's own settlement
    of a straight, which returns its settled row or None while that leg is open. A lost leg
    loses the ticket. A void or pushed leg drops out and the rest reprice from
    their original leg prices, as the book does.
    """
    import nba_reviewed_props
    if grade is None:
        import nba_prop_release
        grade = nba_prop_release.grade
    results, actuals, sources, notes, hurt = [], [], [], [], []
    for index, leg in enumerate(ticket['legs']):
        if football_leg(leg, ticket):
            row = (football(leg, ticket) if football else None) or {}
            results.append(row.get('result'))
            actuals.append(row.get('actualValue'))
            if row:
                sources += [row['resultSource'], *(row.get('settlementReviewSources') or [])]
                notes += filter(None, [row.get('settlementReason')])
                hurt += row.get('injuryPlayers') or []
            continue
        final = finals.get(str(leg['gameId']).removeprefix('NBA-'))
        if team_leg(leg):
            result, margin = grade_team(leg, final)
            results.append(result)
            actuals.append(margin)
            if result:
                sources.append(final['source'])
            continue
        player = next((p for p in (final or {}).get('players') or []
                       if str(p.get('id')) == str(leg['athleteId'])), None)
        row = None
        if final and player:
            play = dict(id=f"{ticket['id']}-leg-{index + 1}", league='NBA', season=final.get('season'),
                        seasonType=2, stat=leg['market'], period='full_game', direction=leg['direction'],
                        line=leg['line'], odds=leg['odds'], book=leg['book'], player=leg['player'],
                        retrievedAt=ticket['quotedAt'], kickoff=leg['kickoff'], eventId=leg['gameId'],
                        athleteId=str(leg['athleteId']), team=str(player.get('team')),
                        publishedAt=ticket['publishedAt'], selectionMethod=nba_reviewed_props.METHOD,
                        model=nba_reviewed_props.METHOD, calibrated=False, rawChance=None, chance=None,
                        game=final_game(final, leg))
            row = grade(play, final, now)
        results.append(row['result'] if row else None)
        actuals.append(row.get('actual') if row else None)
        if row:
            sources.append(row['source'])
    if 'loss' in results:
        result = 'loss'
    elif None in results:
        return None
    else:
        live = [leg['odds'] for leg, r in zip(ticket['legs'], results) if r == 'win']
        result = 'win' if live else 'push'
    value = 1.0
    for leg, r in zip(ticket['legs'], results):
        if r == 'win':
            value *= decimal(leg['odds'])
    repriced = len([r for r in results if r == 'win']) != len(results) and result == 'win'
    if not repriced and type(ticket.get('odds')) in (int, float):
        value = decimal(ticket['odds'])      # graded at the posted price
    units = {'win': round(.25 * (value - 1), 3), 'loss': -.25, 'push': 0.0}[result]
    words = {**review.STATS['NFL'], **review.STATS['NBA']}
    parts = []
    for leg, r, a in zip(ticket['legs'], results, actuals):
        if team_leg(leg):
            parts.append(f"{leg['title']}: not needed (another leg lost)" if r is None else
                         f"{leg['title']}: {'won' if a > 0 else 'lost' if a else 'tied'}{f' by {abs(a)}' if a else ''}"
                         + (', removed from the ticket' if r == 'push' else f' ({r})'))
        elif r is None:
            parts.append(f"{leg['player']}: not needed (another leg lost)")
        elif r in ('void', 'push') or a is None:
            parts.append(f"{leg['player']}: {r}, removed from the ticket")
        else:
            parts.append(f"{leg['player']}: {a:g} {words[leg['market']]} ({r})")
    detail = '; '.join(parts)
    rules = 'rules' if any(football_leg(leg, ticket) for leg in ticket['legs']) else 'NBA rules on file'
    adjustment = {}
    if ticket.get('parlayType') == 'ladder':
        import ladder
        import staking
        info = ticket['ladder']
        returned = info['payout']
        if repriced:
            returned = ladder.payout(info['stake'], american(value), True)
            course = info.get('course')
            if course in ('Dessert', 'Nightcap', 'Done') and returned < (500 if course == 'Dessert' else 1000):
                course = info['regularCourse']
            adjustment['ladder'] = dict(info, payout=returned, nextStake=returned, totalAfter=returned, course=course)
        units = round((returned - info['stake'] if result == 'win' else
                       -info['stake'] if result == 'loss' else 0) / staking.OWNER_UNIT, 3)
    return {**adjustment, 'result': result, 'actual': detail, 'settledAt': gates.stamp(now),
            'resultSource': sources[0] if sources else None, 'units': units,
            'settledOdds': american(value) if repriced else None,
            'settlementLegResults': results, 'settlementLegActuals': actuals,
            'settlementBasis': 'official-stats-and-rules',
            'settlementReason': ' '.join([f"Official final stats under the {ticket.get('book') or 'DraftKings'} {rules}, leg by leg.",
                                          *notes]),
            'settlementReviewSources': sorted(set(sources)), **({'injuryPlayers': hurt} if hurt else {})}


def settle_stored(root, posts, finals, now, grade=None, football=None):
    """Append grades for delivered stored-price NBA tickets. Returns the count added."""
    added = 0
    for key, ticket in rows(root, now).items():
        if ticket.get('selectionMethod') != STORED or not delivery(ticket, posts, now):
            continue
        if ticket.get('result') and not stat_rule_recheck(ticket, now):
            continue
        revision = stored_revision(ticket, finals, now, grade, football)
        if revision is None:
            continue
        if ticket.get('result'):
            if all(revision.get(k) == ticket.get(k) for k in ('result', 'units', 'settledOdds')):
                continue
            if ticket.get('parlayType') == 'ladder':
                # A Climb course that turns on a stat correction is the owner's call: the next course may
                # already be posted. Report it; never rewrite the challenge's path automatically.
                print(f'NBA course {key}: the 48-hour official stats say {revision["result"]}, '
                      f'recorded {ticket["result"]}; a person decides')
                continue
            revision['correctedAt'] = revision['settledAt']
            revision['settlementCorrection'] = {
                'rule': STAT_RULE, 'previousResult': ticket.get('result'), 'previousUnits': ticket.get('units'),
                'previousSettledAt': ticket.get('settledAt')}
        boxscores.append(Path(root) / PATH, [dict(revision, type='settle', id=key)])
        added += 1
    return added


STAT_RULE = 'Official stats as they stood 48 hours after the game (owner, Dec 11)'

# Owner-approved corrections for games before the 48-hour rule (boxscores.STAT_RULE_FROM), which settle_stored never
# moves on its own. Each is appended once as a new dated settle row; the original grade stays in the ledger.
# The leg actuals are ESPN's official box as checked on the date given, and the run's later rungs stand as posted.
OWNER_CORRECTIONS = {
    'NBA-2027-W0-ladder-1210-c6s1-dk': {
        'approvedOn': '2026-12-16',
        'checkedAt': '2026-12-16T14:50:00Z',
        'legActuals': {'5174563': 3, '4277847': 11},
        'sources': ['https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401937109',
                    'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401937108'],
        'note': ("ESPN's official box for event 401937109 now credits Kyshawn George with 3 assists (needed 3+); "
                 'Wendell Carter Jr. had 11 rebounds (needed 6+). The first grade read 2 assists.'),
        # The Christmas Tasting Menu was not continued after this course; Low & Slow (run 7) is the live challenge.
        'closesRun': True,
    },
}


def owner_corrections(root, posts, now, corrections=None):
    """Append each owner-approved correction once, graded by the same leg-by-leg code as every ticket. Returns count."""
    added = 0
    for key, fix in (OWNER_CORRECTIONS if corrections is None else corrections).items():
        ticket = rows(root, now).get(key)
        if (not ticket or not ticket.get('result') or not delivery(ticket, posts, now)
                or (ticket.get('settlementCorrection') or {}).get('approvedOn') == fix['approvedOn']):
            continue
        legs = ticket.get('legs') or []
        sources = fix.get('sources') or ['']
        actuals = {str(k): v for k, v in (fix.get('legActuals') or {}).items()}
        if not legs or not actuals:
            continue
        finals = {}
        for leg in legs:
            if not team_leg(leg) and str(leg.get('athleteId')) in actuals:
                event = str(leg['gameId']).removeprefix('NBA-')
                source = next((url for url in sources if url.endswith('event=' + event)), sources[0])
                # Two legs in one game share one final; each player is added, never overwritten.
                finals.setdefault(event, {'players': [], 'teams': {}, 'source': source})['players'].append(
                    {'id': str(leg['athleteId']), 'team': ''})

        def grade(play, final, _now):
            value = actuals.get(str(play.get('athleteId')))
            if value is None:
                return None                     # no corrected actual for this leg: it stays open, nothing appends
            if value == play['line']:
                result = 'push'
            elif play['direction'] == 'over':
                result = 'win' if value > play['line'] else 'loss'
            else:
                result = 'win' if value < play['line'] else 'loss'
            return {'result': result, 'actual': value, 'source': final['source']}

        revision = stored_revision(ticket, finals, now, grade)
        if revision is None or revision.get('result') == ticket.get('result'):
            continue
        revision['correctedAt'] = revision['settledAt']
        revision['settlementReason'] = ' '.join([revision['settlementReason'], fix['note'],
                                                 f"Owner-approved correction, {fix['approvedOn']}."])
        revision['settlementCorrection'] = {
            'rule': f"Owner-approved correction ({fix['approvedOn']}) for a game before the 48-hour stat rule",
            'approvedBy': 'owner', 'approvedOn': fix['approvedOn'], 'checkedAt': fix['checkedAt'],
            'sources': [u for u in sources if u], 'closesRun': bool(fix.get('closesRun')),
            'previousResult': ticket.get('result'), 'previousUnits': ticket.get('units'),
            'previousSettledAt': ticket.get('settledAt')}
        boxscores.append(Path(root) / PATH, [dict(revision, type='settle', id=key)])
        added += 1
    return added


def stat_rule_recheck(ticket, now):
    """Is a settled ticket's last game past its 48-hour read and still inside the correction window? Every game
    must fall under the rule, so a ticket graded before it never moves."""
    starts = [leg.get('kickoff') for leg in ticket.get('legs') or [] if leg.get('kickoff')] or [ticket['firstKickoff']]
    last = max(starts, key=gates.when)
    return (all(boxscores.stat_rule_applies(start) for start in starts)
            and boxscores.stat_rule_open(last, now) and now >= boxscores.stat_cutoff(last))
