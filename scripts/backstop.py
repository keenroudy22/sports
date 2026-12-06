"""Deadline backstop: a football game window never closes without a posted play.

Owner rulebook, Nov 29: each window's plays post at least 60 minutes before
its first start. When that deadline has passed and a window still has fewer
straights than its minimum, the five-minute worker admits the best-priced
eligible NFL/CFB player prop itself, through the reviewed football route and
every shared gate. The ranking is market-first: where DraftKings and FanDuel
price the same line differently, take the side with the best price against
their combined fair price, checked against the player's recent box scores.
It never places a wager, never invents a price and never moves a deadline.
"""
import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
import pricing

EFFECTIVE = datetime(2026, 11, 29, 20, 0, tzinfo=timezone.utc)
REVIEWER = 'kookn-backstop'
LEAGUES = ('NFL', 'CFB')
WINDOW_GAP = timedelta(minutes=45)
ACT_FROM = timedelta(minutes=60)
ACT_UNTIL = timedelta(minutes=30)
PRICE_RANGE = (-180, 125)
RECENT = 6
ATTEMPTS = 8
WORDS = {'rec': 'catches', 'recYds': 'receiving yards', 'rushYds': 'rushing yards', 'car': 'carries',
         'passYds': 'passing yards', 'att': 'pass attempts', 'cmp': 'completions'}
ONE = {'rec': 'catch', 'recYds': 'receiving yard', 'rushYds': 'rushing yard', 'car': 'carry',
       'passYds': 'passing yard', 'att': 'pass attempt', 'cmp': 'completion'}
ESPN_PATH = {'NFL': 'nfl', 'CFB': 'college-football'}
# Owner rulebook, Dec 5 (replaced the Nov 29 window minimums): up to five straights a day, "three good ones beat
# five forced ones", and a count of recent games is not a reason. On Dec 6 this filler posted a sixth straight
# (Sam Merrill under 8.5 points) on a "3 of the last 6" reason. Window shortfalls are now left to the desk.
AUTO_ADMIT = False


def windows(games, now):
    """Today's unstarted football games, grouped by start time. Each window: first start and game IDs."""
    today = gates.eastern_date(now)
    upcoming = sorted((gates.when(g['kickoff']), g['id']) for g in games.values()
                      if g.get('league') in LEAGUES and g.get('state') in (None, 'pre') and g.get('kickoff')
                      and gates.when(g['kickoff']) > now and gates.eastern_date(gates.when(g['kickoff'])) == today)
    out = []
    for kickoff, game_id in upcoming:
        if out and kickoff - out[-1]['last'] <= WINDOW_GAP:
            out[-1]['games'].append(game_id)
            out[-1]['last'] = kickoff
        else:
            out.append({'first': kickoff, 'last': kickoff, 'games': [game_id]})
    return out


def due(window, now):
    return window['first'] - ACT_FROM <= now <= window['first'] - ACT_UNTIL


def minimum(window):
    """Plays a window must have by its deadline: 1, 2 from three games, 3 from six."""
    games = len(window['games'])
    return 3 if games >= 6 else 2 if games >= 3 else 1


def straights_in(window, first, queue_rows):
    """Public or queued straights on this window's games; withdrawn rows do not count."""
    ids = set(window['games'])
    seen = set()
    for key, pick in (first or {}).items():
        if pick.get('legs') or pick.get('parlayType') or pick.get('status') == 'withdrawn':
            continue
        if ids.intersection(pick.get('gameIds') or []):
            seen.add(key)
    for row in queue_rows or []:
        pick = row.get('pick') or {}
        if row.get('withdrawnAt') or row.get('held') or pick.get('legs') or pick.get('parlayType'):
            continue
        if ids.intersection(pick.get('gameIds') or []):
            seen.add(row.get('id') or pick.get('id'))
    return len(seen)


def decimal(odds):
    return 1 + (odds / 100 if odds > 0 else 100 / -odds)


def no_vig_over(over, under):
    return pricing.fair_chance(over, under)


def _norm(name):
    text = unicodedata.normalize('NFKD', str(name or '')).encode('ascii', 'ignore').decode().lower()
    text = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', text)
    return re.sub(r'[^a-z]', '', text)


