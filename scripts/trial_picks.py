"""Private paper trial picks for the NHL, the Premier League and college basketball: add, grade, report. Publishes nothing.

Picks live in the private trial folder (scripts/trial_odds.py: ~/.config/keenroudy/trials, or KEENROUDY_TRIALS_DIR),
never in the repository. Both files are append-only: picks.jsonl holds each pick as made, grades.jsonl one grade per
pick, written once.

  add     a pick only when its line and price are the latest stored capture of that quote at that book, read
          within 8 hours and before the start, with a short reason (150 characters at most) and at least one fact.
  grade   from ESPN's public finals: team markets once final, player props once 48 hours have passed (owner, Dec 11:
          official stats as of 48 hours after the game decide). The closing price is the last capture of the same
          quote at the same book before the start; the grade says whether our price beat it.
  report  record, units at 1u a pick, and closing-line results by league and market.
  quotes  the stored current quotes for a game, to copy from when adding a pick.
  check   college basketball research (scripts/trial_cbb_check.py): a player's last 10 games and minutes, how often
          he cleared each stored line, and what the opponent allows. Reads the desk's stored ESPN boxes and finals,
          plus one ESPN game-log request (--offline for none).

College basketball (owner, Dec 22) is player props only. Grading reads ESPN's mens-college-basketball summary box
48 hours after the start; a player ESPN lists as did-not-play, or who is not in the box at all, is void (no action).

Examples:
  python scripts/trial_picks.py quotes --league nhl --game nhl_blackhawks_senators_2026-12-18_b2
  python scripts/trial_picks.py add --league nhl --game nhl_blackhawks_senators_2026-12-18_b2 --market total_goals \
      --side under --line 5.5 --odds -115 --book fanduel --reason "Both starters top-10 in save rate" \
      --fact "Ottawa allows 2.6 goals a game" --fact "Chicago 28th in shots"
  python scripts/trial_picks.py check --player "Cooper Flagg" --game ncaab_duke_..._b2
Stdlib only.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trial_odds
from trial_odds import parse_time, stamp

ESPN = 'https://site.api.espn.com/apis/site/v2/sports'
PROP_WAIT = timedelta(hours=48)
REASON_MAX = 150
POSTPONE_WAIT = timedelta(hours=48)   # a game not played within 48 hours of its scheduled start is void
MATCH_NEAR = timedelta(hours=12)
FRESH = timedelta(hours=8)         # a stored quote older than this must be read again before a pick

# market -> how it settles. 'prop' markets name the ESPN stat (NHL boxscore keys, soccer roster stat names).
MARKETS = {
    'nhl': {'moneyline': 'winner', 'moneyline_3-way': 'regulation', 'puck_line': 'handicap', 'total_goals': 'total',
            'player_shots_on_goal': ('shotsTotal',), 'player_points': ('goals', 'assists'),
            'player_goals': ('goals',), 'player_assists': ('assists',), 'player_saves': ('saves',)},
    'epl': {'moneyline': 'result', 'total_goals': 'total', 'asian_handicap': 'handicap', 'both_teams_to_score': 'btts',
            'draw_no_bet': 'dnb', 'double_chance': 'double', 'player_shots': ('totalShots',),
            'player_shots_on_target': ('shotsOnTarget',), 'player_goals': ('totalGoals',), 'player_assists': ('goalAssists',)},
    # College basketball stats as scripts/sport_box.py reads ESPN's box (pts, reb, ast, fg3m), summed for combos.
    'cbb': {'player_points': ('pts',), 'player_rebounds': ('reb',), 'player_assists': ('ast',),
            'player_made_threes': ('fg3m',), 'player_points_+_rebounds_+_assists': ('pts', 'reb', 'ast'),
            'player_points_+_rebounds': ('pts', 'reb'), 'player_points_+_assists': ('pts', 'ast'),
            'player_rebounds_+_assists': ('reb', 'ast')},
}
SIDES = {'winner': {'home', 'away'}, 'regulation': {'home', 'away', 'draw'}, 'result': {'home', 'away', 'draw'},
         'handicap': {'home', 'away'}, 'total': {'over', 'under'}, 'btts': {'yes', 'no'}, 'dnb': {'home', 'away'},
         'double': {'home_draw', 'away_draw', 'home_away'}}


def picks_path(root):
    return Path(root) / 'picks.jsonl'


def grades_path(root):
    return Path(root) / 'grades.jsonl'


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(t) for t in path.read_text(encoding='utf-8').splitlines() if t.strip()]


def append_jsonl(path, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(row, sort_keys=True) + '\n')
        handle.flush()
        os.fsync(handle.fileno())


def profit(odds):
    return odds / 100 if odds > 0 else 100 / -odds


def implied(odds):
    return -odds / (100 - odds) if odds < 0 else 100 / (100 + odds)


# ---- add ------------------------------------------------------------------------------------------------------

class Refused(Exception):
    pass


def add(root, now, league, game, market, side, odds, book, reason, facts, line=None, player=None):
    league, book, side = league.lower(), book.lower(), side.lower()
    if league not in MARKETS:
        raise Refused(f'unknown league {league}')
    kind = MARKETS[league].get(market)
    if kind is None:
        raise Refused(f'{market} is not a trial market for {league}')
    if book not in trial_odds.BOOKS:
        raise Refused('book must be draftkings or fanduel')
    if isinstance(kind, tuple):
        if side not in ('over', 'under') or not player:
            raise Refused('a player prop needs --player and an over or under side')
    elif side not in SIDES[kind]:
        raise Refused(f'{market} sides are {", ".join(sorted(SIDES[kind]))}')
    reason = (reason or '').strip()
    facts = [f.strip() for f in facts or [] if f and f.strip()]
    if not reason or len(reason) > REASON_MAX:
        raise Refused(f'the reason must be 1 to {REASON_MAX} characters')
    if not facts:
        raise Refused('give at least one fact')
    rows = trial_odds.read_rows(Path(root) / league)
    key = (game, book, market, side, player or '')
    current = trial_odds.latest_quotes(rows, before=now).get(key)
    if current is None:
        raise Refused('no stored capture of that quote; run trial_odds.py first')
    # The store grows only when a number moves, so a quote is current only while a COMPLETE read listed it, at this
    # line and price, recently, and no later complete read left it out.
    conf = trial_odds.confirmation(trial_odds.load_status(Path(root) / league), current)
    if conf is None or (conf.get('line'), conf.get('odds')) != (current.get('line'), current.get('odds')) \
            or parse_time(conf['confirmedAt']) > now:
        raise Refused('no complete read has confirmed that quote; capture again first')
    if conf.get('missingAt') and parse_time(conf['missingAt']) <= now:
        raise Refused(f"the books stopped listing that quote at {conf['missingAt']}")
    confirmed = parse_time(conf['confirmedAt'])
    if now - confirmed > FRESH:
        raise Refused(f'the last read of that quote was {stamp(confirmed)}; capture again first')
    if current.get('line') != line or current.get('odds') != odds:
        raise Refused(f"the stored price is {current.get('line')} at {current.get('odds')}, not {line} at {odds}")
    if now >= parse_time(current['start']):
        raise Refused('the game has started')
    for pick in read_jsonl(picks_path(root)):
        if (pick['gameId'], pick['market'], pick['side'], pick.get('player') or '') == (game, market, side, player or ''):
            raise Refused(f"already picked as {pick['id']}")
    made = stamp(now)
    pick = {'id': 'trial-' + hashlib.sha1(f'{league}|{game}|{market}|{side}|{player}|{made}'.encode()).hexdigest()[:10],
            'addedAt': made, 'league': league, 'gameId': game, 'start': current['start'], 'home': current['home'],
            'away': current['away'], 'market': market, 'side': side, 'selection': current.get('selection'),
            'player': player, 'line': line, 'odds': odds, 'book': book, 'stake': 1,
            'quoteRetrievedAt': current['retrievedAt'], 'reason': reason, 'facts': facts}
    append_jsonl(picks_path(root), pick)
    return pick


# ---- results ---------------------------------------------------------------------------------------------------

COMMON = {'fc', 'afc', 'cf', 'the', 'and', 'of', 'united', 'city', 'town', 'hotspur', 'albion', 'wanderers', 'athletic',
          'hove', 'manchester', 'county', 'rovers', 'st', 'new', 'york', 'los', 'angeles', 'san', 'la', 'ny',
          'state', 'university', 'college', 'tech'}   # college names: Kent State is not Kennesaw State
ALIASES = {'wolves': 'wolverhampton wanderers', 'spurs': 'tottenham hotspur', 'man city': 'manchester city',
           'man utd': 'manchester united', 'man united': 'manchester united', 'nottm forest': 'nottingham forest',
           'brighton': 'brighton and hove albion', 'newcastle': 'newcastle united', 'west ham': 'west ham united'}


def flat(text):
    text = unicodedata.normalize('NFKD', str(text or '')).encode('ascii', 'ignore').decode().lower().replace('&', ' and ')
    text = re.sub(r'[^a-z0-9]+', ' ', text).strip()
    text = re.sub(r'\bsaint\b', 'st', text)      # "St. Louis" and "Saint Louis" read the same
    text = re.sub(r'(?<=\w) st$', ' state', text)   # a trailing "St" is a school's "State": "Michigan St"
    return ALIASES.get(text, text)


SCHOOL_WORDS = {'state', 'tech', 'southern', 'northern', 'eastern', 'western', 'central', 'a', 'm', 'am',
                'international', 'christian', 'baptist', 'atlantic', 'pacific', 'coastal', 'poly', 'methodist'}


def team_score(a, b):
    """2 when two team names are the same, 1 when they share a distinctive word or one contains the other, else 0."""
    x, y = flat(a), flat(b)
    if not x or not y:
        return 0
    if x == y:
        return 2
    # "Michigan State" and "Michigan" share a word but are different schools: a school word on one side only is no match.
    if (set(x.split()) ^ set(y.split())) & SCHOOL_WORDS:
        return 0
    if f' {x} ' in f' {y} ' or f' {y} ' in f' {x} ':
        return 1
    return 1 if (set(x.split()) - COMMON) & (set(y.split()) - COMMON) else 0


def candidates(pick, events, window=MATCH_NEAR):
    """ESPN events with both teams named alike, starting within `window` of the pick's start: best names first,
    then nearest start. Each is (event, swapped, start) where swapped means ESPN lists the feed's home team as away."""
    start = parse_time(pick['start'])
    found = {}
    for event in events:
        try:
            when = parse_time(event.get('date'))
        except (TypeError, ValueError):
            continue
        if abs(when - start) > window:
            continue
        teams = {c.get('homeAway'): (c.get('team') or {}).get('displayName') for c in competitors(event)}
        for swapped, (h, a) in ((False, ('home', 'away')), (True, ('away', 'home'))):
            hs, as_ = team_score(pick['home'], teams.get(h)), team_score(pick['away'], teams.get(a))
            if hs and as_:
                rank = (hs + as_, -abs((when - start).total_seconds()))
                if event.get('id') not in found or rank > found[event.get('id')][0]:
                    found[event.get('id')] = (rank, event, swapped, when)
    return [(e, sw, when) for _, e, sw, when in sorted(found.values(), key=lambda c: c[0], reverse=True)]


