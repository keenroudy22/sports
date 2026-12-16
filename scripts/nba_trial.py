"""NBA Trial admission policy and separate append-only record, disabled pending first-card review.

This module makes no feed or social call. Football's publication and record paths
never read this ledger. Opening-night posting integration remains a separate gate.
"""
import math
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import boxscores
import espn_props
import nba_capture
import staking
import nba_pick_policy

STORE=Path(__file__).resolve().parents[1]/'data'/'nba-trial'
OPENING=date(2026,10,20)
EASTERN=ZoneInfo('America/New_York')
ALIGNMENT_FROM=datetime(2026,10,28,14,20,tzinfo=timezone.utc)
# Owner, Dec 16: "one NBA pick per game" is not a rulebook rule for player-prop straights. Two plays from one game
# may post when each has its own case; gates.contradictory_plays still refuses a pair that cannot both win, and the
# same player never posts twice in a day.
SAME_GAME_FROM=datetime(2026,12,16,15,tzinfo=timezone.utc)
# Owner, Dec 8: a straight posts at -101 or shorter, on every route (gates.straight_price_pause for football).
PLUS_MONEY_FROM=datetime(2026,12,8,17,tzinfo=timezone.utc)


def same_game_straights(offer,now,other=None):
    """Whether two of the day's NBA straights may share a game.

    From SAME_GAME_FROM a player prop may share its game with any pick, either order; two team picks still may not.
    Without `other`, answers for the offer alone (a player prop shares with anything)."""
    if now<SAME_GAME_FROM:return False
    return offer.get('marketType')=='player' or (other is not None and other.get('marketType')=='player')


def snapshot(rows):
    published={r['id']:r for r in rows if r.get('type')=='publish'}
    settled={r['id']:r for r in rows if r.get('type')=='settle' and r.get('source') and r.get('result') in ('win','loss','push','void')}
    wins=losses=pushes=0;net=0
    for key,play in published.items():
        final=settled.get(key)
        if not final:continue
        result=final['result']
        wins+=result=='win';losses+=result=='loss';pushes+=result=='push'
        odds=play['odds']
        net += play.get('riskUnits',1)*((100/-odds if odds<0 else odds/100) if result=='win' else -1 if result=='loss' else 0)
    net=round(net,6)
    graded=wins+losses+pushes
    return {'label':nba_pick_policy.label(),'win':wins,'loss':losses,'push':pushes,'graded':graded,
            'units':net,'paused':graded>=30 and net<=-5,
            'promotionReview':graded>=30 and net>=0}


