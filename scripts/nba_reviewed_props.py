"""Explicitly sourced NBA decisions, never a promotion of the probability study.

Only a reviewed packet can enter this route. Current stored identity, exact
two-sided prices, official participation and current-role holds still apply.
No feed call, inferred probability, expected return or automatic selection.
"""
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import boxscores
import nba_capture
import nba_player_props

METHOD = 'sourced-nba-primary-prop-v1'
EFFECTIVE = datetime(2026, 11, 10, 16, 0, tzinfo=timezone.utc)
STATS = {'pts', 'reb', 'ast'}
# Owner rulebook, Nov 29: from this clock the route keeps only hard holds. A
# visible screenshot receipt, a fresh official report clock, a role-review
# clock and the stricter source-host rules are no longer required; the stored
# DraftKings capture must still match the exact two-sided price, and the
# player's own listed status still blocks.
RULEBOOK = datetime(2026, 11, 29, 21, 0, tzinfo=timezone.utc)
# Owner, Dec 8: straights post at -101 or shorter. Checked here too, so a complete offer cannot skip offer_from().
PLUS_MONEY_PAUSE = datetime(2026, 12, 8, 17, 0, tzinfo=timezone.utc)
REVIEWERS = ('kookn-desk', 'kookn-backstop')
# Owner, Dec 1: "You need to check other markets for better lines." Reviewed straights may post at
# FanDuel when its captured number clearly beats DraftKings (line_shop.py). Reviews made before the
# rulebook keep their DraftKings-only terms.
BOOKS = ('DraftKings', 'FanDuel')
SUFFIX = {'DraftKings': 'dk', 'FanDuel': 'fd'}
HARD_HOLDS = ('Availability: ', 'Availability sources disagree', 'Current roster verification needed', 'Schedule update needed',
              'Books disagree sharply')


def rulebook_refusal(play, now, root, current, send_recheck):
    """The Nov 29 hard-hold-only check for reviews made under the rulebook."""
    review = play['sourceReview']
    at = boxscores.instant(review['checkedAt'])
    kick = boxscores.instant(play['kickoff'])
    if ((not send_recheck and not timedelta(0) <= now-at <= timedelta(hours=2))
            or kick <= now+timedelta(minutes=15)
            or kick.astimezone(ZoneInfo('America/New_York')).date() != now.astimezone(ZoneInfo('America/New_York')).date()):
        return 'Current-day review or release window expired'
    if review.get('approved') is not True or review.get('reviewer') not in REVIEWERS:
        return 'Explicit sourced review required'
    if review.get('reviewer') == 'kookn-backstop' and review.get('automated') is not True:
        return 'Backstop reviews must be marked automated'
    for field in ('role', 'countercase', 'why'):
        if not isinstance(review.get(field), str) or len(review[field].strip()) < 20:
            return 'Specific role, reason and countercase required'
    facts = review.get('sources')
    if not isinstance(facts, list) or not facts:
        return 'At least one sourced fact required'
    for fact in facts:
        seen = boxscores.instant(fact['checkedAt'])
        if (not source(fact['url']) or not isinstance(fact.get('fact'), str) or len(fact['fact'].strip()) < 20
                or not timedelta(0) <= at-seen <= timedelta(hours=48)):
            return 'Sourced facts need HTTPS, a specific summary and a check within two days'
    if not source(play.get('source')) or play.get('reasons') != [review['why']]:
        return 'Original source and exact reason required'
    slate = json.loads((Path(root)/'slate.json').read_text())
    g = next((g for g in slate['games'] if g['id'] == play['eventId']), None)
    if not g or any(g.get(k) != play['game'].get(k) for k in ('id', 'providerId', 'season', 'seasonType', 'kickoff', 'teams')):
        return 'Current fixture differs from reviewed fixture'
    if g.get('status') != 'scheduled' or g['season'] != play['season']:
        return 'Current regular-season fixture required'
    data = nba_player_props.build(now, root, limit=None)['rows'] if current is None else current
    r = next((r for r in data if str(r['eventId']).removeprefix('NBA-') == str(play['eventId']).removeprefix('NBA-')
              and all(r.get(k) == play.get(k) for k in ('athleteId', 'team', 'stat', 'line', 'book'))), None)
    if not r or r.get('name') != play['player']:
        return 'Current player identity or exact line is unavailable'
    if r.get('hold') and str(r['hold']).startswith(HARD_HOLDS):
        return f"Hard hold: {r['hold']}"
    role = r.get('currentRole') or {}
    if role.get('games', 0) < 3 or type(role.get('medianMinutes')) not in (int, float) or role['medianMinutes'] < 15:
        return 'Three current role observations and meaningful minutes required'
    if not nba_player_props.fresh(r.get('sourceAt'), now, 4):
        return 'Stored exact price needs renewal'
    side = play['direction']
    other_side = 'under' if side == 'over' else 'over'
    if not send_recheck and (r[side] != play['odds'] or r[other_side] != play['oppositeOdds']):
        return 'Current exact two-sided prices changed'
    if send_recheck and (type(r.get(side)) not in (int, float) or type(r.get(other_side)) not in (int, float)
                         or r[side] < play['odds']):
        return 'Current exact two-sided prices changed'
    if any(type(play[k]) not in (int, float) or not math.isfinite(play[k]) for k in ('line', 'odds', 'oppositeOdds')):
        return 'Finite terms required'
    try:
        injury = json.loads((Path(root)/'injuries-current.json').read_text())
        rows, _ = nba_capture.availability_for_game(injury, g, now, max_hours=4)
    except (OSError, ValueError):
        rows = []
    if any(nba_capture.player_hold(a.get('status')) for a in rows
           if str(a.get('athleteId') or a.get('id')) == str(play['athleteId'])):
        return 'The player is listed out or doubtful'
    if not send_recheck:
        import play_case
        held = (role_change_refusal(play, r, rows, root, now) or agreement_refusal(play, r, review)
                or play_case.refusal(play, review, at))
        if held:
            return held
    import social_style
    if social_style.issues(review['why']):
        return 'Public reason fails current caption policy'
    return None


