#!/usr/bin/env python3
"""Kitchen Ticket SVG builders; data is mapped from the stored record by ticket_card."""
import re
import daily_potd
import ticket_kit as kit
from ticket_kit import (CAP, CHALK, CHARCOAL, CHECK, CROSS, COL_MAX, COL_X, DIM, GREEN, GREEN_INK, HOUSE, INK, INK_SOFT,
                 MINUS, PANEL_TOP, PANEL_X1, PANEL_X2, RED, RULE, W, X1, X2, fit, width)

# The owner approved both accents on October 7, 2026.
ORDER_UP = True
CHEF_CLIP = True


def frame(card, panel_colors, glow, perf, bottom, inner, breakout='', season=None):
    """Felt, brand, tilted paper with its printed content, rail, breakout head, chef clip, footer.
    season='christmas' (from the card's own publish time) adds snow and the chef's Santa hat."""
    kit.base_defs(card, panel_colors, glow)
    kit.felt(card)
    if season == 'christmas':
        kit.snow(card)
    kit.brand(card, 218 if CHEF_CLIP else 52)
    card.add(kit.tilt(kit.paper(card, perf, bottom) + inner))
    kit.rail(card)
    if breakout:
        card.add(kit.tilt(breakout))
    if CHEF_CLIP:
        kit.chef_clip(card, hat=season == 'christmas')
    kit.footer(card)


def stake_stub(card, y, units, big=False):
    label, ls, us = 'RISK', (52 if big else 44), (84 if big else 62)
    lw = width(label, ls, tracking=1)
    return card.text(X1, y, label, ls, INK_SOFT, tracking=1) + card.text(X1 + lw + 20, y + 2, f'{units:g}u', us, INK)


def bet_line(card, side_line, units, baseline, max_size=204, floor=120):
    """'OVER 49.5' in huge ink plus a stacked unit ('REC' over 'YDS'). The set fits X1..X2."""
    def unit_w(size):
        u = round(size * 0.38)
        return max((width(x, u) for x in units), default=0), u
    size = max_size
    while size > floor:
        uw, _ = unit_w(size)
        if width(side_line, size) + (uw + 22 if units else 0) <= X2 - X1:
            break
        size -= 2
    uw, u = unit_w(size)
    s = card.text(X1 - 4, baseline, side_line, size, INK)
    bx = X1 - 4 + width(side_line, size) + 22
    if len(units) == 2:
        s += card.text(bx, baseline - round(u * 0.95), units[0], u, INK) + card.text(bx, baseline, units[1], u, INK)
    elif units:
        s += card.text(bx, baseline, units[0], u, INK)
    return s, size


def reason_lines(reason, room):
    """The saved reason in Barlow 52 caps on at most two lines. Too long: keep its first clause (before ', and',
    ';' or ' and '); still too long: None, and the WHY row is left off rather than shrunk or cut mid-sentence."""
    text = str(reason or '').upper().rstrip('.')
    for candidate in (text, *(text.split(sep)[0] for sep in (', AND ', '; ', ' AND ', ', '))):
        lines = kit.wrap(candidate.strip(), 52, room, max_lines=2)
        if lines:
            return lines
    return None


def why_block(card, y, reason, max_w=X2 - X1):
    """WHY tag plus the saved reason as a hook: Barlow 52 caps, at most two lines (else the caller passes a
    shorter saved reason)."""
    tag_w = width('WHY', 40, tracking=2) + 26
    lines = reason_lines(reason, max_w - tag_w - 18)
    s = (f'<rect x="{X1}" y="{y - 44}" width="{tag_w:.0f}" height="56" rx="6" fill="{INK}"/>'
         + card.text(X1 + 13, y - 2, 'WHY', 40, CHALK, tracking=2))
    for i, line in enumerate(lines):
        s += card.text(X1 + tag_w + 18, y + i * 56, line, 52, INK)
    return s, len(lines)


def name_block(card, name, top, bottom, max_w=COL_MAX - COL_X):
    """Player or team name: one line when it fits at >= 104 px and has <= 9 letters, else two lines (first word /
    the rest). Size is the largest that fits both the width and the space between top and bottom."""
    name = name.upper()
    words = name.split()
    one = len(name.replace(' ', '')) <= 9 and fit(name, 136, max_w, floor=104) >= 104 and width(name, 104) <= max_w
    if one:
        size = min(fit(name, 136, max_w, floor=72), int((bottom - top) / CAP))
        base = top + (bottom - top) / 2 + size * CAP / 2
        return card.text(COL_X - 4, base, name, size, CHALK), size
    if len(words) == 1:                       # one long word: a single line, shrunk to fit (floor 72)
        size = min(fit(name, 136, max_w, floor=72), int((bottom - top) / CAP))
        return card.text(COL_X - 4, top + (bottom - top) / 2 + size * CAP / 2, name, size, CHALK), size
    lines = [words[0], ' '.join(words[1:])]
    size = min(min(fit(l, 104, max_w, floor=72) for l in lines), int((bottom - top) / (CAP + 0.95)))
    block = size * (CAP + 0.95)
    base = top + (bottom - top - block) / 2 + size * CAP
    return (card.text(COL_X - 4, base, lines[0], size, CHALK) + card.text(COL_X - 4, base + size * 0.95, lines[1], size, CHALK)), size


def meta_block(card, p, cy):
    """Logo pair (r40 discs, abbreviation bugs as the fallback) plus 'NMSU at FIU' and the kickoff."""
    s = ''
    cx1, cx2 = COL_X + 40, COL_X + 40 + 88
    for cx, logo, team in ((cx1, p.get('away_logo'), p['away']), (cx2, p.get('home_logo'), p['home'])):
        if logo:
            s += kit.logo_disc(card, logo, cx, cy, 40)
        else:
            s += kit.initials_badge(card, cx, cy, 40, team[:3], p.get('team_colors', {}).get(team, (CHARCOAL[0],))[0])
    tx = cx2 + 40 + 18
    s += card.text(tx, cy - 6, f"{p['away']} at {p['home']}", 40, CHALK, 'd', 700)
    s += card.text(tx, cy + 40, p['when'], 40, CHALK, 'd', 500, extra=' opacity="0.88"')
    return s


# ---------------------------------------------------------------------------- straight plays
NO_WHY_FROM = '2026-11-30T19:20:00Z'   # owner: keep the why in the caption, never on the card (it got cut off)
PERF_MIN = 1100                          # the stub's perforation never rises above this


def play_card(p):
    """Hot Plate (POTD) or best bet: player prop with photo, player prop without photo, or game line."""
    if p.get('published') and str(p['published']) >= NO_WHY_FROM:
        p = dict(p, reason=None)
    card = kit.Card()
    # Moneylines do not have a book line to compare with the projected score
    # margin.  Treating their sentinel line=0 as a real number printed the
    # nonsensical "BOOK SAYS 0" row.
    has_number = False
    from social_copy import projection_free_reason
    p = dict(p, reason=projection_free_reason(p.get('reason')))
    tag_w = width('WHY', 40, tracking=2) + 26
    why = reason_lines(p.get('reason'), X2 - X1 - tag_w - 18) if p.get('reason') else None
    if not why:
        p = dict(p, reason=None)
    n_reason = len(why or [])
    # 584 is the panel bottom with a chance row and a one-line reason. A missing row gives its 74 px to the panel
    # (and so to the photo); a second reason line takes 56 px from it. Capped at 640 so the head still breaks out.
    panel_bottom = 584 + (0 if has_number else 74) + (0 if n_reason else 74) - (56 if n_reason == 2 else 0)
    panel_bottom = min(panel_bottom, 640)

    game = p['kind'] == 'game'
    if game:
        left = kit.team_panel(*p['team_colors'][p['away']])
        right = kit.team_panel(*p['team_colors'][p['home']])
        colors, glow = (left[0], left[1]), CHALK
    else:
        top, bottom, glow = kit.team_panel(*p['team_colors'][p['team']])
        colors = (top, bottom)

    # ---- the panel
    inner = ''
    breakout = ''
    if game:
        inner += kit.split_panel(card, PANEL_TOP, panel_bottom, left[:2], right[:2])
    else:
        inner += kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(790, 330))
    if p.get('photo') and not game:
        height = min(580, (panel_bottom - PANEL_TOP) * 1.37)
        in_panel, breakout = kit.hero_photo(card, p['photo'], PANEL_TOP, panel_bottom, face_x=800, height=height)
        inner += in_panel
        inner += f'<rect x="{PANEL_X1}" y="{PANEL_TOP}" width="{PANEL_X2 - PANEL_X1}" height="{panel_bottom - PANEL_TOP}" rx="14" fill="url(#scrim)"/>'
    elif not game:
        # no photo: the team logo at 260 px on a chalk disc with a 6 px team-deep ring; abbreviation bug if no logo
        logo = p.get('team_logo')
        cy = (PANEL_TOP + panel_bottom) / 2 + 6
        if logo:
            inner += kit.logo_disc(card, logo, 790, cy, 130, ring=colors[1])
        else:
            inner += kit.initials_badge(card, 790, cy, 130, p['team'][:4], p['team_colors'][p['team']][0])
    label = p.get('seriesLabel')
    if label not in (daily_potd.LABEL.upper(), 'NBA TRIAL', 'NBA TRIAL PREVIEW', 'FULL SEND', 'UPSET PICK', "CHEF'S PICK", 'BEST BET',
                      'CBB PICK', 'CBB FINAL · WIN', 'CBB FINAL · LOSS', 'CBB FINAL · PUSH'):
        label = 'HOT PLATE (POTD)' if p.get('featured') else 'BEST BET'
    chip, _ = kit.series_chip(card, COL_X, 204, label, flame=p.get('featured'))
    inner += chip
    if game:
        inner += _game_panel(card, p, panel_bottom, left, right)
    else:
        meta_cy = panel_bottom - 26 - 44
        nb, _ = name_block(card, p['player'], 260 + 26, meta_cy - 40 - 22)
        inner += nb + meta_block(card, p, meta_cy)

    # ---- the printed ticket
    side_line = f"{p['side']} {p['line']}" if p['side'] in ('OVER', 'UNDER') else p['side']
    units = kit.STAT_UNITS.get(p.get('market'), ())
    if p.get('side_short') and width(side_line, 120) > X2 - X1:
        side_line = p['side_short']          # spread: 'CENTRAL MICHIGAN +13.5' -> 'CMU +13.5'
    # Without a WHY row (owner, Nov 30) the printed rows share the freed height evenly instead of leaving a hole
    # above the stub: a third before the bet line, a third before the price, a third left above the perforation.
    spare = 0 if why else max(0, (PERF_MIN - 44) - (panel_bottom + 34 + round(204 * CAP) + 36 + 108))
    base = panel_bottom + 34 + round(204 * CAP) + spare // 3
    b, bet_size = bet_line(card, side_line, units, base)
    inner += b
    y = base + 36 + spare // 6
    inner += kit.dashed(X1, X2, y)
    y += 108 + spare // 6
    pr, book = kit.price(p['odds']), p['book'].upper()
    inner += (card.text(X1 - 2, y, pr, 116, INK) + card.text(X2, y, book, 62, INK, anchor='end')
              + kit.dots(X1 + width(pr, 116) + 22, X2 - width(book, 62) - 22, y - 4))
    if why:
        y += 74
        wb, n = why_block(card, y, p['reason'])
        inner += wb
        y += 56 * (n - 1)
    perf = max(PERF_MIN, y + 44)
    bottom = 1196
    inner += stake_stub(card, perf + (70 if not why else 64), float(p.get('units', 1)), big=not why)
    if ORDER_UP and p.get('seriesLabel') != 'NBA TRIAL PREVIEW':
        inner += kit.order_up(card, X2, perf + 48)
    elif p.get('seriesLabel') == 'NBA TRIAL PREVIEW':
        inner += card.text(X2, perf + 64, 'PREVIEW', 44, INK_SOFT, anchor='end')
    frame(card, colors, glow, perf, bottom, inner, breakout, season=kit.holiday(p.get('published')))
    return card


def _game_panel(card, p, panel_bottom, left, right):
    """Split panel for a game line: kickoff top right, both logos at r90 on their team halves with the team
    names under them, and 'AT' on the seam."""
    s = card.text(PANEL_X2 - 24, 204 + 28 + 44 * CAP / 2, p['when_caps'], 44, CHALK, anchor='end', tracking=1)
    cy = 372
    for cx, logo, team, name, deep in ((322, p['away_logo'], p['away'], p['away_name'], left[1]),
                                       (758, p['home_logo'], p['home'], p['home_name'], right[1])):
        if logo:
            s += kit.logo_disc(card, logo, cx, cy, 90, ring=deep)
        else:
            s += kit.initials_badge(card, cx, cy, 90, team[:3], p['team_colors'][team][0])
        label = name.upper()
        s += card.text(cx, panel_bottom - 32, label, fit(label, 56, 320, floor=40, tracking=1), CHALK, anchor='middle', tracking=1)
    s += f'<circle cx="540" cy="{cy}" r="36" fill="{kit.NIGHT}" stroke="{CHALK}" stroke-width="4"/>'
    s += card.text(540, cy + 40 * CAP / 2, 'AT', 40, CHALK, anchor='middle', tracking=1)
    return s


