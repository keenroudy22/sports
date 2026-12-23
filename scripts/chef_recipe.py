"""The Chef's Pick's second picture on X: the recipe (owner, Dec 21: "I did send you some POTD stuff too i figured we
would do as our chefs pick").

The first picture is the play. This one is why: the reason it was posted with, the facts behind it, what beats us, and the
Chef's Pick record. Every word comes from the play's own reviewed case (play_case.py), so nothing here is new evidence.
The website draws it beside the play's card (feed.py). buffer_post attaches it when it is up; without it the Chef's Pick
goes out with its one card, on time."""
from pathlib import Path

import daily_potd
import play_case

SINCE = '2026-11-29'          # the first day of the Chef's Pick record we show
SUFFIX, CHEF = '-recipe', '-potd'
SIZES = (54, 50, 46, 42, 40)


def key_for(card_key):
    """The recipe's card name beside a Chef's Pick card's name, or None for any other card."""
    text = str(card_key or '')
    return text[:-len(CHEF)] + SUFFIX if text.endswith(CHEF) else None


def units_of(row):
    """What a graded pick made: the units saved when it was graded, else its posted price and stake, as the site counts it."""
    if type(row.get('units')) in (int, float):
        return row['units']
    odds, stake = row.get('odds'), row.get('riskUnits') or 1
    if not odds:
        return None
    return -stake if row['result'] == 'loss' else stake * (odds / 100 if odds > 0 else 100 / -odds)


def record_words(record):
    """("CHEF’S PICKS 14-3", "+17.74u") from the site's own graded record, or None before there is one."""
    seen = {}
    for name in ('picks', 'nbaPicks', 'cbbPicks'):
        for row in (record or {}).get(name) or []:
            if (row.get('dailyChefDay') or '') >= SINCE and row.get('result') in ('win', 'loss'):
                seen[row['id']] = row
    made = [units_of(row) for row in seen.values()]
    if not made or None in made:
        return None
    wins, units = sum(row['result'] == 'win' for row in seen.values()), sum(made)
    return f'Chef’s Picks {wins}-{len(seen) - wins}', f'{units:+.2f}u'


def lines(play):
    """The reasons on the card, strongest first: why, then the facts."""
    why = str((play.get('sourceReview') or {}).get('why') or '').strip()
    return [why, *play_case.facts(play)] if why else []


def card(play, bet, when, record=None):
    """The recipe as a slip on the rail. bet: "VJ Edgecombe over 3.5 assists"; when: "MON, DEC 21"."""
    import swipe_cards as sc
    import ticket_kit as kit
    from ticket_kit import CHALK, DIM, GREEN, INK, INK_SOFT, MINUS, W, fit
    reasons, beats = lines(play), play_case.beats(play)
    if len(reasons) < 2:
        raise ValueError('The recipe needs the reason and at least one fact')
    out = kit.Card(sc.H)
    kit.base_defs(out, kit.HOUSE, CHALK)
    kit.felt(out, sweep=False, bokeh=False, open_table=True)
    if kit.holiday(play.get('publishedAt')) == 'christmas':
        kit.snow(out)
    kit.brand(out, 48, 30)
    out.add(out.text(W - 48, 78, when, 46, CHALK, anchor='end', tracking=1, role='badge'),
            out.text(W - 48, 126, 'CHEF’S PICK', 40, DIM, anchor='end', tracking=1, role='badge'), sc._rail())
    path = kit.ticket_path(sc.X1, sc.X2, sc.TOP, sc.PERF, sc.BOTTOM, tooth=24, depth=13, notch=20)
    s = (f'<g transform="translate(10 20)"><path d="{path}" fill="#000" opacity="0.55" filter="url(#soft)"/></g>'
         f'<path d="{path}" fill="url(#paper)"/>')
    x1, x2, top, end = sc.X1 + 22, sc.X2 - 22, sc.TOP + 40, sc.TOP + 300
    for paint in ('url(#panel)', 'url(#speed)'):
        s += f'<rect x="{x1}" y="{top}" width="{x2 - x1}" height="{end - top}" rx="16" fill="{paint}"/>'
    s += out.text(x1 + 34, end - 104, 'THE RECIPE', 160, CHALK)
    s += out.text(x1 + 36, end - 36, bet.upper(), fit(bet.upper(), 50, x2 - x1 - 72), CHALK)
    space, left, room = sc.PERF - 40 - (end + 30), sc.IN1 + 74, sc.IN2 - sc.IN1 - 74
    for size in SIZES:
        blocks = [kit.wrap(text, size, room, 'd', 600, max_lines=5) for text in reasons]
        last = kit.wrap(beats, size, sc.IN2 - sc.IN1, 'd', 600, max_lines=3) if beats else []
        need = sum(len(b) for b in blocks) * size * 1.24 + 34 * len(blocks) + ((len(last) * 1.24 * size + 110) if beats else 0)
        if all(blocks) and (last or not beats) and need <= space:
            break
    else:
        raise ValueError('The recipe does not fit on the slip')
    gap = min(26, (space - need) / (len(blocks) + 1))
    y = end + 30 + (space - need - gap * (len(blocks) - 1)) / 2
    for n, block in enumerate(blocks, 1):
        first = y + size * .92
        s += f'<circle cx="{sc.IN1 + 26}" cy="{first - size * .34:.0f}" r="28" fill="{INK}"/>'
        s += out.text(sc.IN1 + 26, first - size * .34 + 14, str(n), 40, CHALK, anchor='middle')
        for i, line in enumerate(block):
            s += out.text(left, first + i * size * 1.24, line, size, INK, 'd', 600)
        y += len(block) * size * 1.24 + 34 + gap
    if beats:
        s += kit.dashed(sc.IN1, sc.IN2, y)
        s += out.text(sc.IN1, y + 58, 'WHAT BEATS US', 44, INK_SOFT, tracking=1)
        for i, line in enumerate(last):
            s += out.text(sc.IN1, y + 72 + size * .92 + i * size * 1.24, line, size, INK, 'd', 600)
    s += (f'<line x1="{sc.X1 + 30}" y1="{sc.PERF}" x2="{sc.X2 - 30}" y2="{sc.PERF}" stroke="{INK_SOFT}" stroke-width="3" '
          f'stroke-dasharray="3 11" stroke-linecap="round"/>')
    if record:
        tally, units = record
        units = units.replace('-', MINUS)
        s += out.text(sc.IN1, sc.PERF + 76, tally.upper(), 64, INK)
        s += out.text(sc.IN2, sc.PERF + 76, units, 64, INK, anchor='end')
    else:
        s += out.text(W / 2, sc.PERF + 76, 'EVERY RESULT AT KEENKOOKS.COM', 52, INK, anchor='middle')
    for cx in (sc.X1 + 220, sc.X2 - 220):
        s += (f'<rect x="{cx - 40}" y="{sc.TOP - 34}" width="80" height="62" rx="10" fill="#2A332F"/>'
              f'<rect x="{cx - 30}" y="{sc.TOP - 26}" width="60" height="9" rx="4" fill="#8D9A93"/>')
    out.add(f'<g transform="rotate({sc.TILTS[0]} {W / 2} {sc.RAIL + 20})">{s}</g>')
    out.add(out.text(48, sc.H - 28, 'keenkooks.com', 30, GREEN, 'd', 700, role='footer'),
            out.text(W - 48, sc.H - 28, '@keenkooks', 30, DIM, 'd', 600, 'end', role='footer'))
    if problems := kit.qa(out, 'chef recipe'):
        raise ValueError('; '.join(problems))
    return out