def evaluate(offer, rows, now=None, preview_sent=None, calibration_verified=False, sourced_send_recheck=False):
    now=now or datetime.now(timezone.utc);problems=[]
    try:
        kickoff=boxscores.instant(offer['kickoff']);quoted=boxscores.instant(offer['retrievedAt'])
        game_day=kickoff.astimezone(EASTERN).date()
        if now.astimezone(EASTERN).date()<OPENING or game_day<OPENING:problems.append('opening-night hold')
        if game_day!=now.astimezone(EASTERN).date() or kickoff<=now:problems.append('game-day hold')
        # A sourced delayed send retains the immutable original quote clock,
        # while nba_reviewed_props.refusal(..., send_recheck=True) separately
        # requires a fresh current paired quote at the same line and no worse
        # price.  Do not let the old publication clock contradict that newer
        # release evidence.
        sourced_recheck = (sourced_send_recheck and offer.get('selectionMethod') ==
                            'sourced-nba-primary-prop-v1')
        if ((not sourced_recheck and not timedelta(0) <= now-quoted <= timedelta(hours=4))
                or quoted >= kickoff):
            problems.append('price freshness hold')
        if offer.get('league')!='NBA' or offer.get('seasonType') not in (2,'regular-season'):problems.append('NBA regular-season only')
        if nba_pick_policy.active(now) and not offer.get('eventId'):problems.append('verified game identity required')
        # A reviewed prop may take whichever of the two captured books has the better number; game lines are DraftKings only.
        import nba_reviewed_props
        reviewed=offer.get('marketType')=='player' and offer.get('selectionMethod')==nba_reviewed_props.METHOD
        if (offer.get('marketType') not in ('total','spread','moneyline','player')
                or offer.get('book') not in (nba_reviewed_props.BOOKS if reviewed else ('DraftKings',))):problems.append('market/book hold')
        line=espn_props.number(offer['line'])
        market=offer.get('marketType')
        if market!='player' and any(offer.get(k) is not None for k in ('athleteId','stat','propEvidence')):
            problems.append('prop market identity hold')
        if now >= ALIGNMENT_FROM and not model_agreement(offer):problems.append('moneyline/model direction hold')
        if ((market=='total' and line<=0) or (market=='moneyline' and line!=0)
                or not offer.get('source')):problems.append('line/source hold')
        odds=espn_props.price(offer['odds']);opposite=espn_props.price(offer['oppositeOdds'])
        if not .99<=espn_props.implied(odds)+espn_props.implied(opposite)<=1.15:problems.append('price-pair hold')
        if offer.get('sideVerified') is not True or offer.get('exactLineVerified') is not True:problems.append('exact-side hold')
        if offer.get('roleChecked') is not True or offer.get('roleHold') or offer.get('priceHold') or offer.get('injuryHold'):problems.append('role/price hold')
        if isinstance(offer.get('riskUnits'),bool) or offer.get('riskUnits')!=staking.expected(offer):problems.append('stake policy mismatch')
        if staking.active(now) and offer.get('stakingPolicy')!=staking.policy_for(now,offer.get('lane')):problems.append('current stake policy required')
        prop_verified=False
        sourced=False
        if market=='player':
            import nba_prop_release, nba_reviewed_props
            if offer.get('selectionMethod')==nba_reviewed_props.METHOD:
                reason=nba_reviewed_props.refusal(offer,now,send_recheck=sourced_send_recheck)
                sourced=reason is None
                if reason:problems.append(reason)
            else:
                prop_verified=nba_prop_release.verify(staking.prop_research_copy(offer,now),now)
                if not prop_verified:problems.append('NBA prop evidence/current-source hold')
        calibrated=(prop_verified or calibration_verified is True) and offer.get('calibrated') is True
        if not sourced:
            chance=offer['chance'] if calibrated else offer['rawChance']
            if isinstance(chance,bool) or not isinstance(chance,(float,int)) or not math.isfinite(chance) or not 0<=chance<=1:
                raise ValueError('missing probability')
            if chance-espn_props.implied(odds) < (.04 if calibrated else .06)-1e-9:problems.append('edge hold')
            if not calibrated and chance<.56:problems.append('chance hold')
        today=[]
        for row in rows:
            if row.get('type')=='publish' and row.get('id')==offer.get('id'):problems.append('published ID is immutable')
            if row.get('type')=='publish' and boxscores.instant(row['kickoff']).astimezone(EASTERN).date()==game_day:
                today.append(row)
        replaced=nba_pick_policy.REPLACED.get(game_day.isoformat(),frozenset())
        if len(today)>=nba_pick_policy.daily_cap(now)+len(replaced):
            problems.append('NBA daily pick cap' if nba_pick_policy.active(now) else 'one play per day')
        if (nba_pick_policy.active(now)
                and any(row.get('eventId')==offer.get('eventId') and row.get('id') not in replaced
                        and not same_game_straights(offer,now,row) for row in today)):
            problems.append('one NBA pick per game')
        if market=='player' and offer.get('athleteId') and any(
                str(row.get('athleteId'))==str(offer['athleteId']) and row.get('id') not in replaced for row in today):
            problems.append('one player once a day')
        if now>=PLUS_MONEY_FROM:
            import line_shop
            paused=line_shop.plus_money_refusal(offer.get('odds'))
            if paused:problems.append(paused)
        if snapshot(rows)['paused']:problems.append('30-graded loss pause')
        if not nba_pick_policy.active(now) and (not preview_sent or now-boxscores.instant(preview_sent)<timedelta(hours=2)):problems.append('first-card veto hold')
        if offer.get('ownerVeto'):problems.append('owner veto')
    except (KeyError,ValueError,TypeError,OverflowError):problems.append('missing verified evidence')
    return sorted(set(problems))



def model_agreement(offer):
    """A claimed price edge cannot turn the model's losing side into an NBA ML."""
    if offer.get('marketType') != 'moneyline':
        return True
    snapshot = offer.get('modelSnapshot') or {}
    chance, margin = snapshot.get('homeWinProb'), snapshot.get('margin')
    numeric = lambda n: type(n) in (int, float) and math.isfinite(n)
    if not numeric(chance) or not numeric(margin) or not 0 < chance < 1:
        return False
    direction = offer.get('direction')
    return ((direction == 'home' and chance > .5 and margin > 0)
            or (direction == 'away' and chance < .5 and margin < 0))