# ---------------------------------------------------------------------------- tickets (Chef's Special)
def leg_rows(card, legs, top, row, compact=False, settled=None):
    """One receipt line per leg: checkbox, art, subject (soft ink) + selection (ink) as one fitted set, price."""
    big = not compact and row >= 120                  # a short ticket: bigger faces, names and prices
    psize = 40 if compact else (50 if big else 44)
    pw = max(width(kit.price(l['odds']), psize) for l in legs) if all('odds' in l for l in legs) else 0
    tx = 238 if compact else (268 if big else 252)   # a big face or logo needs room before the name
    sel_right = X2 - (pw + 22 if pw else 0)
    parts = [kit.leg_parts(l['title']) for l in legs]
    room = sel_right - tx
    size = 44 if compact else (54 if big else 48)
    def need(sz, subj, sel):
        return width(subj, sz) + (18 + width(sel, sz) if sel else 0)
    while size > 40 and any(need(size, a, b) > room for a, b in parts):
        size -= 2
    out = ''
    r = 24 if compact else (42 if big else 37 if row >= 100 else 30)   # single thumb radius
    pr = 21 if not compact else 18         # each disc of a game leg's logo pair
    ax = 192 if compact else (204 if big else 198)   # art zone centre: x 160..236 (compact 160..224)
    for i, (leg, (subj, sel)) in enumerate(zip(legs, parts)):
        cy = top + row * i + row / 2
        if i:
            out += f'<line x1="{X1}" y1="{top + row * i:.0f}" x2="{X2}" y2="{top + row * i:.0f}" stroke="{RULE}" stroke-width="2"/>'
        out += kit.checkbox(X1, cy - 19, 38, (settled or {}).get(i))
        art = leg.get('art') or ()
        if art and art[0] == 'photo':
            out += kit.face_thumb(card, art[1], ax, cy, r)
        elif art and art[0] == 'logos':
            out += (kit.logo_disc(card, art[1], ax - pr * 0.8, cy, pr, ring=kit.LINE)
                    + kit.logo_disc(card, art[2], ax + pr * 0.8, cy, pr, ring=kit.LINE))
        elif art and art[0] == 'logo':
            out += kit.logo_disc(card, art[1], ax, cy, r, ring=kit.LINE)
        else:   # no photo: team-colour badge with the player's initials
            out += kit.initials_badge(card, ax, cy, r, kit.initials(subj), leg.get('team_color', CHARCOAL[0]))
        s_name = subj
        if need(size, s_name, sel) > room:   # last resort before a two-line row: first name to an initial
            first, _, rest = s_name.partition(' ')
            s_name = f'{first[0]}. {rest}' if rest else s_name
        base = cy + size * CAP / 2
        out += card.text(tx, base, s_name, size, INK_SOFT)
        sw = width(sel, size)
        out += kit.dots(tx + width(s_name, size) + 14, sel_right - sw - 14, base - 6)
        out += card.text(sel_right, base, sel, size, INK, anchor='end')
        if pw:
            out += card.text(X2, cy + psize * CAP / 2, kit.price(leg['odds']), psize, INK_SOFT, anchor='end')
    return out, size


def tall_rows(card, legs, top, row):
    """A one- or two-leg ticket (the Daily Double): each leg on two lines like a straight card, the player's
    name over the bet in big type, a large face and the leg price, so the slip is full rather than half empty."""
    out = ''
    r, ax, tx = 56, 222, 306
    for i, leg in enumerate(legs):
        cy = top + row * i + row / 2
        if i:
            out += f'<line x1="{X1}" y1="{top + row * i:.0f}" x2="{X2}" y2="{top + row * i:.0f}" stroke="{RULE}" stroke-width="2"/>'
        subj, sel = kit.leg_parts(leg['title'])
        out += kit.checkbox(X1, cy - 19, 38, None)
        art = leg.get('art') or ()
        if art and art[0] == 'photo':
            out += kit.face_thumb(card, art[1], ax, cy, r)
        elif art and art[0] in ('logo', 'logos'):
            out += kit.logo_disc(card, art[1], ax, cy, r - 4, ring=kit.LINE)
        else:
            out += kit.initials_badge(card, ax, cy, r, kit.initials(subj), leg.get('team_color', CHARCOAL[0]))
        price = kit.price(leg['odds']) if 'odds' in leg else ''
        pw = width(price, 56) + 24 if price else 0
        out += card.text(tx, cy - 16, subj, kit.fit(subj, 48, X2 - tx), INK_SOFT)
        bet = sel or subj
        out += card.text(tx, cy + 52, bet, kit.fit(bet, 68, X2 - tx - pw), INK)
        if price:
            out += card.text(X2, cy + 52, price, 56, INK_SOFT, anchor='end')
    return out


def group_photo(card, photos, panel_top, panel_bottom, x_min):
    """The ticket's players standing together like a team poster (owner, Nov 30: "merge the player photos all
    together"). Cutouts share the room right of the odds, shoulders overlapping, the middle player in front,
    heads rising past the rail like the straight card's hero. Returns (in_panel, breakout)."""
    photos = photos[:5]
    count = len(photos)
    x_max = PANEL_X2 - 10
    spacing = max(84, (x_max - x_min) / count)
    left = x_max - spacing * count
    inside, outside = card.uid('grpIn'), card.uid('grpOut')
    # Clipped at x_min: a shoulder can never cross into the odds or the book line.
    card.defs.append(f'<clipPath id="{inside}"><rect x="{x_min:.0f}" y="{panel_top}" width="{PANEL_X2 - x_min:.0f}" height="{panel_bottom - panel_top}" rx="14"/></clipPath>'
                     f'<clipPath id="{outside}"><rect x="{x_min:.0f}" y="-400" width="{PANEL_X2 - x_min:.0f}" height="{panel_top + 400 + 16}"/></clipPath>')
    mid = (count - 1) / 2
    order = sorted(range(count), key=lambda i: -abs(i - mid))          # the middle player lands in front
    pics = ''
    for i in order:
        name = photos[i]
        _, sw, sh = card.image(name)
        grow = 1.1 if abs(i - mid) < 0.6 else 1.0
        # heads just touch at spacing * 2.15; a pair stays near the panel instead of swallowing the rail
        height = min((panel_bottom - panel_top) * (1.32 if count >= 3 else 1.08), spacing * 2.15) * grow
        scale = height / sh
        fx, _ = kit.face_of(name)
        face_x = left + spacing * (i + 0.5)
        pics += card.use(name, face_x - fx * scale, panel_bottom - height, sw * scale, height)
    return (f'<g clip-path="url(#{inside})"><g filter="url(#rim)">{pics}</g></g>',
            f'<g clip-path="url(#{outside})"><g filter="url(#rim)">{pics}</g></g>')


import re as _re

RAIL_TILTS = (-2.4, 1.6, -1.2, 2.2, -1.8)


def _order_rail(y):
    """A steel order rail across the card at height y (the kitchen's ticket rail)."""
    return (f'<rect x="40" y="{y + 26}" width="{W - 80}" height="18" fill="url(#railShade)"/>'
            f'<rect x="40" y="{y}" width="{W - 80}" height="32" rx="8" fill="url(#rail)"/>'
            f'<rect x="52" y="{y + 4}" width="{W - 104}" height="3" rx="1.5" fill="#FFFFFF" opacity="0.55"/>'
            + ''.join(f'<circle cx="{cx}" cy="{y + 16}" r="5" fill="#5C6862"/><circle cx="{cx}" cy="{y + 14.5}" r="3" fill="#D4DDD8"/>'
                      for cx in (62, W - 62)))


def _split_bet(sel):
    """'10+ REBOUNDS' -> ('10+', 'REBOUNDS'); 'UNDER 4.5 REBOUNDS' -> ('UNDER 4.5', 'REBOUNDS'); '+3.5' -> ('+3.5', '')."""
    m = _re.match(r'^((?:OVER|UNDER)\s+[\d.]+|[\d.]+\+|[+\-−][\d.]+)\s*(.*)$', sel or '')
    return (m.group(1), m.group(2)) if m else (sel or '', '')


STAT_SHORT = {'REBOUNDS': 'REB', 'ASSISTS': 'AST', 'POINTS': 'PTS', 'RECEIVING YARDS': 'REC YDS', 'REC YARDS': 'REC YDS',
              'RUSHING YARDS': 'RUSH YDS', 'RUSH YARDS': 'RUSH YDS', 'PASSING YARDS': 'PASS YDS', 'PASS YARDS': 'PASS YDS',
              'RECEPTIONS': 'REC', 'MADE THREES': '3PM', 'THREES': '3PM', 'PTS + REB + AST': 'PRA'}
TICKET_PAD = 30          # every word stays this far inside its own ticket, on both sides


def _display_name(subj, room, size=40):
    """The full name when it fits at a readable size, else the last name (suffixes dropped)."""
    if width(subj, size) <= room:
        return subj
    words = [x for x in subj.split() if x.rstrip('.').lower() not in ('jr', 'sr', 'ii', 'iii', 'iv')]
    return words[-1] if words else subj


def _context_lines(context, room, size=40):
    """A leg's opponent and tip time ('at Monmouth', '5:00 PM') as one line when it fits, else one line each.
    A part that cannot fit at the 40 px floor is left off rather than shrunk."""
    parts = [str(x) for x in (context or ()) if x]
    joined = ' · '.join(parts)
    if parts and width(joined, size) <= room:
        return [joined]
    return [x for x in parts if width(x, size) <= room]


def _rail_leg(leg, room):
    """(title, context lines) as a hanging ticket prints them. The short title (no 'at Monmouth') is used only when
    the opponent line actually fits under the bet; otherwise the full title stays, so the opponent is never lost."""
    context = tuple(leg.get('context') or ())
    lines = _context_lines(context, room)
    opponent = context[0] if context else None
    if leg.get('short_title'):
        if opponent and any(opponent in line for line in lines):
            return leg['short_title'], lines
        return leg['title'], _context_lines((None, *context[1:]), room)
    return leg['title'], lines


def _hanging_ticket(card, leg, x1, x2, top, perf, bottom, angle, compact=False):
    """One leg as its own order ticket clipped to the rail: the player up top like a trading card, the name,
    the bet in big type, and the leg's price on the stub below the perforation. Compact tickets (two rails)
    put the bet on one line ('10+ REB')."""
    w = x2 - x1
    cx = (x1 + x2) / 2
    room = w - 2 * TICKET_PAD
    path = kit.ticket_path(x1, x2, top, perf, bottom, tooth=18, depth=10, notch=14)
    s = (f'<g transform="translate(8 14)"><path d="{path}" fill="#000" opacity="0.5" filter="url(#soft)"/></g>'
         f'<path d="{path}" fill="url(#paper)"/>')
    # the words first: their sizes decide how tall the photo window can be
    title, context = _rail_leg(leg, room)
    subj, sel = kit.leg_parts(title)
    name_lines = [subj]
    if width(subj, 40) > room:
        parts = subj.split()
        halves = [(' '.join(parts[:k]), ' '.join(parts[k:])) for k in range(1, len(parts))]
        roomy = [h for h in halves if max(width(h[0], 40), width(h[1], 40)) <= room] if not compact else []
        name_lines = list(min(roomy, key=lambda h: abs(width(h[0], 40) - width(h[1], 40)))) if roomy \
            else [_display_name(subj, room)]
    name_size = min(fit(line, 46 if not compact else 42, room, floor=40) for line in name_lines)
    big, stat = _split_bet(sel)
    if compact:
        lines = [(f"{big} {STAT_SHORT.get(stat, stat)}".strip(), fit(f"{big} {STAT_SHORT.get(stat, stat)}".strip(), 72, room, floor=40), 0)]
    else:
        lines = [(big, fit(big, 104 if w > 300 else 92, room, floor=40), 0)]
        if stat:
            lines.append((stat, fit(stat, 46, room, floor=40, tracking=1), 1))
    words_h = (len(name_lines) * (18 + round(name_size * CAP)) + sum(18 + round(size * CAP) for _, size, _ in lines)
               + len(context) * (14 + round(40 * CAP)) + 22)
    # the photo window
    px1, px2, ptop = x1 + 12, x2 - 12, top + 14
    tallest = 300 if not compact else 240
    pbottom = ptop + max(110, min(tallest, round(w * 0.86), perf - words_h - ptop))
    win = card.uid('legWin')
    card.defs.append(f'<clipPath id="{win}"><rect x="{px1}" y="{ptop}" width="{px2 - px1}" height="{pbottom - ptop}" rx="10"/></clipPath>')
    s += (f'<rect x="{px1}" y="{ptop}" width="{px2 - px1}" height="{pbottom - ptop}" rx="10" fill="url(#panel)"/>'
          f'<rect x="{px1}" y="{ptop}" width="{px2 - px1}" height="{pbottom - ptop}" rx="10" fill="url(#speed)"/>')
    art = leg.get('art') or ()
    if art and art[0] == 'photo':
        _, sw, sh = card.image(art[1])
        height = (pbottom - ptop) * (1.2 if compact else 1.12)   # compact windows sit a little closer
        scale = height / sh
        fx, head_top = kit.face_of(art[1])
        # the crown of the head sits just inside the window; anything lower than the window is cropped
        y = min(pbottom - height, ptop + 10 - head_top * scale) if compact else pbottom - height
        y = max(y, ptop + 10 - head_top * scale)
        s += f'<g clip-path="url(#{win})"><g filter="url(#rim)">{card.use(art[1], cx - fx * scale, y, sw * scale, height)}</g></g>'
    elif art and art[0] in ('logo', 'logos'):
        s += kit.logo_disc(card, art[1], cx, (ptop + pbottom) / 2, min(90, (pbottom - ptop) * 0.34), ring=kit.LINE)
    else:
        s += kit.initials_badge(card, cx, (ptop + pbottom) / 2, min(70, w * 0.28, (pbottom - ptop) * 0.4),
                                kit.initials(subj), CHARCOAL[0])
    # name, then the bet
    y = pbottom
    for line in name_lines:
        y += 18 + round(name_size * CAP)
        s += card.text(cx, y, line, name_size, INK_SOFT, anchor='middle')
    for text, size, tracked in lines:
        y += 18 + round(size * CAP)
        s += card.text(cx, y, text, size, INK, anchor='middle', tracking=1 if tracked else 0)
    for text in context:
        y += 14 + round(40 * CAP)
        s += card.text(cx, y, text, 40, INK_SOFT, anchor='middle')
    # stub: the leg's own price
    s += f'<line x1="{x1 + 18}" y1="{perf}" x2="{x2 - 18}" y2="{perf}" stroke="{INK_SOFT}" stroke-width="2.5" stroke-dasharray="3 9" stroke-linecap="round"/>'
    ps = 50 if not compact else 42
    stub_y = perf + (bottom - perf) / 2 + ps * CAP / 2 - 4
    if leg.get('made'):
        # a settled leg: what he finished with, and a green check beside it
        made = leg['made']
        size = fit(made, ps, room - 58, floor=40)
        tw = width(made, size)
        left = cx - (tw + 52) / 2
        s += (f'<circle cx="{left + 20:.0f}" cy="{stub_y - size * CAP / 2:.0f}" r="20" fill="{GREEN}"/>'
              f'<path transform="translate({left + 9:.0f} {stub_y - size * CAP / 2 - 10:.0f}) scale(0.42)" d="{CHECK}" fill="none" '
              f'stroke="{GREEN_INK}" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>')
        s += card.text(left + 52, stub_y, made, size, INK)
    elif 'odds' in leg:
        s += card.text(cx, stub_y, kit.price(leg['odds']), ps, INK_SOFT, anchor='middle')
    # the clip that holds it on the rail
    s += (f'<rect x="{cx - 26}" y="{top - 22}" width="52" height="36" rx="6" fill="#2A332F"/>'
          f'<rect x="{cx - 20}" y="{top - 18}" width="40" height="6" rx="3" fill="#8D9A93"/>')
    return f'<g transform="rotate({angle} {cx} {top - 4})">{s}</g>'


