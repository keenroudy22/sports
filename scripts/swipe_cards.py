#!/usr/bin/env python3
"""The order rail as a swipe post (owner, Dec 4: "scrolling images left to right with cool data").

X shows several images as one row you swipe, so each image is one order slip hanging from the same steel rail: the
rail runs off both edges at one height and picks up again on the next image. A slip shows the player, our bet, his last
ten games against that number and why we like it. Once the game is over the same slip is stamped COOKED or BURNT.
"""
import ticket_kit as kit
from ticket_kit import BLUE, CAP, CHALK, CHECK, CROSS, DIM, GREEN, GREEN_INK, HOUSE, INK, INK_SOFT, MINUS, RED, RULE, W, fit, width

H = 1740
RAIL = 176
X1, X2, TOP, PERF, BOTTOM = 76, W - 76, 214, 1532, 1644
IN1, IN2 = X1 + 44, X2 - 44
TILTS = (-0.9, 0.8, -0.6, 1.0)
BURNT_INK = '#2A0306'


def _rail():
    return (f'<rect x="-20" y="{RAIL + 34}" width="{W + 40}" height="26" fill="url(#railShade)"/>'
            f'<rect x="-20" y="{RAIL}" width="{W + 40}" height="42" fill="url(#rail)"/>'
            f'<rect x="-20" y="{RAIL + 5}" width="{W + 40}" height="4" fill="#FFFFFF" opacity="0.55"/>')


def _bars(card, x1, x2, top, bottom, games, line, over):
    """His last games, oldest on the left, against our number. Green cleared our side, red did not."""
    values = [g['value'] for g in games]
    peak = max(values + [line * 1.15]) or 1
    floor, room = bottom - 46, bottom - 46 - (top + 46)
    n = len(values)
    gap = 14
    w = (x2 - x1 - gap * (n - 1)) / n
    s = labels = ''
    axis = min(fit(g['opp'], 42, w + gap - 4, floor=34) for g in games)
    for i, g in enumerate(games):
        x, h = x1 + i * (w + gap), max(8, room * g['value'] / peak)
        good = g['value'] > line if over else g['value'] < line
        fill, ink = (GREEN, INK) if good else (RED, INK)
        s += f'<rect x="{x:.1f}" y="{floor - h:.1f}" width="{w:.1f}" height="{h:.1f}" rx="7" fill="{fill}"{"" if g.get("final") else " opacity=" + chr(34) + "0.92" + chr(34)}/>'
        if g.get('final'):
            s += f'<rect x="{x - 6:.1f}" y="{floor - h - 6:.1f}" width="{w + 12:.1f}" height="{h + 12:.1f}" rx="11" fill="none" stroke="{INK}" stroke-width="5"/>'
        labels += card.text(x + w / 2, floor - h - 14, f"{g['value']:g}", 44, ink, anchor='middle',
                            extra=' stroke="#F0F0F5" stroke-width="10" stroke-linejoin="round" paint-order="stroke"')
        s += card.text(x + w / 2, bottom - 2, g['opp'], axis, INK_SOFT, anchor='middle', role='axis')
    y = floor - room * line / peak
    s += (f'<line x1="{x1 - 14}" y1="{y:.1f}" x2="{x2 + 14}" y2="{y:.1f}" stroke="{INK}" stroke-width="4" stroke-dasharray="4 12" stroke-linecap="round"/>')
    return s + labels          # the numbers sit over the dashed line, never under it


def _reasons(card, body, top, bottom):
    """Why we like it, in the words the play was posted with."""
    space, s = bottom - 22 - top, ''
    for size in (44, 42, 40, 38):
        blocks = [kit.wrap(t, size, IN2 - IN1 - 46, 'd', 600, max_lines=4) for t in body]
        need = sum(len(b) for b in blocks) * size * 1.24 + 14 * (len(blocks) - 1)
        if all(blocks) and need <= space - 20:
            break
    else:
        raise ValueError('The reasons do not fit on the slip')
    y = top + (space - need) / 2 + size * 0.92
    for block in blocks:
        s += f'<circle cx="{IN1 + 10}" cy="{y - size * 0.32:.0f}" r="9" fill="{GREEN}"/>'
        for line in block:
            s += card.text(IN1 + 46, y, line, size, INK, 'd', 600)
            y += size * 1.24
        y += 14
    return s