def athlete_for(name, game, ctx):
    """A unique roster match on either team, or None."""
    teams = {str(game['home']['id']), str(game['away']['id'])}
    on_teams = {pid: n for pid, n in ctx.names.items() if str(ctx.player_team.get(pid)) in teams}
    exact = [pid for pid, n in on_teams.items() if n == name]
    if len(exact) == 1:
        return exact[0]
    loose = [pid for pid, n in on_teams.items() if _norm(n) == _norm(name)]
    return loose[0] if len(loose) == 1 else None


def recent_values(records, athlete, stat, now, league, limit=RECENT):
    """The stat in the player's latest current-season games; a listed player without it had zero."""
    rows = []
    season = max((g['season'] for g in records if g.get('league') == league), default=None)
    for game in sorted(records, key=lambda g: g['kickoff'], reverse=True):
        if game.get('league') != league or game.get('season') != season or gates.when(game['kickoff']) > now:
            continue
        player = next((p for p in game.get('players') or [] if str(p.get('id')) == athlete), None)
        if player is None:
            continue  # not in that box score: did not play, or no stat of any kind
        value = player.get(stat, 0)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            rows.append(value)
        if len(rows) >= limit:
            break
    return rows


def kalshi_records(now, conf, log=print):
    """One bounded, free Kalshi read saved to the private store; {} when unavailable."""
    try:
        import kalshi_capture
        summary = kalshi_capture.capture(now, root=Path(conf) / 'kalshi', log=log)
    except (Exception, SystemExit) as error:
        log(f'backstop: Kalshi reference unavailable ({type(error).__name__})')
        return {}
    return {record['gameId']: record for record in summary.get('records') or []}


def kalshi_over(kalshi, game_id, stat, athlete, line):
    record = (kalshi or {}).get(game_id)
    if not record:
        return None
    import kalshi_capture
    return kalshi_capture.fair_over(record, stat, athlete, line)


def sane_pair(quote):
    """A two-sided quote whose prices describe one market: both sides, normal hold."""
    over, under = (quote or {}).get('over'), (quote or {}).get('under')
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) >= 100 for v in (over, under)):
        return False
    hold = pricing.break_even(over) + pricing.break_even(under)
    return 1.0 <= hold <= 1.15


def candidates(ctx, window, records, now, kalshi=None):
    """Exact-line props ranked for the backstop.

    Fair chance: the no-vig over chance of each book with a sane two-sided quote
    (DraftKings, FanDuel), plus Kalshi's tight-spread chance at the same line when
    available. Books more than 10 points apart are treated as a broken quote.
    Order: unders first (Nov 29 backtest: overs lost about 9% this season, unders
    were about even), then the best price against the fair chance, then the
    player's recent games. The side must be priced two-sided at the listed book.
    """
    rows = []
    for game_id in window['games']:
        game = ctx.games.get(game_id)
        record = (ctx.prop_odds or {}).get(game_id) or {}
        books = record.get('books') or {}
        if not game:
            continue
        by_book = {'DraftKings': (books.get('draftkings') or {}).get('markets') or {},
                   'FanDuel': (books.get('fanduel') or {}).get('markets') or {}}
        for stat in WORDS:
            names = set()
            for markets in by_book.values():
                names |= set(markets.get(stat) or {})
            for name in sorted(names):
                quotes = {book: (markets.get(stat) or {}).get(name) for book, markets in by_book.items()}
                usable = {book: q for book, q in quotes.items() if sane_pair(q)}
                if not usable or len({q['line'] for q in usable.values()}) != 1:
                    continue
                line = float(next(iter(usable.values()))['line'])
                chances = {book: no_vig_over(q['over'], q['under']) for book, q in usable.items()}
                if max(chances.values()) - min(chances.values()) > 0.10:
                    continue
                athlete = athlete_for(name, game, ctx)
                if not athlete:
                    continue
                pool = list(chances.values())
                exchange = kalshi_over(kalshi, game_id, stat, athlete, line)
                if exchange is not None:
                    pool.append(exchange)
                fair_over = sum(pool) / len(pool)
                values = recent_values(records, athlete, stat, now, game['league'])
                if len(values) < 3:
                    continue
                for side in ('under', 'over'):
                    book, quote = max(usable.items(), key=lambda item: decimal(item[1][side]))
                    price = quote[side]
                    if not PRICE_RANGE[0] <= price <= PRICE_RANGE[1]:
                        continue
                    others = [q[side] for b, q in usable.items() if b != book]
                    fair = fair_over if side == 'over' else 1 - fair_over
                    hits = sum(v > line if side == 'over' else v < line for v in values)
                    if hits * 2 < len(values):
                        continue
                    rows.append({'gameId': game_id, 'league': game['league'], 'player': ctx.names[athlete],
                                 'bookName': name, 'athleteId': athlete,
                                 'stat': stat, 'line': line, 'side': side, 'book': book, 'odds': int(price),
                                 'otherOdds': int(others[0]) if others else None, 'fair': fair,
                                 'value': fair - pricing.break_even(price),
                                 'values': values, 'hits': hits, 'retrievedAt': record.get('retrievedAt'),
                                 'kalshiOver': exchange})
    rows.sort(key=lambda r: (r['side'] != 'under', -r['value'], -r['fair'], -r['hits'], r['player']))
    return rows