def bet_words(play):
    """"VJ Edgecombe over 3.5 assists", from the title the play was posted with."""
    import re
    title = str(play.get('title') or '')
    if not title:
        from nba_player_props import NAMES
        title = f"{play['player']} {play['direction']} {play['line']:g} {NAMES[play['stat']]}"
    return re.sub(r'\b(OVER|UNDER)\b', lambda m: m[0].lower(), title)


def render_due(plays, folder, log_book, now, record=None, log=print):
    """The website's part: draw today's recipe until the Chef's Pick is on X. A problem only costs the second picture."""
    import gates
    import pick_card
    import swipe_cards
    from sports_refresh import eastern_date
    sent = {entry.get('id') for entry in log_book.get('posts', []) if entry.get('sentAt')}
    out = {}
    for play in plays:
        try:
            if play.get('result') or play['id'] in sent or not daily_potd.designation(play) or len(lines(play)) < 2:
                continue
            kickoff = gates.when(play.get('kickoff') or (play.get('game') or {}).get('kickoff'))
            day = eastern_date(kickoff)
            if day != eastern_date(now) or now >= kickoff:
                continue
            key = key_for(daily_potd.card_key(play))
            if not key:
                continue
            path = Path(folder) / f'{key}.png'
            if not path.exists():
                drawn = card(play, bet_words(play), f'{day:%a}, {day:%b} {day.day}'.upper(), record_words(record))
                pick_card.render(drawn.svg(), path, size=(swipe_cards.W, swipe_cards.H))
            out[key] = path
        except Exception as error:              # the Chef's Pick still has its own card
            log(f"the Chef's Pick recipe is not drawn: {error}")
    return out


def card_key(guid, posted):
    """The name the recipe hangs on. A basketball Chef's Pick posts with its own "-potd" card; a football one posts
    with its plain card, so its recipe was drawn and never attached (Dec 23, McCown). The website draws a recipe only
    for the Chef's Pick, so any other play simply has none to find."""
    return posted if key_for(posted) else str(guid).lower() + CHEF


def picture(card_key, opener=None):
    """The recipe's live address for a Chef's Pick card, or None."""
    key = key_for(card_key)
    if not key:
        return None
    try:
        import buffer_post
        url = buffer_post.live_card_url(key, opener)
        return url if url and buffer_post.ticket_art_live(url) and buffer_post.plain_art_live(url) else None
    except Exception:                           # a failed look at the second picture never holds the Chef's Pick
        return None
