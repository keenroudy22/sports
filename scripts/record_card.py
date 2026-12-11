#!/usr/bin/env python3
"""Draw the record brag card for Chef's Picks from the site's own graded record (owner, Dec 11: "we need to flaunt our
record when doing well"). Read-only: it draws a PNG; event_post.py --image posts it.

  run.sh py scripts/record_card.py --since 2026-11-29 --out work/events/chef-record-DATE.png

Every graded Chef's Pick since that day is on the card, losses with a cross. Post it only when the run is worth
bragging about (about 70% or better over 8+ picks, or 3+ straight cashed), never to hide a bad stretch."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def chef_rows(record, since):
    seen = {}
    for key in ('picks', 'nbaPicks', 'cbbPicks', 'funPicks'):
        for p in record.get(key) or []:
            if p.get('dailyChefDay') or p.get('lane') == 'chef_pick':
                seen[p['id']] = p
    day = lambda p: p.get('dailyChefDay') or (p.get('kickoff') or '')[:10]
    rows = []
    for p in sorted(seen.values(), key=day):
        if day(p) < since or p.get('result') not in ('win', 'loss'):
            continue
        title = p.get('displayTitle') or p.get('title') or p['id']
        rows.append({'title': title, 'made': (p.get('resultDetail') or '').split(' · ')[0], 'result': p['result']})
    return rows


def summary(rows):
    wins = sum(r['result'] == 'win' for r in rows)
    streak = 0
    for r in reversed(rows):
        if r['result'] != 'win':
            break
        streak += 1
    return wins, len(rows) - wins, streak


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--since', required=True, help='first chef day counted, YYYY-MM-DD')
    parser.add_argument('--out', required=True)
    parser.add_argument('--pill', action='append', default=[], help='an extra short fact, e.g. "10-4 season"')
    args = parser.parse_args(argv)
    import pick_card
    import ticket_cards
    rows = chef_rows(json.loads((ROOT / 'site/data/app/record.json').read_text(encoding='utf-8')), args.since)[-12:]
    if not rows:
        raise SystemExit('no graded Chef\'s Picks in that window')
    wins, losses, streak = summary(rows)
    since = datetime.strptime(args.since, '%Y-%m-%d')
    pills = ([f'{streak} straight cashed'] if streak >= 2 else []) + args.pill
    card = ticket_cards.record_card({'label': "Chef's Picks", 'record': f'{wins}-{losses}',
                                     'since': f'since {since:%b} {since.day}', 'pills': pills, 'rows': rows,
                                     'published': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
    pick_card.render(card.svg(), args.out)
    print(f'{wins}-{losses}, {streak} straight: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
