"""Map immutable published plays into the reviewed Kitchen Ticket artwork."""
import base64
import math
import re
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pick_card
import record_scope
import ticket_cards
import ticket_kit
import social_units
import x_post

ROOT = Path(__file__).resolve().parents[1]


def _chef_profile():
    """The owner's profile mark is the neutral hero for a personal multi-team lotto."""
    path = ROOT / 'site' / 'kookn-chef.png'
    return 'data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')


def _name(pick):
    title = str(pick.get('title') or '')
    match = re.match(r'^(.*?)\s+(?:OVER|UNDER)\s+\d', title, re.I)
    return match.group(1) if match else str(pick.get('player') or title)


def _logo(team, league, fetch):
    url = pick_card.logo_url(team or {}, league)
    return fetch(url) if url else None


def _colors(team):
    return (team.get('color') or '#2A2F33', team.get('alternateColor') or '#0B0D0F')


def _player_side(pick, game, player_side=None):
    if player_side in ('away', 'home'):
        return player_side
    athlete = str(pick.get('athleteId') or '')
    player = next((row for row in game.get('players') or [] if str(row.get('id')) == athlete), None)
    if player:
        for side in ('away', 'home'):
            if str((game.get(side) or {}).get('id')) == str(player.get('team')):
                return side
    raise ValueError(f"Cannot verify team for player-prop card {pick.get('id')}")


def supporting_reason(pick):
    """Use only saved evidence that actually supports this side; otherwise omit WHY."""
    evidence = pick.get('reasoning') or {}
    direction = str(pick.get('direction') or '').lower()
    line = pick.get('line')
    history = str(evidence.get('history') or '').strip()
    match = re.search(r'(\d+) of (\d+)\s+(over|under)\s+(\d+(?:\.\d+)?)', history, re.I)
    if match and line is not None:
        hits, games, side, threshold = match.groups()
        if int(games) >= 5 and int(hits) / int(games) >= .60 and side.lower() == direction and float(threshold) == float(line):
            return history
    for context in evidence.get('context') or []:
        row = str(context)
        rank = re.search(r'(\d+) of (\d+) this season \(1 is stingiest\)', row, re.I)
        if rank:
            place, total = map(int, rank.groups())
            if total >= 12 and ((direction == 'over' and place / total >= 2 / 3) or
                                (direction == 'under' and place / total <= 1 / 3)):
                return row
        rising = re.search(r'(?:targets|carries|share) up from (\d+(?:\.\d+)?) to (\d+(?:\.\d+)?)', row, re.I)
        if rising and float(rising.group(2)) > float(rising.group(1)):
            return row
    return None


# ESPN's NBA codes mix lengths ("UTAH at CHI" read like a name beside a code). Cards print the familiar three-letter
# scoreboard codes instead, the same aliases the availability feed uses.
NBA_CODES = {'SA': 'SAS', 'GS': 'GSW', 'NY': 'NYK', 'NO': 'NOP', 'UTAH': 'UTA', 'PHO': 'PHX', 'WSH': 'WAS'}


def team_code(team, league, fallback):
    code = str((team or {}).get('abbreviation') or fallback)
    return NBA_CODES.get(code, code) if str(league or '').upper() == 'NBA' else code