def match_event(pick, events):
    """The ESPN event for a pick's game: both teams named alike and a start within twelve hours."""
    best = candidates(pick, events)
    return (best[0][0], best[0][1]) if best else (None, False)


def is_final(event):
    return bool(((event.get('status') or {}).get('type') or {}).get('completed'))


def choose_event(pick, events):
    """The scheduled game, or when it was not played, the same teams' game played later inside the postponement
    window (a reschedule gets a new date, and often a new ESPN event)."""
    start = parse_time(pick['start'])
    events = list(events)
    near = candidates(pick, events)
    if near and is_final(near[0][0]):
        return near[0][0], near[0][1]
    later = sorted((c for c in candidates(pick, events, POSTPONE_WAIT + MATCH_NEAR)
                    if c[2] > start + MATCH_NEAR and is_final(c[0])), key=lambda c: c[2])
    if later:
        return later[0][0], later[0][1]
    return (near[0][0], near[0][1]) if near else (None, False)


def competitors(event):
    return ((event.get('competitions') or [{}])[0]).get('competitors') or []


def final_score(event, swapped):
    """{'state', 'home', 'away', 'regHome', 'regAway', 'espnId', 'espnStart'} with home as the feed names it."""
    status = ((event.get('status') or {}).get('type') or {})
    by = {c.get('homeAway'): c for c in competitors(event)}
    home, away = (by.get('away'), by.get('home')) if swapped else (by.get('home'), by.get('away'))
    out = {'espnId': event.get('id'), 'espnStart': event.get('date'), 'state': status.get('name'),
           'completed': bool(status.get('completed'))}
    if not out['completed'] or home is None or away is None:
        return out
    out['home'], out['away'] = int(float(home.get('score'))), int(float(away.get('score')))
    periods = lambda c: [float(x.get('value') or 0) for x in c.get('linescores') or []]
    hp, ap = periods(home), periods(away)
    if len(hp) >= 3 and len(ap) >= 3:
        out['regHome'], out['regAway'] = int(sum(hp[:3])), int(sum(ap[:3]))
    return out


