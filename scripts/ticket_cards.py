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
    psize = 40 if compact else 44
    pw = max(width(kit.price(l['odds']), psize) for l in legs) if all('odds' in l for l in legs) else 0
    tx = 252 if not compact else 238
    sel_right = X2 - (pw + 22 if pw else 0)
    parts = [kit.leg_parts(l['title']) for l in legs]
    room = sel_right - tx
    size = 48 if not compact else 44
    def need(sz, subj, sel):
        return width(subj, sz) + (18 + width(sel, sz) if sel else 0)
    while size > 40 and any(need(size, a, b) > room for a, b in parts):
        size -= 2
    out = ''
    r = 30 if not compact else 24          # single thumb radius
    pr = 21 if not compact else 18         # each disc of a game leg's logo pair
    ax = 198 if not compact else 192       # art zone centre: x 160..236 (compact 160..224)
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


def ticket_card(p):
    """Chef's Special: odds hook, one dominant player, the stake chip and payout, and the actual slip."""
    n = len(p['legs'])
    compact = n >= 7
    extra = max(0, n - 8) * 60                # nine or more legs: the canvas grows, a leg is never dropped
    card = kit.Card(kit.H + extra)
    top, bottom, glow = kit.team_panel(*p['hero_team'])
    hero_size, sub_size = (160, 42) if compact else (232, 46)
    hero_base = 260 + (14 if compact else 20) + round(hero_size * CAP)
    sub_base = hero_base + (50 if compact else 58)
    panel_bottom = sub_base + (22 if compact else 26)
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(790, 300))
    height = min(560, (panel_bottom - PANEL_TOP) * (1.6 if compact else 1.42))
    breakout = ''
    if p.get('photo'):
        in_panel, breakout = kit.hero_photo(card, p['photo'], PANEL_TOP, panel_bottom, face_x=830, height=height)
        inner += in_panel + f'<rect x="{PANEL_X1}" y="{PANEL_TOP}" width="{PANEL_X2 - PANEL_X1}" height="{panel_bottom - PANEL_TOP}" rx="14" fill="url(#scrim)"/>'
    elif p.get('hero_logo'):
        inner += kit.logo_disc(card, p['hero_logo'], 790, (PANEL_TOP + panel_bottom) / 2 + 8, 130, ring=bottom)
    else:
        inner += kit.initials_badge(card, 790, (PANEL_TOP + panel_bottom) / 2 + 8, 130,
                                    p.get('hero_team_name', 'K'), top)
    series = {'daily-double': 'DAILY DOUBLE', 'first-quarter': '1Q PARLAY'}.get(
        p.get('parlayStyle'), 'CHEF’S SPECIAL')
    chip, _ = kit.series_chip(card, COL_X, 204, series)
    inner += chip
    inner += card.text(COL_X - 6, hero_base, kit.price(p['odds']), hero_size, CHALK)
    sub = f"{p['book'].upper()} · {n} LEGS · {p['date']}"
    inner += card.text(COL_X, sub_base, sub, kit.fit(sub, sub_size, COL_MAX + 20 - COL_X, tracking=1), CHALK, tracking=1)

    # stake chip, payout, estimated-price note
    r = 44 if compact else 54
    cy = panel_bottom + 18 + r
    import social_units
    units = p.get('units')
    private = p.get('social_units')
    pay = (social_units.label(units * kit.decimal(p['odds'])) if units is not None else '') if private else kit.money(p['stake'] * kit.decimal(p['odds']))
    psize = 84 if compact else 104
    inner += kit.poker_chip(card, X1 + r, cy, r, (social_units.label(units) if units is not None else 'MY') if private else kit.money(p['stake']))
    lx = X1 + 2 * r + 20
    inner += card.text(lx, cy + 14, ('pays' if units is not None else 'My card'), 42, INK_SOFT, 'd', 600)
    inner += card.text(lx, cy + 58, (f"{float(units):g}u" if units is not None else ''), 40, INK_SOFT)
    inner += kit.dots(lx + width('pays', 42, 'd', 600) + 16, X2 - width(pay, psize) - 18, cy + 8)
    inner += card.text(X2, cy + psize * CAP / 2, pay, psize, INK, anchor='end')
    y = cy + r
    if p.get('price_estimated'):
        y += 40
        inner += card.text(X2, y, 'Combined from leg prices', 40, INK_SOFT, 'd', 500, anchor='end')
    y += 18 if compact else 22
    inner += kit.dashed(X1, X2, y)
    legs_top = y + 8
    perf = (1116 if compact else 1104) + extra
    row = max(60, min(82, (perf - 16 - legs_top) / n))
    rows, _ = leg_rows(card, p['legs'], legs_top, row, compact)
    inner += rows
    label = 'FUN TICKET · TRACKED APART FROM BEST BETS'
    inner += card.text(X1, perf + 58 if not compact else perf + 54, label, kit.fit(label, 40, X2 - X1, tracking=1), INK_SOFT, tracking=1)
    frame(card, (top, bottom), glow, perf, 1196 + extra, inner, breakout, season=kit.holiday(p.get('published')))
    return card