def straight_data(pick, game, *, featured=False, player_side=None, art=None, fetch=None, reason=None):
    """Only source numbers from the posted pick; missing calibration stays absent."""
    import daily_potd
    fetch = fetch or pick_card.fetch_data_uri
    league = game.get('league') or str(pick.get('id') or '').split('-')[0]
    away, home = game.get('away') or {}, game.get('home') or {}
    away_code = team_code(away, league, 'AWAY')
    home_code = team_code(home, league, 'HOME')
    logos = (_logo(away, league, fetch), _logo(home, league, fetch))
    prop = pick_card.play_kind(pick) == 'player'
    if prop:
        player_side = _player_side(pick, game, player_side)
    art = art if art is not None else pick_card.artwork(pick, game, player_side=player_side)
    side = pick_card.side_for(pick, game, player_side)
    team = game.get(side) or home
    team_abbr = team_code(team, league, home_code)
    chance_row = pick.get('probabilityAtPublication') or {}
    calibrated = bool(chance_row.get('calibrated') and isinstance(chance_row.get('chance'), (int, float))
                      and isinstance(chance_row.get('breakEven'), (int, float))
                      and chance_row['chance'] > chance_row['breakEven'])
    if reason is None:
        reason = supporting_reason(pick)
    units = pick.get('riskUnits', pick.get('units', 1))
    if not isinstance(units, (int, float)) or units <= 0:
        units = 1
    output = {
        'kind': 'player' if prop else 'game', 'featured': bool(featured),
        'seriesLabel': daily_potd.LABEL.upper() if daily_potd.designation(dict(pick, game=game)) else {'gut_call': 'FULL SEND', 'upset': 'UPSET PICK', 'chef_pick': "CHEF'S PICK"}.get(pick.get('lane'))
                       or ('BEST BET' if pick.get('selectionPolicy') == '2026-10-19-1u-2u' else None),
        'player': _name(pick) if prop else '', 'team': team_abbr,
        'away': away_code, 'home': home_code,
        'away_name': pick_card.team_label(away, league),
        'home_name': pick_card.team_label(home, league),
        'away_logo': logos[0], 'home_logo': logos[1],
        'when': pick_card.felt_when(game), 'when_caps': pick_card.felt_when(game).upper(),
        'market': pick.get('market') or pick.get('marketType'),
        'line': f"{float(pick['line']):g}", 'odds': pick['odds'], 'book': pick['book'],
        'projection': pick.get('projection'),
        'chance': chance_row.get('chance') if calibrated else None,
        'needs': chance_row.get('breakEven') if calibrated else None,
        'calibrated': calibrated, 'reason': reason,
        'published': pick.get('publishedAt') or pick.get('admittedAt') or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'units': float(units), 'photo': (art or {}).get('uri') if (art or {}).get('kind') == 'photo' else None,
        'team_logo': (art or {}).get('uris', [None])[0] if prop and (art or {}).get('kind') == 'logos' else _logo(team, league, fetch),
        'team_colors': {away_code: _colors(away), home_code: _colors(home), team_abbr: _colors(team)},
    }
    direction = str(pick.get('direction') or '').lower()
    if direction in ('over', 'under'):
        output['side'] = direction.upper()
    elif pick.get('marketType') == 'spread':
        number = float(pick['line'])
        output['side'] = f'{pick_card.team_label(team, league).upper()} {number:+g}'
        output['side_short'] = f'{team_abbr} {number:+g}'
    elif pick.get('marketType') == 'moneyline':
        # A full team name plus MONEYLINE can overflow the printed ticket.
        # The matchup directly above supplies the full names, so use the
        # familiar scoreboard code for the compact wager line.
        output['side'] = f'{team_abbr} TO WIN'
    else:
        output['side'] = str(pick.get('title') or '').upper()
    return output


def straight_svg(pick, game, **kwargs):
    data = straight_data(pick, game, **kwargs)
    card = ticket_cards.play_card(data)
    problems = ticket_kit.qa(card, str(pick.get('id') or 'play'))
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


# "Siena -3.5 at Monmouth": a stored side with its opponent written after it (community tickets).
MATCHUP_SUFFIX = re.compile(r'^(?P<bet>.+?(?:[+\-−]\d+(?:\.\d+)?|\s(?:moneyline|to win)))\s+(?P<where>at|vs\.?|@)\s+(?P<opp>\S.*)$', re.I)


def _team_names(team):
    return {str(team.get(key) or '').strip().lower() for key in
            ('school', 'short', 'name', 'shortName', 'displayName', 'location', 'abbreviation')} - {''}


def leg_context(leg, games=None, player_team=None, league=None, with_day=False):
    """(title without an opponent suffix, (opponent, tip time)) for a ticket leg. Only stored facts: the opponent from
    the leg's own title or its stored game, the tip from its kickoff; either part is None when the record lacks it."""
    title = str(leg.get('title') or '')
    opponent = None
    match = MATCHUP_SUFFIX.match(title)
    if match:
        title = match.group('bet').strip()
        opponent = f"{'vs.' if match.group('where').lower().startswith('vs') else 'at'} {match.group('opp').strip()}"
    else:
        game = (games or {}).get(leg.get('gameId')) or {}
        away, home = game.get('away') or {}, game.get('home') or {}
        side = None
        athlete_team = str((player_team or {}).get(pick_card.leg_athlete_id(leg)) or '')
        if athlete_team:
            side = 'away' if str(away.get('id')) == athlete_team else 'home' if str(home.get('id')) == athlete_team else None
        elif away and home:
            subject = ticket_kit.leg_parts(title)[0].strip().lower()
            side = 'away' if subject in _team_names(away) else 'home' if subject in _team_names(home) else None
        if side:
            other = home if side == 'away' else away
            name = pick_card.team_label(other, league or game.get('league'))
            neutral = game.get('neutralSite') or game.get('neutral')
            opponent = f"{'at' if side == 'away' and not neutral else 'vs.'} {name}" if name else None
    tip = None
    if leg.get('kickoff'):
        try:
            when = datetime.fromisoformat(str(leg['kickoff']).replace('Z', '+00:00'))
            if when.tzinfo is not None:
                when = when.astimezone(ZoneInfo('America/New_York'))
                tip = when.strftime('%a %-I:%M %p ET' if with_day else '%-I:%M %p ET')
        except ValueError:
            tip = None
    return title, (opponent, tip)


