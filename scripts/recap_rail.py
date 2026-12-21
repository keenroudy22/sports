#!/usr/bin/env python3
"""The morning recap as a swipe post on X (owner, Dec 4: "If we did this for our recaps").

The first image is the whole day, every straight with its price and what happened, hit or miss. The next ones are up
to three of those plays as order slips with the player's last ten games. Discord keeps the one-card recap. If these
images are missing for any reason the recap goes out with its usual card.
"""
import hashlib
import json
import re
from datetime import date, timedelta
from pathlib import Path

import boxscores
import gates
import pick_card
import x_post

ROOT = Path(__file__).resolve().parents[1]
FROM = date(2026, 12, 4)
SLIPS = 3            # with the cover, the four images an X post held until Dec 19
EVERY_SLIP = 5       # from swipe_cards.MANY_FROM a post holds more, so every straight gets its slip (owner, Dec 20)
MIN_GAMES = 4
# Give the website a chance to finish drawing them; after this the recap goes with its one card.
WAIT_UNTIL = timedelta(minutes=45)
WORDS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'rec': 'catches', 'recYds': 'receiving yards',
         'rushYds': 'rushing yards', 'passYds': 'passing yards', 'car': 'carries', 'cmp': 'completions',
         'att': 'pass attempts'}
RUN_AND_CATCH = ('rec', 'recYds', 'rushYds', 'car')
SINGULAR = {'catches': 'catch', 'carries': 'carry'}


def stat_of(row):
    return row.get('stat') if row.get('league') == 'NBA' else row.get('market')


def _store(league, season, root):
    path = (root / 'data/sport-box' / f'nba-{season}.jsonl' if league == 'NBA'
            else root / 'data/boxscores' / f'{league.lower()}-{season}.jsonl')
    return boxscores.latest(boxscores.read_store(path)) if path.exists() else {}


def _rows(box):
    return [(p, p.get('stats') if 'stats' in p else p) for p in box.get('players') or []]


def _event(row):
    return str(row.get('eventId') or (row.get('gameIds') or [''])[0]).split('-')[-1]


def _season(row):
    kickoff = gates.when(row['kickoff'])
    if row['league'] == 'NBA':
        return kickoff.year + (kickoff.month >= 7)          # 2026-27 is stored as 2027
    return kickoff.year - (kickoff.month <= 2)              # bowls and playoffs belong to the season before


def awaiting_box(receipt, root=ROOT):
    """Graded player plays whose game has no stored box score yet, so their slips cannot be drawn. A Sunday night game
    is graded about two hours before its full box score arrives (Dec 20: the recap went out without that slip)."""
    rows = receipt.get('railRows') or []
    if not str(receipt.get('key')).startswith('receipt:day:') or len(rows) < 2:
        return []
    out, stores = [], {}
    for row in rows:
        if (row.get('result') not in ('win', 'loss') or row.get('league') not in ('NBA', 'NFL', 'CFB')
                or stat_of(row) not in WORDS or not row.get('athleteId') or not row.get('kickoff')):
            continue
        where = row['league'], _season(row)
        if where not in stores:
            stores[where] = {str(key).split('-')[-1] for key in _store(*where, root)}
        if _event(row) not in stores[where]:
            out.append(row['id'])
    return out


def game_log(row, root=ROOT, limit=10, played=True):
    """(his games this season, team id), ending with the one we bet, or just before it when ``played`` is False.
    None when that box score is not in yet or he has too few games to chart."""
    league, stat = row.get('league'), stat_of(row)
    if league not in ('NBA', 'NFL', 'CFB') or stat not in WORDS or not row.get('athleteId'):
        return None
    if not row.get('kickoff'):
        return None
    event, season = _event(row), _season(row)
    boxes = _store(league, season, root)
    ours = next((b for key, b in boxes.items() if str(key).split('-')[-1] == event), None) if played else None
    if played and not ours:
        return None
    last = str(ours.get('kickoff')) if played else str(row['kickoff'])
    out = []
    for box in sorted(boxes.values(), key=lambda b: (str(b.get('kickoff')), str(b.get('eventId')))):
        if str(box.get('kickoff')) > last or box.get('seasonType') == 1 or (not played and str(box.get('kickoff')) == last):
            continue
        for player, stats in _rows(box):
            if str(player.get('id')) != str(row['athleteId']) or (league == 'NBA' and not (stats or {}).get('min')):
                continue
            value = (stats or {}).get(stat)
            if value is None and stat in RUN_AND_CATCH and any(isinstance(stats.get(k), (int, float)) for k in ('tgt', 'car')):
                value = 0          # he is in the box score with a carry or a target and none of these
            if not isinstance(value, (int, float)):
                continue
            team = str(player.get('team'))
            if league == 'NBA':
                opponent = next((t.get('abbr') for key, t in box['teams'].items() if str(key) != team), '')
            else:
                opponent = next((box[s].get('abbr') or box[s].get('abbreviation') for s in ('away', 'home')
                                 if str((box.get(s) or {}).get('id')) != team), '')
            mine = played and box is ours
            out.append({'value': value, 'opp': opponent or '', **({'final': True} if mine else {}), '_team': team})
    if len(out) < MIN_GAMES or (played and not out[-1].get('final')):
        return None
    team = out[-1]['_team']
    return [{k: v for k, v in g.items() if k != '_team'} for g in out[-limit:]], team