def shows_example(p):
    """Every ticket card prints the $50 example except an owner's personal ticket with no published stake (it shows
    MY CARD, so no dollar figure can read as their stake). Four on the Floor is personal but carries the example by
    the owner's direction for that series ("$50 WINS $X", estimated when the price is)."""
    if p.get('parlayStyle') == 'cbb-four':
        return True
    return not (p.get('personal_no_stake') or (p.get('units') is None and p.get('social_units')))


def example_stake(p):
    """The example stake on a ticket card: $20 on a lotto (owner, Dec 16: "just do 20 pays x on the post"), else $50."""
    if p.get('example_stake'):
        return p['example_stake']
    return 20 if p.get('parlayStyle') == 'stored-lotto' or p.get('lotto') else 50


SERIES = {'daily-double': 'DAILY DOUBLE', 'first-quarter': '1Q PARLAY', 'stored-lotto': 'LOTTO',
          'cbb-four': 'FOUR ON THE FLOOR'}


def rail_rows(n):
    """How the legs hang: one rail up to three, two rails for four to six (top row the larger)."""
    if n <= 3:
        return [n]
    return [(n + 1) // 2, n // 2]


def rail_fits(legs):
    """Every leg's name and bet fit its ticket at a readable size; otherwise the card uses the slip list."""
    n = len(legs)
    if not 2 <= n <= 6:
        return False
    per_row = max(rail_rows(n))
    w = (W - 2 * 100 - 20 * (per_row - 1)) / per_row
    room = w - 2 * TICKET_PAD
    for leg in legs:
        subj, sel = kit.leg_parts(_rail_leg(leg, room)[0])
        big, stat = _split_bet(sel)
        bet = f"{big} {STAT_SHORT.get(stat, stat)}".strip() if n > 3 else big
        if width(_display_name(subj, room), 40) > room or width(bet, 40) > room or (n <= 3 and stat and width(stat, 40, tracking=1) > room):
            return False
    return True


def rail_card(p):
    """Chef's Special as the kitchen's order rail (owner, Nov 30: "get creative"): the ticket price on top,
    each leg its own order ticket hanging from a steel rail with its player, bet and price, and what an example
    $50 wins (profit, stake excluded; EST. when the price is estimated). Props and prices only: no units. Four to
    six legs hang on two rails. A leg may carry 'context' (its opponent and tip time) printed under the bet."""
    legs, n = p['legs'], len(p['legs'])
    rows = rail_rows(n)
    two = len(rows) == 2
    card = kit.Card(kit.H)
    kit.base_defs(card, HOUSE, CHALK)
    kit.felt(card, open_table=True)
    season = kit.holiday(p.get('published'))
    if season == 'christmas':
        kit.snow(card)
    kit.brand(card, 218)
    series = SERIES.get(p.get('parlayStyle'), 'CHEF’S SPECIAL')
    chip_w = width(series, 40, tracking=1.5) + 44
    # Two rails need the height: the price block moves up beside the wordmark (owner: "shift the stuff up top
    # up to the top right to make more room").
    chip, _ = kit.series_chip(card, round(X2 - chip_w) if two else round(W / 2 - chip_w / 2), 30 if two else 186, series)
    card.add(chip)
    odds = kit.price(p['odds'])
    sub = ' · '.join(x for x in (p['book'].upper(), f'{n} LEGS', p.get('date')) if x)
    # Rulebook: "$50 WINS $X" beside the combined odds, X the profit; EST. when the price is estimated.
    example = shows_example(p)
    pay_lead, pay, est = (kit.example_line(p['odds'], p.get('price_estimated'), example_stake(p))
                          if example else ('', '', ''))

    def payout(y, lead_size, pay_size, right=None):
        if not example:
            card.add(card.text(right if right else W / 2, y, 'MY CARD', lead_size + 8, CHALK,
                               anchor='end' if right else 'middle', tracking=2))
            return
        lw, pw = width(pay_lead, lead_size, tracking=1), width(pay, pay_size)
        ew = width(est, lead_size, tracking=1) + 16 if est else 0
        x = (right - lw - 20 - pw - ew) if right else W / 2 - (lw + 20 + pw + ew) / 2
        card.add(card.text(x, y - 4, pay_lead, lead_size, DIM, tracking=1), card.text(x + lw + 20, y, pay, pay_size, CHALK))
        if est:
            card.add(card.text(x + lw + 20 + pw + 16, y - 4, est, lead_size, DIM, tracking=1))

    margin, gap = 100, 20
    if not two:
        card.add(card.text(W / 2, 392, odds, fit(odds, 200, W - 260), CHALK, anchor='middle'))
        card.add(card.text(W / 2, 452, sub, fit(sub, 40, W - 200, tracking=1), DIM, anchor='middle', tracking=1))
        rails = [(490, 530, 1096)]
        payout(1206, 48, 92)
    else:
        odds_size = fit(odds, 124, 420)
        card.add(card.text(X2, 202, odds, odds_size, CHALK, anchor='end'))
        payout(258, 40, 54, right=X2)
        # the book, legs and date sit under the wordmark, left of the price
        room = X2 - width(odds, odds_size) - 40 - 218
        book_line = ' · '.join(x for x in (p['book'].upper(), f'{n} LEGS') if x)
        for i, line in enumerate([book_line] + [x for x in (p.get('date'),) if x]):
            card.add(card.text(218, 168 + 48 * i, line, fit(line, 40, room, tracking=1), DIM, tracking=1))
        rails = [(292, 330, 766), (792, 830, 1244)]
    start = 0
    for (rail_y, top, bottom), count in zip(rails, rows):
        card.add(_order_rail(rail_y))
        w = (W - 2 * margin - gap * (count - 1)) / count if count > 1 or not two else (W - 2 * margin - gap) / 2
        span = count * w + gap * (count - 1)
        left = (W - span) / 2
        perf = bottom - (90 if not two else 58)
        for j in range(count):
            leg = legs[start + j]
            x1 = left + j * (w + gap)
            card.add(_hanging_ticket(card, leg, round(x1), round(x1 + w), top, perf, bottom,
                                     RAIL_TILTS[(start + j) % len(RAIL_TILTS)], compact=two))
        start += count
    kit.chef_clip(card, hat=season == 'christmas')
    kit.footer(card)
    return card


COOKED_GREENS = ('#46EB9E', GREEN, '#0D9A57')    # the table turns winning green: light at the pass, deeper at the edges
COOKED_SHADE = '#0A8249'                          # the headline's hard shadow, a darker cut of the same green


def _cooked_table(card):
    """The whole card in winning green with heat-lamp rays behind the headline."""
    import math
    card.defs.append(
        f'<radialGradient id="cookedBg" cx="50%" cy="22%" r="90%"><stop offset="0" stop-color="{COOKED_GREENS[0]}"/>'
        f'<stop offset="0.45" stop-color="{COOKED_GREENS[1]}"/><stop offset="1" stop-color="{COOKED_GREENS[2]}"/></radialGradient>')
    cx, cy, reach, n = W / 2, 300, 1900, 20
    rays = []
    for i in range(n):
        a0, a1 = 2 * math.pi * (i + 0.25) / n, 2 * math.pi * (i + 0.75) / n
        rays.append(f'<path d="M{cx} {cy} L{cx + reach * math.cos(a0):.0f} {cy + reach * math.sin(a0):.0f} '
                    f'L{cx + reach * math.cos(a1):.0f} {cy + reach * math.sin(a1):.0f} Z"/>')
    card.add(f'<rect width="{W}" height="{card.h}" fill="url(#cookedBg)"/>',
             f'<g fill="#FFFFFF" opacity="0.09">{"".join(rays)}</g>',
             f'<rect width="{W}" height="{card.h}" filter="url(#grain)"/>')


def _ink_brand(card, x=218, y=34):
    """The wordmark in print ink for the green table (chalk on this green would be too faint to read)."""
    card.add(f'<g transform="translate({x} {y}) scale(0.62)">{kit.MARK}</g>'
             f'<g transform="translate({x + 88} {y + 26}) scale(0.46)"><path fill="{GREEN_INK}" fill-rule="evenodd" d="{kit.WORD}"/>'
             f'<path transform="translate(278 0)" fill="{CHALK}" d="{kit.FLAME}"/></g>')


def _ink_footer(card):
    """The usual footer in print ink, straight on the green."""
    y = card.h - 34
    card.add(card.text(56, y, 'keenkooks.com', 26, GREEN_INK, 'd', 700, role='footer'),
             card.text(W - 56, y, '@keenkooks', 26, GREEN_INK, 'd', 700, 'end', role='footer'))


def _ink_pill(card, cx, cy, label, size=50):
    """Chalk words on a print-ink pill, centred on cx."""
    w = width(label, size, tracking=1) + 56
    return (f'<rect x="{cx - w / 2:.0f}" y="{cy - size * 0.74:.0f}" width="{w:.0f}" height="{size * 1.48:.0f}" '
            f'rx="{size * 0.74:.0f}" fill="{GREEN_INK}"/>'
            + card.text(cx - w / 2 + 28, cy + size * CAP / 2, label, size, CHALK, tracking=1)), w


def cooked_ticket_fits(legs):
    """Two to six settled legs hang on the rail; anything else prints as a checked list."""
    return rail_fits(legs)


def cooked_ticket_card(p):
    """A cashed ticket (owner, Dec 3: "more hype when we hit parlays ... a graphic thats green and shows COOKED").
    The table turns winning green, COOKED runs across it in print ink, and every leg still hangs on the order
    rail with its player, the bet, what he finished with and a check. Chalk never sits on the green: ink does."""
    # The game is over: keep who he played, drop the tip time (it printed over what the leg finished with).
    legs = [dict(leg, context=(leg['context'][0], None)) if leg.get('context') else leg for leg in p['legs']]
    n = len(legs)
    hang = cooked_ticket_fits(legs)
    rows = rail_rows(n) if hang else []
    two = len(rows) == 2
    extra = 0 if hang else max(0, n - 10) * 70          # a long ticket grows the card; a leg is never dropped
    card = kit.Card(kit.H + extra)
    kit.base_defs(card, HOUSE, CHALK)
    _cooked_table(card)
    season = kit.holiday(p.get('settled') or p.get('published'))
    if season == 'christmas':
        kit.snow(card)
    _ink_brand(card, 218)
    series = SERIES.get(p.get('parlayStyle'), 'LOTTO' if p.get('lotto') else 'PARLAY')
    top_line = ' · '.join(x for x in (p['book'].upper(), p.get('date')) if x)
    card.add(card.text(X2, 96, top_line, fit(top_line, 40, X2 - 560, tracking=1), GREEN_INK, anchor='end', tracking=1))

    # COOKED: the biggest thing on the card, stamped a few degrees off level
    head = 'COOKED'
    head_size = fit(head, 300 if not two else 232, X2 - X1 - 40, floor=160)
    head_base = (200 if not two else 150) + round(head_size * CAP)
    hx = W / 2 - width(head, head_size, tracking=4) / 2
    mid = head_base - head_size * CAP / 2
    card.add(f'<g transform="rotate(-3 {W / 2} {mid:.0f})">'
             + f'<text x="{hx + 9:.1f}" y="{head_base + 10}" font-family="Barlow Condensed" font-weight="700" font-size="{head_size}" '
               f'letter-spacing="4" fill="{COOKED_SHADE}" aria-hidden="true">{head}</text>'
             + card.text(hx, head_base, head, head_size, GREEN_INK, tracking=4) + '</g>')
    odds = kit.price(p['odds'])
    # The same example as the pre-game ticket, in the past tense: "$50 WON $X", X the profit.
    pills = [f'{n} FOR {n}'] + ([' '.join(x for x in kit.example_line(p['odds'], p.get('price_estimated'),
                                                                     example_stake(p), past=True) if x)]
                                if shows_example(p) else [])
    if two:
        # two rails need the height: the price joins the pills on one row
        pills, pill_size, pill_y = [f'{odds} {series}', *pills], 48, head_base + 66
        while sum(width(t, pill_size, tracking=1) + 56 for t in pills) + 20 * (len(pills) - 1) > X2 - X1 and pill_size > 40:
            pill_size -= 2
        if len(pills) > 2 and sum(width(t, pill_size, tracking=1) + 56 for t in pills) + 40 > X2 - X1:
            pills.pop(1)       # every leg already wears its check; the price and what it won stay big
            pill_size = 48
            while sum(width(t, pill_size, tracking=1) + 56 for t in pills) + 20 > X2 - X1 and pill_size > 40:
                pill_size -= 2
    else:
        line = f'{odds} {series} CASHED'
        line_y = head_base + 104
        card.add(card.text(W / 2, line_y, line, fit(line, 76, X2 - X1, tracking=1), GREEN_INK, anchor='middle', tracking=1))
        pill_size, pill_y = 50, line_y + 78
    widths = [width(text, pill_size, tracking=1) + 56 for text in pills]
    x = W / 2 - (sum(widths) + 20 * (len(pills) - 1)) / 2
    for text, w in zip(pills, widths):
        markup, _ = _ink_pill(card, x + w / 2, pill_y, text, pill_size)
        card.add(markup)
        x += w + 20
    below = pill_y + pill_size * 0.74

    if hang:
        margin, gap = 100, 20
        floor = card.h - 92
        if not two:
            rails = [(below + 34, below + 72, floor)]
        else:
            each = (floor - (below + 28) - 30) / 2
            rails = [(below + 28, below + 64, below + 28 + each), (below + 58 + each, below + 94 + each, floor)]
        start = 0
        for (rail_y, top, bottom), count in zip(rails, rows):
            rail_y, top, bottom = round(rail_y), round(top), round(bottom)
            card.add(_order_rail(rail_y))
            w = (W - 2 * margin - gap * (count - 1)) / count if count > 1 or not two else (W - 2 * margin - gap) / 2
            left = (W - (count * w + gap * (count - 1))) / 2
            perf = bottom - (90 if not two else 62)
            for j in range(count):
                x1 = left + j * (w + gap)
                card.add(_hanging_ticket(card, legs[start + j], round(x1), round(x1 + w), top, perf, bottom,
                                         RAIL_TILTS[(start + j) % len(RAIL_TILTS)], compact=two))
            start += count
    else:
        # the checked list: one chalk slip, a row a leg, the bet on the left and what he finished with on the right
        top, bottom = below + 40, card.h - 96
        row = min(96, (bottom - top - 24) / n)
        slip = (f'<g transform="translate(8 14)"><rect x="{X1 - 28}" y="{top:.0f}" width="{X2 - X1 + 56}" height="{bottom - top:.0f}" rx="18" '
                f'fill="#000" opacity="0.35" filter="url(#soft)"/></g>'
                f'<rect x="{X1 - 28}" y="{top:.0f}" width="{X2 - X1 + 56}" height="{bottom - top:.0f}" rx="18" fill="url(#paper)"/>')
        y = top + 12 + (bottom - top - 24 - row * n) / 2
        for i, leg in enumerate(legs):
            cy = y + row * (i + 0.5)
            made = leg.get('made') or ''
            made_w = width(made, 40) if made else 0
            title = kit.short_words(leg['title'])
            size = fit(title, 46, X2 - X1 - 70 - made_w - (28 if made else 0), floor=40)
            slip += (f'<circle cx="{X1 + 22}" cy="{cy:.0f}" r="22" fill="{GREEN}"/>'
                     f'<path transform="translate({X1 + 10} {cy - 11:.0f}) scale(0.46)" d="{CHECK}" fill="none" stroke="{GREEN_INK}" '
                     f'stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>'
                     + card.text(X1 + 62, cy + size * CAP / 2, title, size, INK))
            if made:
                slip += card.text(X2, cy + 40 * CAP / 2, made, 40, INK_SOFT, anchor='end')
            if i:
                slip += kit.dashed(X1, X2, round(cy - row / 2))
        card.add(slip)
    # the chef on a chalk disc keeps his usual place, with his December hat
    kit.chef_clip(card, hat=season == 'christmas')
    _ink_footer(card)
    return card


def face_fan(card, arts, n, panel_top, panel_bottom, x_min=600):
    """The ticket's players fanned like a hand of cards on the right of the panel (owner, Nov 30: the big chef
    face said nothing about the ticket). Faces fill the room right of the odds (x_min) without touching them:
    up to four, and when that would make them too small, fewer faces and a "+k" chip. A game leg shows its
    first team logo."""
    arts = [a for a in arts if a]
    x_max = PANEL_X2 - 22
    cap = 118 if panel_bottom - panel_top >= 330 else 96

    def size(count):
        return min(cap, {1: 118, 2: 100, 3: 84}.get(count, 70), (x_max - x_min) / (2 + 1.28 * (count - 1)))

    shown = arts[:4]
    while len(shown) > 1 and size(len(shown) + (1 if n > len(shown) else 0)) < 52:
        shown = shown[:-1]
    more = n - len(shown)
    count = len(shown) + (1 if more > 0 else 0)
    r = round(size(count))
    step = r * 1.28
    cx0 = x_max - r - step * (count - 1) / 2                       # right-aligned, inside the panel
    left = cx0 - step * (count - 1) / 2
    mid = (panel_top + panel_bottom) / 2 + 6
    spots = [(left + i * step, mid + 12 * abs(i - (count - 1) / 2) - 6) for i in range(count)]
    order = sorted(range(count), key=lambda i: -abs(i - (count - 1) / 2))   # the middle face lands on top
    out = ''
    for i in order:
        x, y = spots[i]
        out += f'<circle cx="{x:.1f}" cy="{y + 6:.1f}" r="{r + 7}" fill="#000000" opacity="0.28"/>'
        if i < len(shown):
            art = shown[i]
            if art[0] == 'photo':
                out += kit.face_thumb(card, art[1], round(x, 1), round(y, 1), r, ring=CHALK)
            else:
                out += kit.logo_disc(card, art[1], round(x, 1), round(y, 1), r - 3, ring=CHALK)
        else:
            out += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 3}" fill="{CHALK}"/>'
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{kit.NIGHT}"/>'
                    + card.text(round(x, 1), round(y + r * 0.62 * CAP / 2 * 1.1, 1), f'+{more}', round(r * 0.66), CHALK, anchor='middle'))
    return out