def settle(margin):
    return 'win' if margin > 0 else 'loss' if margin < 0 else 'push'


def line_result(line, margin_of):
    """margin_of(line) gives the selection's margin at a line; quarter lines settle half at each neighbour."""
    if line is not None and abs((line * 4) % 2 - 1) < 1e-9:        # x.25 or x.75
        a, b = settle(margin_of(line - 0.25)), settle(margin_of(line + 0.25))
        pair = tuple(sorted((a, b)))
        return {('win', 'win'): 'win', ('push', 'win'): 'half_win', ('loss', 'push'): 'half_loss',
                ('loss', 'loss'): 'loss'}.get(pair, 'push')
    return settle(margin_of(line or 0))


def team_result(pick, kind, score):
    side, line = pick['side'], pick.get('line')
    home, away = score['home'], score['away']
    own, opp = (home, away) if side == 'home' else (away, home)
    if kind == 'winner':
        return settle(own - opp)
    if kind in ('regulation', 'result'):
        h, a = (score.get('regHome'), score.get('regAway')) if kind == 'regulation' else (home, away)
        if h is None:
            return None
        outcome = 'home' if h > a else 'away' if a > h else 'draw'
        return 'win' if outcome == side else 'loss'
    if kind == 'handicap':
        return line_result(line, lambda ln: own + ln - opp)
    if kind == 'total':
        total = home + away
        return line_result(line, lambda ln: (total - ln) if side == 'over' else (ln - total))
    if kind == 'btts':
        both = home > 0 and away > 0
        return 'win' if both == (side == 'yes') else 'loss'
    if kind == 'dnb':
        return settle(own - opp)
    if kind == 'double':
        ok = {'home_draw': home >= away, 'away_draw': away >= home, 'home_away': home != away}[side]
        return 'win' if ok else 'loss'
    return None


