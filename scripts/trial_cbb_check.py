"""College basketball research for the private paper trial (owner, Dec 22): real numbers behind a CBB prop pick.

For one player it shows his last games with minutes, points, rebounds, assists and threes, how often he cleared each
line stored for his game (scripts/trial_odds.py), how many of his team's recent games he played, and what the opponent
allows: points a game from every stored Division I final (data/hoops) and rebounds a game from the stored ESPN boxes
(data/sport-box), each ranked among teams with five or more games (1st = allows the most).

Requests: the stored boxes need none. By default one public ESPN game-log request fills games the stored boxes miss
(site.web.api.espn.com .../mens-college-basketball/athletes/<id>/gamelog); --offline makes none. No key, nothing
written, nothing published: stdout only. Run through scripts/trial_picks.py check. Stdlib only.
"""
import json
import statistics
import sys
from datetime import timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boxscores
import trial_odds
import trial_picks
from trial_odds import parse_time

ROOT = Path(__file__).resolve().parents[1]
BOX = ROOT / 'data' / 'sport-box'
FINALS = ROOT / 'data' / 'hoops'
WEB = 'https://site.web.api.espn.com/apis/common/v3/sports/basketball/mens-college-basketball'
LEAGUE = 'cbb'
MIN_GAMES = 5            # a team needs this many games to be ranked
LABELS = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists',
          'player_made_threes': 'threes', 'player_points_+_rebounds_+_assists': 'pts+reb+ast',
          'player_points_+_rebounds': 'pts+reb', 'player_points_+_assists': 'pts+ast',
          'player_rebounds_+_assists': 'reb+ast'}
GAMELOG = {'minutes': 'min', 'points': 'pts', 'totalRebounds': 'reb', 'assists': 'ast',
           'threePointFieldGoalsMade-threePointFieldGoalsAttempted': 'fg3m'}


def eastern(moment):
    try:
        from zoneinfo import ZoneInfo
        return moment.astimezone(ZoneInfo('America/New_York'))
    except Exception:                      # no tz database: UTC is still a real date
        return moment.astimezone(timezone.utc)


def newest_season(folder, prefix='cbb'):
    seasons = []
    for path in Path(folder).glob(f'{prefix}-*.jsonl'):
        head = path.name[len(prefix) + 1:].split('.')[0]
        if head.isdigit():
            seasons.append(int(head))
    return max(seasons) if seasons else None


def load_boxes(folder=BOX, season=None):
    """The current version of every stored ESPN college box of a season, as scripts/sport_box.py wrote it."""
    season = season or newest_season(folder)
    if season is None:
        return []
    records = []
    for path in boxscores.parts(folder, f'cbb-{season}'):
        records.extend(boxscores.read_store(path))
    return list(boxscores.latest(records).values())


def load_finals(folder=FINALS, season=None):
    season = season or newest_season(folder)
    latest = {}
    for path in sorted(Path(folder).glob(f'cbb-{season}*.jsonl')):
        for rec in boxscores.read_store(path):
            latest[rec['eventId']] = rec
    return [r for r in latest.values() if r.get('state') == 'post'
            and isinstance(r.get('homeScore'), (int, float)) and isinstance(r.get('awayScore'), (int, float))]


def schools(finals):
    out = {}
    for rec in finals:
        for side in ('home', 'away'):
            team = rec.get(side) or {}
            if team.get('id') and team.get('school'):
                out[str(team['id'])] = team['school']
    return out


def team_for(name, names):
    """A feed team name ('Kent State Golden Flashes') -> ESPN team id: the longest school name it starts with."""
    want = trial_picks.flat(name)
    if not want:
        return None
    fits = [(len(trial_picks.flat(school)), tid) for tid, school in names.items()
            if want == trial_picks.flat(school) or want.startswith(trial_picks.flat(school) + ' ')]
    if fits:
        return max(fits)[1]
    loose = [tid for tid, school in names.items() if trial_picks.team_score(name, school) == 2]
    return loose[0] if len(loose) == 1 else None


def find_athlete(name, boxes, team_ids=()):
    """(athlete id, display name, team id) for a player in the stored boxes; his game's team breaks a tie."""
    want = trial_picks.person(name)
    seen = {}
    for box in boxes:
        for p in box.get('players') or []:
            seen.setdefault(p['id'], []).append((box['kickoff'], p.get('name'), p.get('team')))
    exact = {aid: rows for aid, rows in seen.items() if any(trial_picks.person(n) == want for _, n, _ in rows)}
    if not exact:
        words = want.split()
        exact = {aid: rows for aid, rows in seen.items()
                 if len(words) >= 2 and any(trial_picks.person(n).split()[-1:] == words[-1:]
                                            and trial_picks.person(n)[:1] == want[:1] for _, n, _ in rows)}
    if not exact:
        return None
    ranked = sorted(exact.items(), key=lambda kv: (max(r[2] in team_ids for r in kv[1]), max(r[0] for r in kv[1])))
    aid, rows = ranked[-1]
    last = max(rows)
    return aid, last[1], last[2]