def _outcome(card, p, top, bottom):
    """What he finished with, what we needed, and the stamp."""
    cy = (top + bottom) / 2
    made, need = f"{p['actual']:g}", int(p['line']) + 1 if p['side'] == 'over' else int(p['line'])
    size = 230
    base = cy + 40
    w = width(made, size)
    s = card.text(IN1 - 4, base, made, size, INK)
    unit = p['stat'].split()[-1].upper()         # "receiving yards" is already in the bet above
    s += card.text(IN1 + w + 18, base, unit, fit(unit, 76, IN2 - 400 - (IN1 + w + 18), floor=44), INK)
    s += card.text(IN1, base + 78, f"NEEDED {need} OR {'MORE' if p['side'] == 'over' else 'FEWER'}", 50, INK_SOFT, tracking=1)
    win = p['result'] == 'win'
    label, fill, ink, mark = ('COOKED', GREEN, GREEN_INK, CHECK) if win else ('BURNT', RED, BURNT_INK, CROSS)
    return s + kit.big_stamp(card, IN2 - 206, cy - 8, label, fill, ink, mark, angle=-8, size=100)


# Until Dec 19 an X post held four pictures and a fifth play's slip went in our reply under it. X raised that to 20 in
# November and Buffer followed, so from Dec 20 every slip is on the post. Earlier cards keep the words they went out with.
MANY_FROM = '2026-12-20'
ONWARD = {(4, 5): '  ›  ONE MORE BELOW'}


def onward(place, total, published):
    early = published and str(published)[:10] < MANY_FROM
    return (ONWARD.get((place, total)) if early else None) or ('  ›  SWIPE' if place < total else '')