def person(name):
    words = [w for w in flat(name).split() if w not in ('jr', 'sr', 'ii', 'iii', 'iv')]
    return ' '.join(words)


def find_player(name, players):
    """players: {display name: stats}. Exact, then first initial and last name when only one fits."""
    want = person(name)
    flat_players = {}
    for k, v in players.items():
        key = person(k)
        # two box names that read the same once normalized are ambiguous, never one overwriting the other
        flat_players[key] = {'_ambiguous': True} if key in flat_players else v
    if want in flat_players:
        return flat_players[want]
    words = want.split()
    if len(words) >= 2:
        hits = [v for k, v in flat_players.items() if k.split() and k.split()[-1] == words[-1] and k[0] == want[0]]
        if len(hits) == 1:
            return hits[0]
    return None


def nhl_players(summary):
    """{name: {stat key: number}} from ESPN's NHL boxscore; everyone listed dressed."""
    out = {}
    for team in (summary.get('boxscore') or {}).get('players') or []:
        for group in team.get('statistics') or []:
            keys = group.get('keys') or []
            for athlete in group.get('athletes') or []:
                name = (athlete.get('athlete') or {}).get('displayName')
                if not name:
                    continue
                stats = {}
                for k, v in zip(keys, athlete.get('stats') or []):
                    try:
                        stats[k] = float(v)
                    except (TypeError, ValueError):
                        pass
                out.setdefault(name, {}).update(stats)
    return out