def fun_data(pick, games, player_team=None, *, fetch=None, art=None):
    """Build a Chef's Special from the exact published ticket and its priced legs."""
    fetch = fetch or pick_card.fetch_data_uri
    normalized = dict(pick, legs=[{'title': leg} if isinstance(leg, str) else leg for leg in pick.get('legs') or []])
    art = art if art is not None else pick_card.ticket_art(normalized, games, player_team, fetch)
    legs = []
    for leg, image in zip(normalized['legs'], art):
        if not isinstance(leg, dict) or not isinstance(leg.get('odds'), (int, float)):
            raise ValueError('fun ticket leg lacks its published price')
        uris = (image or {}).get('uris') or []
        visual = (('photo', image['uri']) if (image or {}).get('kind') == 'photo' else
                  ('logos', *uris[:2]) if len(uris) >= 2 else
                  ('logo', uris[0]) if uris else None)
        legs.append({'title': leg['title'], 'odds': int(leg['odds']), 'art': visual})
    # Each leg's opponent and tip time, when the record has them (the order rail prints them under the bet).
    # The full title stays the leg's title (every list renderer prints it whole); the order rail prints short_title
    # plus the context only when the opponent actually fits on the ticket, so the opponent is never lost.
    tip_days = set()
    for leg in normalized['legs']:
        try:
            when = datetime.fromisoformat(str(leg['kickoff']).replace('Z', '+00:00'))
        except (KeyError, TypeError, ValueError):
            continue
        if when.tzinfo is not None:                  # a zoneless kickoff is skipped, as leg_context skips it
            tip_days.add(when.astimezone(ZoneInfo('America/New_York')).date())
    for out, leg in zip(legs, normalized['legs']):
        short, context = leg_context(leg, games, player_team, pick.get('league'), with_day=len(tip_days) > 1)
        if any(context):
            out['context'] = context
            if short != out['title']:
                out['short_title'] = short
    if len(legs) != len(normalized['legs']):
        raise ValueError('fun ticket art/leg count mismatch')
    starts = [str(leg.get('kickoff')) for leg in normalized['legs'] if leg.get('kickoff')]
    date = ''
    if starts:
        date = datetime.fromisoformat(min(starts).replace('Z', '+00:00')).astimezone(ZoneInfo('America/New_York')).strftime('%a %b %-d').upper()
    ranked = sorted(range(len(normalized['legs'])),
                    key=lambda index: (str(normalized['legs'][index].get('kickoff') or ''), -index), reverse=True)
    hero_index = next((index for index in ranked if (art[index] or {}).get('kind') == 'photo'), None)
    hero_photo = art[hero_index]['uri'] if hero_index is not None else None
    hero_logo = next((((art[index] or {}).get('uris') or [None])[0] for index in ranked
                      if (art[index] or {}).get('kind') == 'logos' and (art[index] or {}).get('uris')), None)
    hero_team = None
    if hero_index is not None:
        leg = normalized['legs'][hero_index]
        game = games.get(leg.get('gameId')) or {}
        athlete_team = str((player_team or {}).get(pick_card.leg_athlete_id(leg)) or '')
        hero_team = next((team for team in (game.get('away'), game.get('home'))
                          if team and str(team.get('id')) == athlete_team), None)
    # A multi-leg ticket spans unrelated teams, so no one team is its hero. Fan the ticket's own players
    # across the panel instead (owner, Nov 30: the big chef face said nothing about the ticket); the chef
    # mark stays only for a ticket with no leg art at all.
    faces = [leg['art'] for leg in legs if leg['art']] if len(legs) > 1 else []
    if len(legs) > 1:
        hero_photo, hero_logo, hero_team = (None if faces else _chef_profile()), None, None
    return {'odds': int(pick['odds']), 'book': pick['book'], 'date': date, 'stake': 10,
            'social_units': social_units.active(pick),
            'parlayStyle': pick.get('parlayStyle') or ('cbb-four' if 'four-on-the-floor' in str(pick.get('id') or '')
                                                            else 'cbb-three' if 'three-point-play' in str(pick.get('id') or '') else None),
            'units': (None if pick.get('personalTicket') and pick.get('riskUnits') is None else float(pick.get('riskUnits', .25))), 'price_estimated': bool(pick.get('priceEstimated')),
            # an owner's personal ticket with no published stake never prints a dollar example (but Four on the Floor)
            'personal_no_stake': bool(pick.get('personalTicket') and pick.get('riskUnits') is None),
            'photo': hero_photo, 'hero_logo': hero_logo, 'hero_team': _colors(hero_team or {}),
            'hero_team_name': team_code(hero_team, pick.get('league') or str(pick.get('id') or '').split('-')[0], 'K') if hero_team else 'K', 'legs': legs, 'faces': faces,
            'published': pick.get('publishedAt') or pick.get('admittedAt')}


