"""Did our posted price beat the closing price? (owner, Dec 1: "build both")

A season of stored NBA prices showed the last pre-game price is right: a side the market
moved five points against won 47% when its morning price promised 54%. Beating the close is
the earliest honest sign that our picks have an edge, long before a win-loss record means much.

For every posted straight with a stored later quote at the same book this compares the
posted price with the last capture before the start:

- same line: the no-vig chance of our side then and at the close, in percentage points;
- moved line: whether the number moved toward our side (we hold the better number) or away.

Stored captures only; no feed request. Read-only: prints a summary and, with --save, writes
the private work/closing-line.json. It never changes a record or a published play.
"""
import argparse
import glob
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def implied(odds):
    return 100 / (odds + 100) if odds > 0 else -odds / (-odds + 100)


def chance(over, under, side):
    """The no-vig chance of ``side`` from a two-sided price, or None."""
    if not all(type(x) in (int, float) and abs(x) >= 100 for x in (over, under)):
        return None
    po, pu = implied(over), implied(under)
    return po / (po + pu) if side == 'over' else pu / (po + pu)


def compare(side, line, odds, opposite, close):
    """One play against its closing quote {line, over, under}; None when there is no close."""
    if not close or type(close.get('line')) not in (int, float):
        return None
    if close['line'] != line:
        better = close['line'] > line if side == 'over' else close['line'] < line
        return {'kind': 'line', 'closeLine': close['line'], 'beat': better,
                'lineMove': round(abs(close['line'] - line), 1)}
    then = chance(*((odds, opposite) if side == 'over' else (opposite, odds)), side)
    later = chance(close.get('over'), close.get('under'), side)
    if then is None or later is None:
        return None
    move = round((later - then) * 100, 1)
    return {'kind': 'price', 'closeOdds': close.get(side), 'movePoints': move, 'beat': move > 0 if abs(move) >= 1 else None}


def nba_rows(now):
    import boxscores
    import nba_pick_policy
    first, result = {}, {}
    for path in (ROOT / 'data/nba-trial').glob('*.jsonl'):
        for row in boxscores.read_store(path):
            key = row.get('id') or ''
            if not key.startswith('NBA-reviewed') or key in nba_pick_policy.OWNER_WITHDRAWN:
                continue
            if row.get('type') == 'publish':
                first.setdefault(key, row)
            elif row.get('type') == 'settle':
                result[key] = row.get('result')
    quotes = defaultdict(list)
    for path in glob.glob(str(ROOT / 'data/nba-capture/player-quotes/*.jsonl')):
        for line in open(path, encoding='utf-8'):
            q = json.loads(line)
            if q.get('kind') == 'main' and q.get('retrievedAt', '') < q.get('kickoff', ''):
                quotes[(q['book'], str(q['eventId']), str(q['athleteId']), q['stat'])].append(q)
    out = []
    for key, p in first.items():
        if p.get('publishedAt', '') > now or p.get('kickoff', '') > now:
            continue                      # the close is only final once the game starts
        later = sorted((q for q in quotes.get((p['book'], str(p['eventId']).removeprefix('NBA-'),
                                                str(p['athleteId']), p['stat']), [])
                        if q['retrievedAt'] > p['publishedAt']), key=lambda q: q['retrievedAt'])
        out.append(dict(league='NBA', id=key, day=p['publishedAt'][:10], player=p.get('player'), market=p['stat'],
                        side=p['direction'], line=p['line'], odds=p['odds'], book=p['book'],
                        result=result.get(key), close=compare(p['direction'], p['line'], p['odds'],
                                                              p.get('oppositeOdds'), later[-1] if later else None)))
    return out