def ticket_card(p):
    """Chef's Special. Two to six legs hang on the order rail (two rails from four); longer tickets, or names
    too long for a ticket, stand together on the poster slip."""
    n = len(p['legs'])
    if rail_fits(p['legs']):
        return rail_card(p)
    compact = n >= 7
    extra = max(0, n - 8) * 60                # nine or more legs: the canvas grows, a leg is never dropped
    card = kit.Card(kit.H + extra)
    top, bottom, glow = kit.team_panel(*p['hero_team'])
    photos = [a[1] for a in p.get('faces') or [] if a[0] == 'photo']
    group = len(photos) >= 2
    hero_size, sub_size = (150, 40) if compact and group else (160, 42) if compact else (196, 42) if group else (232, 46)
    hero_base = 260 + (14 if compact else 20) + round(hero_size * CAP)
    sub_base = hero_base + (50 if compact else 58)
    # With the players in the panel the book line takes two short lines, so the photos get the room to the right
    # of every word and the odds (owner: "don't block out the verbiage or odds").
    book_line = f"{p['book'].upper()} · {n} LEGS"
    sub_lines = [book_line, p['date']] if group and p.get('date') else [f"{book_line} · {p['date']}" if p.get('date') else book_line]
    sub_gap = sub_size + 10
    panel_bottom = sub_base + sub_gap * (len(sub_lines) - 1) + (22 if compact else 26)
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(790, 300))
    height = min(560, (panel_bottom - PANEL_TOP) * (1.6 if compact else 1.42))
    breakout = ''
    odds_right = COL_X - 6 + width(kit.price(p['odds']), hero_size)
    text_right = max([odds_right] + [COL_X + width(line, sub_size, tracking=1) for line in sub_lines])
    if group:
        in_panel, breakout = group_photo(card, photos, PANEL_TOP, panel_bottom, text_right + 22)
        inner += in_panel
    elif p.get('faces'):
        inner += face_fan(card, p['faces'], n, PANEL_TOP, panel_bottom, odds_right + 28)
    elif p.get('photo'):
        in_panel, breakout = kit.hero_photo(card, p['photo'], PANEL_TOP, panel_bottom, face_x=830, height=height)
        inner += in_panel + f'<rect x="{PANEL_X1}" y="{PANEL_TOP}" width="{PANEL_X2 - PANEL_X1}" height="{panel_bottom - PANEL_TOP}" rx="14" fill="url(#scrim)"/>'
    elif p.get('hero_logo'):
        inner += kit.logo_disc(card, p['hero_logo'], 790, (PANEL_TOP + panel_bottom) / 2 + 8, 130, ring=bottom)
    else:
        inner += kit.initials_badge(card, 790, (PANEL_TOP + panel_bottom) / 2 + 8, 130,
                                    p.get('hero_team_name', 'K'), top)
    series = SERIES.get(p.get('parlayStyle'), 'CHEF’S SPECIAL')
    chip, _ = kit.series_chip(card, COL_X, 204, series)
    inner += chip
    inner += card.text(COL_X - 6, hero_base, kit.price(p['odds']), hero_size, CHALK)
    for i, line in enumerate(sub_lines):
        limit = COL_MAX + 20 - COL_X if not group else text_right - COL_X
        inner += card.text(COL_X, sub_base + sub_gap * i, line, kit.fit(line, sub_size, limit, tracking=1), CHALK, tracking=1)

    # Owner, Nov 30: no units or payout on the ticket, just the props and the odds. The legs take the slip,
    # spread over it rather than leaving a blank stretch above the stub.
    legs_top = panel_bottom + (14 if compact else 20)
    perf = (1116 if compact else 1104) + extra
    room = perf - 16 - legs_top
    if n <= 2:
        row = min(220, room / n)
        legs_top += max(0, (room - row * n) / 2)
        inner += tall_rows(card, p['legs'], legs_top, row)
    else:
        row = max(60, min(82 if n > 4 else 136, room / n))
        legs_top += max(0, (room - row * n) / 2)      # a short ticket sits in the middle of the slip
        rows, _ = leg_rows(card, p['legs'], legs_top, row, compact)
        inner += rows
    # The stub: what an example $50 wins at the posted price (rulebook: "$50 WINS $X", X the profit; EST. when the
    # price is estimated).
    stub_y = perf + 66 if not compact else perf + 60
    if not shows_example(p):
        inner += card.text(X1, stub_y - 4, 'MY CARD', 44, INK_SOFT, tracking=1)
    else:
        lead, pay, est = kit.example_line(p['odds'], p.get('price_estimated'), example_stake(p))
        lw, pw = width(lead, 44, tracking=1), width(pay, 72)
        inner += card.text(X1, stub_y - 4, lead, 44, INK_SOFT, tracking=1)
        inner += card.text(X1 + lw + 20, stub_y, pay, 72, INK)
        if est:
            inner += card.text(X1 + lw + 20 + pw + 16, stub_y - 4, est, 44, INK_SOFT, tracking=1)
    if ORDER_UP:
        inner += kit.order_up(card, X2, perf + 48)
    frame(card, (top, bottom), glow, perf, 1196 + extra, inner, breakout, season=kit.holiday(p.get('published')))
    return card


# ---------------------------------------------------------------------------- 80/20 Climb
# ------------------------------------------------------------------ Christmas Tasting Menu (owner, Dec 9: "get some
# better graphics for these events/climbs... just words will never get attraction"). The Climb ticket becomes a
# printed holiday menu: the course tonight in big letters on a cranberry panel, then the whole menu with every
# served course checked off. Future courses show no guessed dollars; only Dessert ($500) and the Nightcap ($1,000)
# carry their fixed targets.
MENU_PANEL = ('#9A1D2E', '#3E0A13')
MENU_GLOW = '#FFD9DE'
HOLLY, BERRY, SERVED_INK = '#1E7A46', '#D7262F', '#0F7A45'
DINNER = ('Amuse-bouche', 'Soup', 'Salad', 'Fish', 'Main', 'Cheese', 'Seconds')
AFTER_DINNER = ('Coffee', 'Petit fours', 'Digestif', 'Cordial')
ROMAN = ('I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X')


def menu_courses(p):
    """[(label, state, value)] for the printed menu. state: served, tonight, sent-back, push, future, off."""
    course, step, result = p['course'], int(p['step']), p.get('result')
    before = float(p['stake']) + (0 if p.get('full_rollover') else float(p.get('banked') or 0))
    tonight = {'win': 'served', 'loss': 'sent-back', 'push': 'push', 'void': 'push'}.get(result, 'tonight')
    after = 'off' if result == 'loss' else 'future'
    rows = []
    if before < 500:
        if course in DINNER:
            names = list(DINNER[:max(5, DINNER.index(course) + 1)])
        else:                                  # Dessert (or a Nightcap reached in one jump) closes dinner
            names = list(DINNER[:max(0, step - 1)])
        for index, name in enumerate(names, 1):
            rows.append((name, 'served' if index < step else tonight if name == course else after, ''))
        rows.append(('Dessert', tonight if course == 'Dessert' else 'served' if course == 'Nightcap' else after, '$500'))
    else:
        rows.append(('Dinner through Dessert', 'served', '$500'))
        served = AFTER_DINNER.index(course) if course in AFTER_DINNER else 0
        for name in AFTER_DINNER[:served]:
            rows.append((name, 'served', ''))
        if course in AFTER_DINNER:
            rows.append((course, tonight, ''))
    rows.append(('Nightcap', tonight if course == 'Nightcap' else after, '$1,000'))
    return rows


def holly(cx, cy, flip=False):
    """Two holly leaves and three berries, drawn (no emoji font needed)."""
    sx = -1 if flip else 1
    leaf = 'M0 0 C10 -16 26 -18 40 -10 C34 -4 36 4 30 8 C24 6 18 12 12 10 C10 4 4 4 0 0 Z'
    return (f'<g transform="translate({cx} {cy}) scale({sx} 1)">'
            f'<path d="{leaf}" fill="{HOLLY}"/><path d="{leaf}" transform="rotate(150) scale(1 -1)" fill="{HOLLY}"/>'
            f'<circle cx="-2" cy="-4" r="7" fill="{BERRY}"/><circle cx="8" cy="-10" r="6" fill="{BERRY}"/>'
            f'<circle cx="6" cy="3" r="6" fill="{BERRY}"/></g>')


def menu_mark(x, cy, state):
    """Row bullet: green check served, cranberry ring tonight, red cross sent back, muted ring later."""
    if state == 'served':
        return (f'<circle cx="{x}" cy="{cy}" r="20" fill="{GREEN}"/>'
                f'<path transform="translate({x - 12} {cy - 11}) scale(0.46)" d="{CHECK}" fill="none" stroke="{GREEN_INK}" '
                f'stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>')
    if state == 'sent-back':
        return (f'<circle cx="{x}" cy="{cy}" r="20" fill="{RED}"/>'
                f'<path transform="translate({x - 10} {cy - 10}) scale(0.42)" d="{CROSS}" fill="none" stroke="{INK}" '
                f'stroke-width="12" stroke-linecap="round"/>')
    if state in ('tonight', 'push'):
        return (f'<circle cx="{x}" cy="{cy}" r="20" fill="{MENU_PANEL[0]}"/>'
                f'<circle cx="{x}" cy="{cy}" r="8" fill="{CHALK}"/>')
    return f'<circle cx="{x}" cy="{cy}" r="15" fill="none" stroke="{kit.MUTED}" stroke-width="5"/>'