def box_games(athlete_id, team_id, boxes):
    """The team's stored games, newest first, each with the player's line (or dnp / not listed)."""
    out = []
    for box in boxes:
        teams = box.get('teams') or {}
        if team_id not in teams:
            continue
        opp = next((t for t in teams if t != team_id), None)
        row = next((p for p in box.get('players') or [] if p['id'] == athlete_id), None)
        game = {'eventId': str(box['eventId']).replace('CBB-', ''), 'kickoff': trial_odds.stamp(parse_time(box['kickoff'])),
                'oppId': opp,
                'status': 'not listed' if row is None else 'dnp' if row.get('dnp') else 'played'}
        if row is not None and not row.get('dnp'):
            game.update({k: row['stats'][k] for k in ('min', 'pts', 'reb', 'ast', 'fg3m') if k in row.get('stats', {})})
        out.append(game)
    return sorted(out, key=lambda g: g['kickoff'], reverse=True)


def gamelog_games(log):
    """Played games from ESPN's athlete game log (every event category of the season it returns)."""
    names = log.get('names') or []
    events = log.get('events') or {}
    out = []
    for season in log.get('seasonTypes') or []:
        for category in season.get('categories') or []:
            if category.get('type') != 'event':
                continue
            for row in category.get('events') or []:
                event = events.get(str(row.get('eventId')))
                stats = row.get('stats') or []
                if not isinstance(event, dict) or len(stats) != len(names):
                    continue
                game = {'eventId': str(row['eventId']), 'kickoff': trial_odds.stamp(parse_time(event['gameDate'])),
                        'oppName': (event.get('opponent') or {}).get('displayName'),
                        'oppId': str((event.get('opponent') or {}).get('id') or '') or None, 'status': 'played'}
                for key, short in GAMELOG.items():
                    if key in names:
                        raw = str(stats[names.index(key)]).split('-')[0]
                        try:
                            game[short] = float(raw)
                        except ValueError:
                            pass
                out.append(game)
    return out


def merge(stored, live):
    by = {g['eventId']: g for g in stored}
    for g in live:
        if g['eventId'] not in by or by[g['eventId']]['status'] != 'played':
            by[g['eventId']] = g
    return sorted(by.values(), key=lambda g: g['kickoff'], reverse=True)


def stat_value(game, keys):
    if any(k not in game for k in keys):
        return None
    return sum(game[k] for k in keys)


def cleared(games, keys, line):
    values = [v for v in (stat_value(g, keys) for g in games) if v is not None]
    return {'n': len(values), 'over': sum(v > line for v in values), 'under': sum(v < line for v in values),
            'avg': round(statistics.mean(values), 1) if values else None,
            'median': statistics.median(values) if values else None}


def allowed(finals, boxes):
    """team id -> {'pts': per game, 'ptsRank', 'reb', 'rebRank', 'games'}; rank 1 allows the most."""
    pts, reb = {}, {}
    for rec in finals:
        h, a = str((rec.get('home') or {}).get('id')), str((rec.get('away') or {}).get('id'))
        pts.setdefault(h, []).append(rec['awayScore'])
        pts.setdefault(a, []).append(rec['homeScore'])
    for box in boxes:
        teams = list((box.get('teams') or {}))
        if len(teams) != 2:
            continue
        totals = {t: 0.0 for t in teams}
        for p in box.get('players') or []:
            if not p.get('dnp') and p.get('team') in totals:
                totals[p['team']] += p.get('stats', {}).get('reb', 0)
        for t in teams:
            other = teams[1] if t == teams[0] else teams[0]
            if totals[other]:
                reb.setdefault(t, []).append(totals[other])
    out = {}
    for name, table in (('pts', pts), ('reb', reb)):
        avgs = {t: statistics.mean(v) for t, v in table.items() if len(v) >= MIN_GAMES}
        order = sorted(avgs, key=lambda t: avgs[t], reverse=True)
        for rank, t in enumerate(order, 1):
            out.setdefault(t, {})[name] = round(avgs[t], 1)
            out[t][name + 'Rank'] = rank
            out[t][name + 'Games'] = len(table[t])
            out[t][name + 'Of'] = len(order)
    return out


def stored_lines(root, game, player):
    """market -> line -> {book: {side: odds}} from the latest stored trial quotes of this player in this game."""
    rows = trial_odds.read_rows(Path(root) / LEAGUE)
    out, meta = {}, None
    want = trial_picks.person(player)
    for key, row in trial_odds.latest_quotes(rows).items():
        if key[0] != game:
            continue
        meta = meta or row
        if row.get('player') and trial_picks.person(row['player']) == want and row.get('line') is not None:
            out.setdefault(row['market'], {}).setdefault(row['line'], {}).setdefault(row['book'], {})[row['side']] = row['odds']
    return out, meta


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def fmt(value):
    return '-' if value is None else f'{value:g}'