def nba_teams(root=ROOT):
    return json.loads((root / 'data/team-colors-nba.json').read_text(encoding='utf-8'))['teams']


def _units(value):
    return f'{value:+.2f}u'.replace('-', '−')


def slip_base(row, games, history, team, root=ROOT):
    """What any slip shows about a play: the player, the bet, the price and his games. None when he is not in this game."""
    line = row['line']
    if row['league'] == 'NBA':
        table, sides = nba_teams(root), row['game']['teams']
        if team not in {str(sides[s]['id']) for s in ('away', 'home')}:
            return None
        mine = table.get(team) or {}
        colors = mine.get('color'), mine.get('alternateColor')
        names = {s: (table.get(str(sides[s]['id'])) or {}).get('short') or sides[s]['name'] for s in ('away', 'home')}
        abbr = {s: sides[s]['abbreviation'] for s in ('away', 'home')}
        player = row['player']
    else:
        game = (games or {}).get((row.get('gameIds') or [None])[0])
        if not game:
            return None
        side = next((s for s in ('away', 'home') if str(game[s].get('id')) == team), None)
        if not side:
            return None
        colors = pick_card.team_colors(game, side)
        names = {s: game[s].get('short') or game[s]['name'] for s in ('away', 'home')}
        abbr = {s: game[s]['abbreviation'] for s in ('away', 'home')}
        player = re.split(r'\s+(?:over|under)\s+', str(row.get('title') or ''), flags=re.I)[0].strip()
        if not player:
            return None
    words = WORDS[stat_of(row)]
    return {'id': row['id'], 'league': row['league'], 'athleteId': str(row['athleteId']), 'player': player,
            'colors': list(colors), 'chef': bool(row.get('dailyChef') or row.get('lane') == 'chef_pick'),
            'bet': f"{row['direction']} {line:g} {words}", 'side': row['direction'], 'line': line, 'stat': words,
            'games': history, 'odds': row['odds'], 'book': x_post.public_book(row['book']), 'units': row.get('riskUnits') or 1,
            'matchup': f"{names['away']} at {names['home']}", 'short': f"{abbr['away']} at {abbr['home']}"}


def slip_data(row, games, root=ROOT):
    """One settled play as a slip, or None when its box score cannot be shown."""
    if row.get('result') not in ('win', 'loss') or row.get('direction') not in ('over', 'under'):
        return None
    log = game_log(row, root)
    if not log:
        return None
    history, team = log
    made, line = history[-1]['value'], row['line']
    if (made > line if row['direction'] == 'over' else made < line) != (row['result'] == 'win'):
        return None                 # the box score and the official grade disagree: show neither
    base = slip_base(row, games, history, team, root)
    return base and dict(base, result=row['result'], actual=made, made=_units(x_post.units_for(row)))


def _amount(value, words):
    return f"{value:g} {SINGULAR.get(words, words[:-1]) if value == 1 else words}"


def _listed(row, games, slip, units):
    """One line of the cover: the bet and its price, and what happened."""
    import receipts
    import ticket_card
    price = f"{int(row['odds']):+d}".replace('-', '−')
    book = x_post.public_book(row['book'])
    if slip:
        titles = [f"{slip['player']} {slip['bet']}", f"{' '.join(slip['player'].split()[1:]) or slip['player']} {slip['bet']}"]
        happened = _amount(slip['actual'], slip['stat'])
        chef = 'Chef’s Pick · ' if slip['chef'] else ''
        details = [f'{chef}{price} {book} · {happened}', f'{chef}{price} · {happened}', f'{price} · {happened}']
    else:
        titles = [receipts.label(row, games)]
        happened = row.get('dailyActual') or ticket_card.final_detail(row) or 'No action'
        short = happened.split(' · ')[0]
        details = [f'{price} {book} · {happened}', f'{price} {book} · {short}', f'{price} · {short}', short]
    return {'titles': titles, 'details': details, 'result': row['result'], 'units': units}


