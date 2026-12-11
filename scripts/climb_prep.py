"""Private next-day Climb shortlist from current captured evidence; never a release."""
import argparse
import json
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
import boxscores
import gates
import game_alternates
import ladder
import pricing
import parlay
from itertools import combinations


def two_leg_options(legs, now, supported=False, limit=8, mixed_review=False, target=ladder.TARGET):
    """Bounded private shortlist. Derived cross-game odds are not a book receipt.

    Mixed NFL/CFB pairs require the explicit sourced route. Watch-list model support is
    not established performance, admission or permission to publish.
    """
    grouped={}
    for leg in legs:
        if (leg.get('alternate') is not True or leg.get('book') not in ladder.SLUGS
                or not ladder.LEG_PRICES[0] <= leg['odds'] <= ladder.LEG_PRICES[1]):
            continue
        grouped.setdefault((leg['league'],leg['book'],leg['gameId']),[]).append(leg)
    pool=[]
    for rows in grouped.values():
        rows.sort(key=lambda r:(len(r.get('holds',[])),-r.get('rawChance',0),r['title'],r['odds']))
        pool.extend(rows[:4])
    options=[]
    for a,b in combinations(pool,2):
        mixed = a['league'] != b['league']
        if mixed and not (mixed_review and now >= ladder.MIXED_REVIEW_FROM and {a['league'], b['league']} == {'NFL', 'CFB'}):
            continue
        if a['gameId']==b['gameId'] or a['book']!=b['book']:
            continue
        price=parlay.american(parlay.decimal(a['odds'])*parlay.decimal(b['odds']))
        if not target[0] <= price <= target[1]:continue
        if supported and a['chance']*b['chance'] <= pricing.break_even(price):continue
        holds=sorted(set(a.get('holds',[])+b.get('holds',[])))
        options.append(dict(book=a['book'],league='NFL/CFB' if mixed else a['league'],derivedOdds=price,
            priceBasis='Product of separate cross-game prices; final ticket price needs confirmation',
            status='supported-watch' if supported else 'evidence-held-watch',planningOnly=True,
            legs=[a,b],holds=holds,
            releaseChecks=['Fresh game-day prices and news','Exact ticket price',
                           'Normal admission, exposure and one-open-step checks']))
    midpoint = sum(target) / 2
    options.sort(key=lambda r:(len(r['holds']),abs(r['derivedOdds']-midpoint),
                               r['book'],tuple(l['title'] for l in r['legs'])))
    return options[:limit]