def fun_svg(pick, games, player_team=None, **kwargs):
    card = ticket_cards.ticket_card(fun_data(pick, games, player_team, **kwargs))
    problems = ticket_kit.qa(card, str(pick.get('id') or 'fun'))
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def climb_data(pick, games, player_team=None, **kwargs):
    if pick.get('parlayType') != 'ladder':
        raise ValueError('80/20 Climb card needs a published rung')
    info = pick.get('ladder') or {}
    full = info.get('fullRollover') is True
    legs = fun_data(pick, games, player_team, **kwargs)['legs']
    money = float if full else int
    stake, payout = money(info['stake']), money(info['payout'])
    bank_this = int(info.get('bankThisWin', round(payout * .2)))
    return {'social_units': social_units.active(pick), 'full_rollover': full,
            'hide_amounts': social_units.hide_climb_amounts(pick), 'course': info.get('course'),
            'run': int(info['run']), 'step': int(info['step']), 'stake': stake, 'payout': payout,
            'banked': int(info.get('banked') or 0), 'bank_this': bank_this,
            'next_stake': money(info.get('nextStake', payout - bank_this)),
            'goal': int(info.get('goal') or 1000), 'odds': int(pick['odds']), 'book': pick['book'], 'legs': legs}


def climb_card_for(data):
    """A Christmas Tasting Menu course gets the printed holiday menu and a Low & Slow cook (run 7, owner Dec 11)
    gets the roast and its thermometer; every other rung keeps the Climb ticket."""
    if data.get('course') and social_units.low_slow(data):
        return ticket_cards.low_slow_card(data)
    return ticket_cards.tasting_menu_card(data) if data.get('course') else ticket_cards.climb_card(data)


def climb_svg(pick, games, player_team=None, **kwargs):
    card = climb_card_for(climb_data(pick, games, player_team, **kwargs))
    problems = ticket_kit.qa(card, str(pick.get('id') or 'climb'))
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def climb_result_svg(pick, games, player_team=None, **kwargs):
    """Settle a rung from recorded leg results; never infer a miss from the headline."""
    data = climb_data(pick, games, player_team, **kwargs)
    info = pick.get('ladder') or {}
    result = str(pick.get('result') or '').lower()
    if result not in ('win', 'loss', 'push', 'void'):
        raise ValueError('Climb result card needs a recorded result')
    actual = str(pick.get('actual') or '')
    if isinstance(pick.get('settlementLegResults'), list):
        marks = pick['settlementLegResults']
    elif actual.lower().startswith('legs:'):
        marks = [part.strip().lower() for part in actual.split(':', 1)[1].split(',')]
    else:
        marks = ['win'] * len(data['legs']) if result == 'win' else []
    data['leg_results'] = {index: {'win': 'hit', 'loss': 'miss'}.get(mark)
                           for index, mark in enumerate(marks[:len(data['legs'])])}
    data['result'] = result
    data['start'] = int(info.get('start') or 50)
    if result == 'win':
        data['banked'] = int(info.get('bankedAfter') if info.get('bankedAfter') is not None else data['banked'] + data['bank_this'])
        data['complete'] = (info.get('totalAfter') if info.get('totalAfter') is not None
                            else data['banked'] + data['next_stake']) >= int(info.get('finish') or data['goal'])
    card = climb_card_for(data)
    problems = ticket_kit.qa(card, str(pick.get('id') or 'climb-result'))
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def straight_result_data(pick, game, *, art=None, fetch=None, player_side=None):
    """Use the recorded stat or selected-team margin, score and original price."""
    import result_display
    kind = pick_card.play_kind(pick)
    result = pick.get('result')
    if kind not in ('player', 'team') or result not in ('win', 'loss', 'push', 'void'):
        raise ValueError('An individual Final needs a settled straight play')
    value = pick.get('actualValue')
    if result != 'void' and not isinstance(value, (int, float)):
        raise ValueError('An individual Final needs the recorded numeric result')
    fetch = fetch or pick_card.fetch_data_uri
    prop = kind == 'player'
    side = _player_side(pick, game, player_side) if prop else pick_card.side_for(pick, game, player_side)
    art = art if art is not None else pick_card.artwork(pick, game, player_side=side)
    subject, selection = ticket_kit.leg_parts(str(pick.get('title') or ''))
    team_side = not prop and pick.get('marketType') in ('spread', 'moneyline')
    data = {'player': subject if team_side else _name(pick),
            'side': selection if team_side else str(pick['direction']).upper(),
            'line': '' if team_side else f"{float(pick['line']):g}",
            'market': pick.get('market') or pick.get('marketType'),
            'odds': pick['odds'], 'book': pick['book'], 'result': result,
            'final_label': 'FINAL · SCORING MARGIN' if team_side else 'FINAL',
            'score_detail': str(pick.get('actual') or '') if team_side else '',
            'final': value if result != 'void' else 'VOID',
            'margin': f"{result_display.line_distance(pick, value):g}" if result != 'void' else '',
            'photo': (art or {}).get('uri') if (art or {}).get('kind') == 'photo' else None,
            'team_logo': _logo(game.get(side) or {}, game.get('league'), fetch), 'close_line': None}
    units = x_post.units_for(pick)
    if result == 'win':
        if units is None or units <= 0:
            raise ValueError('Cooked preview needs priced won units')
        data['units_won'] = units
    elif result == 'loss':
        data['units_lost'] = units if units is not None and units < 0 else -float(pick.get('riskUnits') or 1)
    return data