def menu_rows(card, p, top, pitch):
    out = ''
    size = 44 if pitch >= 52 else 40
    words = {'served': ('SERVED', SERVED_INK), 'tonight': ('TONIGHT', MENU_PANEL[0]),
             'sent-back': ('SENT BACK', RED), 'push': ('AGAIN', MENU_PANEL[0])}
    for index, (name, state, value) in enumerate(menu_courses(p)):
        base = top + pitch * index
        out += menu_mark(X1 + 22, base - 15, state)
        label = f'{ROMAN[min(index, len(ROMAN) - 1)]}.  {name.upper()}'
        ink = INK if state in ('served', 'tonight', 'sent-back', 'push') else INK_SOFT
        out += card.text(X1 + 62, base, label, size, ink, tracking=1)
        right, fill = words.get(state, (value, INK_SOFT))
        if state == 'tonight':
            right = f"{kit.money(p['stake'])} {p.get('next_word', 'TONIGHT')}"
        if state in ('tonight', 'push'):
            out += kit.pill(card, X2, base - 15, right, MENU_PANEL[0], CHALK, size=40)
            rw = width(right, 40, tracking=1) + 48
        else:
            out += card.text(X2, base, right, size, fill, anchor='end') if right else ''
            rw = width(right, size) if right else 0
        out += kit.dots(X1 + 62 + width(label, size, tracking=1) + 16, X2 - rw - 16, base - 6)
    return out


