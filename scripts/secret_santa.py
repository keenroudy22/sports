"""Derive the site-only rollover from reviewed selections and stored finals."""

import re
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import boxscores
from fun_ticket_review import https

START_CENTS = 2000
LAST_DAY = date(2026, 12, 25)
EASTERN = ZoneInfo('America/New_York')
FOOTBALL_PROPS = {'recYds': 'receiving yards', 'rec': 'receptions',
                  'rushYds': 'rushing yards', 'passYds': 'passing yards'}


def return_on_win(cents, odds):
    profit = Decimal(cents) * 100 / abs(odds) if odds < 0 else Decimal(cents) * odds / 100
    return cents + int(profit.quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def grade(play, game, now):
    if not game or boxscores.instant(game['kickoff']) != boxscores.instant(play['startsAt']):
        return None
    observed = boxscores.instant(game['retrievedAt'])
    if not boxscores.instant(play['startsAt']) <= observed <= now:
        return None
    if any(str(game[side]['id']) != play[f'{side}Id'] for side in ('home', 'away')):
        return None
    if play['league'] in ('NBA', 'CBB'):
        if game.get('type') != 2:
            return None
        away, home = game.get('awayScore'), game.get('homeScore')
    else:
        away, home = game['away'].get('score'), game['home'].get('score')
    if any(type(score) is not int or score < 0 for score in (away, home)):
        return None
    side = play['side']
    detail = f'{away}–{home}'
    if play['market'] == 'player':
        players = [p for p in game.get('players', []) if str(p.get('id')) == play['athleteId']]
        if len(players) != 1 or str(players[0].get('team')) != play['teamId']:
            return None
        actual = players[0].get(play['stat'])
        if type(actual) is not int or players[0].get('dnp'):
            return None
        margin = (actual - play['line']) * (1 if side == 'over' else -1)
        detail = f"{actual} {FOOTBALL_PROPS[play['stat']]}"
    elif play['market'] == 'total':
        margin = (home + away - play['line']) * (1 if side == 'over' else -1)
    else:
        margin = (home - away if side == 'home' else away - home) + play.get('line', 0)
    return ('win' if margin > 0 else 'loss' if margin < 0 else 'push', detail)


def build_singles(entries, football, basketball, now, football_revisions=()):
    finals = {(game['league'], str(game['eventId'])): game for game in football}
    finals.update({(league, str(game['eventId'])): game for league, games in basketball.items() for game in games})
    balance, history, current = START_CENTS, [], None
    count = Counter()
    seen = set()
    previous = None
    settled = None
    last_event = None
    run, step = 1, 0
    pass_today = None
    withdrawal_index = None
    for index, play in enumerate(entries):
        if 'withdrawBeforeKickoff' in play:
            if index == withdrawal_index:
                continue
            raise ValueError('Secret Santa withdrawal must immediately follow its original')
        if 'restartAfter' in play:
            if balance or last_event != play['restartAfter']:
                break
            run, step, balance = run + 1, 0, START_CENTS
            continue
        league, event = play['league'], play['eventId']
        key = league, event
        if (league not in ('NFL', 'CFB', 'NBA', 'CBB') or not event.isdigit()
                or key in seen or type(play['odds']) is not int or not -450 <= play['odds'] <= -350):
            raise ValueError('Secret Santa needs a distinct supported single near −400')
        seen.add(key)
        market, side = play['market'], play['side']
        if market == 'player' and (league not in ('NFL', 'CFB') or play.get('stat') not in FOOTBALL_PROPS
                or not isinstance(play.get('athleteId'), str) or not play['athleteId'].isdigit()
                or play.get('teamId') not in (play['homeId'], play['awayId'])):
            raise ValueError('Secret Santa player prop requires an exact supported athlete, team and stat')
        if (market not in ('spread', 'moneyline', 'total', 'player')
                or side not in (('over', 'under') if market in ('total', 'player') else ('home', 'away'))
                or market != 'moneyline' and type(play.get('line')) not in (int, float)
                or market == 'moneyline' and play.get('line', 0) != 0):
            raise ValueError('Invalid Secret Santa market')
        checked, start = (boxscores.instant(play[field]) for field in ('checkedAt', 'startsAt'))
        day = start.astimezone(EASTERN).date()
        count[day] += 1
        if (checked >= start or checked.astimezone(EASTERN).date() != day or day > LAST_DAY
                or count[day] > 2 or previous and checked <= previous):
            raise ValueError('Invalid Secret Santa review or kickoff order')
        previous = start
        sources = play['sources']
        if not sources or any(urlsplit(source['url']).scheme != 'https' for source in sources):
            raise ValueError('Secret Santa requires published research and book evidence')
        if checked > now or not balance or settled and checked < settled:
            break
        ticket = {field: play[field] for field in ('selection', 'matchup', 'startsAt', 'book', 'checkedAt',
                  'odds', 'reason', 'countercase', 'sources')}
        ticket.update(run=run, step=step + 1, balance=balance, winReturn=return_on_win(balance, play['odds']))
        action = entries[index + 1] if index + 1 < len(entries) else {}
        if 'withdrawBeforeKickoff' in action:
            withdrawn = boxscores.instant(action['withdrawnAt'])
            reason = action['reason']
            if (action['withdrawBeforeKickoff'] != event or not checked < withdrawn < start
                    or not isinstance(reason, str) or not reason.strip()):
                raise ValueError('Secret Santa withdrawal needs the exact original and a pregame reason')
            if withdrawn <= now:
                history.append(dict(ticket, result='withdrawn', withdrawnAt=action['withdrawnAt'],
                                    withdrawalReason=reason, after=balance))
                if withdrawn.astimezone(EASTERN).date() == now.astimezone(EASTERN).date():
                    pass_today = reason
                previous = withdrawn
                count[day] -= 1
                withdrawal_index = index + 1
                continue
        step += 1
        if day == now.astimezone(EASTERN).date():
            pass_today = None
        final = grade(play, finals.get(key), now)
        if not final:
            current = ticket
            break
        result, score = final
        after = {'win': ticket['winReturn'], 'loss': 0, 'push': balance}[result]
        final_game = finals[key]
        result_url = (final_game.get('sources') or {}).get('page') or final_game.get('source')
        # The official hoops store retains ESPN event IDs rather than page URLs.
        if (not result_url and league in ('NBA', 'CBB') and final_game.get('state') == 'post'
                and str(final_game.get('eventId')) == event):
            sport = 'nba' if league == 'NBA' else 'mens-college-basketball'
            result_url = f'https://www.espn.com/{sport}/boxscore/_/gameId/{event}'
        if not isinstance(result_url, str) or urlsplit(result_url).scheme != 'https':
            current = ticket
            break
        history.append(dict(ticket, result=result, score=score, after=after, resultUrl=result_url))
        balance = after
        settled = boxscores.instant(final_game['retrievedAt'])
        # A later identical final must not move the settlement past the next review.
        for revision in reversed(football_revisions):
            if (revision['league'], str(revision['eventId'])) != key:
                continue
            if (grade(play, revision, now) != final
                    or not https((revision.get('sources') or {}).get('page') or revision.get('source'))):
                break
            settled = min(settled, boxscores.instant(revision['retrievedAt']))
        last_event = event
    results = Counter(row['result'] for row in history if row['run'] == run)
    return dict(run=run, balance=balance, current=current, history=history, passToday=pass_today,
                wins=results['win'], losses=results['loss'], pushes=results['push'],
                closed=not balance or (not current and now.astimezone(EASTERN).date() > LAST_DAY))


PAIR_FORMAT = 'two-player-rollover-v1'
SLIP_URL = re.compile(r'https://sportsbook\.draftkings\.com/(?:event/\d+)?\?outcomes=[\w%+.\-]+')      # the one-tap button
GOAL_CENTS = 1_000_000
PLAN_WINS = 20
MIN_PAIR_ODDS = -270
# Owner, Nov 30: "you can shift odds to get there and be smarter". The plan aims near -200 a step, so fewer
# wins reach $10,000 and more days can pass. -270 stays the shortest ordinary price; only a finishing step
# whose win return reaches the goal may be shorter.
PLAN_ODDS = -200
HOOPS_PROPS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'fg3m': 'made threes'}
REVIEW_FIELDS = ('workload', 'availability', 'matchup', 'countercase')