def cooked_data(pick, game, **kwargs):
    if pick.get('result') != 'win':
        raise ValueError('Cooked preview needs a won straight play')
    return straight_result_data(pick, game, **kwargs)


def burnt_data(pick, game, **kwargs):
    if pick.get('result') != 'loss':
        raise ValueError('Burnt preview needs a lost straight play')
    return straight_result_data(pick, game, **kwargs)


def straight_final_svg(pick, game, **kwargs):
    data = straight_result_data(pick, game, **kwargs)
    card = ticket_cards.result_card(data, pick['result'] == 'win')
    problems = ticket_kit.qa(card, str(pick.get('id') or 'final'))
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def cooked_svg(pick, game, **kwargs):
    if pick.get('result') != 'win':
        raise ValueError('Cooked preview needs a won straight play')
    return straight_final_svg(pick, game, **kwargs)


def burnt_svg(pick, game, **kwargs):
    if pick.get('result') != 'loss':
        raise ValueError('Burnt preview needs a lost straight play')
    return straight_final_svg(pick, game, **kwargs)


def final_detail(pick):
    """A final stat and exact-line margin, only when the stored result supports the arithmetic."""
    import receipts
    import result_display
    if pick.get('league') == 'CBB' and pick.get('dailyActual'):
        return pick['dailyActual']
    if spread := result_display.spread_detail(pick):
        return spread
    is_prop = pick.get('marketType') == 'prop' or bool(pick.get('athleteId')) or pick.get('kind') == 'props'
    if is_prop:
        rich = result_display.detail(pick)
        if rich:
            return rich
    actual = result_display.clean_actual(pick)
    market = str(pick.get('market') or '')
    market_type = 'prop' if is_prop else str(pick.get('marketType') or '')
    value = pick.get('actualValue')
    if market_type == 'prop':
        match = re.search(r':\s*(-?\d+(?:\.\d+)?)\b', actual)
        value = float(match.group(1)) if match else value
        stat = {'recYds': 'rec yds', 'rec': 'recs', 'passYds': 'pass yds', 'rushYds': 'rush yds',
                'passTD': 'pass TDs', 'rushTD': 'rush TDs', 'recTD': 'rec TDs', 'car': 'carries',
                'att': 'attempts', 'cmp': 'completions', 'targets': 'targets'}.get(market)
        base = f'{float(value):g} {stat}' if isinstance(value, (int, float)) and stat else receipts.result_detail(pick)
    elif market_type == 'total':
        scores = re.findall(r'\b\d+\b', actual)
        if len(scores) == 2:
            value = sum(map(int, scores))
        base = f'Final: {actual}' if actual else receipts.result_detail(pick)
    else:
        base = re.sub(r'^Final: [^:]+: ', 'Final: ', receipts.result_detail(pick))
    line = pick.get('line')
    if pick.get('result') in ('win', 'loss') and isinstance(value, (int, float)) and isinstance(line, (int, float)):
        return f"{base} · {'cleared' if pick['result'] == 'win' else 'missed'} by {result_display.line_distance(pick, value):g}"
    return base


def final_data(rows, day, running=None):
    """One settled day, best bets only; fun tickets and Climb are tracked apart."""
    import receipts
    straight = [pick for pick in rows if pick_card.play_kind(pick) not in ('parlay', 'ladder')]
    if not straight or any(pick.get('result') not in ('win', 'loss', 'push', 'void') for pick in straight):
        raise ValueError('Final preview needs a settled slate of best bets')
    wins = sum(pick['result'] == 'win' for pick in straight)
    losses = sum(pick['result'] == 'loss' for pick in straight)
    result_names = {'win': 'hit', 'loss': 'miss', 'push': 'push', 'void': 'void'}
    try:
        when = date.fromisoformat(str(day))
    except ValueError:
        when = None
    dated = when is not None and when >= receipts.DATED_RECAP_FROM
    # The caption rounds through summarize; the card must show the same net.
    net = x_post.summarize(straight)['units'] if dated else math.fsum(x_post.units_for(pick) or 0 for pick in straight)
    body = [{'result': result_names[pick['result']], 'title': re.sub(r'\s+', ' ', receipts.label(pick)).strip(),
             'detail': ((f"{pick['odds']:+g} {x_post.public_book(pick['book'])} · {pick['riskUnits']:g}u · "
                         if pick.get('combinedOriginalTerms') else '') + final_detail(pick)), 'unit_text':
             (f"{0.0 if pick['result'] == 'void' else x_post.units_for(pick):+.2f}u"
              if pick['result'] == 'void' or x_post.units_for(pick) is not None else 'unavailable')}
            for pick in straight]
    return {'headline': f'{wins}-{losses}', 'day': day, 'rows': body, 'net_units': net,
            'combined': any(pick.get('combinedOriginalTerms') for pick in straight),
            'row_label': 'BEST BETS' if all(record_scope.is_headline(pick) for pick in straight) else 'PLAYS',
            **({'when': f'{when:%a, %b %-d}'.upper(), 'running': running} if dated else {})}