def tasting_menu_card(p):
    """One Christmas Tasting Menu course, open or settled."""
    result = p.get('result')
    card = kit.Card()
    panel_bottom = 500
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(760, 300))
    chip, _ = kit.series_chip(card, COL_X, 196, 'CHRISTMAS TASTING MENU')
    inner += chip + holly(X2 - 40, 226) + holly(X2 - 100, 236, flip=True)
    course, step = p['course'], int(p['step'])
    stake, payout = p['stake'], p['payout']
    price_line = f"{kit.price(p['odds'])} {p['book'].upper()}"
    if not result:
        inner += card.text(COL_X, 304, f'COURSE {step}', 52, MENU_GLOW, tracking=3)
        inner += card.text(COL_X, 410, course.upper(), fit(course.upper(), 120, X2 - COL_X, floor=72), CHALK)
        money_line = f"{kit.money(stake)} → {kit.money(payout)}  {kit.DOT}  {price_line}"
    else:
        inner += card.text(COL_X, 304, f'COURSE {step}  {kit.DOT}  {course.upper()}', 52, MENU_GLOW, tracking=2)
        complete = result == 'win' and course in ('Dessert', 'Nightcap')
        verdict = {'win': f'{course.upper()} IS SERVED' if complete else 'SERVED',
                   'loss': 'SENT BACK', 'push': 'BACK TO THE KITCHEN', 'void': 'BACK TO THE KITCHEN'}[result]
        inner += card.text(COL_X, 410, verdict, fit(verdict, 120, X2 - COL_X, floor=64), CHALK)
        if result == 'win':
            money_line = f"{kit.money(stake)} → {kit.money(payout)}  {kit.DOT}  {price_line}"
        elif result == 'loss':
            money_line = f"{kit.money(stake)} RODE  {kit.DOT}  THE MENU ENDS HERE"
        else:
            money_line = f"{kit.money(stake)} RIDES THIS COURSE AGAIN"
    inner += card.text(COL_X, panel_bottom - 34, money_line, fit(money_line, 50, X2 - COL_X, floor=40), CHALK, tracking=1)
    top = panel_bottom + 18
    legs = p['legs'][:3]
    pitch = 64 if len(legs) == 3 else 84
    rows, _ = leg_rows(card, legs, top, pitch, compact=len(legs) == 3, settled=p.get('leg_results'))
    inner += rows
    perf = top + pitch * len(legs) + 22
    courses = menu_courses(p)
    head = perf + 66
    tw = width('THE MENU', 48, tracking=6)
    inner += (holly(540 - tw / 2 - 52, head - 16, flip=True) + holly(540 + tw / 2 + 52, head - 16)
              + card.text(540, head, 'THE MENU', 48, INK, anchor='middle', tracking=6))
    bottom = 1196
    first = head + 66
    spare = bottom - 54 - first - (64 if not result else 0)          # room for the closing line on an open course
    row_pitch = max(44, min(60, spare // max(1, len(courses) - 1)))
    inner += menu_rows(card, p, first, row_pitch)
    closing = first + row_pitch * (len(courses) - 1) + 64
    if not result and closing <= bottom - 44:
        inner += card.text(540, closing, 'ONE SHOT. A MISS ENDS THE MENU.', 40, INK_SOFT, anchor='middle', tracking=2)
    frame(card, MENU_PANEL, MENU_GLOW, perf, bottom, inner, season='christmas')
    return card


def menu_board_card(p):
    """The Tasting Menu between courses (teasers, launches, milestones): where the menu stands, no legs.
    p: course, step, stake (riding into the next course), kicker (one line, e.g. 'COURSE 1 COMES OUT THURSDAY'),
    served (courses already won). Only the money already riding and the fixed targets are printed."""
    card = kit.Card()
    panel_bottom = 500
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(760, 300))
    chip, _ = kit.series_chip(card, COL_X, 196, 'CHRISTMAS TASTING MENU')
    inner += chip + holly(X2 - 40, 226) + holly(X2 - 100, 236, flip=True)
    kicker = str(p.get('kicker') or f"COURSE {p['step']} IS NEXT").upper()
    inner += card.text(COL_X, 304, kicker, fit(kicker, 52, X2 - COL_X, floor=40), MENU_GLOW, tracking=2)
    stake = float(p['stake'])
    target = 1000 if stake >= 500 else 500
    hero = f"{kit.money(stake)} → {kit.money(target)}"
    inner += card.text(COL_X, 410, hero, fit(hero, 120, X2 - COL_X, floor=72), CHALK)
    sub = 'BY CHRISTMAS  ·  THEN ON TO $1,000' if target == 500 else 'THE NIGHTCAP IS $1,000'
    inner += card.text(COL_X, panel_bottom - 34, sub, fit(sub, 50, X2 - COL_X, floor=40), CHALK, tracking=1)
    perf = panel_bottom + 30
    head = perf + 74
    tw = width('THE MENU', 48, tracking=6)
    inner += (holly(540 - tw / 2 - 52, head - 16, flip=True) + holly(540 + tw / 2 + 52, head - 16)
              + card.text(540, head, 'THE MENU', 48, INK, anchor='middle', tracking=6))
    menu = dict(p, result=None, full_rollover=True, next_word='NEXT')
    courses = menu_courses(menu)
    first = head + 74
    bottom = 1196
    row_pitch = max(44, min(66, (bottom - 54 - first - 64) // max(1, len(courses) - 1)))
    inner += menu_rows(card, menu, first, row_pitch)
    closing = first + row_pitch * (len(courses) - 1) + 70
    inner += card.text(540, closing, 'ONE SHOT. EVERY COURSE GRADED IN PUBLIC.', 40, INK_SOFT, anchor='middle', tracking=2)
    frame(card, MENU_PANEL, MENU_GLOW, perf, bottom, inner, season='christmas')
    return card


# ------------------------------------------------------------------ Low & Slow, the Christmas roast (owner, Dec 11:
# "Lets do it our own... Fun graphics fun plays fun money"). Run 7: $50 cooks into $1,000 by Christmas Day, one oven
# hour a day. The card is a roast in the oven with a dial meat thermometer whose needle climbs from $50 toward DONE
# at $1,000. Ember red and charcoal, never a bright green. Only the dollars the challenge itself carries are printed:
# the $50 start, the money riding, what a win returns and the $1,000 finish.
ROAST_PANEL = ('#8A1C1C', '#2A0A0A')
ROAST_GLOW = '#FFE1DC'
EMBER, EMBER_DEEP, MEAT, MEAT_DARK, TWINE, STEEL = '#C8261E', '#7A1010', '#6E2A1E', '#3F150E', '#F3E7DA', '#C9D2CE'
ROAST_START, ROAST_DONE, ROAST_HOURS = 50, 1000, 14
DIAL = (800, 290, 114)              # centre x, centre y, radius of the thermometer face in the panel
DIAL_SWEEP = (210, -30)             # degrees, counter-clockwise from 3 o'clock: $50 at lower left, DONE at lower right


def roast_fraction(value, start=ROAST_START, done=ROAST_DONE):
    """Where a balance sits on the thermometer: 0 at $50, 1 at DONE, on a doubling (log) scale."""
    import math
    value = max(float(value or start), start)
    return max(0.0, min(1.0, math.log(value / start) / math.log(done / start)))


def _dial_point(fraction, radius, cx=DIAL[0], cy=DIAL[1]):
    import math
    angle = math.radians(DIAL_SWEEP[0] + (DIAL_SWEEP[1] - DIAL_SWEEP[0]) * fraction)
    return cx + radius * math.cos(angle), cy - radius * math.sin(angle)


def _dial_arc(f0, f1, radius):
    (x0, y0), (x1, y1) = _dial_point(f0, radius), _dial_point(f1, radius)
    large = 1 if (f1 - f0) * (DIAL_SWEEP[0] - DIAL_SWEEP[1]) > 180 else 0
    return f'M{x0:.1f} {y0:.1f} A{radius} {radius} 0 {large} 1 {x1:.1f} {y1:.1f}'


def roast(card, cx=DIAL[0], base=514):
    """The roast in its pan, tied with twine, under the thermometer."""
    dome = f'M{cx - 160} {base} C{cx - 166} {base - 126} {cx + 166} {base - 126} {cx + 160} {base} Z'
    clip = card.uid('roast')
    card.defs.append(f'<clipPath id="{clip}"><path d="{dome}"/></clipPath>')
    twine = ''.join(f'<path d="M{cx + dx - 8} {base} C{cx + dx - 2} {base - 50} {cx + dx + 2} {base - 80} {cx + dx + 8} {base - 130}" '
                    f'fill="none" stroke="{TWINE}" stroke-width="7" stroke-linecap="round"/>'
                    for dx in (-100, -34, 34, 100))
    return (f'<ellipse cx="{cx}" cy="{base + 6}" rx="196" ry="20" fill="#000" opacity="0.35"/>'
            f'<path d="{dome}" fill="{MEAT}"/>'
            f'<g clip-path="url(#{clip})">'
            f'<path d="M{cx - 170} {base - 34} C{cx - 70} {base - 10} {cx + 70} {base - 10} {cx + 170} {base - 34} V{base} H{cx - 170} Z" fill="{MEAT_DARK}"/>'
            f'<path d="M{cx - 104} {base - 64} C{cx - 50} {base - 92} {cx + 10} {base - 96} {cx + 66} {base - 86}" fill="none" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="12" stroke-linecap="round"/>'
            + twine + '</g>' +
            f'<path d="M{cx - 196} {base - 6} H{cx + 196} L{cx + 176} {base + 26} H{cx - 176} Z" fill="#15171A"/>'
            f'<rect x="{cx - 206}" y="{base - 12}" width="412" height="10" rx="5" fill="{STEEL}"/>')


def thermometer(card, needle, win=None, done=False):
    """The dial meat thermometer: chalk face, ember arc up to the needle, $50 at the start and DONE at the end.
    ``needle`` is the balance riding now; ``win`` marks what a win returns."""
    cx, cy, r = DIAL
    f = roast_fraction(needle)
    ticks = ''
    for i in range(29):
        x0, y0 = _dial_point(i / 28, r - 14)
        x1, y1 = _dial_point(i / 28, r - (30 if i % 7 == 0 else 22))
        ticks += f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{INK_SOFT}" stroke-width="{4 if i % 7 == 0 else 2.5}" stroke-linecap="round"/>'
    out = (f'<rect x="{cx - 7}" y="{cy + r - 6}" width="14" height="{514 - 72 - (cy + r - 6)}" rx="5" fill="{STEEL}"/>'
           f'<circle cx="{cx}" cy="{cy}" r="{r + 12}" fill="{EMBER_DEEP}" filter="url(#drop)"/>'
           f'<circle cx="{cx}" cy="{cy}" r="{r + 4}" fill="{STEEL}"/>'
           f'<circle cx="{cx}" cy="{cy}" r="{r - 2}" fill="{CHALK}"/>'
           f'<path d="{_dial_arc(0, 1, r - 44)}" fill="none" stroke="{RULE}" stroke-width="16" stroke-linecap="round"/>')
    if f > 0.004:
        out += f'<path d="{_dial_arc(0, f, r - 44)}" fill="none" stroke="{EMBER}" stroke-width="16" stroke-linecap="round"/>'
    out += ticks
    if win is not None and not done:
        wx0, wy0 = _dial_point(roast_fraction(win), r - 56)
        wx1, wy1 = _dial_point(roast_fraction(win), r - 32)
        out += f'<line x1="{wx0:.1f}" y1="{wy0:.1f}" x2="{wx1:.1f}" y2="{wy1:.1f}" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    nx, ny = _dial_point(1.0 if done else f, r - 26)
    out += (f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>'
            f'<circle cx="{cx}" cy="{cy}" r="15" fill="{EMBER}"/><circle cx="{cx}" cy="{cy}" r="6" fill="{CHALK}"/>')
    out += card.text(cx - 40, cy + 92, kit.money(ROAST_START), 40, INK_SOFT, anchor='middle')
    out += card.text(cx + 40, cy + 92, 'DONE', 40, EMBER_DEEP, anchor='middle')
    return out


def hour_pips(card, step, result, top, hours=ROAST_HOURS, label=True):
    """One pip per oven hour: cooked hours checked, tonight's ring, a burnt cross, hours still to come muted."""
    count = max(hours, int(step))
    pitch = (X2 - X1) / count
    out = ''
    for index in range(1, count + 1):
        cx = X1 + pitch * (index - 0.5)
        state = ('cooked' if index < step or (index == step and result == 'win') else
                 'burnt' if index == step and result == 'loss' else
                 'tonight' if index == step else 'later')
        if state == 'cooked':
            out += (f'<circle cx="{cx:.1f}" cy="{top}" r="22" fill="{EMBER}"/>'
                    f'<path transform="translate({cx - 13:.1f} {top - 12}) scale(0.5)" d="{CHECK}" fill="none" stroke="{CHALK}" '
                    f'stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>')
        elif state == 'burnt':
            out += (f'<circle cx="{cx:.1f}" cy="{top}" r="22" fill="{INK}"/>'
                    f'<path transform="translate({cx - 11:.1f} {top - 11}) scale(0.46)" d="{CROSS}" fill="none" stroke="{RED}" '
                    f'stroke-width="12" stroke-linecap="round"/>')
        elif state == 'tonight':
            out += (f'<circle cx="{cx:.1f}" cy="{top}" r="24" fill="none" stroke="{EMBER}" stroke-width="7"/>'
                    f'<circle cx="{cx:.1f}" cy="{top}" r="10" fill="{EMBER}"/>')
        else:
            out += f'<circle cx="{cx:.1f}" cy="{top}" r="17" fill="none" stroke="{kit.MUTED}" stroke-width="5"/>'
        if label and (pitch >= 50 or index % 2 == 0 or index == count):
            ink = INK if state in ('cooked', 'tonight', 'burnt') else INK_SOFT
            out += card.text(cx, top + 70, str(index), 40, ink, anchor='middle')
    return out


def roast_flames(cx, cy, scale=1.0):
    """Two small ember flames, drawn (no emoji font needed)."""
    return ''.join(f'<path transform="translate({cx + dx} {cy}) scale({scale * s})" d="{kit.CHIP_FLAME}" fill="{EMBER}"/>'
                   for dx, s in ((-14, 0.9), (14, 0.7)))


def _roast_panel(card, panel_bottom, kicker, hero, sub, needle, win=None, done=False):
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(DIAL[0], DIAL[1]))
    chip, _ = kit.series_chip(card, COL_X, 196, 'LOW & SLOW', flame=True)
    inner += chip
    room = DIAL[0] - 190 - COL_X
    inner += card.text(COL_X, 312, kicker, fit(kicker, 52, room, floor=40, tracking=2), ROAST_GLOW, tracking=2)
    inner += card.text(COL_X, 430, hero, fit(hero, 150, room, floor=72), CHALK)
    inner += card.text(COL_X, panel_bottom - 34, sub, fit(sub, 50, room, floor=40, tracking=1), CHALK, tracking=1)
    inner += roast(card) + thermometer(card, needle, win, done)
    return inner


def _roast_head(card, y, words='THE COOK'):
    tw = width(words, 48, tracking=6)
    return (roast_flames(540 - tw / 2 - 44, y - 16, 0.9) + roast_flames(540 + tw / 2 + 44, y - 16, 0.9)
            + card.text(540, y, words, 48, INK, anchor='middle', tracking=6))


def low_slow_card(p):
    """One Low & Slow cook, open or settled: the hour, the legs, the thermometer and every hour of the roast."""
    result = p.get('result')
    card = kit.Card()
    panel_bottom = 540
    step, stake, payout = int(p['step']), float(p['stake']), float(p['payout'])
    done = p.get('course') == 'Done'
    price_line = f"{kit.price(p['odds'])} {p['book'].upper()}"
    if not result:
        kicker = 'THE CHRISTMAS ROAST'
        hero = f'HOUR {step}'
        needle, win = stake, payout
    else:
        kicker = f'HOUR {step}  {kit.DOT}  THE CHRISTMAS ROAST'
        hero = {'win': 'DONE' if done or p.get('complete') else 'COOKED', 'loss': 'BURNT',
                'push': 'BACK IN THE OVEN', 'void': 'BACK IN THE OVEN'}[result]
        needle, win = (payout if result == 'win' else stake), None
    inner = _roast_panel(card, panel_bottom, kicker, hero, price_line, needle, win,
                         done=result == 'win' and (done or p.get('complete')))
    top = panel_bottom + 18
    legs = p['legs'][:2]
    pitch = 130 if len(legs) == 1 else 100
    rows, _ = leg_rows(card, legs, top, pitch, settled=p.get('leg_results'))
    inner += rows
    perf = top + pitch * len(legs) + 22
    bottom = 1196
    spare = 0 if len(legs) > 1 else 30            # one leg leaves room to breathe
    head = perf + 62 + spare
    inner += _roast_head(card, head)
    pips = head + 56 + spare // 2
    inner += hour_pips(card, step, result, pips)
    y = pips + 128 + spare // 2
    if not result:
        lines = [('RIDING TONIGHT', kit.money(stake)), ('A WIN RETURNS', kit.money(payout)),
                 ('DONE AT', kit.money(ROAST_DONE))]
    elif result == 'win':
        lines = [('RODE', kit.money(stake)), ('CAME BACK', kit.money(payout)),
                 ('DONE AT', kit.money(ROAST_DONE))]
    elif result == 'loss':
        lines = [('RODE', kit.money(stake)), ('STARTED AT', kit.money(ROAST_START))]
    else:
        lines = [('RIDES THIS HOUR AGAIN', kit.money(stake)), ('DONE AT', kit.money(ROAST_DONE))]
    pitch_lines = 50 if len(lines) == 3 else 60
    for label, value in lines:
        inner += kit.leader(card, y, label, value, lsize=40, rsize=48)
        y += pitch_lines
    closing = ('ONE SHOT. BURNT ENDS IT.' if not result else
               'THE ROAST IS OVER. NO RESTART.' if result == 'loss' else
               'OUT OF THE OVEN.' if result == 'win' and (done or p.get('complete')) else
               'THE WHOLE RETURN RIDES ON.' if result == 'win' else 'SAME HOUR, SAME MONEY.')
    if y - 2 <= bottom - 20:
        inner += card.text(540, y - 2, closing, 40, INK_SOFT, anchor='middle', tracking=2)
    frame(card, ROAST_PANEL, ROAST_GLOW, perf, bottom, inner, season='christmas')
    return card


def roast_pace(stake, today=None, done=ROAST_DONE):
    """(American price each remaining cook needs, 'N DAYS') to reach $1,000 by Christmas Day, one cook a day from
    today. Owner, Dec 17: Christmas stays the finish; the board shows the pace so followers see the race each day.
    None outside the roast's dates or once the money is already there."""
    from datetime import date, datetime, timezone
    from zoneinfo import ZoneInfo
    if today is None:
        today = datetime.now(timezone.utc).astimezone(ZoneInfo('America/New_York')).date()
    elif isinstance(today, str):
        today = date.fromisoformat(today[:10])
    days = (date(today.year, 12, 25) - today).days + 1
    if not 1 <= days <= 14 or not stake or stake >= done:
        return None
    multiple = (done / float(stake)) ** (1 / days) - 1
    price = round(-100 / multiple) if multiple < 1 else round(100 * multiple)
    return price, f"{days} DAY{'S' if days != 1 else ''}"


def low_slow_board_card(p):
    """Low & Slow between cooks (the launch, teasers, milestones): where the roast stands, no legs.
    p: step (the next hour), stake (riding into it), kicker (one line, e.g. 'FIRST COOK SATURDAY')."""
    card = kit.Card()
    panel_bottom = 540
    step, stake = int(p.get('step') or 1), float(p['stake'])
    kicker = str(p.get('kicker') or f'HOUR {step} IS NEXT').upper()
    hero = f"{kit.money(stake)} → {kit.money(ROAST_DONE)}"
    inner = _roast_panel(card, panel_bottom, kicker, hero, 'BY CHRISTMAS DAY', stake)
    perf = panel_bottom + 30
    head = perf + 86
    inner += _roast_head(card, head, 'THE COOK')
    pips = head + 96
    inner += hour_pips(card, step, None, pips)
    y = pips + 170
    pace = roast_pace(stake, p.get('today'))
    lines = [('RIDING NEXT', kit.money(stake)),
             ('PACE TO DONE', f"{kit.price(pace[0])} A DAY, {pace[1]} LEFT") if pace else ('ONE COOK A DAY', 'DEC 12 TO 25'),
             ('DONE AT', kit.money(ROAST_DONE))]
    for label, value in lines:
        inner += kit.leader(card, y, label, value, lsize=42, rsize=52)
        y += 72
    inner += card.text(540, y + 14, 'ONE SHOT. BURNT ENDS IT.', 40, INK_SOFT, anchor='middle', tracking=2)
    frame(card, ROAST_PANEL, ROAST_GLOW, perf, 1196, inner, season='christmas')
    return card


def climb_card(p):
    import social_units
    full = p.get('full_rollover')
    money = social_units.climb if p.get('social_units') and not full else kit.money
    result = p.get('result')
    card = kit.Card()
    panel_bottom = 568
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(540, 380))
    chip, _ = kit.series_chip(card, COL_X, 204, 'THE CLIMB' if full else '80/20 CLIMB')
    inner += chip
    if p.get('hide_amounts'):
        title = f"STEP {p['step']}"
        inner += card.text(COL_X, 430, title, 126, CHALK)
        sub = f"CLIMB #{p['run']} · {kit.price(p['odds'])} {p['book'].upper()}"
        inner += card.text(COL_X, panel_bottom - 30, sub, 46, CHALK, tracking=1)
        pitch = 72 if len(p['legs']) > 2 else 84
        rows, _ = leg_rows(card, p['legs'], panel_bottom + 24, pitch, compact=len(p['legs']) > 2,
                           settled=p.get('leg_results'))
        inner += rows
        y = panel_bottom + 44 + pitch * len(p['legs'])
        wording = {'win': 'CASHED', 'loss': 'MISSED', 'push': 'PUSH', 'void': 'VOID'}
        inner += kit.leader(card, y + 70, 'Climb', wording[result] if result else 'OPEN STEP')
        frame(card, HOUSE, CHALK, y + 114, 1196, inner)
        return card
    cy, r = 396, 104
    a, b = 316, 764
    inner += kit.poker_chip(card, a, cy, r, money(p['stake']))
    payout = p['payout']
    if full and result in ('loss', 'push', 'void'):
        payout = 0 if result == 'loss' else p['stake']
    inner += kit.poker_chip(card, b, cy, r, money(payout))
    inner += (f'<path d="M{a + r + 34} {cy} H{b - r - 46}" stroke="{CHALK}" stroke-width="12" stroke-linecap="round"/>'
              f'<path d="M{b - r - 70} {cy - 30} L{b - r - 34} {cy} L{b - r - 70} {cy + 30}" fill="none" stroke="{CHALK}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>')
    sub = f"CLIMB #{p['run']} · STEP {p['step']} · {kit.price(p['odds'])} {p['book'].upper()}"
    if p.get('combined'):
        push_count = sum(r['result'] == 'push' for r in p['rows'])
        void_count = sum(r['result'] == 'void' for r in p['rows'])
        sub = f"{count_label(len(p['rows']), 'BEST BETS')} · {wins}W/{misses}L/{push_count}P/{void_count}V"
    inner += card.text(COL_X, panel_bottom - 30, sub, 46, CHALK, tracking=1)
    # legs
    top = panel_bottom + 24
    pitch = 64 if len(p['legs']) == 3 else 84
    rows, _ = leg_rows(card, p['legs'], top, pitch, compact=len(p['legs']) == 3, settled=p.get('leg_results'))
    inner += rows
    y = top + pitch * len(p['legs']) + 20
    inner += kit.dashed(X1, X2, y)
    y += 70
    if full:
        inner += kit.leader(card, y, 'The goal', money(p['goal']))
    else:
        inner += kit.leader(card, y, 'Banked so far' if not result else 'All climbs banked', money(p['banked']))
    y += 70
    if result == 'win':
        next_line = (f"CLIMB COMPLETE · NEXT {money(p['start'])}" if p.get('complete') else
                     f"{money(p['bank_this'])} BANKED · STEP {p['step'] + 1} {money(p['next_stake'])} RIDES")
    elif result == 'loss':
        next_line = f"MISSED · NEXT CLIMB {money(p['start'])}"
    elif result in ('push', 'void'):
        next_line = f"{result.upper()} · STEP {p['step']} AGAIN · {money(p['stake'])} RIDES"
    else:
        next_line = f"{money(p['bank_this'])} BANKED · {money(p['next_stake'])} RIDES"
    if full and (not result or result == 'win' and not p.get('complete')):
        next_line = f"{money(p['next_stake'])} ROLLS TO STEP {p['step'] + 1}"
    if p.get('course') and (result == 'loss' or p.get('complete')):
        next_line = 'MENU ENDED' if result == 'loss' else 'MENU COMPLETE'
    inner += kit.leader(card, y, 'If it cashes' if not result else 'Result', next_line)
    perf = y + 44
    inner += climb_route(card, p, perf)
    frame(card, HOUSE, CHALK, perf, 1196, inner)
    return card


def climb_route(card, p, perf):
    """Printed route: cashed steps get green checks, the current step is outlined, the future is a muted line
    to the $1,000 flag. No future step count and no guessed amounts."""
    import social_units
    money = social_units.climb if p.get('social_units') and not p.get('full_rollover') else kit.money
    cy = perf + 92
    flag_x = X2 - 70
    # Show the latest five steps on long climbs so the milestone stays clear.
    steps = range(max(1, p['step'] - 4), p['step'] + 1)
    xs = [X1 + 38 + i * 132 for i in range(len(steps))]
    s = f'<line x1="{xs[0]}" y1="{cy}" x2="{xs[-1]}" y2="{cy}" stroke="{INK}" stroke-width="8"/>'
    s += f'<line x1="{xs[-1] + 40}" y1="{cy}" x2="{flag_x - 20}" y2="{cy}" stroke="{kit.MUTED}" stroke-width="6" stroke-dasharray="4 14" stroke-linecap="round"/>'
    for i, x in zip(steps, xs):
        if i < p['step']:
            s += (f'<circle cx="{x}" cy="{cy}" r="32" fill="{GREEN}"/>'
                  f'<path transform="translate({x - 17} {cy - 15}) scale(0.66)" d="{CHECK}" fill="none" stroke="{GREEN_INK}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>')
            s += card.text(x, cy + 86, f'STEP {i}', 40, INK_SOFT, anchor='middle')
        else:
            s += (f'<circle cx="{x}" cy="{cy}" r="36" fill="{CHALK}" stroke="{INK}" stroke-width="8"/>'
                  + card.text(x, cy + 40 * CAP / 2, str(i), 40, INK, anchor='middle'))
            s += card.text(x, cy + 86, 'NOW', 40, INK, anchor='middle', tracking=1)
    # the $1,000 flag, printed in ink (a goal marker, never a result colour)
    s += (f'<path d="M{flag_x} {cy + 34} V{cy - 60}" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>'
          f'<path d="M{flag_x + 3} {cy - 60} h64 l-16 21 l16 21 h-64 z" fill="{INK}"/>')
    s += card.text(flag_x + 20, cy + 86, money(p['goal']), 40, INK, anchor='middle')
    return s


# ---------------------------------------------------------------------------- Cooked (win) / Burnt (honest near miss)
def result_card(p, won):
    """The reviewed v4 settled-play ticket, with the result colour and copy tied to the grade."""
    card = kit.Card()
    panel_bottom = 548
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=None)
    inner += f'<circle cx="790" cy="330" r="360" fill="url(#halo)"/>'
    height = min(580, (panel_bottom - PANEL_TOP) * 1.42)
    breakout = ''
    if p.get('photo'):
        in_panel, breakout = kit.hero_photo(card, p['photo'], PANEL_TOP, panel_bottom, face_x=790, height=height)
        inner += in_panel + f'<rect x="{PANEL_X1}" y="{PANEL_TOP}" width="{PANEL_X2 - PANEL_X1}" height="{panel_bottom - PANEL_TOP}" rx="14" fill="url(#scrim)"/>'
    elif p.get('team_logo'):
        inner += kit.logo_disc(card, p['team_logo'], 790, 342, 126)
    chip, _ = kit.series_chip(card, COL_X, 204, p.get('chip') or 'BEST BET · FINAL')
    inner += chip
    nb, _ = name_block(card, p['player'], 286, 452)
    inner += nb
    inner += card.text(COL_X, 506, f"{kit.price(p['odds'])} · {p['book'].upper()}", 46, CHALK, tracking=1, extra=' opacity="0.92"')
    side_line = f"{p['side']} {p['line']}".strip()
    base = 772
    b, _ = bet_line(card, side_line, kit.STAT_UNITS.get(p.get('market'), ()), base, max_size=176)
    inner += b
    inner += kit.dashed(X1, X2, base + 38)
    inner += card.text(X1, base + 98, p.get('final_label', 'FINAL'), 40, INK_SOFT, tracking=2)
    fb = base + 266
    inner += card.text(X1 - 4, fb, str(p['final']), 176, INK)
    fx = X1 - 4 + width(str(p['final']), 176) + 22
    neutral = p.get('result') in ('push', 'void')
    u = () if p.get('result') == 'void' else kit.STAT_UNITS.get(p.get('market'), ())
    if len(u) == 2:
        inner += card.text(fx, fb - 68, u[0], 70, INK) + card.text(fx, fb, u[1], 70, INK)
    elif u:
        inner += card.text(fx, fb, u[0], 70, INK)
    if neutral:
        wording = 'ON THE LINE' if p['result'] == 'push' else 'STAKE RETURNED'
        inner += kit.pill(card, X2, fb - 62, wording, RULE, INK, 44)
    elif won:
        inner += kit.pill(card, X2, fb - 62, f"CLEARED BY {p['margin']}", GREEN, GREEN_INK, 52, CHECK)
    else:
        inner += kit.pill(card, X2, fb - 62, f"MISSED BY {p['margin']}", RED, '#2A0306', 52, CROSS)
    if p.get('score_detail') or p.get('close_line'):
        inner += card.text(X1, fb + 40, p.get('score_detail') or p['close_line'], 40, INK_SOFT, 'd', 600)
    perf = 1100
    if neutral:
        label, accent, ink, mark = p['result'].upper(), RULE, INK, 'M5 25 H45'
        result_units = '+0.00u'
    elif won:
        label, accent, ink, mark = 'COOKED', GREEN, GREEN_INK, CHECK
        result_units = f"+{float(p.get('units_won', 0)):.2f}u WON"
    else:
        label, accent, ink, mark = 'BURNT', RED, '#2A0306', CROSS
        result_units = f"{float(p.get('units_lost', -1)):.2f}u"
    inner += card.text(X1, perf + 64, result_units.replace('-', MINUS), 62, INK)
    inner += kit.logo_disc(card, p['team_logo'], X2 - 40, perf + 46, 36, ring=kit.LINE)
    stamp = kit.big_stamp(card, 742, panel_bottom - 16, label, accent, ink, mark, angle=-6)
    frame(card, CHARCOAL, accent, perf, 1196, inner, breakout + stamp)
    return card