def _threshold(line, side):
    return f"{int(line + 0.5)}+" if side == 'over' else f"{int(line - 0.5)} or fewer"


def spec_for(row, now):
    """An automated review in Kook'n's voice that states only stored facts."""
    words = WORDS[row['stat']]
    last = row['player'].split()[-1] if row['player'].split()[-1].rstrip('.').lower() not in ('jr', 'sr', 'ii', 'iii', 'iv') \
        else row['player'].split()[-2]
    other_book = 'FanDuel' if row['book'] == 'DraftKings' else 'DraftKings'
    n = len(row['values'])
    if row.get('otherOdds') is not None:
        price = (f"{row['book']} has the {row['side']} at {row['odds']:+d} while {other_book} charges "
                 f"{row['otherOdds']:+d}. I'll take the better number.")
    else:
        price = f"{row['book']} has the {row['side']} at {row['odds']:+d}."
    why = f"{last} has {_threshold(row['line'], row['side'])} {words} in {row['hits']} of the last {n} games, and {price}"
    worst = min(row['values']) if row['side'] == 'over' else max(row['values'])
    unit = ONE[row['stat']] if worst == 1 else words
    risk = (f"The worst of those {n} games was {worst:g} {unit}. A quiet game script or a smaller role "
            f"puts this short.")
    role = f"{row['player']} played in each of the last {n} games with {words}: {', '.join(f'{v:g}' for v in row['values'])}."
    stamp = gates.stamp(now)
    league_path = ESPN_PATH[row['league']]
    sources = [{'kind': 'stats', 'url': f"https://www.espn.com/{league_path}/player/gamelog/_/id/{row['athleteId']}",
                'fact': f"Last {n} games, {words}: {', '.join(f'{v:g}' for v in row['values'])}.",
                'checkedAt': stamp}]
    return {'gameId': row['gameId'], 'athleteId': row['athleteId'], 'player': row['player'], 'market': row['stat'],
            'line': row['line'], 'direction': row['side'], 'book': row['book'], 'odds': row['odds'],
            'review': {'reviewer': REVIEWER, 'reviewedAt': stamp, 'automated': True, 'why': why, 'risk': risk,
                       'role': role, 'sources': sources,
                       'price': {'book': row['book'], 'odds': row['odds'], 'otherOdds': row['otherOdds'],
                                 'fair': round(row['fair'], 4), 'value': round(row['value'], 4),
                                 'kalshiOver': row.get('kalshiOver'), 'retrievedAt': row['retrievedAt']}}}


def state_path(conf):
    return Path(conf) / 'backstop' / 'state.json'


def log_path(conf, now):
    return Path(conf) / 'backstop' / f"{gates.eastern_date(now)}.jsonl"


def _write_log(conf, now, row):
    path = log_path(conf, now)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(dict(row, at=gates.stamp(now)), sort_keys=True) + '\n')


def due_windows(slate_games, now, conf):
    """Cheap check from the slate alone: windows in their backstop interval not yet handled today."""
    if now < EFFECTIVE:
        return []
    state = _load(state_path(conf))
    done = set(state.get('done') or [])
    return [w for w in windows(slate_games, now) if due(w, now) and key(w) not in done]


def key(window):
    return f"{gates.stamp(window['first'])}|{','.join(sorted(window['games']))}"


def _load(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _mark(conf, window):
    path = state_path(conf)
    state = _load(path)
    state['done'] = sorted(set(state.get('done') or []) | {key(window)})[-200:]
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(state, indent=1) + '\n', encoding='utf-8')
    tmp.replace(path)