def plan(receipt, games, root=ROOT):
    """[{key, kind, data}] for the recap's images, cover first; [] when the day does not get a swipe post."""
    rows = receipt.get('railRows') or []
    if not str(receipt.get('key')).startswith('receipt:day:') or len(rows) < 2:
        return []
    day = date.fromisoformat(receipt['key'].removeprefix('receipt:day:'))
    if day < FROM:
        return []
    import receipts
    units = {row['id']: 0 if row['result'] == 'void' else x_post.units_for(row) for row in rows}
    if any(value is None for value in units.values()):
        return []
    slips = [s for s in (slip_data(row, games, root) for row in rows) if s]
    known = {s['id']: s for s in slips}
    # The Chef's Pick always shows, hit or miss. Then the wins that paid most, then the misses that came closest.
    slips.sort(key=lambda s: (not s['chef'], s['result'] != 'win',
                              -units[s['id']] if s['result'] == 'win' else abs(s['actual'] - s['line'])))
    import swipe_cards
    slips = slips[:EVERY_SLIP if day.isoformat() >= swipe_cards.MANY_FROM else SLIPS]
    if not slips:
        return []
    summary = x_post.summarize(rows)
    when = f'{day:%a}, {day:%b} {day.day}'.upper()
    total = len(slips) + 1
    running = receipt.get('running')
    stamp = f'{day.isoformat()}T16:00:00Z'
    listed = [_listed(row, games, known.get(row['id']), units[row['id']]) for row in rows]
    cards = [{'kind': 'cover', 'data': {
        'when': when, 'record': receipts.record_text(summary), 'net': summary['units'], 'published': stamp, 'rows': listed,
        'running': receipts.running_line(running) if running else f'{when} straights'}}]
    cards += [{'kind': 'slip', 'data': dict(s, when=when, place=[n, total], published=stamp)}
              for n, s in enumerate(slips, 2)]
    digest = hashlib.sha256(json.dumps(cards, sort_keys=True).encode('utf-8')).hexdigest()[:10]
    return [dict(card, key=f'rail-{day.isoformat()}-{digest}-{n}') for n, card in enumerate(cards, 1)]


def photo(data):
    import nba_prop_release
    if data['league'] == 'NBA':
        return nba_prop_release.player_headshot(data)
    sport = 'nfl' if data['league'] == 'NFL' else 'college-football'
    uri = pick_card.fetch_data_uri(pick_card.HEADSHOT.format(sport=sport, athlete=data['athleteId']))
    return uri if uri and uri.startswith('data:image/png;base64,') else None


def draw(card):
    """The finished SVG for one planned image. Raises when the words do not fit or break a house rule."""
    import swipe_cards
    import ticket_kit
    data = dict(card['data'])
    if card['kind'] == 'slip':
        data['photo'] = photo(data)
        drawn = swipe_cards.slip(data)
    else:
        drawn = swipe_cards.cover(data)
    problems = ticket_kit.qa(drawn, card['key'])
    if problems:
        raise ValueError('; '.join(problems))
    return drawn.svg()


def render_due(receipts_due, games, folder, now, log=print, root=ROOT):
    """Draw every recap that can still post. All of a day's images or none."""
    import swipe_cards
    out = {}
    for receipt in receipts_due:
        if not receipt.get('stale') or receipt['stale'] <= now:
            continue
        try:
            cards = plan(receipt, games, root)
            paths = {card['key']: Path(folder) / f"{card['key']}.png" for card in cards}
            drawn = {key: draw(card) for key, card in ((c['key'], c) for c in cards) if not paths[key].exists()}
            for key, svg in drawn.items():
                pick_card.render(svg, paths[key], size=(swipe_cards.W, swipe_cards.H))
            out.update(paths)
        except Exception as error:        # the recap still has its one card
            log(f"swipe recap for {receipt.get('key')} not drawn: {error}")
    return out


def images(receipt, games, due, now, opener=None, log=print, root=ROOT):
    """(URLs to attach, wait): the live images in order. ([], False) means use the one card; wait means try again soon."""
    import buffer_post
    try:
        if due - now > WAIT_UNTIL and awaiting_box(receipt, root):
            return [], True             # a late game's box score is still coming, and its play should have a slip too
        cards = plan(receipt, games, root)
    except Exception as error:
        log(f"swipe recap skipped: {error}")
        return [], False
    if not cards:
        return [], False
    urls = [buffer_post.live_card_url(card['key'], opener) for card in cards]
    if all(urls) and all(buffer_post.ticket_art_live(url) and buffer_post.plain_art_live(url) for url in urls):
        return urls, False
    return [], due - now > WAIT_UNTIL


def waiting(planned, ctx, games, log_book, now, opener=None):
    """Should this planned post hold for its swipe images? Reads only our own website."""
    guid, _kind, text, due, card = planned
    if not str(guid).startswith('receipt:day:') or due - now <= WAIT_UNTIL:
        return False
    import receipts
    receipt = next((r for r in receipts.ready(ctx.first, ctx.latest, games, log_book, now)
                    if r['key'] == guid and r.get('text') == text and r.get('card') == card), None)
    return bool(receipt) and images(receipt, games, due, now, opener, log=lambda *_: None)[1]