# ---------------------------------------------------------------------------- 80/20 Climb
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
        sub = f"{len(p['rows'])} BEST BETS · {wins}W/{misses}L/{push_count}P/{void_count}V"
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
def final_detail_lines(detail, room):
    """Fit a factual result without letting one verbose box-score line block the card."""
    text = str(detail or '')
    if width(text, 40, 'd', 500) > room:
        text = re.sub(r'^(\d+) catches on \d+ targets(?= ·|$)', r'\1 catches', text)
        text = re.sub(r'^(\d+) targets, (\d+) catches, (\d+) yards(?= ·|$)', r'\2 catches, \3 yards', text)
    if width(text, 40, 'd', 500) <= room:
        return [text], 40
    lines = kit.wrap(text, 40, room, family='d', weight=500, max_lines=3)
    if lines:
        return lines, 40
    without_margin = re.sub(r' · (?:cleared|missed) by \d+(?:\.\d+)?$', '', text)
    if width(without_margin, 40, 'd', 500) <= room:
        return [without_margin], 40
    lines = kit.wrap(without_margin, 40, room, family='d', weight=500, max_lines=3)
    if lines:
        return lines, 40
    # Stored result prose is sentence text, so word wrapping should always win.
    # Keep a final small-text fallback instead of refusing the entire Results post.
    return kit.wrap(without_margin, 40, room, family='d', weight=500) or [without_margin], 40


def final_card(p):
    panel_bottom = 474
    # Keep a real gutter before the right-aligned units and result stamp. The
    # embedded-font advance table is a little tighter than Chrome's painted ink.
    detail_room = 520
    layouts = []
    for result in p['rows']:
        lines, detail_size = final_detail_lines(result['detail'], detail_room)
        layouts.append((result, lines, detail_size, 112 + max(0, len(lines) - 1) * 38))
    perf = max(1100, panel_bottom + 20 + sum(layout[3] for layout in layouts) + 34)
    footer = 146 if p.get('category_units') else 96
    card = kit.Card(perf + footer + 154)
    inner = kit.panel_rect(card, PANEL_TOP, panel_bottom, hot=(760, 300))
    chip, _ = kit.series_chip(card, COL_X, 204, 'FINAL')
    inner += chip
    head = p['headline'].upper()
    size = fit(head, 140, PANEL_X2 - 24 - COL_X, floor=96)
    inner += card.text(COL_X - 4, 268 + round(size * CAP) + 18, head, size, CHALK)
    wins = sum(r['result'] == 'hit' for r in p['rows'])
    misses = sum(r['result'] == 'miss' for r in p['rows'])
    pushes = sum(r['result'] in ('push', 'void') for r in p['rows'])
    sub = f"{len(p['rows'])} {p.get('row_label') or 'BEST BETS'} · {wins} HIT · {misses} MISSED" + (f" · {pushes} PUSH" if pushes else '')
    if p.get('combined'):
        push_count = sum(r['result'] == 'push' for r in p['rows'])
        void_count = sum(r['result'] == 'void' for r in p['rows'])
        sub = f"{len(p['rows'])} BEST BETS · {wins}W/{misses}L/{push_count}P/{void_count}V"
    sub = p.get('subheading') or sub
    sub_size = fit(sub, 46, PANEL_X2 - 24 - COL_X, floor=30)
    inner += card.text(COL_X, panel_bottom - 30, sub, sub_size, CHALK, tracking=1)
    top = panel_bottom + 20
    y = top
    for i, (r, detail_lines, detail_size, row_height) in enumerate(layouts):
        if i:
            inner += f'<line x1="{X1}" y1="{y}" x2="{X2}" y2="{y}" stroke="{RULE}" stroke-width="2"/>'
        subj, sel = kit.leg_parts(r['title'])
        tw = X2 - 176 - 24 - X1
        size_r = 46
        while size_r > 40 and width(f'{subj} {sel}', size_r) > tw:
            size_r -= 2
        inner += card.text(X1, y + 50, subj, size_r, INK_SOFT) + card.text(X1 + width(subj + ' ', size_r), y + 50, sel, size_r, INK)
        unit_text = str(r.get('unit_text') or '—')
        unit_x = X2 - 194
        for line_index, detail in enumerate(detail_lines):
            inner += card.text(X1, y + 96 + line_index * 38, detail, detail_size, INK_SOFT, 'd', 500)
        if not r.get('hide_units'):
            inner += card.text(unit_x, y + 99, unit_text, 40, INK if unit_text.startswith('+') else RED if unit_text.startswith('-') else INK_SOFT, anchor='end')
        inner += kit.result_stamp(card, X2, y + row_height / 2, r['result'])
        y += row_height
    net_units = p.get('net_units', 0)
    if net_units is not None:
        net_line = f"{p.get('net_label') or 'NET'} {float(net_units):+.2f}u"
        inner += card.text(X1, perf + 64, net_line, fit(net_line, 62, X2 - X1), INK)
    if category_units := p.get('category_units'):
        inner += card.text(X1, perf + 115, category_units, fit(category_units, 42, X2 - X1), INK_SOFT)
    frame(card, HOUSE, CHALK, perf, perf + footer, inner)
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