def soccer_players(summary):
    """{name: stats} for players who appeared (started or came on); others are absent and their props void."""
    out = {}
    for team in summary.get('rosters') or []:
        for entry in team.get('roster') or []:
            if not (entry.get('starter') or entry.get('subbedIn')):
                continue
            name = (entry.get('athlete') or {}).get('displayName')
            if name:
                out[name] = {s.get('name'): float(s.get('value') or 0) for s in entry.get('stats') or [] if s.get('name')}
    return out


def cbb_players(summary):
    """{name: stats} from ESPN's college basketball summary, only once ESPN calls it final (scripts/sport_box.py checks
    the event, the league and the stat columns). A player listed as did-not-play maps to {'_dnp': True}: void."""
    import sport_box
    try:
        event_id = str((summary.get('header') or {}).get('id') or '')
        box = sport_box.extract(summary, event_id, '', league='CBB')
    except (ValueError, KeyError, TypeError, IndexError):
        return {}
    out, seen = {}, set()
    for player in box['players']:
        name = player.get('name')
        if not name:
            continue
        if name in seen:
            out[name] = {'_ambiguous': True}   # two players share the name: never grade from the wrong one
            continue
        seen.add(name)
        out[name] = {'_dnp': True} if player['dnp'] else dict(player['stats'])
    return out


PLAYERS = {'nhl': nhl_players, 'epl': soccer_players, 'cbb': cbb_players}


def prop_result(pick, keys, players):
    stats = find_player(pick['player'], players)
    if stats is not None and stats.get('_ambiguous'):
        return None, None                       # stays pending for a person to settle by team
    if stats is None or stats.get('_dnp'):
        return 'void', None
    if any(k not in stats for k in keys):
        return None, None
    value = sum(stats[k] for k in keys)
    margin = (value - pick['line']) if pick['side'] == 'over' else (pick['line'] - value)
    return settle(margin), value


UNITS = {'win': lambda o: profit(o), 'half_win': lambda o: profit(o) / 2, 'push': lambda o: 0.0, 'void': lambda o: 0.0,
         'half_loss': lambda o: -0.5, 'loss': lambda o: -1.0}


# ---- closing price ---------------------------------------------------------------------------------------------

def closing(root, pick, start):
    """The last stored capture of the pick's quote at its book before the start, and how it compares."""
    rows = trial_odds.read_rows(Path(root) / pick['league'])
    key = (pick['gameId'], pick['book'], pick['market'], pick['side'], pick.get('player') or '')
    close = trial_odds.latest_quotes(rows, before=start).get(key)
    if close is None:
        return {'clv': 'none'}
    conf = trial_odds.confirmation(trial_odds.load_status(Path(root) / pick['league']), close) or {}
    confirmed = close['retrievedAt']
    if (conf.get('line'), conf.get('odds')) == (close.get('line'), close.get('odds')) and conf.get('confirmedAt') \
            and parse_time(close['retrievedAt']) <= parse_time(conf['confirmedAt']) <= start:
        confirmed = conf['confirmedAt']
    out = {'closeLine': close.get('line'), 'closeOdds': close['odds'], 'closeRetrievedAt': close['retrievedAt'],
           'closeConfirmedAt': confirmed, 'clv': clv(pick, close)}
    if close.get('line') == pick.get('line'):
        out['clvPoints'] = round((implied(close['odds']) - implied(pick['odds'])) * 100, 2)
    return out


def clv(pick, close):
    """beat when our number or price was better than the close, lost when worse, even when the same."""
    ours, theirs = pick.get('line'), close.get('line')
    if ours != theirs and ours is not None and theirs is not None:
        side = pick['side']
        if side == 'over':
            better = theirs > ours
        elif side == 'under':
            better = theirs < ours
        else:                                         # a handicap: more points for our side is better
            better = ours > theirs
        return 'beat' if better else 'lost'
    a, b = implied(pick['odds']), implied(close['odds'])
    return 'beat' if a < b - 1e-9 else 'lost' if a > b + 1e-9 else 'even'


# ---- grade -----------------------------------------------------------------------------------------------------

def get_json(url, opener=urllib.request.urlopen):
    request = urllib.request.Request(url, headers={'User-Agent': 'keenroudy-sports'})
    with opener(request, timeout=30) as response:
        return json.load(response)