def record_publish(offer,now,root=STORE,preview_sent=None,calibration_verified=False,dry_run=False):
    """Admit and append one NBA play. With dry_run, every admission check runs and nothing is written, so a
    preview refuses exactly what admission would (Dec 16: plays passed preview and then failed admission)."""
    rows=[r for p in root.glob('*.jsonl') for r in boxscores.read_store(p)]
    problems=evaluate(offer,rows,now,preview_sent,calibration_verified)
    if problems:raise ValueError('; '.join(problems))
    if staking.active(now):
        import gates, release_queue
        ctx=gates.Stores(root=root.parent.parent).as_of(now)
        conf = Path(os.environ.get('KEENROUDY_CONF', str(Path.home()/'.config/keenroudy'))) if root == STORE else root.parent.parent/'work'
        release_queue.merge_context(ctx, conf)
        refusal=staking.check(offer,ctx)
        if refusal:raise ValueError(refusal)
    required=('id','league','season','seasonType','kickoff','marketType','line','odds','oppositeOdds','book',
              'retrievedAt','rawChance','riskUnits','source')
    row={key:offer[key] for key in required}
    for key in ('eventId','game','reasons','projection','model','direction','stakingPolicy','modelSnapshot',
                'athleteId','team','player','stat','period','chance','calibrated','propEvidence','roleReview','availabilitySource',
                'selectionMethod','sourceReview','dailyChef','stingyReason'):
        if key in offer:row[key]=offer[key]
    row.update(type='publish',series=nba_pick_policy.label(now),publishedAt=boxscores.stamp(now))
    if dry_run:
        return 0
    return nba_capture.append_changed([row],root,lambda r:(r['type'],r['id']))


def preview_svg(game, quote, *, preview=True, direction='under', reason=None, market='total', line=None, odds=None, units=1, series_label=None, published=None):
    """Real stored total quote, clearly labeled layout preview; no admission or invented chance."""
    import ticket_cards
    import ticket_kit
    home,away=game['teams']['home'],game['teams']['away']
    current=quote['current']; selected=current['total'] if market=='total' else current[direction]
    if market=='total':
        first,second=espn_props.price(selected['over']),espn_props.price(selected['under'])
        chosen_line=selected['line']; chosen_odds=selected[direction]
        side=direction.upper()
    elif market=='moneyline':
        first,second=espn_props.price(current['home']['moneyline']),espn_props.price(current['away']['moneyline'])
        chosen_line=0 if line is None else line; chosen_odds=selected['moneyline'] if odds is None else odds
        side=f"{game['teams'][direction]['abbreviation']} MONEYLINE"
    else:
        first,second=espn_props.price(current['home']['spreadPrice']),espn_props.price(current['away']['spreadPrice'])
        chosen_line=selected['spreadLine'] if line is None else line; chosen_odds=selected['spreadPrice'] if odds is None else odds
        side=f"{game['teams'][direction]['abbreviation']} {chosen_line:+g}"
    if not .99<=espn_props.implied(first)+espn_props.implied(second)<=1.15:
        raise ValueError('Preview needs two genuine matching prices')
    data={'kind':'game','featured':False,'seriesLabel':'NBA TRIAL PREVIEW' if preview else (series_label or nba_pick_policy.label()).upper(),
          'away':away['abbreviation'],'home':home['abbreviation'],'team':home['abbreviation'],
          'away_name':away['name'],'home_name':home['name'],'away_logo':None,'home_logo':None,
          'when':'Opening night · Oct 20' if preview else boxscores.instant(game['kickoff']).astimezone(EASTERN).strftime('%b %-d · %-I:%M %p'),
          'when_caps':'OPENING NIGHT · OCT 20' if preview else boxscores.instant(game['kickoff']).astimezone(EASTERN).strftime('%b %-d · %-I:%M %p').upper(),
          'market':market,'line':f"{chosen_line:g}",'odds':chosen_odds,'book':quote['book'],
          'chance':None,'needs':None,'calibrated':False,
          'reason':('Layout preview only. No play posted. Price seen '+quote['retrievedAt'][:10]+'.') if preview else reason,
          'units':units,'photo':None,'team_logo':None,
          'team_colors':{home['abbreviation']:('#17241f','#eef4ec'),away['abbreviation']:('#17241f','#eef4ec')},
          'side':side,'published':published}
    card=ticket_cards.play_card(data)
    problems=ticket_kit.qa(card,'NBA Trial preview')
    if problems:raise ValueError('; '.join(problems))
    return card.svg()