ROLE_JUMP = 1.3            # last game's minutes against the earlier median


def rotation_players(root, now, days=7):
    """Athlete ids the books priced in the last week: the rotation, from our own captures."""
    seen = set()
    for back in range(days):
        day = (now - timedelta(days=back)).astimezone(ZoneInfo('America/New_York')).date()
        for path in (Path(root) / 'player-quotes').glob(f'*-{day.isoformat()}.jsonl'):
            for line in path.read_text(encoding='utf-8').splitlines():
                try:
                    seen.add(str(json.loads(line).get('athleteId')))
                except ValueError:
                    continue
    return seen


def role_change_refusal(play, row, availability, root, now):
    """Owner, Nov 30 (the Kel'el Ware under): history alone cannot back an under through a role change.

    An under is refused when the player's last game ran well past his usual minutes, and every pick
    must say in its role sentence how a teammate from the rotation being out changes his role.
    """
    review = play['sourceReview']
    minutes = [m for m in (row.get('currentRole') or {}).get('minutes') or [] if isinstance(m, (int, float))]
    if play['direction'] == 'under' and len(minutes) >= 3:
        earlier = sorted(minutes[:-1])
        middle = earlier[len(earlier) // 2] if len(earlier) % 2 else sum(earlier[len(earlier) // 2 - 1:len(earlier) // 2 + 1]) / 2
        if middle and minutes[-1] >= ROLE_JUMP * middle:
            return (f"No under after a minutes jump: his last games ran {', '.join(f'{m:g}' for m in minutes)}. "
                    'Re-rank him on the bigger role')
    rotation = rotation_players(root, now)
    out = [a for a in availability if str(a.get('team')) == str(play.get('team'))
           and str(a.get('athleteId') or a.get('id')) != str(play['athleteId'])
           and str(a.get('status') or '').lower() == 'out' and str(a.get('athleteId') or a.get('id')) in rotation]
    missing = [a.get('name') for a in out if a.get('name') and a['name'].split()[-1].lower() not in review['role'].lower()]
    if missing:
        return (f"{', '.join(missing)} {'is' if len(missing) == 1 else 'are'} out for his team; say in the role sentence "
                'how that changes his minutes or shots, or skip him')
    return None


PROJECTION_MARGIN = {'pts': 1.0}       # other stats: half a unit
CANNED_WHY = re.compile(r"I'm taking .+ (?:under|over): \d+ of his last \d+ totals stayed (?:below|above) this number\.?")


def against_projection(direction, line, projection, stat):
    """Our own number sits on the other side of the line by a real margin."""
    if not isinstance(projection, (int, float)) or not isinstance(line, (int, float)):
        return False
    margin = PROJECTION_MARGIN.get(stat, .5)
    return projection - line >= margin if direction == 'under' else line - projection >= margin


SIDE_LINE = re.compile(r'\b(over|under)\s+(\d+\.5)\b')


def reason_side_refusal(play, review):
    """The written reason has to argue for the side and number being bet.

    Dec 2: a draft took De'Aaron Fox over 14.5 points with a reason that said "I like Fox under 14.5".
    It was caught by eye; from now on the command catches it.
    """
    for side, number in SIDE_LINE.findall(str(review.get('why') or '').lower()):
        if side != play['direction'] or float(number) != float(play['line']):
            return (f"The reason says {side} {number} but the play is {play['direction']} {play['line']:g}; "
                    'fix whichever one is wrong')
    return None


REASON_LENGTH = 150          # what fits on X with the game, the play and the price
COUNTED = re.compile(r'\d|\b(?:two|three|four|five|six|seven|eight|nine|ten)\b')


def thin_reason_refusal(play, review):
    """Owner, Dec 2, on the story that beat our play captions: say what changed and show it.

    "Steady wing workload has not translated" could be said about anyone. A reason names something a reader can check.
    """
    why = str(review.get('why') or '')
    if not COUNTED.search(re.sub(rf"(?<!\d){float(play['line']):g}(?!\d)", '', why.lower())):
        return ('Say what changed and show it with a number besides the line: minutes, shots, games, or where the line was. '
                '"RJ Barrett\'s out and Graves went from 14 minutes a night to 30. His number\'s still 8.5."')
    if len(why) > REASON_LENGTH:
        return f'Keep the reason to {REASON_LENGTH} characters so the X post fits; this one is {len(why)}'
    return None


def agreement_refusal(play, row, review):
    """Owner, Nov 30 (Kevin Durant under 4.5 with our number at 5.4): never bet against our own number,
    and the reason has to be more than the hit rate."""
    projection = (row.get('projection') or {}).get('value')
    if against_projection(play['direction'], play['line'], projection, play.get('stat')):
        return (f"Our own projection is {projection:g} against a {play['line']:g} line; "
                "Kook'n does not bet against its own number")
    if CANNED_WHY.fullmatch(str(review.get('why') or '').strip()):
        return 'Write a real reason (role, matchup or price), not only the hit rate'
    return reason_side_refusal(play, review) or thin_reason_refusal(play, review)


def source(url):
    try:
        p = urlsplit(url)
        return p.scheme == 'https' and bool(p.hostname) and not p.username and not p.password
    except (TypeError, ValueError):
        return False


def refusal(play, now, *, root=nba_capture.STORE, current=None, send_recheck=False):
    try:
        if now < EFFECTIVE or play.get('selectionMethod') != METHOD:
            return 'Sourced NBA method is not effective'
        if (play.get('league') != 'NBA' or play.get('marketType') != 'player'
                or play.get('book') not in BOOKS or play.get('stat') not in STATS
                or play.get('period') != 'full_game' or play.get('direction') not in ('over', 'under')
                or not re.fullmatch(r'NBA-reviewed-[A-Za-z0-9-]{1,120}', str(play.get('id', '')))):
            return 'Unsupported sourced NBA identity or market'
        if any(play.get(k) is not None for k in ('chance', 'rawChance', 'fairOdds', 'expectedValue', 'propEvidence')) or play.get('calibrated') is not False:
            return 'Sourced decisions cannot claim model probability or EV'
        if play.get('model') != METHOD:
            return 'Sourced model label required'
        if any(play.get(k) for k in ('legs', 'parlayType', 'paidProtection', 'allAction', 'alternate')):
            return 'Primary unboosted straight terms only'
        review = play['sourceReview']
        at = boxscores.instant(review['checkedAt'])
        if at >= PLUS_MONEY_PAUSE:
            import line_shop
            paused = line_shop.plus_money_refusal(play.get('odds'))
            if paused:
                return paused
        if send_recheck and not at<=boxscores.instant(play['publishedAt'])<=now:
            return 'Original reviewed publication clock required'
        if at >= RULEBOOK:
            held = rulebook_refusal(play, now, root, current, send_recheck)
            if held or send_recheck:
                return held
            # Admission only (every caller, not just the CLI); a posted play is rechecked without it and stands.
            return stingy_refusal(play, now)
        if play.get('book') != 'DraftKings':
            return 'Unsupported sourced NBA identity or market'
        kick = boxscores.instant(play['kickoff'])
        # Initial admission needs a recent human review. A delayed send keeps
        # that immutable original review and proves the current exact price,
        # role and official availability again below. A deployment delay must
        # not make an unchanged original permanently impossible to deliver.
        if ((not send_recheck and not timedelta(0) <= now-at <= timedelta(hours=1))
                or kick <= now+timedelta(minutes=15)
                or kick.astimezone(ZoneInfo('America/New_York')).date() != now.astimezone(ZoneInfo('America/New_York')).date()):
            return 'Current-day review or release window expired'
        if review.get('approved') is not True or review.get('reviewer') != 'kookn-desk':
            return 'Explicit sourced review required'
        for field in ('role', 'matchup', 'countercase', 'why'):
            if not isinstance(review.get(field), str) or len(review[field].strip()) < 20:
                return 'Specific role, matchup, reason and countercase required'
        facts = review.get('sources')
        if not isinstance(facts, list) or not {'role', 'matchup'} <= {r.get('kind') for r in facts}:
            return 'Role and matchup source evidence required'
        for fact in facts:
            seen = boxscores.instant(fact['checkedAt'])
            host = urlsplit(fact['url']).hostname or ''
            if (not source(fact['url']) or not isinstance(fact.get('fact'), str)
                    or not (host in ('nba.com', 'espn.com') or host.endswith(('.nba.com', '.espn.com')))
                    or len(fact['fact'].strip()) < 20 or not timedelta(0) <= now-seen <= timedelta(hours=24)):
                return 'Fresh specific source facts required'
        quote = review['quote']
        if not quote.get('receipt') or not source(quote.get('url')) or quote.get('verified') is not True:
            return 'Visible exact sportsbook receipt required'
        host = urlsplit(quote['url']).hostname or ''
        if host != 'draftkings.com' and not host.endswith('.draftkings.com'):
            return 'DraftKings quote source required'
        seen = boxscores.instant(quote['checkedAt'])
        if ((not send_recheck and not timedelta(0) <= now-seen <= timedelta(hours=1))
                or seen > at):
            return 'Visible quote needs renewal'
        for key in ('athleteId', 'stat', 'line', 'direction', 'odds', 'oppositeOdds'):
            if quote.get(key) != play.get(key):
                return 'Reviewed quote and original terms differ'
        if not source(play.get('source')) or play.get('reasons') != [review['why']]:
            return 'Original source and exact reason required'
        slate = json.loads((Path(root)/'slate.json').read_text())
        g = next((g for g in slate['games'] if g['id'] == play['eventId']), None)
        if not g or any(g.get(k) != play['game'].get(k) for k in ('id', 'providerId', 'season', 'seasonType', 'kickoff', 'teams', 'status')):
            return 'Current fixture differs from reviewed fixture'
        if g.get('status') != 'scheduled' or g['season'] != play['season']:
            return 'Current regular-season fixture required'
        data = nba_player_props.build(now, root, limit=None)['rows'] if current is None else current
        r = next((r for r in data if str(r['eventId']).removeprefix('NBA-') == str(play['eventId']).removeprefix('NBA-')
                  and all(r.get(k) == play.get(k) for k in ('athleteId', 'team', 'stat', 'line', 'book'))), None)
        if not r or r.get('hold') or r.get('name') != play['player']:
            return 'Current player identity, availability or workload is held'
        role = r.get('currentRole') or {}
        if role.get('games', 0) < 3 or type(role.get('medianMinutes')) not in (int, float) or role['medianMinutes'] < 15:
            return 'Three current role observations and meaningful minutes required'
        # Initial admission must follow the latest stored role observation. A
        # delayed send intentionally refreshes that role below; a newer fresh
        # observation is evidence for the recheck, not a reason to invalidate
        # the immutable original human review.
        if role.get('receivedAt') and not send_recheck and at < boxscores.instant(role['receivedAt']):
            return 'Review must follow the latest observed role'
        if not nba_player_props.fresh(r.get('sourceAt'), now, 1):
            return 'Stored exact price needs renewal'
        side = play['direction']
        other_side = 'under' if side == 'over' else 'over'
        if (not send_recheck and (r[side] != play['odds'] or r[other_side] != play['oppositeOdds'])):
            return 'Current exact two-sided prices changed'
        # Preserve the immutable reviewed terms, but do not strand an unsent
        # original when the same line is now offered at a better price.  The
        # current paired quote is still required and a worse price still holds.
        if send_recheck and (type(r.get(side)) not in (int, float)
                             or type(r.get(other_side)) not in (int, float)
                             or r[side] < play['odds']):
            return 'Current exact two-sided prices changed'
        if any(type(play[k]) not in (int, float) or not math.isfinite(play[k]) for k in ('line', 'odds', 'oppositeOdds')):
            return 'Finite terms required'
        injury = json.loads((Path(root)/'injuries-current.json').read_text())
        rows, holds = nba_capture.availability_for_game(injury, g, now, max_hours=1)
        if nba_capture.player_team_holds(holds) or any(nba_capture.player_hold(a.get('status')) for a in rows if str(a.get('athleteId') or a.get('id')) == str(play['athleteId'])):
            return 'Official participation unresolved'
        reported = (injury.get('official') or {}).get('reportedAt')
        # Initial review follows its source report. A stored original may remain
        # eligible after a newer report only because current identities/statuses,
        # roles and exact prices have all passed the checks above again.
        if not reported or (not send_recheck and at < boxscores.instant(reported)):
            return 'Review must follow the current official report'
        import social_style
        if social_style.issues(review['why']):
            return 'Public reason fails current caption policy'
    except (OSError, KeyError, ValueError, TypeError, OverflowError, StopIteration):
        return 'Incomplete sourced NBA evidence'
    return None


def verify(play, now):
    return refusal(play, now) is None


def audit_original(play):
    """Audit immutable sourced terms without using today's role/price for yesterday."""
    try:
        review = play['sourceReview']
        if boxscores.instant(review['checkedAt']) >= RULEBOOK:
            at = boxscores.instant(play['publishedAt'])
            return (play.get('model') == METHOD and play.get('selectionMethod') == METHOD
                    and play.get('calibrated') is False
                    and all(play.get(k) is None for k in ('chance', 'rawChance', 'fairOdds', 'expectedValue', 'propEvidence'))
                    and play.get('stat') in STATS and play.get('period') == 'full_game' and play.get('book') in BOOKS
                    and play['id'].endswith('-' + SUFFIX[play['book']])
                    and review.get('approved') is True and review.get('reviewer') in REVIEWERS
                    and play.get('reasons') == [review['why']]
                    and timedelta(0) <= at-boxscores.instant(review['checkedAt']) <= timedelta(hours=2)
                    and bool(review.get('sources'))
                    and all(source(f['url']) and f.get('fact') for f in review['sources'])
                    and all(len(review[k].strip()) >= 20 for k in ('role', 'countercase', 'why')))
    except (KeyError, TypeError, ValueError):
        return False
    try:
        at=boxscores.instant(play['publishedAt']);review=play['sourceReview'];quote=review['quote']
        return (at>=EFFECTIVE and play.get('model')==METHOD and play.get('selectionMethod')==METHOD
                and play.get('calibrated') is False
                and all(play.get(k) is None for k in ('chance','rawChance','fairOdds','expectedValue','propEvidence'))
                and play.get('stat') in STATS and play.get('period')=='full_game' and play.get('book')=='DraftKings'
                and review.get('approved') is True and review.get('reviewer')=='kookn-desk'
                and play.get('reasons')==[review['why']]
                and timedelta(0)<=at-boxscores.instant(review['checkedAt'])<=timedelta(hours=1)
                and timedelta(0)<=at-boxscores.instant(quote['checkedAt'])<=timedelta(hours=1)
                and quote.get('verified') is True and bool(quote.get('receipt'))
                and all(quote.get(k)==play.get(k) for k in ('athleteId','stat','line','direction','odds','oppositeOdds'))
                and {'role','matchup'}<={f.get('kind') for f in review['sources']}
                and all(source(f['url']) and f.get('fact') for f in review['sources'])
                and all(len(review[k].strip())>=20 for k in ('role','matchup','countercase','why')))
    except (KeyError,TypeError,ValueError):
        return False


def proposal(row, game, review, now, chef=False):
    """Build exact terms from a stored row, never from a model-written price."""
    import staking
    side = review['quote']['direction']
    play = dict(id=f"NBA-reviewed-{game['providerId']}-{row['athleteId']}-{row['stat']}-{side}-{SUFFIX[row['book']]}",
        selectionMethod=METHOD, model=METHOD, league='NBA', season=game['season'], seasonType=2,
        eventId=game['id'], game=game, kickoff=game['kickoff'], athleteId=row['athleteId'],
        team=row['team'], player=row['name'], stat=row['stat'], period='full_game',marketType='player',
        direction=side, line=row['line'], odds=row[side], oppositeOdds=row['under' if side=='over' else 'over'],
        book=row['book'], retrievedAt=row['sourceAt'], rawChance=None, chance=None, calibrated=False,
        roleChecked=True, sideVerified=True, exactLineVerified=True, source=review['sources'][0]['url'],
        reasons=[review['why']], projection=None, sourceReview=review)
    if chef:
        play['dailyChef'] = True      # owner, Nov 29: the day's Chef's Pick is 2u
    staking.apply(play,now)
    return play


# Owner, Dec 1: "some of the best bets weve taken today have turned for the worst in odds.. dont love that."
# A side the market has already turned against is a pass: the late price is the better forecast (a season of
# stored NBA prices: sides that moved five points against us lost money). Measured from the first stored main
# quote for the same player, stat and book to the number being admitted.
MOVE_LINE = 1.0          # a full point against the side
MOVE_CHANCE = 4.0        # or, at the same line, four points of the side's no-vig chance


def opening_quote(row, root=nba_capture.STORE):
    """The first stored main quote for this player, stat and book, from the capture days before the game."""
    import boxscores as _b
    event, athlete = str(row.get('eventId')).removeprefix('NBA-'), str(row.get('athleteId'))
    try:
        tip = _b.instant(row['kickoff']).date()
    except (KeyError, TypeError, ValueError):
        return None
    days = {(tip - timedelta(days=d)).isoformat() for d in range(3)}
    first = None
    for path in sorted((Path(root) / 'player-quotes').glob('nba-*.jsonl')):
        if path.stem[-10:] not in days:
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            if f'"{athlete}"' not in line:
                continue
            try:
                q = json.loads(line)
            except ValueError:
                continue
            if (q.get('kind') == 'main' and str(q.get('eventId')).removeprefix('NBA-') == event
                    and str(q.get('athleteId')) == athlete and q.get('stat') == row.get('stat')
                    and q.get('book') == row.get('book') and isinstance(q.get('line'), (int, float))
                    and all(isinstance(q.get(k), (int, float)) for k in ('over', 'under'))
                    and (first is None or q['retrievedAt'] < first['retrievedAt'])):
                first = q
    return first


def moved_against(row, side, root=nba_capture.STORE):
    """The refusal text when the market has turned against ``side`` since it opened, else None."""
    import closing_line
    first = opening_quote(row, root)
    if not first:
        return None
    mine, other = (first['over'], first['under']) if side == 'over' else (first['under'], first['over'])
    move = closing_line.compare(side, first['line'], mine, other, {'line': row['line'], 'over': row['over'], 'under': row['under']})
    if not move:
        return None
    opened = f"{first['book']} {side} {first['line']:g} {int(mine):+d}"
    now_ = f"{side} {row['line']:g} {int(row[side]):+d}"
    if move['kind'] == 'line' and move['beat'] is False and move['lineMove'] >= MOVE_LINE:
        return (f'The market has moved against this side since it opened: {opened} is now {now_}. '
                'Pass, or pick a side the market has not turned on')
    if move['kind'] == 'price' and move['movePoints'] <= -MOVE_CHANCE:
        return (f"The market has moved against this side since it opened: {opened} is now {now_} "
                f"({-move['movePoints']:g} points less likely). Pass, or pick a side the market has not turned on")
    return None


def offer_from(spec, now, root=nba_capture.STORE):
    """Build exact terms from a short spec: eventId, athleteId, stat, direction and a review.

    The line and both prices come from the latest stored DraftKings and FanDuel captures, never
    from the spec. The spec may name a book and line; either way a clearly better captured number
    at the other book is refused with the better offer named (owner, Dec 1: shop the line).
    """
    import line_shop
    import public_copy
    wording = public_copy.review_issue(spec.get('review'))
    if wording:
        raise ValueError(wording)
    rows = nba_player_props.build(now, root, limit=None)['rows']
    event = str(spec['eventId']).removeprefix('NBA-')
    side = spec['direction']
    if side not in ('over', 'under'):
        raise ValueError('direction must be over or under')
    offers = [r for r in rows if str(r['eventId']).removeprefix('NBA-') == event
              and str(r['athleteId']) == str(spec['athleteId']) and r['stat'] == spec['stat']
              and r.get('book') in BOOKS and line_shop.two_sided(r)
              and nba_player_props.fresh(r.get('sourceAt'), now, 4)]
    if not offers:
        raise ValueError('No current DraftKings or FanDuel line for that player and stat')
    wanted = [r for r in offers if (spec.get('book') in (None, r['book']))
              and (spec.get('line') is None or float(spec['line']) == r['line'])]
    if not wanted:
        current = ', '.join(line_shop.describe(r, side) for r in offers)
        raise ValueError(f'No current offer at that book and line. Current numbers: {current}; re-rank at one of them')
    row = line_shop.best(wanted, side)
    row = shopped(row, offers, side, (spec.get('review') or {}).get('why'))
    turned = moved_against(row, side, root)
    if turned:
        raise ValueError(turned)
    paused = line_shop.plus_money_refusal(row.get(side))
    if paused:
        raise ValueError(paused)
    named = set(re.findall(r'\b\d+\.5\b', (spec.get('review') or {}).get('why') or ''))
    if named and f"{row['line']:g}" not in named and any(f"{r['line']:g}" in named for r in offers):
        raise ValueError(f'The best number is {line_shop.describe(row, side)} but the reason names another line; '
                         'rewrite it for this number')
    slate = json.loads((Path(root)/'slate.json').read_text())
    game = next(g for g in slate['games'] if str(g['id']).removeprefix('NBA-') == event)
    review = dict(spec['review'], approved=True)
    review.setdefault('checkedAt', now.strftime('%Y-%m-%dT%H:%M:%SZ'))
    review['quote'] = dict(review.get('quote') or {}, direction=spec['direction'])
    play = proposal(row, game, review, now, chef=spec.get('chef') is True)
    note = str(spec.get('stingyReason') or '').strip()
    if note:
        play['stingyReason'] = note    # recorded with the play (owner, Dec 16)
    return play


def stored_offers(play, now, rows):
    """Every stored book's current main number for this player and stat, for private comparison."""
    import book_compare
    event = str(play['eventId']).removeprefix('NBA-')
    found = [dict(r, readAt=r['sourceAt']) for r in rows if str(r.get('eventId')).removeprefix('NBA-') == event
             and str(r.get('athleteId')) == str(play['athleteId']) and r.get('stat') == play['stat'] and r.get('sourceAt')]
    return [r for r in found if book_compare.fresh(r, now)]


def book_gap_refusal(play, now, rows, reason=None):
    """Jan 2 (John Mateer): another stored book clearly better for our side holds the play until the spec explains it."""
    import book_compare
    side = play['direction']
    mine = {'book': play['book'], 'line': play['line'], side: play['odds']}
    return book_compare.refusal(mine, stored_offers(play, now, rows), side, play['stat'], reason)


def easier_or_same(a, b, side):
    """Is offer a's number the same as or easier than b's for this side?"""
    return a['line'] <= b['line'] if side == 'over' else a['line'] >= b['line']


def shopped(row, offers, side, why=None):
    """The offer to post: a clearly better captured quote at the same or an easier number, else ``row`` (Dec 16).

    The owner approved switching to the better book on its own instead of refusing the play. Never to a harder
    number, never to plus money (a straight posts at -101 or shorter), and never to a number the reason does not
    name when the reason names one.
    """
    import line_shop
    beat = line_shop.better(row, offers, side)
    if (not beat or not easier_or_same(beat, row, side) or line_shop.plus_money_refusal(beat.get(side))):
        return row
    named = set(re.findall(r'\b\d+\.5\b', why or ''))
    if named and f"{beat['line']:g}" not in named and beat['line'] != row['line']:
        return row
    return beat


def stingy_refusal(play, now, root=None):
    """Rulebook (Dec 5, section 2 item 3): no over into a defense pick_check ranks among the 8 stingiest for that
    stat. Admission only; a posted play stands. Unders, an unknown team or an unreadable ranking pass."""
    if play.get('direction') != 'over':
        return None
    import pick_check
    game = play.get('game') or {}
    opponent = pick_check.opponent_of(game.get('teams') or game, play.get('team'))
    if not opponent:
        return None
    return pick_check.stingy_over_refusal('NBA', opponent, play.get('stat'), 'over', now, root=root or pick_check.ROOT,
                                          reason=play.get('stingyReason'))


def main():
    import argparse
    import run
    import nba_trial
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', required=True, type=Path)
    parser.add_argument('--admit', action='store_true')
    args = parser.parse_args()
    with run.Lock(run.CONF/'run.lock', wait=run.RUN_LOCK_WAIT):
        if args.admit:
            run.sync()
        now = datetime.now(timezone.utc)
        offer = json.loads(args.spec.read_text())
        gap_reason = offer.pop('bookGapReason', None)      # private: never recorded on the play
        if 'selectionMethod' not in offer:
            offer = offer_from(offer, now)
        held = refusal(offer, now)
        if held:
            raise ValueError(held)
        import book_compare
        rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
        compared = book_compare.lines(stored_offers(offer, now, rows), offer['direction'])
        held = book_gap_refusal(offer, now, rows, gap_reason)
        if held:
            raise ValueError(f"{held}. Stored books: {'; '.join(compared)}")
        import gates
        import passed_today
        import release_queue
        import stored_ticket
        ctx = gates.Stores().as_of(now)
        release_queue.merge_context(ctx, run.CONF)
        held = (passed_today.refusal(offer, now) or stored_ticket.overlap_refusal(offer, ctx)
                or stored_ticket.santa_refusal(offer))
        if held:
            raise ValueError(held)
        import daily_checklist
        held = daily_checklist.cap_refusal(offer, now)
        if held:
            raise ValueError(held)
        if offer.get('dailyChef'):
            import daily_potd
            if daily_potd.play_day(offer) in daily_potd.entries(run.ROOT):
                raise ValueError("Today already has its Chef's Pick")
        # Preview runs the same admission checks with nothing written (Dec 16), so a play that previews clean
        # is not refused by admission a minute later.
        nba_trial.record_publish(offer, now, dry_run=not args.admit)
        if args.admit:
            if offer.get('dailyChef'):
                import daily_potd
                daily_potd.reserve_play(offer, run.ROOT, now)
            print(json.dumps({'state': 'admitted', 'id': offer['id'], 'riskUnits': offer['riskUnits'],
                              'commit': run.commit_log(now)}))
        else:
            print(json.dumps({'state': 'reviewed-preview', 'id': offer['id'], 'storedBooks': compared}))


if __name__ == '__main__':
    main()