def slip(p):
    """One order slip. p: player, photo, colors, bet, stat, line, side, games[], odds, book, units, when, matchup, short,
    place (i, n), and either starts and reasons[] before the game or result, actual and made once it is graded."""
    card = kit.Card(H)
    top, bottom, glow = kit.team_panel(*p['colors'])
    result = p.get('result')
    stamp_color = {'win': GREEN, 'loss': RED}.get(result)
    kit.base_defs(card, (top, bottom), stamp_color or glow, CHALK)
    kit.felt(card, sweep=False, bokeh=False, open_table=True)
    if kit.holiday(p.get('published')) == 'christmas':
        kit.snow(card)
    place, total = p['place']
    kit.brand(card, 48, 30)
    card.add(card.text(W - 48, 78, p['when'], 46, CHALK, anchor='end', tracking=1, role='badge'),
             card.text(W - 48, 126, f'{place} OF {total}' + onward(place, total, p.get('published')), 40, DIM,
                       anchor='end', tracking=1, role='badge'))
    card.add(_rail())

    path = kit.ticket_path(X1, X2, TOP, PERF, BOTTOM, tooth=24, depth=13, notch=20)
    s = (f'<g transform="translate(10 20)"><path d="{path}" fill="#000" opacity="0.55" filter="url(#soft)"/></g>'
         f'<path d="{path}" fill="url(#paper)"/>')
    # the photo window, in his team's colour
    wx1, wx2, wt, wb = X1 + 22, X2 - 22, TOP + 40, TOP + 448
    win = card.uid('win')
    card.defs.append(f'<clipPath id="{win}"><rect x="{wx1}" y="{wt}" width="{wx2 - wx1}" height="{wb - wt}" rx="16"/></clipPath>')
    s += (f'<rect x="{wx1}" y="{wt}" width="{wx2 - wx1}" height="{wb - wt}" rx="16" fill="url(#panel)"/>'
          f'<rect x="{wx1}" y="{wt}" width="{wx2 - wx1}" height="{wb - wt}" rx="16" fill="url(#speed)"/>')
    face_x = wx2 - 250
    if p.get('photo'):
        _, sw, sh = card.image(p['photo'])
        height = (wb - wt) * 1.04
        scale = height / sh
        fx, _head = kit.face_of(p['photo'])
        s += (f'<g clip-path="url(#{win})"><circle cx="{face_x}" cy="{wt + 170}" r="320" fill="url(#halo)"/>'
              f'<g filter="url(#rim)">{card.use(p["photo"], face_x - fx * scale, wb - height, sw * scale, height)}</g></g>')
    else:
        s += kit.initials_badge(card, face_x, (wt + wb) / 2, 130, kit.initials(p['player']), CHALK)
    # name over the window's left side
    left, room = wx1 + 36, face_x - 190 - (wx1 + 36)
    if p.get('chef'):
        chip, _ = kit.series_chip(card, left, wt + 30, 'CHEF’S PICK')
        s += chip
    words = p['player'].upper().split()
    lines = [words[0], ' '.join(words[1:])] if len(words) > 1 else words
    size = min(fit(t, 118, room, floor=58) for t in lines)
    y = wb - 92 - size * 0.98 * (len(lines) - 1)
    for t in lines:
        s += card.text(left, y, t, size, CHALK)
        y += size * 0.98
    clear = face_x - 272 - left
    named = [p['matchup'].upper(), p['short'].upper()]
    if p.get('starts'):                          # before the game, when it starts matters more than full team names
        named = [f"{m} · {p['starts']}" for m in named]
    matchup = next((m for m in named if width(m, 44, tracking=1) <= clear), named[-1])
    s += card.text(left, wb - 34, matchup, fit(matchup, 44, clear, tracking=1), CHALK, tracking=1, extra=' opacity="0.92"')

    # the bet
    y = wb + 34 + round(128 * CAP)
    bet = p['bet'].upper()
    bsize = fit(bet, 128, IN2 - IN1, floor=60)
    s += card.text(W / 2, y, bet, bsize, INK, anchor='middle')
    y += 30
    s += kit.dashed(IN1, IN2, y)

    # last games against the number
    games = p['games']
    over = p['side'] == 'over'
    hits = sum((g['value'] > p['line']) if over else (g['value'] < p['line']) for g in games)
    y += 56
    s += card.text(IN1, y, f"LAST {len(games)} GAMES", 44, INK, tracking=1)
    s += card.text(IN2, y, f"{p['side'].upper()} {p['line']:g} IN {hits} OF {len(games)}", 44, INK_SOFT, anchor='end', tracking=1)
    chart_top, chart_bottom = y + 22, y + 306
    s += _bars(card, IN1, IN2, chart_top, chart_bottom, games, p['line'], over)

    # why we like it, or what happened
    y = chart_bottom + 34
    s += kit.dashed(IN1, IN2, y)
    if result:
        s += _outcome(card, p, y, PERF)
    else:
        s += _reasons(card, p['reasons'], y, PERF)

    # the stub: price, book and stake; units won or lost once it is graded
    s += f'<line x1="{X1 + 30}" y1="{PERF}" x2="{X2 - 30}" y2="{PERF}" stroke="{INK_SOFT}" stroke-width="3" stroke-dasharray="3 11" stroke-linecap="round"/>'
    sy = PERF + 76
    s += card.text(IN1, sy, f"{kit.price(p['odds'])}  {p['book'].upper()}", 68, INK)
    right = p['made'].upper() if result else f"RISK {p['units']:g}U"
    s += card.text(IN2, sy, right, fit(right, 68, 420), INK, anchor='end')
    # clips
    for cx in (X1 + 220, X2 - 220):
        s += (f'<rect x="{cx - 40}" y="{TOP - 34}" width="80" height="62" rx="10" fill="#2E2E33"/>'
              f'<rect x="{cx - 30}" y="{TOP - 26}" width="60" height="9" rx="4" fill="#929297"/>')
    card.add(f'<g transform="rotate({TILTS[(place - 1) % len(TILTS)]} {W / 2} {RAIL + 20})">{s}</g>')
    card.add(card.text(48, H - 28, 'keenkooks.com', 30, BLUE, 'd', 700, role='footer'),
             card.text(W - 48, H - 28, '@keenkooks', 30, DIM, 'd', 600, 'end', role='footer'))
    return card


