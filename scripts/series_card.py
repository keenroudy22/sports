#!/usr/bin/env python3
"""The card for our weekly series: 10 for 10, I Tested It, The Trash Can, Test Kitchen and holiday posts.

One order slip on the rail with a title, an optional big number and up to eight rows (owner, Dec 21: data posts, things
we tested, holiday themes).

  run.sh py scripts/series_card.py --spec PATH --out PNG
  ... then scripts/event_post.py --key i-tested-it:DATE --text-file TXT --image PNG --channel recaps [--go]

Spec JSON:
  {"title": "I tested it", "line": "He's hit 5 straight. Bet it.", "tag": "Week 1", "day": "2026-12-22" (optional),
   "big": "351-286", "big_note": "at real prices, 1u each", "big_right": "-20.1u", "big_right_note": "the bill",
   "heads": ["By stat", "Record"], "rows": [{"name": "Assists", "detail": "54-35", "right": "+6.2u", "good": true}],
   "foot": "A streak is not a reason."}
Every number has to come from our own records or a stored price."""
import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

import gates
from sports_refresh import eastern_date

MOST_ROWS = 8
GOOD = '#0E7A45'


def card(p, now):
    import swipe_cards as sc
    import ticket_kit as kit
    from ticket_kit import CHALK, DIM, GREEN, INK, INK_SOFT, MINUS, RULE, W, fit, width
    say = lambda value: str(value or '').replace('-', MINUS) if str(value or '')[:1] in '-+' else str(value or '')
    rows = p.get('rows') or []
    if len(rows) > MOST_ROWS or not (rows or p.get('big')):
        raise ValueError(f'The card needs a big number or rows, {MOST_ROWS} rows at most')
    out = kit.Card(sc.H)
    kit.base_defs(out, kit.HOUSE, CHALK)
    kit.felt(out, sweep=False, bokeh=False, open_table=True)
    if kit.holiday(gates.stamp(now)) == 'christmas':
        kit.snow(out)
    kit.brand(out, 48, 30)
    day = date.fromisoformat(p['day']) if p.get('day') else eastern_date(now)
    out.add(out.text(W - 48, 78, f'{day:%a}, {day:%b} {day.day}'.upper(), 46, CHALK, anchor='end', tracking=1, role='badge'),
            out.text(W - 48, 126, str(p.get('tag') or '').upper(), 40, DIM, anchor='end', tracking=1, role='badge'))
    out.add(sc._rail())
    path = kit.ticket_path(sc.X1, sc.X2, sc.TOP, sc.PERF, sc.BOTTOM, tooth=24, depth=13, notch=20)
    s = (f'<g transform="translate(10 20)"><path d="{path}" fill="#000" opacity="0.55" filter="url(#soft)"/></g>'
         f'<path d="{path}" fill="url(#paper)"/>')
    x1, x2, top, end = sc.X1 + 22, sc.X2 - 22, sc.TOP + 40, sc.TOP + 300
    for paint in ('url(#panel)', 'url(#speed)'):
        s += f'<rect x="{x1}" y="{top}" width="{x2 - x1}" height="{end - top}" rx="16" fill="{paint}"/>'
    title, line = str(p['title']).upper(), str(p['line']).upper()
    s += out.text(x1 + 34, end - 104, title, fit(title, 160, x2 - x1 - 68), CHALK)
    s += out.text(x1 + 36, end - 36, line, fit(line, 46, x2 - x1 - 72), CHALK)
    y = end
    if p.get('big'):
        big, side = say(p['big']), say(p.get('big_right'))
        size = fit(big, 190, (sc.IN2 - sc.IN1) * (.6 if side else 1))
        s += out.text(sc.IN1, y + 178, big, size, INK)
        s += out.text(sc.IN1 + 4, y + 236, str(p.get('big_note') or '').upper(), 40, INK_SOFT, tracking=1)
        if side:
            s += out.text(sc.IN2, y + 178, side, fit(side, 130, (sc.IN2 - sc.IN1) * .38), INK, anchor='end')
            s += out.text(sc.IN2, y + 236, str(p.get('big_right_note') or '').upper(), 40, INK_SOFT, anchor='end', tracking=1)
        y += 250
    if rows:
        left, right = (p.get('heads') or ['', ''])[:2]
        s += out.text(sc.IN1, y + 56, left.upper(), 40, INK_SOFT, tracking=1)
        s += out.text(sc.IN2, y + 56, right.upper(), 40, INK_SOFT, anchor='end', tracking=1)
    first = y + 76
    each = min(150 if any(r.get('detail') for r in rows) else 210, (sc.PERF - 14 - first) / max(1, len(rows)))
    if each < 112:
        raise ValueError('Too many rows under the big number')
    for i, row in enumerate(rows):
        cy = first + each * (i + .5)
        s += f'<line x1="{sc.IN1}" y1="{cy - each / 2:.0f}" x2="{sc.IN2}" y2="{cy - each / 2:.0f}" stroke="{RULE}" stroke-width="3"/>'
        name, indent, r, cx = str(row['name']), 0, 44, sc.IN1 + 44
        if row.get('photo'):
            clip = out.uid('face')
            out.defs.append(f'<clipPath id="{clip}"><circle cx="{cx}" cy="{cy:.0f}" r="{r}"/></clipPath>')
            s += (f'<circle cx="{cx}" cy="{cy:.0f}" r="{r}" fill="#DCE6E0"/><g clip-path="url(#{clip})">'
                  f'<image href="{row["photo"]}" x="{cx - 74}" y="{cy - 44:.0f}" width="148" height="108" preserveAspectRatio="xMidYMin meet"/></g>')
            indent = 112
        elif row.get('badge'):
            s += kit.initials_badge(out, cx, cy, r, kit.initials(name), kit.CHARCOAL[0])
            indent = 112
        tally = say(row.get('right')).upper().replace('U', 'u') if str(row.get('right') or '')[:1] in '-+' else str(row.get('right') or '').upper()
        detail = str(row.get('detail') or '').replace(' -', f' {MINUS}')
        size = 54 if detail else 76         # a row with no second line is one big line
        room = sc.IN2 - sc.IN1 - indent - width(tally, size) - 24
        s += out.text(sc.IN1 + indent, cy - 6 if detail else cy + size * .36, name.upper(), fit(name.upper(), size, room), INK)
        if detail:
            if width(detail, 40, 'd', 600) > room + 60:   # it sits lower than the number, so it may run a little under it
                raise ValueError(f'Shorten the second line under {name}')
            s += out.text(sc.IN1 + indent, cy + 44, detail, fit(detail, 42, room, 'd', 600, floor=40), INK_SOFT, 'd', 600)
        s += out.text(sc.IN2, cy + size * .36, tally, size, GOOD if row.get('good') else INK, anchor='end')
    s += (f'<line x1="{sc.X1 + 30}" y1="{sc.PERF}" x2="{sc.X2 - 30}" y2="{sc.PERF}" stroke="{INK_SOFT}" stroke-width="3" '
          f'stroke-dasharray="3 11" stroke-linecap="round"/>')
    foot = str(p['foot']).upper()
    s += out.text(W / 2, sc.PERF + 74, foot, fit(foot, 56, sc.IN2 - sc.IN1), INK, anchor='middle')
    for cx in (sc.X1 + 220, sc.X2 - 220):
        s += (f'<rect x="{cx - 40}" y="{sc.TOP - 34}" width="80" height="62" rx="10" fill="#2A332F"/>'
              f'<rect x="{cx - 30}" y="{sc.TOP - 26}" width="60" height="9" rx="4" fill="#8D9A93"/>')
    out.add(f'<g transform="rotate({sc.TILTS[0]} {W / 2} {sc.RAIL + 20})">{s}</g>')
    out.add(out.text(48, sc.H - 28, 'keenkooks.com', 30, GREEN, 'd', 700, role='footer'),
            out.text(W - 48, sc.H - 28, '@keenkooks', 30, DIM, 'd', 600, 'end', role='footer'))
    if problems := kit.qa(out, 'series card'):
        raise ValueError('; '.join(problems))
    return out


def main(argv=None):
    import pick_card
    import swipe_cards
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--spec', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(argv)
    drawn = card(json.loads(args.spec.read_text(encoding='utf-8')), datetime.now(timezone.utc))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pick_card.render(drawn.svg(), args.out, size=(swipe_cards.W, swipe_cards.H))
    print(args.out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