def check(root, now, player, game=None, market=None, line=None, opponent=None, count=10, offline=False,
          get=trial_picks.get_json, box_dir=BOX, finals_dir=FINALS, log=print):
    finals = [r for r in load_finals(finals_dir) if parse_time(r['kickoff']) < now]
    boxes = [b for b in load_boxes(box_dir) if parse_time(b['kickoff']) < now]
    names = schools(finals)
    lines, meta = stored_lines(root, game, player) if game else ({}, None)
    if game and meta is None:
        log(f'no stored cbb quotes for {game}; run trial_odds.py first')
    game_teams = [t for t in (team_for(meta['home'], names), team_for(meta['away'], names)) if t] if meta else []
    found = find_athlete(player, boxes, set(game_teams))
    if found is None:
        log(f'{player}: not in the stored ESPN college boxes')
        return 1
    athlete_id, shown, team_id = found
    games = box_games(athlete_id, team_id, boxes)
    if not offline:
        try:
            live = gamelog_games(get(f'{WEB}/athletes/{athlete_id}/gamelog'))
            games = merge(games, [g for g in live if parse_time(g['kickoff']) < now])
        except Exception as error:            # stored boxes still answer
            log(f'game log request failed ({type(error).__name__}); stored boxes only')
    played = [g for g in games if g['status'] == 'played']
    recent_team = games[:count]
    log(f"{shown} ({names.get(team_id, 'team ' + str(team_id))}), ESPN athlete {athlete_id}")
    log(f"played {sum(g['status'] == 'played' for g in recent_team)} of his team's last {len(recent_team)} games"
        + (f" (dnp {sum(g['status'] == 'dnp' for g in recent_team)})" if any(g['status'] == 'dnp' for g in recent_team) else ''))
    log(f"last {min(count, len(played))} games:  date   opponent                 min  pts  reb  ast  3pm")
    for g in played[:count]:
        opp = g.get('oppName') or names.get(str(g.get('oppId')), str(g.get('oppId')))
        log(f"  {eastern(parse_time(g['kickoff'])):%m-%d}  {opp[:24]:24} {fmt(g.get('min')):>4} {fmt(g.get('pts')):>4} "
            f"{fmt(g.get('reb')):>4} {fmt(g.get('ast')):>4} {fmt(g.get('fg3m')):>4}")
    mins = [g['min'] for g in played[:5] if 'min' in g]
    if mins:
        log(f'minutes, last {len(mins)}: {statistics.mean(mins):.1f} a game')
    if market and line is not None:
        lines.setdefault(market, {}).setdefault(line, {})
    report = {'athleteId': athlete_id, 'team': team_id, 'games': played[:count], 'lines': {}}
    for mkt in sorted(lines):
        keys = trial_picks.MARKETS[LEAGUE].get(mkt)
        if not keys:
            continue
        for ln in sorted(lines[mkt]):
            last, season = cleared(played[:count], keys, ln), cleared(played, keys, ln)
            report['lines'][(mkt, ln)] = {'last': last, 'season': season}
            prices = '  '.join(f"{b} " + '/'.join(f'{s} {o:+d}' for s, o in sorted(sides.items()))
                               for b, sides in sorted(lines[mkt][ln].items()))
            log(f"{LABELS.get(mkt, mkt)} {ln:g}: over in {last['over']} of {last['n']} (under {last['under']}), "
                f"avg {fmt(last['avg'])}, median {fmt(last['median'])}; season over {season['over']} of {season['n']}"
                + (f'  [{prices}]' if prices else ''))
    opp_id = None
    if game_teams and team_id in game_teams:
        opp_id = next((t for t in game_teams if t != team_id), None)
    elif opponent:
        opp_id = team_for(opponent, names)
    if opp_id:
        table = allowed(finals, boxes).get(opp_id, {})
        report['opponent'] = dict(table, id=opp_id)
        parts = []
        if 'pts' in table:
            parts.append(f"{table['pts']} points a game ({ordinal(table['ptsRank'])} most of {table['ptsOf']}, {table['ptsGames']} games)")
        if 'reb' in table:
            parts.append(f"{table['reb']} rebounds a game ({ordinal(table['rebRank'])} most of {table['rebOf']}, {table['rebGames']} stored boxes)")
        log(f"opponent {names.get(opp_id, opp_id)} allows " + ('; '.join(parts) if parts else 'too few stored games to say'))
        meetings = [g for g in played if str(g.get('oppId')) == str(opp_id)]
        for g in meetings[:3]:
            log(f"  vs them {eastern(parse_time(g['kickoff'])):%Y-%m-%d}: {fmt(g.get('pts'))} pts, {fmt(g.get('reb'))} reb, "
                f"{fmt(g.get('ast'))} ast in {fmt(g.get('min'))} min")
    elif game or opponent:
        log('opponent: could not match the team name to an ESPN school')
    return report


def main(root, now, args, get=trial_picks.get_json):
    if args.market and args.market not in trial_picks.MARKETS[LEAGUE]:
        print(f'{args.market} is not a cbb trial market')
        return 1
    result = check(root, now, args.player, game=args.game, market=args.market, line=args.line,
                   opponent=args.opponent, count=args.games, offline=args.offline, get=get)
    return 1 if result == 1 else 0