def cooked_card(p):
    return result_card(p, True)


def burnt_card(p):
    return result_card(p, False)


# ---------------------------------------------------------------------------- Final receipt
def final_detail_lines(detail, room, size=40):
    """Fit a factual result without letting one verbose box-score line block the card."""
    text = str(detail or '')
    if width(text, size, 'd', 500) > room:
        text = re.sub(r'^(\d+) catches on \d+ targets(?= ·|$)', r'\1 catches', text)
        text = re.sub(r'^(\d+) targets, (\d+) catches, (\d+) yards(?= ·|$)', r'\2 catches, \3 yards', text)
    if width(text, size, 'd', 500) <= room:
        return [text], size
    lines = kit.wrap(text, size, room, family='d', weight=500, max_lines=3)
    if lines:
        return lines, size
    without_margin = re.sub(r' · (?:cleared|missed) by \d+(?:\.\d+)?$', '', text)
    if width(without_margin, size, 'd', 500) <= room:
        return [without_margin], size
    lines = kit.wrap(without_margin, size, room, family='d', weight=500, max_lines=3)
    if lines:
        return lines, size
    # Stored result prose is sentence text, so word wrapping should always win.
    # Keep a final small-text fallback instead of refusing the entire Results post.
    return kit.wrap(without_margin, size, room, family='d', weight=500) or [without_margin], size


def count_label(n, label):
    """'1 BEST BET', '2 BEST BETS', '1 PLAY': the label is written plural and loses its S for one."""
    label = str(label)
    return f"{n} {label[:-1] if n == 1 and label.endswith('S') else label}"


# A light day (one to three plays) prints bigger rows on a shorter receipt, so the paper is not left mostly blank
# (owner, Dec 16: "graphics are slacking"). The card never drops below a 1080 px square.
LIGHT_ROWS = 3
LIGHT_PERF = 830


def final_card(p):
    panel_bottom = 474
    light = len(p['rows']) <= LIGHT_ROWS
    # Keep a real gutter before the right-aligned units and result stamp. The
    # embedded-font advance table is a little tighter than Chrome's painted ink.
    # A light row: the stamp beside the title, the result line underneath with the units at its right end.
    detail_room = 520 if not light else X2 - X1 - 180
    title_size, detail_size, unit_size = (46, 40, 40) if not light else (60, 46, 46)
    stamp = {} if not light else {'w': 200, 'h': 76, 'size': 46}
    base_h, line_h = (112, 38) if not light else (168, 52)
    layouts = []
    for result in p['rows']:
        lines, size = final_detail_lines(result['detail'], detail_room, detail_size)
        layouts.append((result, lines, size, base_h + max(0, len(lines) - 1) * line_h))
    rows_h = sum(layout[3] for layout in layouts)
    perf = max(LIGHT_PERF if light else 1100, panel_bottom + 20 + rows_h + 34)
    footer = 146 if p.get('category_units') else 96
    card = kit.Card(perf + footer + 154)
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(760, 300))
    chip, chip_width = kit.series_chip(card, COL_X, 204, 'FINAL')
    inner += chip
    if p.get('when'):
        inner += card.text(COL_X + chip_width + 20, 248, p['when'], 44, CHALK, tracking=1)
    head = p['headline'].upper()
    running = p.get('running')
    if running:
        # Right half of the header: how the straights have gone since the date shown, win or lose.
        left, right = 600, PANEL_X2 - 28
        middle = (left + right) / 2
        units = f"{running['units']:+.2f}u".replace('-', MINUS)
        inner += f'<line x1="{left - 26}" y1="212" x2="{left - 26}" y2="{panel_bottom - 92}" stroke="{CHALK}" stroke-opacity=".28" stroke-width="3"/>'
        inner += card.text(middle, 246, f"SINCE {running['since']}".upper(), 40, CHALK, anchor='middle', tracking=2)
        record_size = fit(running['record'], 104, right - left, floor=64)
        inner += card.text(middle, 340, running['record'], record_size, GREEN if running['units'] > 0 else CHALK, anchor='middle')
        inner += card.text(middle, panel_bottom - 92, units, 44, CHALK, anchor='middle')
    size = fit(head, 140, (560 if running else PANEL_X2 - 24) - COL_X, floor=96)
    inner += card.text(COL_X - 4, 268 + round(size * CAP) + 18, head, size, CHALK)
    wins = sum(r['result'] == 'hit' for r in p['rows'])
    misses = sum(r['result'] == 'miss' for r in p['rows'])
    pushes = sum(r['result'] in ('push', 'void') for r in p['rows'])
    sub = f"{count_label(len(p['rows']), p.get('row_label') or 'BEST BETS')} · {wins} HIT · {misses} MISSED" + (f" · {pushes} PUSH" if pushes else '')
    if p.get('combined'):
        push_count = sum(r['result'] == 'push' for r in p['rows'])
        void_count = sum(r['result'] == 'void' for r in p['rows'])
        sub = f"{count_label(len(p['rows']), 'BEST BETS')} · {wins}W/{misses}L/{push_count}P/{void_count}V"
    sub = p.get('subheading') or sub
    sub_size = fit(sub, 46, PANEL_X2 - 24 - COL_X, floor=30)
    inner += card.text(COL_X, panel_bottom - 30, sub, sub_size, CHALK, tracking=1)
    top = panel_bottom + 20
    # a light day's rows sit in the middle of the paper above the perforation
    y = top + (max(0, (perf - 34 - top - rows_h) / 2) if light else 0)
    stamp_w = stamp.get('w', 176)
    for i, (r, detail_lines, detail_size, row_height) in enumerate(layouts):
        if i:
            inner += f'<line x1="{X1}" y1="{y}" x2="{X2}" y2="{y}" stroke="{RULE}" stroke-width="2"/>'
        subj, sel = kit.leg_parts(r['title'])
        tw = X2 - stamp_w - 24 - X1
        size_r = title_size
        while size_r > 40 and width(f'{subj} {sel}', size_r) > tw:
            size_r -= 2
        title_y = y + (50 if not light else 68)
        inner += card.text(X1, title_y, subj, size_r, INK_SOFT) + card.text(X1 + width(subj + ' ', size_r), title_y, sel, size_r, INK)
        unit_text = str(r.get('unit_text') or '—')
        unit_x = X2 - stamp_w - 18 if not light else X2
        detail_y = y + (96 if not light else 132)
        for line_index, detail in enumerate(detail_lines):
            inner += card.text(X1, detail_y + line_index * line_h, detail, detail_size, INK_SOFT, 'd', 500)
        if not r.get('hide_units'):
            inner += card.text(unit_x, detail_y + 3, unit_text, unit_size, INK if unit_text.startswith('+') else RED if unit_text.startswith('-') else INK_SOFT, anchor='end')
        inner += kit.result_stamp(card, X2, y + (row_height / 2 if not light else 50), r['result'], **stamp)
        y += row_height
    net_units = p.get('net_units', 0)
    if net_units is not None:
        net_line = f"{p.get('net_label') or 'NET'} {float(net_units):+.2f}u"
        inner += card.text(X1, perf + 64, net_line, fit(net_line, 62, X2 - X1), INK)
    if category_units := p.get('category_units'):
        inner += card.text(X1, perf + 115, category_units, fit(category_units, 42, X2 - X1), INK_SOFT)
    frame(card, HOUSE, CHALK, perf, perf + footer, inner, season=kit.holiday(p.get('published') or p.get('day')))
    return card