def final_svg(rows, day, running=None):
    card = ticket_cards.final_card(final_data(rows, day, running))
    problems = ticket_kit.qa(card, 'final')
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def daily_result_svg(rows, day, running=None):
    """Keep every new unit-backed fun result on mixed and fun-only daily cards."""
    import receipts
    complete = str(day) >= receipts.COMPLETE_CARD_FROM.isoformat()
    shown = rows if complete else [row for row in rows if not receipts.quiet_parlay_result(row)]
    if len(shown) == len(rows) and not any(row.get('settlementBasis') == 'published-unit-stake-v1' or row.get('family') == 'NBA-alts'
                                         or (complete and pick_card.play_kind(row) in ('ladder', 'parlay')) for row in rows):
        return final_svg(rows, day, running)
    if not rows or any(row.get('result') not in receipts.MARKS for row in rows):
        raise ValueError('Complete graded daily card required')
    from result_display import DAILY_RECAP_ONLY_FROM
    kinds = [pick_card.play_kind(row) for row in rows]
    private = [kind == 'ladder' and str(day) >= DAILY_RECAP_ONLY_FROM.isoformat() for kind in kinds]
    values = [None if hide else 0 if row['result'] == 'void' else x_post.units_for(row)
              for row, hide in zip(rows, private)]
    public_values = [value for value, hide in zip(values, private) if not hide]
    totals = []
    if complete:
        for label, group in (('STRAIGHTS', ('player', 'team')), ('PARLAYS', ('parlay',)), ('CLIMB', ('ladder',))):
            unit_rows = [value for kind, value, hide in zip(kinds, values, private) if kind in group and not hide]
            if unit_rows and all(value is not None for value in unit_rows):
                totals.append(f"{label} {math.fsum(unit_rows):+.2f}u")
    card = ticket_cards.final_card({
        'headline': 'DAILY FINAL', 'row_label': 'PLAYS', 'day': day,
        'subheading': (f'{ticket_cards.count_label(len(rows), "PLAYS")} TOTAL · {receipts.record_text(x_post.summarize(rows))}'
                       if len(shown) < len(rows) else None),
        'net_units': (math.fsum(public_values) if public_values and all(value is not None for value in public_values) else None),
        'net_label': 'STRAIGHTS + PARLAYS NET' if any(private) else 'NET',
        'category_units': ' · '.join(totals),
        'rows': [{'result': {'win': 'hit', 'loss': 'miss', 'push': 'push', 'void': 'void'}[row['result']],
                  'title': (row.get('dailyCaptionSelection') if complete else None) or receipts.label(row),
                  'detail': (f"{int(row['odds']):+d} {x_post.public_book(row['book'])} · {receipts.result_detail(row)}"
                             if pick_card.play_kind(row) == 'parlay' else row.get('dailyActual') or final_detail(row)),
                  'unit_text': f'{value:+.2f}u' if value is not None else None, 'hide_units': hide}
                 for row, value, hide in zip(rows, values, private) if complete or not receipts.quiet_parlay_result(row)],
    })
    problems = ticket_kit.qa(card, 'daily-final-'+day)
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def cooked_ticket_data(pick, games=None, player_team=None, **kwargs):
    """A ticket whose every leg won, as the COOKED card's data: the original legs with what each finished with."""
    import receipts
    marks = receipts.leg_results(pick)
    if (pick.get('result') != 'win' or len(marks) < 2 or any(mark != 'win' for mark in marks)
            or receipts.repriced_odds(pick) is not None):
        return None
    try:
        data = fun_data(pick, games or {}, player_team, **kwargs)
    except (KeyError, TypeError, ValueError):
        return None       # an older ticket without priced, titled legs keeps the plain list
    for index, leg in enumerate(data['legs']):
        leg['made'] = receipts.leg_made(pick, index).upper()
    data['settled'] = pick.get('settledAt')
    data['lotto'] = receipts.label(pick).endswith('lotto')
    return data