def source_review_options(legs, now, limit=8, full=False, run=None):
    """Price-only drafts for the approved sourced review; never model approval."""
    grouped={}
    for leg in legs:
        if leg.get('book') not in ladder.SLUGS or not ladder.LEG_PRICES[0]<=leg['odds']<=ladder.LEG_PRICES[1]:continue
        grouped.setdefault((leg['league'],leg['book'],leg['gameId'],leg['team']),[]).append(leg)
    pool=[]
    target = ladder.rollover_target(run) if full else ladder.TARGET   # Low & Slow (run 7): -450 to -350
    preferred_leg = parlay.american(parlay.decimal(sum(target) / 2) ** .5) if full else -400
    for rows in grouped.values():
        # Two quoted rungs per team near the preferred two-leg price shape.
        rows.sort(key=lambda r:(abs(r['odds']-preferred_leg),r['line']))
        pool.extend(rows[:2])
    result=two_leg_options(pool,now,limit=limit,mixed_review=True,target=target)
    if full:
        singles = [dict(book=leg['book'], league=leg['league'], derivedOdds=leg['odds'],
                        priceBasis='Captured alternate price; exact sportsbook offer needs confirmation',
                        legCount=1, planningOnly=True, legs=[leg], holds=leg.get('holds', []),
                        releaseChecks=['Fresh game-day price and news', 'Exact unboosted sportsbook offer'])
                   for leg in legs if leg.get('alternate') is True and leg.get('book') in ladder.SLUGS
                   and target[0] <= leg['odds'] <= target[1]]
        singles.sort(key=lambda row: (len(row['holds']), abs(row['derivedOdds'] - sum(target) / 2),
                                      row['book'], row['legs'][0]['title']))
        result = singles[:limit // 2] + result
    for option in result:
        option.update(status='source-review-needed',reviewRoute='sourced-climb-review-v1')
        option['releaseChecks']+=['Sourced matchup/availability reason and countercase for each leg','Existing reviewed-ticket admission; no probability/EV claim']
    return result[:limit]


def multi_leg_drafts(legs, counts, target, *, style, ideal_leg=-225, limit=4):
    """Separate big-slate fun-ticket drafts from the two-leg Climb.

    These are price-shape research only. Separate cross-game prices are
    multiplied for sorting, but the sportsbook's visible combined ticket is
    still required before anything can be released.
    """
    grouped={}
    for leg in legs:
        if (leg.get('alternate') is not True or leg.get('book') not in ladder.SLUGS
                or not ladder.LEG_PRICES[0] <= leg.get('odds',0) <= ladder.LEG_PRICES[1]):
            continue
        league = 'football' if style == 'daily-double' else leg['league']
        grouped.setdefault((league,leg['book']),{}).setdefault(leg['gameId'],[]).append(leg)
    options=[]
    for (league,book),games in grouped.items():
        # One leg per game keeps the derived cross-game price meaningful. Keep
        # the bounded pool diverse and near the requested ticket shape.
        pool=[]
        for rows in games.values():
            rows.sort(key=lambda row:(len(row.get('holds',[])),abs(row['odds']-ideal_leg),row['title']))
            pool.append(rows[0])
        pool.sort(key=lambda row:(len(row.get('holds',[])),abs(row['odds']-ideal_leg),row['kickoff'],row['title']))
        pool=pool[:12]
        for count in counts:
            if len(pool)<count:continue
            for chosen in combinations(pool,count):
                dec=1.0
                for leg in chosen:dec*=parlay.decimal(leg['odds'])
                price=parlay.american(dec)
                if not target[0] <= price <= target[1]:continue
                holds=sorted(set(sum((leg.get('holds',[]) for leg in chosen),[])))
                leagues={leg['league'] for leg in chosen}
                options.append(dict(book=book,league=chosen[0]['league'] if len(leagues)==1 else 'NFL/CFB',
                    legs=list(chosen),derivedOdds=price,
                    legCount=count,planningOnly=True,status='source-review-needed',
                    parlayType='longshot',parlayStyle=style,reviewRoute='sourced-fun-ticket-review-v1',
                    priceBasis='Product of separate cross-game prices; exact sportsbook ticket price required',
                    holds=holds,releaseChecks=['Fresh game-day prices and news',
                        'Exact same-book combined ticket price','Current role and availability review per leg',
                        'Normal fun-ticket admission and delivery; no probability/EV claim']))
    midpoint=sum(target)/2
    options.sort(key=lambda row:(len(row['holds']),abs(row['derivedOdds']-midpoint),row['legCount'],
                                 row['book'],tuple(leg['title'] for leg in row['legs'])))
    return options[:limit]


def prepare(ctx, now, day=None):
    day = day or gates.eastern_date(now)+timedelta(days=1)
    out=[];supported_legs=[];watch_legs=[];review_legs=[]
    confirmed=ladder.confirmed_at()
    for game in sorted(ctx.games.values(),key=lambda g:(g['kickoff'],g['id'])):
        if game.get('state') != 'pre' or gates.when(game['kickoff']) <= now:
            continue
        if game.get('league') not in ('NFL','CFB') or gates.eastern_date(gates.when(game['kickoff'])) != day:
            continue
        snap=ctx.snapshot(game['id'])
        quotes=[]
        for book,side,line,price,at,_ in game_alternates.quotes(ctx.prop_odds.get(game['id']) or {}):
            try:
                desk=pricing.price(snap,'spread',side,line,price) if snap else None
            except (KeyError,TypeError,ValueError):
                desk=None
            rate=ladder.segment_hit_rate(ctx,game['league'],'spread',ladder.BOOKS.get(book),price,side)
            holds=[]
            if not desk: holds.append('No usable current model snapshot')
            elif desk['rawChance'] < ladder.MANUAL_RAW_CHANCE: holds.append('Model support below Climb requirement')
            if rate is None: holds.append('Alternate-spread results have not established an open segment')
            try:
                if not timedelta(0) <= now-gates.when(at) <= ladder.GAME_FRESH: holds.append('Quote needs refresh')
            except (TypeError,ValueError): holds.append('Quote time missing')
            if not ladder.LEG_PRICES[0] <= price <= ladder.LEG_PRICES[1]:holds.append('Outside individual Climb price band')
            if desk and rate is not None and min(desk['rawChance'],rate)<=desk['breakEven']:
                holds.append('Supported chance does not cover price')
            row=dict(team=game[side]['short'],line=line,odds=price,book=book,observedAt=at,
                projection=desk['projection'] if desk else None,holds=holds)
            quotes.append(row)
            if ladder.LEG_PRICES[0]<=price<=ladder.LEG_PRICES[1]:
                main_spread = ((((ctx.odds.get(game['id']) or {}).get('books') or {}).get(book) or {})
                               .get('spread') or {}).get('home')
                main_line = ((main_spread if side == 'home' else -main_spread)
                             if isinstance(main_spread, (int, float)) else None)
                review_legs.append(dict(team=game[side]['short'],line=line,odds=price,
                    book=ladder.BOOKS.get(book),observedAt=at,gameId=game['id'],league=game['league'],
                    kickoff=game['kickoff'],title=f"{game[side]['short']} {pricing.signed(line)}",alternate=True,
                    marketType='spread',direction=side,mainLine=main_line,marketWindow='Full game',
                    holds=['Unreviewed price option; current matchup/news research and exact final ticket price required']+
                          (['Quote needs refresh'] if 'Quote needs refresh' in holds else [])))
            if desk and desk['rawChance']>=ladder.MANUAL_RAW_CHANCE:
                watch_legs.append(dict(row,book=ladder.BOOKS.get(book),gameId=game['id'],league=game['league'],
                    kickoff=game['kickoff'],title=f"{game[side]['short']} {pricing.signed(line)}",
                    alternate=True,rawChance=desk['rawChance']))
        supported=ladder.alternate_spread_legs(game,ctx,now)
        props=ladder.legs_for_game(game,ctx.prop_odds.get(game['id']),ctx,now,confirmed,proven=True)
        raw_props=ladder.legs_for_game(game,ctx.prop_odds.get(game['id']),ctx,now,confirmed,proven=False)
        for leg in raw_props:
            if leg.get('alternate') is not True:continue
            rate=ladder.segment_hit_rate(ctx,game['league'],leg['market'],leg['book'],leg['odds'],leg['direction'])
            holds=[]
            if rate is None:holds.append('Alternate-prop results have not established an open segment')
            elif min(leg['rawChance'],rate)<=leg['implied']:holds.append('Supported chance does not cover price')
            if not ladder.strict_legs([leg],getattr(ctx,'policy',{}),now,game['league']):
                holds.append('Learned direction safety flag remains active')
            watch_legs.append(dict(leg,league=game['league'],holds=holds))
        eligible=ladder.strict_legs(supported+props,getattr(ctx,'policy',{}),now,game['league'])
        supported_legs.extend(dict(leg,league=game['league']) for leg in eligible)
        out.append(dict(gameId=game['id'],matchup=f"{game['away']['name']} at {game['home']['name']}",
            kickoff=game['kickoff'],alternateSpreads=quotes,supportedSpreadLegs=len(supported),
            supportedPropLegs=len(props),roleEligiblePropWatch=len(raw_props),
            coverageHold=None if quotes else 'No complete current two-sided alternate spread ladder captured'))
    where = ladder.state(*ladder.with_nba(ctx), now)
    full = now >= ladder.FULL_ROLLOVER_FROM and where['fullRollover']
    supported_options=two_leg_options(supported_legs,now,supported=True) if not full else []
    big_slate=len(out)>=8
    return dict(asOf=gates.stamp(now),targetDate=day.isoformat(),planningOnly=True,games=out,
                twoLegOptions=supported_options,
                evidenceHeldOptions=two_leg_options(watch_legs,now) if not full and not supported_options else [],
                sourceReviewOptions=source_review_options(review_legs,now,full=full,run=where['run']),
                dailyDoubleDrafts=multi_leg_drafts(review_legs,(2,),(-110,110),style='daily-double',ideal_leg=-240),
                shortParlayDrafts=multi_leg_drafts(review_legs,(3,4),(200,1500),style='short',ideal_leg=-250) if big_slate else [],
                lottoDrafts=multi_leg_drafts(review_legs,(6,7,8),(1500,20000),style='lotto',ideal_leg=-190) if big_slate else [],
                releaseReady=False,
                nextAction='Refresh prices, news and models at existing game-day morning checks; release only through normal admission and delivery.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='work/climb-prep.json')
    parser.add_argument('--target-date',type=date.fromisoformat)
    args=parser.parse_args()
    now=datetime.now(timezone.utc)
    report=prepare(gates.Stores().as_of(now),now,day=args.target_date)
    boxscores.write_json(Path(args.output),report)
    print(json.dumps(dict(path=args.output,targetDate=report['targetDate'],games=len(report['games']),
        alternateSpreads=sum(len(g['alternateSpreads']) for g in report['games']),
        supported=sum(g['supportedSpreadLegs']+g['supportedPropLegs'] for g in report['games']))))