def fill(window, ctx, records, context_file, now, conf, *, log=print, admit=True, kalshi=None):
    """Admit up to the window's shortfall. Returns (admitted IDs, attempts)."""
    import football_reviewed_props
    import release_queue
    queue_rows = release_queue.load(conf).get('plays') or []
    need = minimum(window) - straights_in(window, ctx.first, queue_rows)
    attempts, admitted = [], []
    if need <= 0:
        return admitted, attempts
    used = set()
    for row in candidates(ctx, window, records, now, kalshi):
        if len(admitted) >= need or len(attempts) >= ATTEMPTS:
            break
        if row['athleteId'] in used:
            continue
        spec = spec_for(row, now)
        pick, held = football_reviewed_props.build(spec, ctx, now, records, context_file)
        if pick and admit:
            pick, held = football_reviewed_props.enqueue(pick, ctx, now, conf)
        attempts.append({'player': row['player'], 'market': row['stat'], 'line': row['line'], 'side': row['side'],
                         'book': row['book'], 'odds': row['odds'], 'value': round(row['value'], 4),
                         'result': ('admitted' if admit else 'cleared') if pick else held})
        if pick:
            used.add(row['athleteId'])
            admitted.append(pick['id'])
            # The next candidate must see this admission for card and overlap checks.
            release_queue.merge_context(ctx, conf)
    return admitted, attempts


def run_if_due(now, *, log=print, alert=None, conf=None, root=None):
    """Called by the five-minute worker. Does nothing unless a window is due and short."""
    if not AUTO_ADMIT:
        return []
    import build_site
    import run
    conf = Path(conf or run.CONF)
    slate = build_site.read((Path(root) if root else run.ROOT) / 'site' / 'data' / 'slate.json', {'games': []})
    games = {g['id']: g for g in slate.get('games') or [] if g.get('league') in LEAGUES}
    pending = due_windows(games, now, conf)
    state = _load(state_path(conf))
    done = set(state.get('done') or [])
    nba_pending = [w for w in nba_windows(now) if due(w, now) and 'NBA|' + key(w) not in done] if now >= EFFECTIVE else []
    if not pending and not nba_pending:
        return []
    results = []
    kalshi = {}
    with run.Lock(conf / 'run.lock', wait=run.RUN_LOCK_WAIT):
        run.sync()
        import release_queue
        records = run.features.load()
        stores = gates.Stores(records=records)
        ctx = stores.as_of(now)
        release_queue.merge_context(ctx, conf)
        queue_rows = release_queue.load(conf).get('plays') or []
        short = any(straights_in(w, ctx.first, queue_rows) < minimum(w) for w in pending)
        kalshi = kalshi_records(now, conf, log) if short else {}
        for window in pending:
            admitted, attempts = fill(window, ctx, records, stores.context_file, now, conf, log=log, kalshi=kalshi)
            entry = {'window': key(window), 'minimum': minimum(window), 'admitted': admitted, 'attempts': attempts}
            _write_log(conf, now, entry)
            _mark(conf, window)
            results.append(entry)
            first = window['first'].astimezone(run.EASTERN).strftime('%-I:%M %p')
            if admitted:
                log(f"backstop: {first} ET window was short; admitted {', '.join(admitted)}")
            elif attempts or minimum(window) > 0:
                held = '; '.join(f"{a['player']}: {a['result']}" for a in attempts[:3]) or 'no two-book candidate'
                if straights_in(window, ctx.first, release_queue.load(conf).get('plays') or []) < minimum(window):
                    log(f'backstop: {first} ET window still short; {held}')
                    if alert:
                        alert("Kook'n backstop found no play", f'{first} ET window: {held}')
        if nba_pending:
            nba_kalshi = kalshi or kalshi_records(now, conf, log)
            for window in nba_pending:
                admitted, attempts = nba_fill(window, now, kalshi=nba_kalshi, log=log)
                entry = {'window': 'NBA|' + key(window), 'minimum': minimum(window), 'admitted': admitted,
                         'attempts': attempts}
                _write_log(conf, now, entry)
                state = _load(state_path(conf))
                state['done'] = sorted(set(state.get('done') or []) | {'NBA|' + key(window)})[-200:]
                path = state_path(conf)
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                path.with_suffix('.tmp').write_text(json.dumps(state, indent=1) + '\n', encoding='utf-8')
                path.with_suffix('.tmp').replace(path)
                results.append(entry)
                first = window['first'].astimezone(run.EASTERN).strftime('%-I:%M %p')
                if admitted:
                    log(f"backstop: NBA {first} ET window was short; admitted {', '.join(admitted)}")
                    run.commit_log(now)
                elif nba_posted(window) < minimum(window):
                    held = '; '.join(f"{a['player']}: {a['result']}" for a in attempts[:3]) or 'no eligible NBA prop'
                    log(f'backstop: NBA {first} ET window still short; {held}')
                    if alert:
                        alert("Kook'n backstop found no NBA play", f'{first} ET window: {held}')
    return results