def american_price(value):
    return type(value) is int and abs(value) >= 100


def finishes(cents, odds):
    """A finishing step: its full win return reaches the goal (owner: finish with a heavy favorite)."""
    return american_price(odds) and odds >= -1000 and return_on_win(cents, odds) >= GOAL_CENTS


def finishing_odds(cents, goal=GOAL_CENTS):
    """The shortest American price whose full win return still reaches the goal from this balance."""
    profit = goal - cents
    if profit <= 0:
        return None
    if profit >= cents:
        return max(100, -(-100 * profit // cents))
    return -(100 * cents // profit)


def route(state, now, plan_odds=PLAN_ODDS):
    """The Secret Santa route: real settled steps, the open step, then a labeled plan to the goal.
    Planned steps are projections at plan_odds, never picks or a promise; the last one only needs
    the price that lands on the goal. Their target days spread evenly to Christmas Day."""
    run, goal = state['run'], state.get('goalCents', GOAL_CENTS)
    day_of = lambda value: boxscores.instant(value).astimezone(EASTERN).date()
    steps = [dict(step=row['step'], kind=row['result'], before=row['balance'], after=row['after'], odds=row['odds'],
                  day=day_of(row['startsAt']).isoformat())
             for row in state['history'] if row.get('run') == run and row.get('step') and row['result'] != 'withdrawn']
    current = state.get('current')
    if current:
        steps.append(dict(step=current['step'], kind='open', before=current['balance'], after=current['winReturn'],
                          odds=current['odds'], day=day_of(current['startsAt']).isoformat()))
    out = dict(steps=steps, planOdds=plan_odds, goalCents=goal, lastDay=LAST_DAY.isoformat())
    cents = current['winReturn'] if current else state['balance']
    if state.get('closed') or not state['balance'] or cents >= goal:
        return out
    start = day_of(current['startsAt']) + timedelta(days=1) if current else now.astimezone(EASTERN).date()
    plan, step = [], steps[-1]['step'] if steps else 0
    while cents < goal:
        step += 1
        odds = plan_odds if return_on_win(cents, plan_odds) < goal else min(plan_odds, finishing_odds(cents, goal))
        after = return_on_win(cents, odds)
        plan.append(dict(step=step, kind='plan', before=cents, after=after, odds=odds))
        cents = after
    span = max(0, (LAST_DAY - start).days)
    for i, row in enumerate(plan):
        offset = round(i * span / (len(plan) - 1)) if len(plan) > 1 else span
        row['day'] = (start + timedelta(days=offset)).isoformat()
    out['steps'] = steps + plan
    out['planWins'] = len(plan)
    out['passDays'] = max(0, span + 1 - len(plan))
    return out


def team_leg(leg):
    """A team to win instead of a player (Dec 4). Favorites' moneylines cost about 2% at the book; low player overs 6 to 12%."""
    return leg.get('market') == 'moneyline' and not leg.get('athleteId')


def supported_leg(leg):
    """The exact bet a leg names: one player's number, or one of the two teams to win."""
    if leg['homeId'] == leg['awayId'] or leg['teamId'] not in (leg['homeId'], leg['awayId']):
        return False
    if team_leg(leg):
        return (leg['league'] in ('NFL', 'CFB', 'NBA') and leg.get('side') in ('home', 'away')
                and leg['teamId'] == leg[leg['side'] + 'Id'] and not {'stat', 'line'} & set(leg))
    stat_names = FOOTBALL_PROPS if leg['league'] in ('NFL', 'CFB') else HOOPS_PROPS
    return (isinstance(leg['athleteId'], str) and leg['athleteId'].isdigit() and leg['stat'] in stat_names
            and leg['side'] in ('over', 'under') and type(leg['line']) in (int, float) and 0 <= leg['line'] < 2000
            and leg['line'] * 2 == int(leg['line'] * 2))


def pair_ticket(play, day, balance, run, step):
    """Validate the prospective paper original before deriving anything public."""
    legs = play.get('legs', [])
    book, odds = play.get('book'), play.get('odds')
    single = play.get('format') == 'single-player-rollover-v1'
    if (len(legs) != (1 if single else 2) or single and legs[0].get('odds') != odds or book not in ('DraftKings', 'FanDuel') or not american_price(odds)
            or odds < MIN_PAIR_ODDS and not finishes(balance, odds) or play.get('unboosted') is not True or play.get('quoteVerified') is not True
            or not https(play.get('quoteUrl'), book)):
        raise ValueError('Two researched players and an exact qualifying unboosted book ticket are required')
    checked = boxscores.instant(play['checkedAt'])
    starts = []
    keys = set()
    players = set()
    public = []
    for leg in legs:
        league, event = leg['league'], leg['eventId']
        athlete = leg['teamId'] if team_leg(leg) else leg['athleteId']
        key = league, event
        start = boxscores.instant(leg['startsAt'])
        if (leg.get('book') != book or league not in ('NFL', 'CFB', 'NBA', 'CBB') or not isinstance(event, str) or not event.isdigit()
                or key in keys or (league, athlete) in players or not supported_leg(leg) or not american_price(leg.get('odds'))):
            raise ValueError('Each leg needs a distinct fixture and an exact supported player prop or team to win')
        if start.astimezone(EASTERN).date() != day or checked >= start:
            raise ValueError('Both legs must be reviewed before the first start on the same slate')
        review = leg['review']
        reviewed = boxscores.instant(review['checkedAt'])
        if (not timedelta(0) <= checked - reviewed <= timedelta(minutes=90)
                or not all(isinstance(review.get(k), str) and review[k].strip() for k in REVIEW_FIELDS)
                or not all(https(review.get(k)) for k in ('roleSource', 'matchupSource', 'availabilitySource'))
                or not https(leg.get('quoteUrl'), book) or not leg.get('selection') or not leg.get('matchup')):
            raise ValueError('Fresh sourced role, opponent, availability, countercase and same-book price required for each leg')
        starts.append(start)
        keys.add(key)
        players.add((league, athlete))
        public.append({k: leg[k] for k in ('selection', 'matchup', 'startsAt', 'odds')})
    if not isinstance(play.get('reason'), str) or not play['reason'].strip():
        raise ValueError('Missing reviewed ticket rationale')
    return dict(run=run, step=step, selection=legs[0]['selection'] if single else
                'Two-leg parlay' if any(map(team_leg, legs)) else 'Two-player parlay', legs=public,
                startsAt=min(starts).isoformat(), checkedAt=play['checkedAt'], balance=balance,
                winReturn=return_on_win(balance, odds), odds=odds, book=book, reason=play['reason'],
                **({'slipUrl': play['slipUrl']} if SLIP_URL.fullmatch(str(play.get('slipUrl') or '')) else {}))


def pair_leg_final(leg, finals, player_boxes, now):
    league, event = leg['league'], leg['eventId']
    game = finals.get((league, event))
    start = boxscores.instant(leg['startsAt'])
    if (not game or boxscores.instant(game['kickoff']) != start
            or any(str(game[s]['id']) != leg[s + 'Id'] for s in ('home', 'away'))):
        return None
    source = (game.get('sources') or {}).get('page')
    box = game
    if league in ('NBA', 'CBB'):
        if game.get('state') != 'post' or game.get('type') != 2:
            return None
        box = player_boxes.get((league, event))
        if not box or boxscores.instant(box['kickoff']) != start:
            return None
        if set(box.get('teams', {})) != {leg['homeId'], leg['awayId']}:
            return None
        source = box.get('source')
    elif any(type(game[s].get('score')) is not int for s in ('home', 'away')):
        return None
    clocks = [boxscores.instant(row['retrievedAt']) for row in (game, box)]
    if not https(source) or min(clocks) < start or max(clocks) > now:
        return None
    if team_leg(leg):
        scores = {key: (box['teams'][leg[key + 'Id']] if league in ('NBA', 'CBB') else game[key]).get('score')
                  for key in ('home', 'away')}
        if any(type(score) is not int or score < 0 for score in scores.values()) or not any(scores.values()):
            return None
        margin = (scores['home'] - scores['away']) * (1 if leg['side'] == 'home' else -1)
        return dict(result='win' if margin > 0 else 'loss' if margin < 0 else 'push',
                    score=f"{'Won' if margin > 0 else 'Lost' if margin < 0 else 'Tied'} {max(scores.values())}–{min(scores.values())}",
                    resultUrl=source, observed=max(clocks))
    found = [p for p in box.get('players', []) if str(p.get('id')) == leg['athleteId']]
    if len(found) != 1 or str(found[0].get('team')) != leg['teamId']:
        return None
    player = found[0]
    if player.get('dnp') is True:
        result, detail = 'void', 'Did not play'
    else:
        actual = player.get('stats', player).get(leg['stat'])
        if type(actual) is not int:
            return None
        margin = (actual - leg['line']) * (1 if leg['side'] == 'over' else -1)
        result = 'win' if margin > 0 else 'loss' if margin < 0 else 'push'
        detail = f"{actual} {(FOOTBALL_PROPS | HOOPS_PROPS)[leg['stat']]}"
    return dict(result=result, score=detail, resultUrl=source, observed=max(clocks))


def settled_at(leg, final, finals, boxes, revisions, now):
    """When this leg's result was first known. A league can correct a box score days later; the same result saved again
    must not push the settlement past the step that already followed it. A result that changed keeps the later time."""
    league, event = leg['league'], leg['eventId']
    key, parts = (league, event), {False: [], True: []}
    for row in revisions:                                  # stored oldest first; a basketball leg has a final and a box
        name = str(row['eventId'])
        if row['league'] == league and name.split('-')[-1] == event:
            parts['-' in name].append(row)
    times = []
    for boxed, rows in parts.items():
        first = None
        for row in reversed(rows):
            seen = (pair_leg_final(leg, finals, {key: row}, now) if boxed
                    else pair_leg_final(leg, {key: row}, boxes, now))
            if not seen or seen['result'] != final['result']:
                break
            at = boxscores.instant(row['retrievedAt'])
            first = at if first is None else min(first, at)
        if first:
            times.append(first)
    complete = len(times) == (2 if league in ('NBA', 'CBB') else 1)
    return min(final['observed'], max(times)) if complete else final['observed']


def pulled(play, action, now):
    """The pregame withdrawal that directly follows this step, once its time has come; else None."""
    if 'withdrawStep' not in action or action['withdrawStep'] != play['checkedAt']:
        return None
    at, reason = boxscores.instant(action['withdrawnAt']), action.get('reason')
    if (not boxscores.instant(play['checkedAt']) < at < min(boxscores.instant(leg['startsAt']) for leg in play['legs'])
            or not isinstance(reason, str) or not reason.strip()):
        raise ValueError('A withdrawal needs a reason and a time before the first leg starts')
    return {'withdrawnAt': action['withdrawnAt'], 'withdrawalReason': reason} if at <= now else None


def standing(entries):
    """The ledger without steps pulled before they started; those players and games are free again."""
    gone = {entry['withdrawStep'] for entry in entries if isinstance(entry, dict) and 'withdrawStep' in entry}
    return [entry for entry in entries if isinstance(entry, dict) and 'withdrawStep' not in entry
            and not (entry.get('legs') and entry.get('checkedAt') in gone)]


def build(entries, football, basketball, now, basketball_boxes=(), football_revisions=()):
    split = next((i for i, p in enumerate(entries) if p.get('format') == PAIR_FORMAT), len(entries))
    old = build_singles(entries[:split], football, basketball, now, football_revisions)
    if split == len(entries):
        return old
    marker = entries[split]
    if not split or marker.get('restartAfter') != entries[split-1].get('eventId'):
        raise ValueError('The new paper run must identify its preceding original')
    opened = boxscores.instant(marker['openedAt'])
    if opened > now or old['balance'] or old['current'] or old['history'][-1]['result'] != 'loss':
        return old
    finals = {(g['league'], str(g['eventId'])): g for g in football}
    finals.update({(league, str(g['eventId'])): g for league, games in basketball.items() for g in games})
    boxes = {(g['league'], str(g['eventId']).split('-')[-1]): g for g in basketball_boxes}
    history = old['history'].copy()
    balance, run, step = START_CENTS, old['run'] + 1, 0
    ready = opened
    current = None
    days = Counter()
    totals = Counter()
    seen = set()
    rest = entries[split+1:]
    lost = None
    for index, play in enumerate(rest):
        if 'withdrawStep' in play:
            if index and rest[index-1].get('checkedAt') == play['withdrawStep']:
                continue            # read with its original, below
            raise ValueError('A withdrawal must directly follow the step it names')
        if 'restartAfterStep' in play:
            # The owner's direction to run it back (Dec 5): a fresh simulated $20 after a graded loss ends a run.
            opened_at = boxscores.instant(play['openedAt'])
            if opened_at > now:
                break
            if balance or lost != play['restartAfterStep'] or opened_at < ready:
                raise ValueError('A new paper run must follow the graded loss that ended the last one')
            carry, reason = play.get('carryCents'), play.get('reason')
            if carry is None:
                balance, run, step = START_CENTS, run + 1, 0
                totals = Counter()
            else:
                # Owner, Dec 5: "I cashed out" before step 7 lost, then "Santa can start at where we left off yesterday".
                # The step shows as cashed out, and the run goes on from the balance it rode with.
                last = history[-1]
                if (type(carry) is not int or not 0 < carry <= last['balance']
                        or not isinstance(reason, str) or not reason.strip()):
                    raise ValueError('A cash-out carries at most the balance the step rode with, and says why')
                history[-1] = dict(last, result='cashout', after=carry, cashoutReason=reason.strip())
                totals['loss'] -= 1
                totals['cashout'] += 1
                balance = carry
            ready, lost = opened_at, None
            continue
        checked = boxscores.instant(play['checkedAt'])
        if checked > now:
            break
        day = checked.astimezone(EASTERN).date()
        if not balance or balance >= GOAL_CENTS or day > LAST_DAY or checked < ready or days[day] >= 2:
            raise ValueError('Ticket falls outside the open paper rollover')
        step += 1
        ticket = pair_ticket(play, day, balance, run, step)
        keys = {(leg['league'], leg['eventId']) for leg in play['legs']}
        if keys & seen:
            raise ValueError('A new rollover step must use new games')
        withdrawn = pulled(play, rest[index+1] if index + 1 < len(rest) else {}, now)
        if withdrawn:
            # Changed before the first leg started: the original stays in the history, and the step, balance, games
            # and the day's count are as if it had not been placed.
            step -= 1
            history.append(dict(ticket, result='withdrawn', after=balance, **withdrawn))
            ready = boxscores.instant(withdrawn['withdrawnAt'])
            continue
        seen.update(keys)
        days[day] += 1
        grades = [pair_leg_final(leg, finals, boxes, now) for leg in play['legs']]
        if any(g is None for g in grades):
            current = ticket
            break
        results = [g['result'] for g in grades]
        if 'loss' in results:
            result, after = 'loss', 0
        elif results == ['win', 'win']:
            result, after = 'win', ticket['winReturn']
        elif 'win' in results:
            result = 'win'
            after = return_on_win(balance, play['legs'][results.index('win')]['odds'])
        else:
            result, after = 'push', balance
        ready = max(settled_at(leg, g, finals, boxes, football_revisions, now) for leg, g in zip(play['legs'], grades))
        for public, grade_row in zip(ticket['legs'], grades):
            public.update({k: grade_row[k] for k in ('result', 'score', 'resultUrl')})
        history.append(dict(ticket, result=result, after=after))
        totals[result] += 1
        balance = after
        lost = play['checkedAt'] if result == 'loss' else None
    state = dict(run=run, balance=balance, current=current, history=history, passToday=None,
                 wins=totals['win'], losses=totals['loss'], pushes=totals['push'], goalCents=GOAL_CENTS,
                 planWins=PLAN_WINS, targetOdds=MIN_PAIR_ODDS, planOdds=PLAN_ODDS, format=PAIR_FORMAT,
                 closed=not balance or balance >= GOAL_CENTS or (not current and now.astimezone(EASTERN).date() > LAST_DAY))
    state['route'] = route(state, now)
    return state