def grade(root, now, get=get_json, log=print):
    picks = read_jsonl(picks_path(root))
    done = {g['pickId'] for g in read_jsonl(grades_path(root))}
    boards, summaries, written = {}, {}, []
    for pick in picks:
        if pick['id'] in done or now < parse_time(pick['start']) + timedelta(hours=3):
            continue
        sport = trial_odds.LEAGUES[pick['league']]['espn']
        start = parse_time(pick['start'])
        events, failed = [], False
        hours = range(-12, int((POSTPONE_WAIT + MATCH_NEAR).total_seconds() // 3600) + 1, 12)
        for day in sorted({(start + timedelta(hours=h)).strftime('%Y%m%d') for h in hours}):
            key = (sport, day)
            if key not in boards:
                try:
                    extra = trial_odds.LEAGUES[pick['league']].get('espnQuery', '')
                    boards[key] = get(f'{ESPN}/{sport}/scoreboard?dates={day}{extra}').get('events') or []
                except Exception as error:
                    log(f'grade: scoreboard {sport} {day} failed ({type(error).__name__})')
                    boards[key] = None
            failed = failed or boards[key] is None
            events.extend(boards[key] or [])
        event, swapped = choose_event(pick, {e.get('id'): e for e in events}.values())
        expired = now >= start + POSTPONE_WAIT
        kind = MARKETS[pick['league']][pick['market']]
        value, note = None, None
        score = final_score(event, swapped) if event is not None else {'completed': False}
        late = event is not None and parse_time(event.get('date')) > start + POSTPONE_WAIT
        if event is None:
            # Every scoreboard through the window answered and none lists these teams: not played inside 48 hours.
            if failed or now < start + POSTPONE_WAIT + MATCH_NEAR:
                log(f"grade: {pick['id']} no ESPN game found yet")
                continue
            result, note = 'void', 'no game between these teams within 48 hours of the scheduled start'
        elif 'CANCEL' in str(score.get('state') or '').upper():
            result, note = 'void', 'canceled'
        elif not score['completed'] or late:
            if not expired:
                continue                                  # not final yet, or postponed and still inside the window
            result, note = 'void', 'postponed and not played within 48 hours of the scheduled start'
        elif isinstance(kind, tuple):
            if now < start + PROP_WAIT:
                continue
            if event['id'] not in summaries:
                try:
                    summaries[event['id']] = get(f"{ESPN}/{sport}/summary?event={event['id']}")
                except Exception as error:
                    log(f"grade: summary {event['id']} failed ({type(error).__name__})")
                    continue
            players = PLAYERS[pick['league']](summaries[event['id']])
            if not players:
                continue
            result, value = prop_result(pick, kind, players)
            if result == 'void':
                found = find_player(pick['player'], players)
                note = "did not play" if found is not None else "not listed in the box score"
        else:
            result = team_result(pick, kind, score)
        if result is None:
            continue
        actual_start = parse_time(score['espnStart']) if score.get('espnStart') else start
        row = {'pickId': pick['id'], 'gradedAt': stamp(now), 'league': pick['league'], 'market': pick['market'],
               'result': result, 'units': round(UNITS[result](pick['odds']), 4),
               'espnEventId': event.get('id') if event is not None else None,
               'final': {k: score[k] for k in ('home', 'away', 'regHome', 'regAway') if k in score}}
        if value is not None:
            row['statValue'] = value
        if note:
            row['note'] = note
        row.update(closing(root, pick, min(actual_start, start)))
        append_jsonl(grades_path(root), row)
        written.append(row)
        log(f"grade: {pick['id']} {pick['market']} {pick['side']} {pick.get('player') or ''} -> {result}, close {row['clv']}")
    return written


# ---- report ----------------------------------------------------------------------------------------------------

def report(root):
    picks = {p['id']: p for p in read_jsonl(picks_path(root))}
    grades = read_jsonl(grades_path(root))
    table = {}
    for g in grades:
        pick = picks.get(g['pickId'])
        if pick is None:
            continue
        for key in ((pick['league'], 'all'), (pick['league'], pick['market'])):
            t = table.setdefault(key, {'win': 0, 'loss': 0, 'push': 0, 'void': 0, 'units': 0.0, 'beat': 0, 'lost': 0,
                                       'even': 0, 'none': 0, 'n': 0})
            r = g['result']
            if r == 'void':                       # no action: outside the record, the ROI and the 50-play count
                t['void'] += 1
                continue
            t['win' if r in ('win', 'half_win') else 'loss' if r in ('loss', 'half_loss') else 'push'] += 1
            t['units'] += g['units']
            t[g.get('clv', 'none')] += 1
            t['n'] += 1
    pending = sum(1 for p in picks if p not in {g['pickId'] for g in grades})
    return {'rows': table, 'pending': pending}


def format_report(data):
    lines = ['Private NHL / Premier League / college basketball paper trial (not public). 1u a pick.']
    for (league, market), t in sorted(data['rows'].items(), key=lambda kv: (kv[0][0], kv[0][1] != 'all', kv[0][1])):
        label = f'{league.upper()} all' if market == 'all' else f'  {market}'
        roi = t['units'] / t['n'] * 100 if t['n'] else 0
        lines.append(f"{label}: {t['win']}-{t['loss']}-{t['push']}, {t['units']:+.2f}u ({roi:+.1f}%), "
                     f"close beat {t['beat']} lost {t['lost']} even {t['even']} unknown {t['none']}"
                     + (f", void {t['void']}" if t['void'] else '')
                     + (f"  [{t['n']} of 50 graded]" if market == 'all' else ''))
    lines.append(f"pending: {data['pending']}")
    return '\n'.join(lines)


def show_quotes(root, league, game, market=None):
    rows = trial_odds.read_rows(Path(root) / league)
    current = trial_odds.latest_quotes(rows)
    out = [q for k, q in sorted(current.items()) if (game is None or k[0] == game) and (market is None or k[2] == market)]
    return out


def main(argv=None, now=None):
    parser = argparse.ArgumentParser(description='Private NHL/EPL/CBB paper trial picks')
    sub = parser.add_subparsers(dest='command', required=True)
    a = sub.add_parser('add')
    a.add_argument('--league', required=True)
    a.add_argument('--game', required=True)
    a.add_argument('--market', required=True)
    a.add_argument('--side', required=True)
    a.add_argument('--line', type=float)
    a.add_argument('--odds', type=int, required=True)
    a.add_argument('--book', required=True)
    a.add_argument('--player')
    a.add_argument('--reason', required=True)
    a.add_argument('--fact', action='append', default=[])
    sub.add_parser('grade')
    sub.add_parser('report')
    q = sub.add_parser('quotes')
    q.add_argument('--league', required=True)
    q.add_argument('--game')
    q.add_argument('--market')
    c = sub.add_parser('check', help='college basketball player research')
    c.add_argument('--player', required=True)
    c.add_argument('--game', help='a stored cbb game id: its lines and opponent are used')
    c.add_argument('--market', help='with --line, a line that is not stored')
    c.add_argument('--line', type=float)
    c.add_argument('--opponent', help='opponent team name when no --game is given')
    c.add_argument('--games', type=int, default=10)
    c.add_argument('--offline', action='store_true', help='stored ESPN boxes only, no game-log request')
    args = parser.parse_args(argv)
    root = trial_odds.trials_dir()
    now = now or datetime.now(timezone.utc)
    if args.command == 'add':
        line = args.line
        try:
            pick = add(root, now, args.league, args.game, args.market, args.side, args.odds, args.book, args.reason,
                       args.fact, line=line, player=args.player)
        except Refused as error:
            print(f'refused: {error}')
            return 1
        print(f"added {pick['id']}: {pick['market']} {pick['side']} {pick.get('player') or ''} {pick.get('line')} "
              f"{pick['odds']} at {pick['book']}")
        return 0
    if args.command == 'grade':
        grade(root, now)
        return 0
    if args.command == 'report':
        print(format_report(report(root)))
        return 0
    if args.command == 'check':
        import trial_cbb_check
        return trial_cbb_check.main(root, now, args)
    for row in show_quotes(root, args.league.lower(), args.game, args.market):
        print(f"{row['gameId']}  {row['book']:10} {row['market']:24} {row['side']:9} {row.get('player') or '':24} "
              f"{'' if row.get('line') is None else row['line']:>6} {row['odds']:>6}  {row['retrievedAt']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