def football_rows(now):
    import boxscores
    import build_site
    import gates
    stores = gates.Stores()
    reports = [r for r in stores.reports if r.get('publishedAt') and r['publishedAt'] <= now]
    first, latest = build_site.first_publications(reports)
    captures = defaultdict(list)
    for path in (ROOT / 'data/prop-odds').glob('*.jsonl'):
        for row in boxscores.read_store(path):
            if row.get('gameId') and row.get('retrievedAt'):
                captures[row['gameId']].append(row)
    out = []
    for key, p in first.items():
        if not p.get('athleteId') or not p.get('market') or p.get('legs') or p.get('direction') not in ('over', 'under') \
                or type(p.get('odds')) not in (int, float) or not p.get('gameIds'):
            continue
        name = re.split(r'\s+(?:over|under)\s+', p.get('title') or '', maxsplit=1, flags=re.I)[0].strip()
        game = p['gameIds'][0]
        if any((r.get('kickoff') or '') > now for r in captures.get(game, [])):
            continue                      # the close is only final once the game starts
        rows = [r for r in captures.get(game, []) if p['publishedAt'] < r['retrievedAt'] < (r.get('kickoff') or '9999')]
        close, opposite = None, None
        if rows:
            last = max(rows, key=lambda r: r['retrievedAt'])
            quotes = build_site.price_quotes(last, p['market'], name, p['line'])
            close = next(({'line': q[1], 'over': q[2], 'under': q[3]} for q in quotes
                          if build_site.role_sanity.book_key(q[0]) == build_site.role_sanity.book_key(p['book'])), None)
        at_post = [r for r in captures.get(game, []) if r['retrievedAt'] <= p['publishedAt']]
        if at_post:
            quotes = build_site.price_quotes(max(at_post, key=lambda r: r['retrievedAt']), p['market'], name, p['line'])
            pair = next((q for q in quotes if build_site.role_sanity.book_key(q[0]) == build_site.role_sanity.book_key(p['book'])
                         and q[1] == p['line']), None)
            if pair:
                opposite = pair[3] if p['direction'] == 'over' else pair[2]
        out.append(dict(league=game.split('-')[0], id=key, day=p['publishedAt'][:10], player=name, market=p['market'],
                        side=p['direction'], line=p['line'], odds=int(p['odds']), book=p.get('book'),
                        result=(latest.get(key) or {}).get('result'),
                        close=compare(p['direction'], p['line'], int(p['odds']), opposite, close)))
    return out


def summary(rows):
    groups = defaultdict(list)
    for row in rows:
        if row['close']:
            groups[(row['league'], row['market'], row['side'])].append(row)
            groups[(row['league'], 'all', 'all')].append(row)
            groups[('all', 'all', 'all')].append(row)
    out = []
    for (league, market, side), items in sorted(groups.items()):
        priced = [r['close']['movePoints'] for r in items if r['close']['kind'] == 'price']
        beat = sum(1 for r in items if r['close']['beat'] is True)
        lost = sum(1 for r in items if r['close']['beat'] is False)
        record = defaultdict(int)
        for r in items:
            if r['result'] in ('win', 'loss', 'push'):
                record[r['result']] += 1
        out.append({'league': league, 'market': market, 'side': side, 'plays': len(items),
                    'beatClose': beat, 'lostClose': lost, 'flat': len(items) - beat - lost,
                    'averageMovePoints': round(sum(priced) / len(priced), 1) if priced else None,
                    'record': f"{record['win']}-{record['loss']}" + (f"-{record['push']}" if record['push'] else '')})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', type=int, default=14, help='posted plays from the last N days (default 14)')
    parser.add_argument('--save', action='store_true', help='also write the private work/closing-line.json')
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=args.days)).strftime('%Y-%m-%d')
    stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    rows = [r for r in nba_rows(stamp) + football_rows(stamp) if r['day'] >= since]
    report = {'at': stamp, 'days': args.days, 'summary': summary(rows), 'plays': rows}
    for s in report['summary']:
        move = '' if s['averageMovePoints'] is None else f", average move {s['averageMovePoints']:+.1f} points"
        print(f"{s['league']:3} {s['market']:7} {s['side']:5} {s['plays']:3} plays: beat the close {s['beatClose']}, "
              f"lost it {s['lostClose']}, flat {s['flat']}{move}; record {s['record']}")
    if args.save:
        target = ROOT / 'work' / 'closing-line.json'
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(report, indent=1) + '\n')
        print(f'saved {target}')


if __name__ == '__main__':
    main()