def fun_final_svg(pick, games=None, player_team=None, **kwargs):
    """Render the settled fun ticket through the same art guard as other Finals. A clean sweep is the green
    COOKED card (owner, Dec 3); every other outcome keeps the leg-by-leg list."""
    import nba_fun_record
    import receipts
    result = pick.get('result')
    allowed = ('win', 'loss', 'push', 'void') if receipts.supports_neutral_fun_final(pick) else ('win', 'loss')
    if not receipts.has_fun_final(pick) or result not in allowed:
        raise ValueError('Individual fun Final needs a settled ticket and every original leg grade')
    cooked = cooked_ticket_data(pick, games, player_team, **kwargs)
    if cooked:
        card = ticket_cards.cooked_ticket_card(cooked)
        problems = ticket_kit.qa(card, str(pick['id']))
        if problems:
            raise ValueError('; '.join(problems))
        return card.svg()
    units = 0 if result == 'void' else x_post.units_for(pick)
    headline = {'win': 'TICKET WON', 'loss': 'TICKET LOST', 'push': 'TICKET PUSH', 'void': 'TICKET VOID'}[result]
    detail = f"{receipts.fun_final_price(pick)} · {receipts.result_detail(pick)}"
    rows = [{'result': {'win': 'hit', 'loss': 'miss', 'push': 'push', 'void': 'void'}[result],
             'title': receipts.label(pick), 'detail': detail,
             'unit_text': f'{units:+.2f}u' if units is not None else None}]
    actuals = pick.get('settlementLegActuals')
    marks = receipts.leg_results(pick)
    detailed = (isinstance(actuals, list) and len(actuals) == len(pick.get('legs') or [])
                and len(marks) == len(actuals)
                and all(isinstance(leg, dict) and isinstance(leg.get('line'), (int, float))
                        and (leg.get('player') or nba_fun_record.team_leg(leg)) and leg.get('market')
                        for leg in pick['legs']))
    if detailed:
        import prop_ticket_review
        stats = prop_ticket_review.STATS.get(pick.get('league'), {})
        if pick.get('league') == 'NBA':             # an NBA ticket may hold football legs too
            stats = {**prop_ticket_review.STATS['NFL'], **stats}
        rows = []
        for leg, actual, mark in zip(pick['legs'], actuals, marks):
            if nba_fun_record.team_leg(leg):
                shown = (f"Final: {'won' if actual > 0 else 'lost'} by {abs(actual):g}"
                         if type(actual) in (int, float) and actual else mark.upper())
                rows.append({'result': {'win': 'hit', 'loss': 'miss', 'push': 'push', 'void': 'void'}[mark],
                             'title': leg['title'], 'detail': shown, 'hide_units': True})
                continue
            period = ' · 1Q' if leg.get('period') == '1Q' else ''
            stat = stats.get(leg['market'], leg['market'])
            milestone = leg.get('milestone')
            threshold = milestone if type(milestone) in (int, float) else leg['line']
            selection = f'{milestone:g}+' if type(milestone) in (int, float) else f"{leg['direction'].upper()} {leg['line']:g}"
            shown = (f"Final: {actual:g} {stat}{period} · {'cleared' if mark == 'win' else 'missed'} by {abs(actual-threshold):g}"
                     if type(actual) in (int, float) and mark in ('win', 'loss') else f'{stat}{period} · {mark.upper()}')
            rows.append({'result': {'win': 'hit', 'loss': 'miss', 'push': 'push', 'void': 'void'}[mark],
                         'title': f"{leg['player']} {selection}",
                         'detail': shown, 'hide_units': True})
    card = ticket_cards.final_card({
        'headline': headline,
        'row_label': 'LEGS' if detailed else 'FUN TICKET',
        **({'subheading': f"{receipts.fun_final_price(pick)} · {len(rows)} LEGS"} if detailed else {}),
        'net_units': units,
        'rows': rows,
    })
    problems = ticket_kit.qa(card, str(pick['id']))
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def prep_svg(prep, *, fetch=None):
    """Render a research-only Prep List from the site's already checked rows."""
    from datetime import date
    fetch = fetch or pick_card.fetch_data_uri
    rows = []
    for source in prep.get('rows') or []:
        league = source.get('league')
        athlete = str(source.get('athleteId') or '')
        sport = 'nfl' if league == 'NFL' else 'college-football' if league == 'CFB' else None
        photo = fetch(pick_card.HEADSHOT.format(sport=sport, athlete=athlete)) if sport and athlete else None
        units = ' '.join(ticket_kit.STAT_UNITS.get(source.get('stat'), (source.get('stat') or 'STAT',)))
        games, hits = source.get('games'), source.get('hits')
        if not isinstance(games, int) or not isinstance(hits, int) or games < 1 or not 0 <= hits <= games:
            raise ValueError('Prep List requires an exact stored hit count')
        rows.append({'player': source['player'],
                     'selection': f"{str(source['direction']).upper()} {float(source['line']):g} {units}",
                     'hits': f'{hits}/{games}', 'odds': source['odds'], 'book': source['book'],
                     'clears': bool(source.get('clears')), 'photo': photo,
                     'team_color': source.get('teamColor') or '#2A2F33',
                     'league': league, 'dvp': source.get('dvp'), 'vsQuality': source.get('vsQuality'),
                     'includesPriorSeason': bool(source.get('includesPriorSeason'))})
    if not rows:
        raise ValueError('Prep List has no checked rows')
    day = date.fromisoformat(prep['day'])
    card = ticket_cards.prep_card({'day': f'{day:%a %b} {day.day}', 'rows': rows,
                                   'stub': 'RESEARCH · NOT A BET'})
    problems = ticket_kit.qa(card, 'prep-list')
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def research_list_svg(choice, *, art=None):
    """Render any approved research family on the Kitchen Ticket list."""
    rows = []
    art = art or {}
    kind = str(choice.get('kind') or '')
    right_label = {
        'end-zone': 'INSIDE THE 10',
        'season': 'HIT RATE',
        'matchup': 'HIT RATE',
        'upset': 'MY % / VEGAS %',
        'spread-dog': 'MY % / VEGAS %',
        'numbers': 'MY TOTAL',
    }.get(kind, 'THE NUMBER')
    for index, source in enumerate((choice.get('rows') or [])[:5]):
        subject = str(source.get('title') or source.get('player') or '').strip()
        if not subject:
            raise ValueError('Research list row needs a subject')
        metric = str(source.get('metric') or '').strip()
        price_text = str(source.get('price') or '').strip()
        detail = str(source.get('detail') or '').strip()
        if kind in ('season', 'matchup'):
            subject, selection = ticket_kit.leg_parts(subject)
            right = f"{source.get('hits')}/{source.get('games')}" if isinstance(source.get('hits'), int) and isinstance(source.get('games'), int) else metric
            line = ' · '.join(x for x in (selection, price_text) if x)
            detail = detail if kind == 'matchup' else ''
        elif kind == 'end-zone':
            right = price_text.replace(' inside the 10', '')
            labels = []
            if source.get('tdLean'):
                labels.append('ANYTIME TD LEAN')
            if source.get('firstTdDart'):
                labels.append('FIRST TD DART')
            # Separate the editorial calls from the workload so both remain legible.
            line = ' + '.join(labels) if labels else metric
            detail = metric if labels else ''
        elif kind == 'upset':
            match = re.search(r'(\d+)%.*?(\d+)%', str(source.get('copyMetric') or metric))
            right = f'{match.group(1)}% / {match.group(2)}%' if match else metric
            line = ' '.join(x for x in (price_text, str(source.get('book') or '')) if x)
            detail = ''
        elif kind == 'numbers':
            right = metric.removeprefix('Mine ').strip()
            line = ' · '.join(x for x in (price_text, str(source.get('book') or '')) if x)
        else:
            match = re.search(r'(\d+)%.*?(\d+)%', metric)
            right = f'{match.group(1)}% / {match.group(2)}%' if match else metric
            line = ' '.join(x for x in (price_text, str(source.get('book') or '')) if x)
            detail = ''
        rows.append({'subject': subject, 'line': line, 'right': right, 'detail': detail,
                     'art': art.get(index), 'team_color': source.get('teamColor') or '#2A2F33'})
    card = ticket_cards.research_list_card({'title': choice.get('title'), 'kicker': choice.get('kicker'),
                                            'right_label': right_label, 'rows': rows,
                                            'stub': 'RESEARCH · NOT A BET'})
    problems = ticket_kit.qa(card, f"research-{kind or 'list'}")
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def end_zone_svg(choice, *, fetch=None):
    """Render a real, named game's End-Zone Work in the Kitchen Ticket family."""
    fetch = fetch or pick_card.fetch_data_uri
    rows = []
    for source in choice.get('rows') or []:
        athlete = str(source.get('athleteId') or '')
        photo = fetch(pick_card.HEADSHOT.format(sport='nfl', athlete=athlete)) if athlete else None
        metric = str(source.get('metric') or '')
        inside = str(source.get('price') or '')
        red = re.fullmatch(r'(\d+) red-zone opportunities', metric)
        ten = re.fullmatch(r'(\d+) inside the 10', inside)
        if not red or not ten or not str(source.get('title') or '').strip():
            raise ValueError('End-Zone Work needs stored player and opportunity counts')
        rows.append({'player': source['title'], 'photo': photo,
                     'redZone': int(red.group(1)), 'inside10': int(ten.group(1))})
    card = ticket_cards.end_zone_card({'game': choice['game'], 'rows': rows})
    problems = ticket_kit.qa(card, 'end-zone-work')
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()


def daily_straight_svg(snapshot, games):
    """Every frozen official straight on one neutral Kitchen Ticket summary."""
    import daily_straight_card
    from datetime import date
    rows = snapshot['rows']
    if snapshot.get('version') != 1 or daily_straight_card.signature(rows) != snapshot.get('fingerprint'):
        raise ValueError('Combined straight-card terms do not match their snapshot')
    body = []
    for row in rows:
        if daily_straight_card.terms(row) != row:
            raise ValueError('Combined straight card needs complete original terms')
        body.append({'title': daily_straight_card.row_label(row, games),
                     'detail': daily_straight_card.price(row)})
    card = ticket_cards.daily_straight_card({'day': date.fromisoformat(snapshot['day']).strftime('%A, %b %-d'),
                                            'rows': body})
    problems = ticket_kit.qa(card, 'daily-straights')
    if problems:
        raise ValueError('; '.join(problems))
    return card.svg()