# ---------------------------------------------------------------- closing reference

CLOSE_FROM = timedelta(minutes=20)
CLOSE_UNTIL = timedelta(minutes=3)


def close_windows(games, now):
    """NFL and NBA start windows from the Kalshi module's slates, grouped like the backstop's."""
    upcoming = sorted((g['at'], g['id']) for g in games if g.get('pregame') and g['at'] > now
                      and gates.eastern_date(g['at']) == gates.eastern_date(now))
    out = []
    for kickoff, game_id in upcoming:
        if out and kickoff - out[-1]['last'] <= WINDOW_GAP:
            out[-1]['games'].append(game_id)
            out[-1]['last'] = kickoff
        else:
            out.append({'first': kickoff, 'last': kickoff, 'games': [game_id]})
    return out


def capture_close_if_due(now, *, log=print, conf=None):
    """One free Kalshi read shortly before each start window, so every play gets a closing reference.

    Saved only to the private store. Returns the window key captured, or None.
    """
    if now < EFFECTIVE:
        return None
    import kalshi_capture
    import run
    conf = Path(conf or run.CONF)
    state = _load(state_path(conf))
    closed = set(state.get('closed') or [])
    window = next((w for w in close_windows(kalshi_capture.load_games(), now)
                   if w['first'] - CLOSE_FROM <= now <= w['first'] - CLOSE_UNTIL and key(w) not in closed), None)
    if not window:
        return None
    try:
        summary = kalshi_capture.capture(now, root=conf / 'kalshi', log=lambda *_: None)
        log(f"closing reference: Kalshi read for the {window['first'].astimezone(run.EASTERN):%-I:%M %p} ET window, "
            f"{summary.get('written', 0)} game records saved")
    except (Exception, SystemExit) as error:
        log(f'closing reference unavailable ({type(error).__name__})')
    state = _load(state_path(conf))
    state['closed'] = sorted(set(state.get('closed') or []) | {key(window)})[-200:]
    path = state_path(conf)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(state, indent=1) + '\n', encoding='utf-8')
    tmp.replace(path)
    return key(window)


# ---------------------------------------------------------------- NBA windows

NBA_WORDS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists'}
NBA_ONE = {'pts': 'point', 'reb': 'rebound', 'ast': 'assist'}


def _event(value):
    return str(value or '').removeprefix('NBA-')