# ---------------------------------------------------------------------------- Prep List (research)
def prep_card(p):
    rows = p['rows']
    row = 126
    panel_bottom = 474
    head_y = panel_bottom + 56
    top = head_y + 22
    perf = top + row * len(rows) + 30
    bottom = perf + 96
    height = bottom + 154
    card = kit.Card(height)
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(760, 300))
    chip, _ = kit.series_chip(card, COL_X, 204, 'RESEARCH')
    inner += chip
    head_size = fit('PREP LIST', 140, 652 - 28 - COL_X, floor=96)
    inner += card.text(COL_X - 4, 268 + 22 + round(head_size * CAP), 'PREP LIST', head_size, CHALK)
    inner += card.text(COL_X, panel_bottom - 30, f"{p['day']} · {len(rows)} LINES", 46, CHALK, tracking=1)
    # the faces, a 3 x 2 grid on the right of the panel
    for i, r in enumerate(rows[:6]):
        cx, cy = 704 + (i % 3) * 102, 254 + (i // 3) * 108
        if r.get('photo'):
            inner += kit.face_thumb(card, r['photo'], cx, cy, 46, ring=CHALK)
        else:
            inner += kit.initials_badge(card, cx, cy, 46, kit.initials(r['player']), r.get('team_color', CHARCOAL[0]))
    inner += card.text(X1, head_y, 'THE LINE', 40, INK_SOFT, tracking=2) + card.text(X2, head_y, 'HIT', 40, INK_SOFT, anchor='end', tracking=2)
    inner += kit.dashed(X1, X2, head_y + 18)
    for i, r in enumerate(rows):
        y = top + row * i
        if i:
            inner += f'<line x1="{X1}" y1="{y}" x2="{X2}" y2="{y}" stroke="{RULE}" stroke-width="2"/>'
        cy = y + row / 2
        inner += (kit.face_thumb(card, r['photo'], X1 + 34, cy, 34) if r.get('photo')
                  else kit.initials_badge(card, X1 + 34, cy, 34, kit.initials(r['player']), r.get('team_color', CHARCOAL[0])))
        tx = X1 + 84
        hits = r['hits'].upper()
        hw = width(hits, 56)
        subj, sel = r['player'], r['selection']
        room = X2 - hw - 24 - tx
        size = 46
        while size > 40 and width(f'{subj} {sel}', size) > room:
            size -= 2
        inner += card.text(tx, y + 54, subj, size, INK_SOFT) + card.text(tx + width(subj + ' ', size), y + 54, sel, size, INK)
        inner += card.text(X2, y + 58, hits, 56, INK, anchor='end')
        check = 'My price check: clears' if r['clears'] else 'History only · no edge at this price'
        line2 = f"{kit.price(r['odds'])} {r['book']} · {check}{' · incl. 2025' if r.get('includesPriorSeason') else ''}"
        inner += card.text(tx, y + 92, line2, kit.fit(line2, 40, X2 - tx), INK_SOFT)
        dvp, splits = r.get('dvp') or {}, r.get('vsQuality') or {}
        if dvp.get('rank') and dvp.get('of'):
            if r.get('league') == 'CFB':
                groups = [('fbsTopHalf', 'TOP'), ('fbsBottomHalf', 'BTM'), ('fcs', 'FCS EXCL.')]
            else:
                groups = [('top10', 'TOP 10'), ('middle', 'MIDDLE'), ('bottom10', 'BOTTOM 10')]
            context = f"DEF #{dvp['rank']}/{dvp['of']} · " + ' · '.join(
                f"{label} {(splits.get(key) or {}).get('hits', 0)}/{(splits.get(key) or {}).get('games', 0)}"
                for key, label in groups)
            inner += card.text(tx, y + 120, context, kit.fit(context, 40, X2 - tx), INK_SOFT)
    note = p['stub']
    inner += card.text(X1, perf + 60, note, kit.fit(note, 40, X2 - X1, tracking=1), INK_SOFT, tracking=1)
    frame(card, HOUSE, CHALK, perf, bottom, inner)
    return card


def research_list_card(p):
    """One Kitchen Ticket list for every research family."""
    rows = list(p.get('rows') or [])
    if not 2 <= len(rows) <= 5:
        raise ValueError('Research list needs two to five verified rows')
    panel_bottom, top = 474, 552
    row_h = min(170, 520 // len(rows))
    perf, bottom = 1084, 1196
    card = kit.Card(1350)
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(760, 300))
    chip, _ = kit.series_chip(card, COL_X, 204, 'RESEARCH')
    inner += chip
    title = str(p.get('title') or 'RESEARCH').upper()
    title_size = fit(title, 126, X2 - COL_X, floor=72)
    inner += card.text(COL_X - 4, 290 + round(title_size * CAP), title, title_size, CHALK)
    kicker = str(p.get('kicker') or 'TODAY’S FOOTBALL RESEARCH').upper()
    inner += card.text(COL_X, panel_bottom - 30, kicker, fit(kicker, 42, 830, floor=32), CHALK)
    inner += card.text(X1, 530, 'WHAT I’M WATCHING', 40, INK_SOFT, tracking=1)
    inner += card.text(X2, 530, str(p.get('right_label') or 'THE NUMBER').upper(), 40, INK_SOFT, anchor='end', tracking=1)
    inner += kit.dashed(X1, X2, 548)
    for i, row in enumerate(rows):
        y = top + i * row_h
        if i:
            inner += f'<line x1="{X1}" y1="{y}" x2="{X2}" y2="{y}" stroke="{RULE}" stroke-width="2"/>'
        cy, tx = y + row_h / 2, X1 + 84
        inner += (kit.face_thumb(card, row['art'], X1 + 34, cy, 34) if row.get('art')
                  else kit.initials_badge(card, X1 + 34, cy, 34, kit.initials(row['subject']), row.get('team_color', CHARCOAL[0])))
        right = str(row.get('right') or '')
        right_w = width(right, 48) if right else 0
        room = X2 - tx - right_w - (30 if right else 0)
        subject = str(row.get('subject') or '')
        inner += card.text(tx, y + 48, subject, fit(subject, 46, room, floor=40), INK)
        if right:
            inner += card.text(X2, y + 50, right, fit(right, 48, 250, floor=40), INK, anchor='end')
        line = str(row.get('line') or '')
        detail = str(row.get('detail') or '')
        if line:
            inner += card.text(tx, y + 88, line, fit(line, 40, X2 - tx, floor=40), INK_SOFT)
        if detail:
            inner += card.text(tx, y + 120, detail, fit(detail, 40, X2 - tx, floor=40), INK_SOFT)
    stub = str(p.get('stub') or 'RESEARCH · NOT A BET')
    inner += card.text(X1, perf + 60, stub, kit.fit(stub, 40, X2 - X1, tracking=1), INK_SOFT, tracking=1)
    frame(card, HOUSE, CHALK, perf, bottom, inner)
    return card


def end_zone_card(p):
    """Approved Prep List-style research ticket for observed scoring-area work."""
    rows = p['rows']
    if not 2 <= len(rows) <= 5:
        raise ValueError('End-Zone Work needs two to five verified rows')
    row_h, panel_bottom = (104 if len(rows) == 5 else 114), 474
    heading_y, top = panel_bottom + 56, panel_bottom + 78
    perf, bottom = 1084, 1196
    card = kit.Card(1350)
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(760, 300))
    chip, _ = kit.series_chip(card, COL_X, 204, 'RESEARCH')
    inner += chip
    title = 'END-ZONE WORK'
    size = fit(title, 126, 620 - COL_X, floor=80)
    inner += card.text(COL_X - 4, 290 + round(size * CAP), title, size, CHALK)
    inner += card.text(COL_X, panel_bottom - 30, p['game'], fit(p['game'], 42, 830, floor=40), CHALK)
    for i, r in enumerate(rows):
        cx, cy = 704 + (i % 3) * 102, 254 + (i // 3) * 108
        if r.get('photo'):
            inner += kit.face_thumb(card, r['photo'], cx, cy, 46, ring=CHALK)
        else:
            inner += kit.initials_badge(card, cx, cy, 46, kit.initials(r['player']), CHARCOAL[0])
    inner += card.text(X1, heading_y, 'THE PLAYER', 40, INK_SOFT, tracking=2)
    inner += card.text(X2, heading_y, 'INSIDE THE 10', 40, INK_SOFT, anchor='end', tracking=1)
    inner += kit.dashed(X1, X2, heading_y + 18)
    for i, r in enumerate(rows):
        y = top + i * row_h
        if i:
            inner += f'<line x1="{X1}" y1="{y}" x2="{X2}" y2="{y}" stroke="{RULE}" stroke-width="2"/>'
        cy, tx = y + row_h / 2, X1 + 84
        inner += (kit.face_thumb(card, r['photo'], X1 + 34, cy, 34) if r.get('photo')
                  else kit.initials_badge(card, X1 + 34, cy, 34, kit.initials(r['player']), CHARCOAL[0]))
        count = str(r['inside10'])
        name = r['player']
        inner += card.text(tx, y + 50, name, fit(name, 48, X2 - tx - width(count, 56) - 32, floor=40), INK)
        inner += card.text(X2, y + 54, count, 56, INK, anchor='end')
        detail = f"{r['redZone']} red-zone opportunities"
        inner += card.text(tx, y + 92, detail, fit(detail, 40, X2 - tx, floor=40), INK_SOFT)
    note = 'RESEARCH · NOT A BET'
    inner += card.text(X1, perf + 68, note, 40, INK_SOFT)
    frame(card, HOUSE, CHALK, perf, bottom, inner)
    return card


def daily_straight_card(p):
    """Variable-height list: no omitted plays, forecasts, parlay odds or outcome stamps."""
    if not 2 <= len(p['rows']) <= 10:
        raise ValueError('Combined straight card needs two to ten released straights')
    layouts = []
    for row in p['rows']:
        title = str(row['title'])
        lines = kit.wrap(title, 46, X2 - X1, max_lines=4)
        if not lines:
            raise ValueError('Combined straight wager cannot fit without losing facts')
        layouts.append((row, lines, 84 + len(lines) * 50))
    top = 486
    perf = max(1100, top + sum(h for _, _, h in layouts) + 28)
    card = kit.Card(perf + 96 + 154)
    inner = kit.panel_rect(card, PANEL_TOP, 450, hot=(760, 300))
    chip, _ = kit.series_chip(card, COL_X, 204, 'BEST BETS')
    inner += chip
    inner += card.text(COL_X, 350, f"{len(p['rows'])} STRAIGHTS", 106, CHALK)
    inner += card.text(COL_X, 414, p['day'].upper(), 42, CHALK)
    y = top
    for row, lines, height in layouts:
        for index, line in enumerate(lines):
            inner += card.text(X1, y + 48 + index * 50, line, 46, INK)
        inner += card.text(X1, y + height - 24, row['detail'], 40, INK_SOFT, 'd', 500)
        inner += f'<line x1="{X1}" y1="{y + height}" x2="{X2}" y2="{y + height}" stroke="{RULE}" stroke-width="2"/>'
        y += height
    inner += card.text(X1, perf + 60, 'AT MY POSTED PRICES', 42, INK_SOFT)
    frame(card, HOUSE, CHALK, perf, perf + 96, inner)
    return card


# ---------------------------------------------------------------------------- Record brag
def record_card(p):
    """A run we are proud of, on the winning-green table (owner, Dec 11: "we need to flaunt our record when doing
    well"). p: label ("CHEF'S PICKS"), record ("8-2"), since ("SINCE NOV 29"), pills (short facts), rows
    [{title, made, result}] oldest first. Losses stay on the card with a cross: the record is the whole record."""
    rows, n = p['rows'], len(p['rows'])
    extra = max(0, n - 10) * 70
    card = kit.Card(kit.H + extra)
    kit.base_defs(card, HOUSE, CHALK)
    _cooked_table(card)
    season = kit.holiday(p.get('published'))
    if season == 'christmas':
        kit.snow(card)
    _ink_brand(card, 218)
    label = str(p['label']).upper()
    card.add(card.text(X2, 96, label, fit(label, 40, X2 - 560, tracking=1), GREEN_INK, anchor='end', tracking=1))
    head = str(p['record'])
    head_size = fit(head, 280, X2 - X1 - 40, floor=160)
    head_base = 190 + round(head_size * CAP)
    hx = W / 2 - width(head, head_size, tracking=4) / 2
    mid = head_base - head_size * CAP / 2
    card.add(f'<g transform="rotate(-3 {W / 2} {mid:.0f})">'
             + f'<text x="{hx + 9:.1f}" y="{head_base + 10}" font-family="Barlow Condensed" font-weight="700" font-size="{head_size}" '
               f'letter-spacing="4" fill="{COOKED_SHADE}" aria-hidden="true">{head}</text>'
             + card.text(hx, head_base, head, head_size, GREEN_INK, tracking=4) + '</g>')
    line = f"{label} {str(p['since']).upper()}"
    line_y = head_base + 96
    card.add(card.text(W / 2, line_y, line, fit(line, 70, X2 - X1, tracking=1), GREEN_INK, anchor='middle', tracking=1))
    pills, pill_size, pill_y = [str(x).upper() for x in p.get('pills') or ()], 48, line_y + 76
    if pills:
        widths = [width(t, pill_size, tracking=1) + 56 for t in pills]
        x = W / 2 - (sum(widths) + 20 * (len(pills) - 1)) / 2
        for text, w in zip(pills, widths):
            markup, _ = _ink_pill(card, x + w / 2, pill_y, text, pill_size)
            card.add(markup)
            x += w + 20
    top, bottom = pill_y + pill_size * 0.74 + 36, card.h - 96
    row = min(96, (bottom - top - 24) / n)
    slip = (f'<g transform="translate(8 14)"><rect x="{X1 - 28}" y="{top:.0f}" width="{X2 - X1 + 56}" height="{bottom - top:.0f}" rx="18" '
            f'fill="#000" opacity="0.35" filter="url(#soft)"/></g>'
            f'<rect x="{X1 - 28}" y="{top:.0f}" width="{X2 - X1 + 56}" height="{bottom - top:.0f}" rx="18" fill="url(#paper)"/>')
    y = top + 12 + (bottom - top - 24 - row * n) / 2
    for i, r in enumerate(rows):
        cy = y + row * (i + 0.5)
        won = r['result'] == 'win'
        made = r.get('made') or ''
        made_w = width(made, 38) if made else 0
        title = kit.short_words(r['title'])
        size = fit(title, 44, X2 - X1 - 70 - made_w - (28 if made else 0), floor=34)
        mark = (f'<path transform="translate({X1 + 10} {cy - 11:.0f}) scale(0.46)" d="{CHECK}" fill="none" stroke="{GREEN_INK}" '
                f'stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>') if won else \
               (f'<path transform="translate({X1 + 11} {cy - 11:.0f}) scale(0.46)" d="{CROSS}" fill="none" stroke="{CHALK}" '
                f'stroke-width="12" stroke-linecap="round"/>')
        slip += (f'<circle cx="{X1 + 22}" cy="{cy:.0f}" r="22" fill="{GREEN if won else RED}"/>' + mark
                 + card.text(X1 + 62, cy + size * CAP / 2, title, size, INK if won else INK_SOFT))
        if made:
            slip += card.text(X2, cy + 38 * CAP / 2, made, 38, INK_SOFT, anchor='end')
        if i:
            slip += kit.dashed(X1, X2, round(cy - row / 2))
    card.add(slip)
    kit.chef_clip(card, hat=season == 'christmas')
    _ink_footer(card)
    return card