def cover(p):
    """The recap's first slip: every play that day, hit or miss, with the day's record and the running one.
    p: when, record, net, rows [{titles, details, result, units}] (longest wording first; the first that fits is used), running."""
    card = kit.Card(H)
    kit.base_defs(card, HOUSE, CHALK)
    kit.felt(card, sweep=False, bokeh=False, open_table=True)
    if kit.holiday(p.get('published')) == 'christmas':
        kit.snow(card)
    kit.brand(card, 48, 30)
    card.add(card.text(W - 48, 78, p['when'], 46, CHALK, anchor='end', tracking=1, role='badge'),
             card.text(W - 48, 126, 'SWIPE  ›', 40, DIM, anchor='end', tracking=1, role='badge'))
    card.add(_rail())
    path = kit.ticket_path(X1, X2, TOP, PERF, BOTTOM, tooth=24, depth=13, notch=20)
    s = (f'<g transform="translate(10 20)"><path d="{path}" fill="#000" opacity="0.55" filter="url(#soft)"/></g>'
         f'<path d="{path}" fill="url(#paper)"/>')
    wx1, wx2, wt, wb = X1 + 22, X2 - 22, TOP + 40, TOP + 448
    s += (f'<rect x="{wx1}" y="{wt}" width="{wx2 - wx1}" height="{wb - wt}" rx="16" fill="url(#panel)"/>'
          f'<rect x="{wx1}" y="{wt}" width="{wx2 - wx1}" height="{wb - wt}" rx="16" fill="url(#speed)"/>')
    chip, _ = kit.series_chip(card, wx1 + 36, wt + 30, 'STRAIGHT BETS')
    s += chip
    s += card.text(wx1 + 32, wb - 92, p['record'], 270, CHALK)
    net = f"{p['net']:+.2f}u".replace('-', MINUS)
    s += card.text(wx1 + 36, wb - 30, 'AT THE PRICES I POSTED', 40, CHALK, tracking=1, extra=' opacity="0.85"')
    s += card.text(wx2 - 36, wb - 92, net, fit(net, 150, 420), CHALK, anchor='end')
    s += card.text(wx2 - 36, wb - 30, 'ON THE DAY', 40, CHALK, anchor='end', tracking=1, extra=' opacity="0.85"')
    top, rows = wb + 30, p['rows']
    if len(rows) > 7:
        raise ValueError('More plays than the cover holds')
    each = min(168, (PERF - 24 - top) / len(rows))
    top += (PERF - 24 - top - each * len(rows)) / 2
    for i, row in enumerate(rows):
        cy = top + each * (i + 0.5)
        fill, ink, mark = {'win': (GREEN, GREEN_INK, CHECK), 'loss': (RED, BURNT_INK, CROSS)}.get(row['result'], (INK_SOFT, CHALK, 'M4 26 H46'))
        s += (f'<circle cx="{IN1 + 34}" cy="{cy:.0f}" r="34" fill="{fill}"/>'
              f'<path transform="translate({IN1 + 15} {cy - 17:.0f}) scale(0.72)" d="{mark}" fill="none" '
              f'stroke="{ink}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>')
        unit = f"{row['units']:+.2f}u".replace('-', MINUS) if row['units'] else '0.00u'
        room = IN2 - IN1 - 92 - width(unit, 56) - 24
        titles = [kit.short_words(t).upper() for t in row['titles']]
        title = next((t for t in titles if width(t, 46) <= room), titles[-1])
        s += card.text(IN1 + 92, cy - 4, title, fit(title, 56, room), INK)
        detail = next((d for d in row['details'] if width(d, 42, 'd', 600) <= room + 40), row['details'][-1])
        s += card.text(IN1 + 92, cy + 46, detail, fit(detail, 42, room + 40, 'd', 600), INK_SOFT, 'd', 600)
        s += card.text(IN2, cy - 4, unit, 56, INK, anchor='end')
        if i:
            s += f'<line x1="{IN1}" y1="{cy - each / 2:.0f}" x2="{IN2}" y2="{cy - each / 2:.0f}" stroke="{RULE}" stroke-width="3"/>'
    s += f'<line x1="{X1 + 30}" y1="{PERF}" x2="{X2 - 30}" y2="{PERF}" stroke="{INK_SOFT}" stroke-width="3" stroke-dasharray="3 11" stroke-linecap="round"/>'
    running = p['running'].upper()
    s += card.text(W / 2, PERF + 76, running, fit(running, 64, IN2 - IN1), INK, anchor='middle')
    for cx in (X1 + 220, X2 - 220):
        s += (f'<rect x="{cx - 40}" y="{TOP - 34}" width="80" height="62" rx="10" fill="#2E2E33"/>'
              f'<rect x="{cx - 30}" y="{TOP - 26}" width="60" height="9" rx="4" fill="#929297"/>')
    card.add(f'<g transform="rotate({TILTS[0]} {W / 2} {RAIL + 20})">{s}</g>')
    card.add(card.text(48, H - 28, 'keenkooks.com', 30, BLUE, 'd', 700, role='footer'),
             card.text(W - 48, H - 28, '@keenkooks', 30, DIM, 'd', 600, 'end', role='footer'))
    return card