def nba_windows(now, slate=None):
    """Tonight's unstarted NBA tips, grouped like football windows."""
    import nba_capture
    if slate is None:
        try:
            slate = json.loads((nba_capture.STORE / 'slate.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return []
    games = {g['id']: {'id': g['id'], 'league': 'NFL', 'state': 'pre', 'kickoff': g['kickoff']}
             for g in slate.get('games') or [] if g.get('status') == 'scheduled' and g.get('kickoff')}
    out = windows(games, now)        # same grouping; the league tag only satisfies the football filter
    for window in out:
        window['league'] = 'NBA'
    return out


def nba_posted(window, ledger=None):
    """NBA straights already published for the window's games."""
    import nba_trial_runtime
    events = {_event(g) for g in window['games']}
    rows = nba_trial_runtime.rows() if ledger is None else ledger
    return len({r['id'] for r in rows if r.get('type') == 'publish' and _event(r.get('eventId')) in events})


def nba_candidates(window, now, kalshi=None, rows=None):
    """DraftKings pts/reb/ast props in the window that clear the hard holds, unders first."""
    import nba_capture
    import nba_player_props
    import nba_reviewed_props
    events = {_event(g) for g in window['games']}
    rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows'] if rows is None else rows
    out = []
    for row in rows:
        if (_event(row.get('eventId')) not in events or row.get('book') != 'DraftKings'
                or row.get('stat') not in NBA_WORDS or not sane_pair(row)):
            continue
        if row.get('hold') and str(row['hold']).startswith(nba_reviewed_props.HARD_HOLDS):
            continue
        role = row.get('currentRole') or {}
        if role.get('games', 0) < 3 or not isinstance(role.get('medianMinutes'), (int, float)) or role['medianMinutes'] < 15:
            continue
        if not nba_player_props.fresh(row.get('sourceAt'), now, 4):
            continue
        values = [v for v in ((row.get('last10') or {}).get('values') or []) if isinstance(v, (int, float))][-RECENT:]
        if len(values) < 5:
            continue
        line = float(row['line'])
        pool = [no_vig_over(row['over'], row['under'])]
        exchange = kalshi_over(kalshi, 'NBA-' + _event(row['eventId']), row['stat'], str(row['athleteId']), line)
        if exchange is not None:
            pool.append(exchange)
        fair_over = sum(pool) / len(pool)
        for side in ('under', 'over'):
            price = row[side]
            if not PRICE_RANGE[0] <= price <= PRICE_RANGE[1]:
                continue
            hits = sum(v > line if side == 'over' else v < line for v in values)
            if hits * 2 < len(values):
                continue
            fair = fair_over if side == 'over' else 1 - fair_over
            out.append({'eventId': row['eventId'], 'athleteId': str(row['athleteId']), 'player': row['name'],
                        'stat': row['stat'], 'line': line, 'side': side, 'odds': int(price), 'fair': fair,
                        'value': fair - pricing.break_even(price), 'values': values, 'hits': hits,
                        'minutes': role['medianMinutes'], 'roleGames': role['games'], 'kalshiOver': exchange})
    out.sort(key=lambda r: (r['side'] != 'under', -r['value'], -r['hits'], r['player']))
    return out


def nba_spec(row, now):
    words = NBA_WORDS[row['stat']]
    parts = row['player'].split()
    last = parts[-1] if parts[-1].rstrip('.').lower() not in ('jr', 'sr', 'ii', 'iii', 'iv') else parts[-2]
    n = len(row['values'])
    stamp = gates.stamp(now)
    why = (f"{last} has {_threshold(row['line'], row['side'])} {words} in {row['hits']} of the last {n} games, "
           f"and DraftKings has the {row['side']} at {row['odds']:+d}.")
    worst = min(row['values']) if row['side'] == 'over' else max(row['values'])
    unit = NBA_ONE[row['stat']] if worst == 1 else words
    countercase = (f"The swing game in that stretch was {worst:g} {unit}. Foul trouble or a blowout can change "
                   f"the minutes this needs.")
    role = f"{row['player']} has played a median {row['minutes']:g} minutes over the last {row['roleGames']} games."
    sources = [{'kind': 'stats', 'url': f"https://www.espn.com/nba/player/gamelog/_/id/{row['athleteId']}",
                'fact': f"Last {n} games, {words}: {', '.join(f'{v:g}' for v in row['values'])}.", 'checkedAt': stamp}]
    return {'eventId': row['eventId'], 'athleteId': row['athleteId'], 'stat': row['stat'], 'direction': row['side'],
            'line': row['line'],
            'review': {'reviewer': REVIEWER, 'automated': True, 'checkedAt': stamp, 'why': why, 'role': role,
                       'countercase': countercase, 'sources': sources,
                       'price': {'odds': row['odds'], 'fair': round(row['fair'], 4), 'value': round(row['value'], 4),
                                 'kalshiOver': row.get('kalshiOver')}}}


def nba_fill(window, now, *, kalshi=None, admit=True, log=print):
    """Admit NBA plays up to the window's shortfall, one per game. Returns (admitted, attempts)."""
    import nba_reviewed_props
    import nba_trial
    need = minimum(window) - nba_posted(window)
    admitted, attempts, used = [], [], set()
    if need <= 0:
        return admitted, attempts
    for row in nba_candidates(window, now, kalshi):
        if len(admitted) >= need or len(attempts) >= ATTEMPTS:
            break
        if _event(row['eventId']) in used:
            continue
        spec = nba_spec(row, now)
        try:
            offer = nba_reviewed_props.offer_from(spec, now)
            held = nba_reviewed_props.refusal(offer, now)
            if not held and admit:
                nba_trial.record_publish(offer, now)
        except (OSError, ValueError, KeyError, StopIteration) as error:
            held = f'{type(error).__name__}: {error}'
        attempts.append({'player': row['player'], 'market': row['stat'], 'line': row['line'], 'side': row['side'],
                         'odds': row['odds'], 'value': round(row['value'], 4),
                         'result': ('admitted' if admit else 'cleared') if not held else held})
        if not held:
            used.add(_event(row['eventId']))
            admitted.append(offer['id'])
    return admitted, attempts
