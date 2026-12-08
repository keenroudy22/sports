"""The desk learning from its own record. Stdlib only.

Every run records what it considered (scripts/learning.py). This module closes the loop:

  grade    every recorded candidate, published or not, once its box score is stored: the result, and the
           closing line value (how far the market moved toward our side by kickoff). Runs every run.
  weekly   Tuesday morning, after Monday night is graded:
           - segments   each league and market (NFL totals, NFL receiving yards, ...) measured on what it
                        published since its last change. Losing to the close with confidence makes it pickier
                        one step; still losing at the cap adds a higher-bar performance caution. Beating the close, with the near misses
                        it refused beating it too, eases it one step back toward the written rule, never past.
           - props      the raw player chances calibrated against the graded record (every projected player
                        against the DraftKings line and the box score). A calibration ships only when it
                        predicts the later part of the record better than the raw chances do; then a prop must
                        also clear its price on the calibrated chance.
           - direction  the owner's bounded course corrections (scripts/direction.py, 2026-10-07): segment edge bars
                        and pauses, the winning-segment ranking, the weekend card ceiling, shorter fun tickets, the
                        stricter Climb pool and the Prep List thresholds. They only tighten, pause, shift weight or
                        restore, never below the Oct 7 baseline, and the owner can veto each one.
           - gates, judge, researcher, posts, the number: measured and reported; the researcher is told which
             sites keep checking out and which do not, and the post's reason ranking leans toward the kinds
             of reasons people engage with, within bounds, once engagement numbers exist.
           Everything it changes goes into data/learning/policy.json with its evidence, and the week's
           findings into data/learning/REPORT.md.

  python scripts/learn.py grade            grade what can be graded
  python scripts/learn.py backfill         put the season's published picks on the record, once
  python scripts/learn.py weekly [--dry]   the weekly step (--dry: report only, change nothing)
"""
import argparse
import copy
import json
import re
import math
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boxscores
import features
import learning
import pricing
import scoreboard
import market_review

ROOT = Path(__file__).resolve().parents[1]
MIN_N = 30            # published, graded plays a segment needs before learning moves it
NEAR_MIN = 20         # near misses needed before a segment eases back
CAL_MIN = 300         # graded prop projections before a calibration may ship
DOMAIN_MIN = 5        # researched facts from a site before it is preferred or avoided
ENGAGE_MIN = 8        # posts with numbers per reason kind before its weight moves
THRESHOLD_RULES = {'straight_value', 'lean_edge', 'prop_raw_edge', 'prop_calibrated_value', 'learned_pause', 'bar-4'}


# ------------------------------------------------------------------ the store's view of finished games

def store_games():
    records = features.load()
    return {scoreboard.game_id(g): g for g in records}


def close_for(row, game, captures):
    """The closing number for the candidate's own market and side, from the store; None when unknown."""
    if row.get('athleteId'):
        capture = captures.get(game and scoreboard.game_id(game))
        if not capture:
            return None
        main = (capture[1].get(str(row['athleteId'])) or {}).get(row.get('market'))
        return main[0] if main else None
    lines = features.market_lines(game or {})
    if row.get('marketType') == 'spread':
        home = lines.get('closeSpread')
        if home is None:
            return None
        return home if row.get('direction') == 'home' else -home
    return lines.get('closeTotal')


def grade_row(row, games, captures):
    """{result, value, close, clv} for a recorded candidate whose game is in the store; None when it cannot be."""
    import run
    game = games.get((row.get('gameIds') or [None])[0])
    if not game or row.get('legs'):
        return None
    if row.get('athleteId'):
        graded = run.grade_prop(row, game)
        market = 'prop'
    else:
        graded = run.grade_game_pick(row, game)
        market = row.get('marketType') or 'total'
    if not graded:
        return None
    result, _, value = graded
    close = close_for(row, game, captures)
    return {'result': result, 'value': value, 'close': close,
            'clv': learning.clv('spread' if market == 'spread' else 'total', row.get('direction'), row.get('line'), close)}


def grade_pending(now=None, root=learning.STORE, games=None, captures=None):
    """Grade every recorded candidate not graded yet whose game is final in the store. Returns the count."""
    now = now or learning.now_utc()
    seasons = sorted({int(p.stem.split('-')[1]) for p in Path(root).glob('candidates-*.jsonl')})
    pending = {}
    for season in seasons:
        done = {g['id'] for g in learning.read('graded', season, root)}
        for row in learning.read('candidates', season, root):
            if row['id'] not in done and row['id'] not in pending.get(season, {}):
                pending.setdefault(season, {})[row['id']] = row
    if not any(pending.values()):
        return 0
    games = games if games is not None else store_games()
    captures = captures if captures is not None else scoreboard.captured_lines(games)
    total = 0
    for season, rows in pending.items():
        out = []
        for key, row in rows.items():
            graded = grade_row(row, games, captures)
            if graded:
                out.append(dict(graded, id=key, gradedAt=learning.stamp(now)))
        total += learning.append('graded', season, out, root)
    return total


# ------------------------------------------------------------------ the joined record

def joined(root=learning.STORE):
    """One row per candidate: its numbers, its final decision (published if it ever was), every rule it
    failed, and its grade when it has one."""
    out = {}
    for path in sorted(Path(root).glob('candidates-*.jsonl')):
        season = int(path.stem.split('-')[1])
        grades = {g['id']: g for g in learning.read('graded', season, root)}
        for row in learning.read('candidates', season, root):
            seen = out.get(row['id'])
            if seen and seen['decision'] == 'published':
                continue
            merged = dict(row, **{k: v for k, v in (grades.get(row['id']) or {}).items() if k != 'id'})
            if seen and row['decision'] != 'published':
                merged['rules'] = sorted(set(seen.get('rules') or []) | set(row.get('rules') or []))
            out[row['id']] = merged
    return list(out.values())


def distinct(rows):
    """One learning row per segment, game, side and athlete.

    A published decision wins. Otherwise the earliest observation wins. This
    only fixes learning denominators; it never changes the public record.
    """
    chosen = {}
    for row in rows:
        games = tuple(row.get('gameIds') or ())
        key = (row.get('segment'), games[0] if games else row.get('id'),
               row.get('direction') or row.get('side'), row.get('athleteId'))
        old = chosen.get(key)
        if old is None:
            chosen[key] = row
            continue
        rank = (0 if row.get('decision') == 'published' else 1, row.get('decidedAt') or '')
        old_rank = (0 if old.get('decision') == 'published' else 1, old.get('decidedAt') or '')
        if rank < old_rank:
            chosen[key] = row
    return list(chosen.values())


def shadow_window(policy, rows):
    """Filter each segment's observation window before shadow deduplication."""
    return [row for row in rows if (row.get('decidedAt') or '') >= since(policy, row.get('segment'))]


def record_of(rows):
    counts = {'win': 0, 'loss': 0, 'push': 0}
    units = 0.0
    for row in rows:
        result, odds = row.get('result'), row.get('odds')
        if result in counts:
            counts[result] += 1
        if result == 'win' and isinstance(odds, (int, float)):
            units += pricing.payout(int(odds))
        elif result == 'loss':
            units -= 1
    return {**counts, 'units': round(units, 2)}


def summary(rows):
    graded = [r for r in rows if r.get('result')]
    return {'graded': len(graded), 'record': record_of(graded), 'clv': learning.interval([r.get('clv') for r in graded])}


# ------------------------------------------------------------------ segments

def knob_for(segment):
    return ('prop.minEdge', 'minEdge') if '/prop:' in segment else ('lean.minEdge', 'minEdge')


def since(policy, segment):
    return ((policy.get('segments') or {}).get(segment) or {}).get('since') or ''


def learn_segments(policy, rows, now, dry=False, apply_r0=False):
    """One step at most per segment per week, each judged only on what happened since its last change.

    R0 remains an observation unless a caller explicitly applies it after owner approval. When that day comes,
    deduplication happens inside each segment's post-change window so an older held row cannot erase newer evidence.
    """
    findings, changes = [], []
    by_segment = defaultdict(list)
    for row in rows:
        if row.get('segment') and not row['segment'].endswith('/parlay'):
            by_segment[row['segment']].append(row)
    for segment, seg_rows in sorted(by_segment.items()):
        start = since(policy, segment)
        fresh = [r for r in seg_rows if (r.get('decidedAt') or '') >= start and r.get('result')]
        if apply_r0:
            fresh = distinct(fresh)
        published = [r for r in fresh if r['decision'] == 'published']
        near = [r for r in fresh if r['decision'] == 'refused' and r.get('rules') and set(r['rules']) <= THRESHOLD_RULES]
        pub, miss = summary(published), summary(near)
        finding = {'segment': segment, 'since': start or None, 'published': pub, 'nearMisses': miss,
                   'minEdge': learning.threshold(policy, knob_for(segment)[0], segment), 'paused': learning.paused(policy, segment)}
        findings.append(finding)
        if dry:
            continue
        knob, field = knob_for(segment)
        clv, near_clv = pub['clv'], miss['clv']
        evidence = {'published': pub, 'nearMisses': miss}
        change = None
        if learning.paused(policy, segment):
            if near_clv and near_clv['n'] >= MIN_N and near_clv['low'] > 0:
                change = learning.set_paused(policy, segment, False, 'near misses under the higher bar beat the close', evidence, now)
        elif clv and clv['n'] >= MIN_N and clv['high'] < 0:
            change = learning.move(policy, segment, field, knob, +1, 'its plays lost to the closing line', evidence, now)
            if change is None:
                change = learning.set_paused(policy, segment, True, 'still losing to the close at the strictest setting; apply the higher bar', evidence, now)
        elif (clv and clv['n'] >= MIN_N and clv['low'] > 0 and near_clv and near_clv['n'] >= NEAR_MIN and near_clv['mean'] > 0):
            change = learning.move(policy, segment, field, knob, -1, 'its plays and its near misses beat the closing line', evidence, now)
        if change:
            changes.append(change)
    return findings, changes


# ------------------------------------------------------------------ prop calibration

def prop_rows(games, snapshots, captures):
    """Every projected player against the last DraftKings line before kickoff and the box score: the raw
    chance of the side our number favoured, and whether it came in (pushes left out)."""
    rows = []
    for gid, snapshot in snapshots.items():
        game, capture = games.get(gid), captures.get(gid)
        if not game or not capture:
            continue
        box = {p['id']: p for p in game.get('players') or []}
        for side in ('home', 'away'):
            for player in (snapshot['players'].get(side) or {}).get('players', []):
                lines = capture[1].get(player['id'], {})
                for stat, market in scoreboard.PROP_STATS.items():
                    if stat not in player or market not in lines or player['id'] not in box:
                        continue
                    mean, low, high = player[stat][:3]
                    sd = (high - mean) / pricing.Z80
                    line = lines[market][0]
                    actual = scoreboard.settle_value(box[player['id']], market)
                    if sd <= 0 or actual is None or not isinstance(line, (int, float)) or actual == line:
                        continue
                    over, _, under = pricing.chances(mean, sd, line)
                    if over + under <= 0:
                        continue
                    favours_over = over >= under
                    raw = (over if favours_over else under) / (over + under)
                    rows.append({'league': game['league'], 'market': market, 'kickoff': game['kickoff'], 'raw': raw,
                                 'won': (actual > line) if favours_over else (actual < line)})
    return sorted(rows, key=lambda r: r['kickoff'])


def loglik(rows, k):
    total = 0.0
    for row in rows:
        p = min(max(pricing.neutral_chance(row['raw'], k), 1e-4), 1 - 1e-4)
        total += math.log(p if row['won'] else 1 - p)
    return total


def fit_k(rows):
    return max((i / 100 for i in range(0, 101)), key=lambda k: loglik(rows, k))


def learn_calibration(policy, rows, now, dry=False):
    """Fit k on the earlier part of the record, test it on the later part against the raw chances and against
    the calibration in use. Keep whole kickoff dates together and ship only the coefficient actually tested."""
    findings, changes = [], []
    for league in sorted({r['league'] for r in rows}):
        group = [r for r in rows if r['league'] == league]
        train, test = market_review.split_dates(group)
        key = f'{league}/prop'
        current = ((policy.get('calibration') or {}).get(key) or {}).get('k')
        finding = {'segment': key, 'n': len(group), 'current': current}
        if len(group) < CAL_MIN or len({r['kickoff'][:10] for r in train}) < 4 or len({r['kickoff'][:10] for r in test}) < 2:
            finding['note'] = f'{len(group)} graded projections; a calibration needs {CAL_MIN}, four earlier dates and two later dates'
            findings.append(finding)
            continue
        k_train = fit_k(train)
        held = {'k': round(loglik(test, k_train), 2), 'raw': round(loglik(test, 1.0), 2)}
        if current is not None:
            held['current'] = round(loglik(test, current), 2)
        k_all = fit_k(group)
        hits = sum(r['won'] for r in group)
        finding.update(kTrain=k_train, kAll=k_all, heldOut=held, trainN=len(train), testN=len(test),
                       trainThrough=max(r['kickoff'] for r in train), testFrom=min(r['kickoff'] for r in test),
                       hitRate=round(hits / len(group), 3),
                       meanRaw=round(sum(r['raw'] for r in group) / len(group), 3))
        findings.append(finding)
        better = held['k'] > held['raw'] and (current is None or held['k'] > held['current'])
        if dry or not better or k_train == current:
            continue
        policy.setdefault('calibration', {})[key] = {'k': k_train, 'n': len(group), 'trainN': len(train), 'testN': len(test),
                                                     'at': learning.stamp(now), 'heldOut': held}
        change = {'at': learning.stamp(now), 'segment': key, 'knob': 'calibration', 'from': current, 'to': k_train,
                  'why': 'calibrated chances predicted the later record better than the raw ones', 'evidence': finding}
        policy['history'].append(change)
        changes.append(change)
    return findings, changes


# ------------------------------------------------------------------ the rest of the kitchen

# C4 briefly wrote the public display label into candidate identity. These
# append-only rows remain evidence, but the two jurisdiction refusals were
# caused by that regression and must not teach a rule that ESPN BET was illegal.
RULE_STATS_EXCLUDED_IDS = {
    'CFB-2026-W6-uga-ala-over-52-5-thescore-bet',
    'CFB-2026-W6-haw-asu-over-49-5-thescore-bet',
}

def by_rule(rows):
    """Every rule that refused something, and how what it refused did."""
    groups = defaultdict(list)
    for row in rows:
        if row.get('id') in RULE_STATS_EXCLUDED_IDS:
            continue
        if row['decision'] in ('refused', 'held'):
            for rule in row.get('rules') or [row['decision']]:
                groups[rule].append(row)
    return {rule: summary(group) for rule, group in sorted(groups.items())}


def judge_findings(rows):
    held = [r for r in rows if r['decision'] == 'held']
    kinds = defaultdict(list)
    for row in held:
        reason = str(row.get('reason') or '')
        kinds['argues against' if 'argues against' in reason else 'unsure' if 'unsure' in reason else 'rule of thumb'].append(row)
    return {'published': summary([r for r in rows if r['decision'] == 'published']),
            **{kind: summary(group) for kind, group in sorted(kinds.items())}}


def learn_domains(policy, rows, now, dry=False):
    counts = defaultdict(lambda: [0, 0])
    for row in rows:
        for fact in row.get('research') or []:
            if fact.get('domain'):
                counts[fact['domain']][0] += 1
                counts[fact['domain']][1] += bool(fact.get('verified'))
    table = {d: {'facts': n, 'verified': v, 'rate': round(v / n, 2)} for d, (n, v) in sorted(counts.items())}
    prefer = sorted((d for d, t in table.items() if t['facts'] >= DOMAIN_MIN and t['rate'] >= 0.8), key=lambda d: -table[d]['facts'])[:8]
    avoid = sorted(d for d, t in table.items() if t['facts'] >= DOMAIN_MIN and t['rate'] < 0.3)
    changes = []
    old = policy.get('researcher') or {}
    if not dry and (prefer != old.get('preferDomains') or avoid != old.get('avoidDomains')) and (prefer or avoid):
        policy['researcher'] = {'preferDomains': prefer, 'avoidDomains': avoid}
        change = {'at': learning.stamp(now), 'segment': 'researcher', 'knob': 'domains', 'from': old, 'to': policy['researcher'],
                  'why': 'which sites the researcher cites keep checking out', 'evidence': table}
        policy['history'].append(change)
        changes.append(change)
    return table, changes


def engagement(entry):
    metrics = entry.get('metrics') or {}
    views = metrics.get('impressions') or metrics.get('views') or 0
    likes = metrics.get('reactions') if metrics.get('reactions') is not None else (metrics.get('likes') or 0)
    replies = metrics.get('comments') or 0
    public_text = ' '.join(str(value or '') for value in
                           (entry.get('text'), entry.get('caption'), (entry.get('discord') or {}).get('text')))
    if '@playbook' in public_text.lower() and replies:
        replies -= 1
    if entry.get('slipReply') and replies:
        replies -= 1                    # our own betslip link under the play
    acts = likes + replies + sum(metrics.get(k) or 0 for k in ('reposts', 'quotes', 'clicks'))
    return (1000.0 * acts / views) if views else None


def engagement_scorecard(log_book, now=None):
    """Minimal settled scorecard using the owner's public engagement formula.

    Buffer names likes ``reactions``.  The retired @Playbook mention generated one automated reply, so that one
    comment is removed before counting human replies.  Missing-view rows are not silently treated as zero.
    """
    from statistics import median
    now = now or datetime.now(timezone.utc)
    rows = []
    for entry in log_book.get('posts', []):
        metrics = entry.get('metrics') or {}
        views = metrics.get('impressions') or metrics.get('views') or 0
        rate = engagement(entry)
        if not views or rate is None:
            continue
        rows.append({'kind': str(entry.get('kind') or 'unknown').removeprefix('buffer:'),
                     'reasonKind': entry.get('reasonKind') or 'unknown',
                     'sentAt': entry.get('sentAt'),
                     'theme': entry.get('cardTheme') or ('none' if entry.get('card') is False else 'legacy'),
                     'views': views, 'interactions': round(rate * views / 1000.0)})

    def summary(items):
        views = sum(row['views'] for row in items)
        interactions = sum(row['interactions'] for row in items)
        return {'posts': len(items), 'impressions': views, 'interactions': interactions,
                'medianViews': median([row['views'] for row in items]) if items else None,
                'perThousand': round(1000.0 * interactions / views, 2) if views else None,
                'smallSample': len(items) < ENGAGE_MIN}

    by_kind = {kind: summary([row for row in rows if row['kind'] == kind]) for kind in sorted({r['kind'] for r in rows})}
    by_theme = [{'category': kind, 'theme': theme,
                 **summary([row for row in rows if (row['kind'], row['theme']) == (kind, theme)])}
                for kind, theme in sorted({(r['kind'], r['theme']) for r in rows})]
    def past(value, days=None):
        try:
            age = now - datetime.fromisoformat(str(value).replace('Z', '+00:00'))
            return age.total_seconds() >= 0 and (days is None or age < timedelta(days=days))
        except (ValueError, TypeError):
            return False
    sent = [e for e in log_book.get('posts', []) if past(e.get('sentAt'), 30)]
    measured = sum(bool(e.get('metrics')) for e in sent)
    recent = [r for r in rows if past(r['sentAt'], 30)]
    clocks = [e['metricsAt'] for e in log_book.get('posts', [])
              if e.get('metrics') and past(e.get('metricsAt'))]
    latest = max(clocks, key=lambda t: datetime.fromisoformat(t.replace('Z', '+00:00')), default=None)
    return {'generatedAt': now.isoformat(),
            'formula': '(likes + reposts + quotes + human replies + clicks) per 1,000 impressions',
            'measuredPosts': len(rows), 'overall': summary(rows), 'byKind': by_kind, 'byTheme': by_theme,
            'coverage': {'confirmedLast30Days': len(sent), 'measuredLast30Days': measured,
                         'unmeasuredLast30Days': len(sent)-measured, 'latestMetricsAt': latest,
                         'metricsStale': latest is None or not past(latest, 8)},
            'last30Days': summary(recent),
            'last30ByKind': {kind: summary([r for r in recent if r['kind'] == kind])
                             for kind in sorted({r['kind'] for r in recent})},
            'byReasonKind': {kind: summary([r for r in rows if r['reasonKind'] == kind])
                             for kind in sorted({r['reasonKind'] for r in rows})}}


MATCHUP_COVERAGE = {
    'NFL/CFB': 'player defense-vs-position and opponent-quality splits are active',
    'NBA/CBB': 'team projections are active; player defense-vs-position is not live yet',
    'EPL/MLS': 'team-level score and market shadows only',
    'MLB': 'scores and market collection only; no batter-vs-pitcher lean yet',
    'NHL': 'scores and market collection only; no skater/goalie lean yet',
}


def matchup_scorecard(rows):
    """How graded, matchup-supported leans performed, without double-counting captures.

    The reason saved with a candidate is the auditable source of the defense rank and
    position.  This is reporting only: it changes no probability, gate or record.
    """
    groups = defaultdict(list)
    for row in distinct(rows):
        if row.get('result') not in ('win', 'loss', 'push'):
            continue
        reason = next((item for item in (row.get('reasons') or row.get('planReasons') or [])
                       if item.get('type') == 'matchup' and item.get('direction') == 'for'
                       and isinstance(item.get('number'), dict)), None)
        number = (reason or {}).get('number') or {}
        rank, teams = number.get('rank'), number.get('teams')
        if not isinstance(rank, int) or not isinstance(teams, int) or teams < 2:
            continue
        text = str(reason.get('text') or '')
        match = re.search(r'\bto ([A-Z]{1,3})s?\b', text)
        position = match.group(1) if match else 'players'
        tier = 'top 10 defense' if rank <= 10 else ('top-half defense' if rank <= teams / 2 else 'bottom-half defense')
        market = row.get('market') or row.get('marketType') or 'market'
        key = (row.get('league') or 'unknown', position, market, row.get('direction') or 'side', tier)
        groups[key].append(row)
    results = []
    for (league, position, market, direction, tier), values in sorted(groups.items()):
        results.append({'league': league, 'position': position, 'market': market,
                        'direction': direction, 'defenseTier': tier, **summary(values)})
    results.sort(key=lambda row: (-row['graded'], -row['record']['units'], row['league'], row['position']))
    return {'coverage': dict(MATCHUP_COVERAGE), 'groups': results,
            'graded': sum(row['graded'] for row in results)}


def ticket_scorecard(first, latest, log_book):
    """Settled, actually released multi-leg tickets by lane and construction.

    Older tickets do not always store units or structured legs.  Keep those in
    the W-L count, but never invent units or call them alternate tickets.
    """
    import receipts
    released = receipts.released_first(first, log_book)
    groups = defaultdict(list)
    for key, original in released.items():
        if not original.get('posted'):
            continue
        pick = dict(original, **(latest.get(key) or {}))
        if pick.get('result') not in ('win', 'loss', 'push', 'void') or not pick.get('legs'):
            continue
        legs = pick.get('legs') or []
        structured = [leg for leg in legs if isinstance(leg, dict)]
        flags = [leg.get('alternate') for leg in structured if isinstance(leg.get('alternate'), bool)]
        construction = ('all alternates' if flags and all(flags) and len(flags) == len(legs)
                        else 'mixed alternates' if any(flags)
                        else 'main lines' if flags and not any(flags) and len(flags) == len(legs)
                        else 'unclassified')
        lane = {'ladder': 'Climb', 'easyProps': 'Appetizer'}.get(pick.get('parlayType'), 'Fun ticket')
        groups[(lane, construction, len(legs))].append(pick)
    results = []
    for (lane, construction, legs), values in groups.items():
        counts = {name: sum(row.get('result') == name for row in values) for name in ('win', 'loss', 'push', 'void')}
        known = [float(row['units']) for row in values if isinstance(row.get('units'), (int, float))]
        results.append({'lane': lane, 'construction': construction, 'legs': legs, 'graded': len(values),
                        'record': counts, 'units': round(sum(known), 2), 'unitsKnown': len(known)})
    results.sort(key=lambda row: (-row['graded'], row['lane'], row['construction'], row['legs']))
    return {'groups': results, 'graded': sum(row['graded'] for row in results)}


def learn_reasons(policy, log_book, now, dry=False):
    """Engagement per thousand views by the kind of reason a play post gave; weights move within 0.8 to 1.25."""
    groups = defaultdict(list)
    for entry in log_book.get('posts', []):
        rate = engagement(entry)
        if entry.get('kind') == 'buffer:play' and rate is not None:
            groups[entry.get('reasonKind') or 'none'].append(rate)
    table = {kind: {'posts': len(v), 'perThousand': round(sum(v) / len(v), 2)} for kind, v in sorted(groups.items())}
    everything = [x for v in groups.values() for x in v]
    changes = []
    if dry or len(everything) < 2 * ENGAGE_MIN:
        return table, changes
    overall = sum(everything) / len(everything)
    weights = dict(policy.get('reasonWeights') or {})
    for kind, values in groups.items():
        if kind not in learning.REASON_KINDS or len(values) < ENGAGE_MIN or overall <= 0:
            continue
        ratio = (sum(values) / len(values)) / overall
        target = round(min(max(weights.get(kind, 1.0) * (1 + 0.5 * (ratio - 1)), 0.8), 1.25), 2)
        if abs(target - weights.get(kind, 1.0)) >= 0.02:
            changes.append({'at': learning.stamp(now), 'segment': 'posts', 'knob': f'reasonWeights.{kind}',
                            'from': weights.get(kind, 1.0), 'to': target, 'why': 'engagement per thousand views by reason kind',
                            'evidence': table})
            weights[kind] = target
    if changes:
        policy['reasonWeights'] = weights
        policy['history'].extend(changes)
    return table, changes


EASTERN = ZoneInfo('America/New_York')
HOURS = ((0, 9, 'before 9 AM'), (9, 11, '9 to 11 AM'), (11, 14, '11 AM to 2 PM'), (14, 18, '2 to 6 PM'), (18, 24, 'after 6 PM'))


def post_times(log_book):
    """Engagement per thousand views by the kind of post (play, receipt, menu, book, cashed) and by the Eastern hour it
    went out. A report for the owner, not a knob: after a couple of weeks it says which posts and which times work."""
    kinds, hours = defaultdict(list), defaultdict(list)
    for entry in log_book.get('posts', []):
        rate = engagement(entry)
        sent = entry.get('sentAt') or entry.get('dueAt')
        if rate is None or not str(entry.get('kind') or '').startswith('buffer:') or not sent:
            continue
        kinds[entry['kind'].split(':', 1)[1]].append(rate)
        hour = datetime.fromisoformat(str(sent).replace('Z', '+00:00')).astimezone(EASTERN).hour
        hours[next(name for low, high, name in HOURS if low <= hour < high)].append(rate)
    table = lambda groups: {k: {'posts': len(v), 'perThousand': round(sum(v) / len(v), 2)} for k, v in groups.items()}
    order = [name for _, _, name in HOURS]
    return {'byKind': dict(sorted(table(kinds).items())), 'byHour': dict(sorted(table(hours).items(), key=lambda kv: order.index(kv[0])))}


def post_themes(log_book):
    """Settled engagement by post category and recorded image theme; text-only rows are excluded."""
    groups = defaultdict(list)
    for entry in log_book.get('posts', []):
        rate = engagement(entry)
        if rate is None or not str(entry.get('kind') or '').startswith('buffer:'):
            continue
        kind = entry['kind'].split(':', 1)[1]
        if entry.get('cardTheme') == 'none' or entry.get('card') is False:
            continue
        theme = entry.get('cardTheme') if entry.get('cardTheme') in ('legacy', 'felt') else 'legacy'
        groups[(kind, theme)].append(rate)
    return [{'category': kind, 'theme': theme, 'posts': len(values),
             'perThousand': round(sum(values) / len(values), 2),
             'smallSample': len(values) < ENGAGE_MIN}
            for (kind, theme), values in sorted(groups.items())]


def shadow_step(now=None, root=learning.STORE, policy=None, games=None, captures=None):
    """Append one silent daily R0-R7 snapshot when its policy flags are on."""
    import results_shadows
    now = now or learning.now_utc()
    policy = policy or learning.load_policy(Path(root) / 'policy.json')
    if not any((policy.get('shadows') or {}).values()):
        return 0
    raw = shadow_window(policy, joined(root))
    unique = distinct(raw)
    games = games if games is not None else store_games()
    captures = captures if captures is not None else {**scoreboard.feed_lines(games), **scoreboard.captured_lines(games)}
    _, snapshots = scoreboard.v2_rows(games)
    props = prop_rows(games, snapshots, captures)
    return results_shadows.append(results_shadows.snapshots(policy, raw, unique, props, now), now, root)


def model_findings():
    board = json.loads((ROOT / 'site' / 'data' / 'scoreboard.json').read_text(encoding='utf-8')) if (ROOT / 'site' / 'data' / 'scoreboard.json').exists() else {}
    out = {}
    for row in board.get('live') or []:
        s = row.get('summary') or {}
        out[f"{row.get('league')} {row.get('model')}"] = {'games': s.get('games'), 'ourTotalMiss': s.get('totalMiss'),
                                                          'closeTotalMiss': s.get('closeTotalMiss'), 'closerTotal': s.get('closerTotal')}
    return out


# ------------------------------------------------------------------ the week

def official_record(now):
    """(first, latest) publications from research/ as of now, for the direction rules' fun-ticket and Climb windows."""
    try:
        import gates
        ctx = gates.Stores().as_of(now)
        import ladder
        return ladder.with_nba(ctx)
    except Exception:
        return {}, {}


def learn_direction(policy, rows, now, games, props, record=None, dry=False):
    """The direction rules' weekly step: (report section, applied changes, error). Never touches the record, and
    never aborts the weekly step: the moves are worked out on a copy of the policy and only a step that finishes
    is kept, so a failure leaves the policy as it was and every other learning change is still saved."""
    try:
        import direction
        import two_way
        trial = copy.deepcopy(policy)
        first, latest = record if record is not None else official_record(now)
        evidence = direction.evidence(rows, first, latest, list((games or {}).values()), props, policy=trial, now=now)
        moves = direction.evaluate(trial, evidence, now)
        actionable = [move for move in moves if not move.get('reportOnly')]
        applied = []
        pending = ((trial.setdefault('twoWay', {})).setdefault('directionPending', {}))
        this_week = two_way.week_key(now)
        previous = two_way.previous_week(this_week)
        active = {move['key']: move for move in actionable}
        if not dry:
            for key in list(pending):
                if key not in active:
                    del pending[key]
            confirmed = []
            for move in actionable:
                signature = json.dumps({'to': move.get('to'), 'rule': move.get('rule')}, sort_keys=True)
                old = pending.get(move['key']) or {}
                if old.get('week') == previous and old.get('signature') == signature:
                    confirmed.append(move)
                    pending.pop(move['key'], None)
                elif old.get('week') != this_week or old.get('signature') != signature:
                    pending[move['key']] = {'week': this_week, 'signature': signature,
                                             'sentence': move.get('sentence') or move.get('why')}
            applied = direction.apply(trial, confirmed, now)
        section = {'moves': moves, 'applied': applied, 'ping': direction.ping(applied),
                   'standing': direction.standing(trial, now), 'pending': copy.deepcopy(pending), 'dry': bool(dry)}
    except Exception as error:          # reported in the report, REPORT.md and the run status; learning goes on
        return None, [], type(error).__name__
    if not dry:
        policy['direction'] = trial.get('direction', {})
        policy['twoWay'] = trial.get('twoWay', {})
        policy['history'] = trial.get('history', [])
    return section, applied, None


def changes_on_day(history, now):
    """Report saved moves from this Eastern day without applying or pinging them again."""
    zone = ZoneInfo('America/New_York')
    day = now.astimezone(zone).date()
    out = []
    for row in history:
        try:
            at = datetime.fromisoformat(str(row.get('at')).replace('Z', '+00:00'))
            if at.tzinfo and at <= now and at.astimezone(zone).date() == day and row not in out:
                out.append(copy.deepcopy(row))
        except (TypeError, ValueError):
            continue
    return out


def weekly(now=None, dry=False, root=learning.STORE, policy_path=None, log_book=None, games=None, record=None):
    now = now or learning.now_utc()
    policy_path = policy_path or Path(root) / 'policy.json'
    policy = learning.load_policy(policy_path)
    games = games if games is not None else store_games()
    # DraftKings' NFL lines from ESPN's feed, and college lines from the priced feed (learning calibrates each league apart).
    captures = {**scoreboard.feed_lines(games), **scoreboard.captured_lines(games)}
    grade_pending(now, root, games, captures)
    rows = joined(root)
    if log_book is None:
        import x_post
        log_book = x_post.load_log()
    changes = []
    import climb_validation
    climb_validation_report = climb_validation.refresh(policy, now, root=Path(root).parent.parent, store=root, dry=dry)
    # Autopilot supersedes the old one-week segment mover. Keep its table for the report,
    # but two_way.step is the only segment/trust/gap/pause writer now.
    segments, _ = learn_segments(policy, rows, now, True, apply_r0=True)
    _, snapshots = scoreboard.v2_rows(games)
    historical_props = prop_rows(games, snapshots, captures)
    calibration, moved = learn_calibration(policy, historical_props, now, dry)
    changes += moved
    domains, moved = learn_domains(policy, rows, now, dry)
    changes += moved
    # Engagement is still measured here. Bet-reason weights move only from graded ROI
    # through the two-week-confirmed Autopilot layer below.
    reasons, _ = learn_reasons(policy, log_book, now, True)
    direction_report, moved, direction_error = learn_direction(policy, rows, now, games, historical_props, record, dry)
    changes += moved
    import two_way
    research_grades = []
    for path in sorted(Path(root).glob('research-graded-*.jsonl')):
        try:
            research_grades += [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
        except (OSError, ValueError):
            continue
    two_way_signals, two_way_applied = two_way.step(
        policy, rows, now, dry, log_book=log_book, research_grades=research_grades)
    changes += two_way_applied
    import results_shadows
    shadow_raw = shadow_window(policy, rows)
    shadow_rows = []
    shadow_error = None
    try:
        shadow_rows = results_shadows.snapshots(policy, shadow_raw, distinct(shadow_raw), historical_props, now)
    except Exception as error:
        shadow_error = type(error).__name__
    first_picks, latest_picks = record if record is not None else official_record(now)
    import ladder
    climb = ladder.state(first_picks, latest_picks)
    week_start = (now.astimezone(ZoneInfo('America/New_York')).date() - timedelta(days=7)).isoformat()
    week_rows = [row for row in rows if row.get('decision') == 'published' and row.get('result')
                 and str(row.get('gradedAt') or row.get('decidedAt') or '')[:10] >= week_start]
    week_lanes = {segment: summary([row for row in week_rows if row.get('segment') == segment])
                  for segment in sorted({row.get('segment') for row in week_rows if row.get('segment')})}
    report = {'at': learning.stamp(now), 'candidates': len(rows), 'distinctCandidates': len(distinct(rows)),
              'graded': sum(1 for r in rows if r.get('result')),
              'segments': segments, 'climbValidation': climb_validation_report,
              'calibration': calibration, 'gates': by_rule(rows), 'judge': judge_findings(rows),
              'researcher': domains, 'posts': reasons, 'postTimes': post_times(log_book),
              'cardThemes': post_themes(log_book), 'engagementScorecard': engagement_scorecard(log_book, now=now),
              'matchups': matchup_scorecard(rows),
              'tickets': ticket_scorecard(first_picks, latest_picks, log_book),
              'model': model_findings(), 'changes': changes,
              'changesToday': changes_on_day(policy.get('history') or [], now),
              'marketReview': market_review.audit(historical_props), 'resultsShadows': shadow_rows,
              'direction': direction_report, 'weekLanes': week_lanes,
              'climb': {'run': climb.get('run'), 'step': climb.get('step'), 'stake': climb.get('stake'),
                        'banked': climb.get('saved'), 'open': (climb.get('open') or {}).get('id')}}
    report['twoWay'] = {'signals': two_way_signals, 'applied': two_way_applied,
                        'pending': copy.deepcopy((policy.get('twoWay') or {}).get('pending') or {}),
                        'disabled': __import__('os').environ.get('KEENROUDY_TWO_WAY_LEARNING', '1') == '0'}
    if shadow_error:
        report['resultsShadowError'] = shadow_error
    if direction_error:
        report['directionError'] = direction_error
    if not dry:
        learning.save_policy(policy, policy_path)
        try:
            results_shadows.append(shadow_rows, now, root)
        except Exception as error:
            report['resultsShadowError'] = type(error).__name__
        boxscores.write_json(Path(root) / 'report.json', report)
        (Path(root) / 'REPORT.md').write_text(markdown(report), encoding='utf-8')
        (Path(root) / 'OWNER-NOTE.md').write_text(owner_note(report, now), encoding='utf-8')
    return report


def owner_note(report, now):
    """The deterministic Tuesday phone note: ten short, auditable lines."""
    score = report.get('engagementScorecard') or {}
    overall = score.get('overall') or {}
    direction_ = report.get('direction') or {}
    two = report.get('twoWay') or {}
    applied = list(report.get('changesToday') or direction_.get('applied') or [])
    for change in two.get('applied') or []:
        if change not in applied:
            applied.append(change)
    pending = {**(direction_.get('pending') or {}), **(two.get('pending') or {})}
    segments = report.get('segments') or []
    changed = '; '.join(str(row.get('why') or row.get('sentence') or row.get('key')) for row in applied[:3])
    if not changed and direction_.get('ping'):
        changed = str(direction_['ping']).splitlines()[0]
    if not changed:
        changed = f'held; {len(pending)} signal(s) need a second Tuesday'
    ranked = sorted((score.get('byKind') or {}).items(),
                    key=lambda item: (-(item[1].get('perThousand') or 0), item[0]))
    top = ', '.join(f"{name} {row.get('perThousand')}" for name, row in ranked[:3]) or 'metrics not yet available'
    bottom = f"{ranked[-1][0]} {ranked[-1][1].get('perThousand')}" if ranked else 'unknown'
    timed = sorted(((report.get('postTimes') or {}).get('byHour') or {}).items(),
                   key=lambda item: (-(item[1].get('perThousand') or 0), item[0]))
    best_time = f"{timed[0][0]} {timed[0][1].get('perThousand')}" if timed else 'unknown'
    lane_bits = []
    for name, row in (report.get('weekLanes') or {}).items():
        rec = row.get('record') or {}
        lane_bits.append(f"{name} {rec.get('win', 0)}-{rec.get('loss', 0)} {rec.get('units', 0):+.2f}u")
    climb = report.get('climb') or {}
    matchups = report.get('matchups') or {}
    mature = [row for row in matchups.get('groups', []) if row.get('graded', 0) >= 3]
    matchup_bits = []
    for row in sorted(mature, key=lambda item: (-item['record']['units'], -item['graded']))[:3]:
        rec = row['record']
        matchup_bits.append(f"{row['league']} {row['position']} {row['direction']} {row['market']} vs {row['defenseTier']}: "
                            f"{rec['win']}-{rec['loss']} {rec['units']:+.2f}u ({row['graded']})")
    matchup_line = '; '.join(matchup_bits) if matchup_bits else \
        f"{matchups.get('graded', 0)} graded; no three-play matchup bucket yet"
    tickets = report.get('tickets') or {}
    mature_tickets = [row for row in tickets.get('groups', []) if row.get('graded', 0) >= 3]
    ticket_bits = []
    for row in mature_tickets[:3]:
        rec = row['record']
        units = f", {row['units']:+.2f}u on {row['unitsKnown']} priced" if row.get('unitsKnown') else ''
        ticket_bits.append(f"{row['lane']} {row['legs']}-leg {row['construction']}: {rec['win']}-{rec['loss']}{units}")
    ticket_line = '; '.join(ticket_bits) if ticket_bits else \
        f"{tickets.get('graded', 0)} released and graded; no three-ticket construction yet"
    lines = [
        f"Kook'n Tuesday note · {now.astimezone(ZoneInfo('America/New_York')):%b %-d}",
        f"Week by lane: {', '.join(lane_bits) or 'no newly graded published plays'}; {report.get('graded', 0)} candidate outcomes.",
        f"Changed: {changed}; undo keys {', '.join(row.get('undoKey') or row.get('key') or '?' for row in applied) or 'none'}.",
        f"Engagement: {score.get('measuredPosts', 0)} measured posts, {overall.get('perThousand', 'n/a')} per 1,000.",
        f"Posts: top {top}; bottom {bottom}; best time {best_time}.",
        f"Matchup leans: {matchup_line}.",
        f"Multi-leg builds: {ticket_line}.",
        "Coverage: football defense-vs-position is live; basketball player matchups, MLB batter-pitcher, NHL skater/goalie and soccer player models are not live yet.",
        f"Climb: run {climb.get('run', '?')} step {climb.get('step', '?')}, ${climb.get('stake', '?')} next; lifetime bank ${climb.get('banked', '?')}.",
        f"Audience: counters unavailable; Owner needed: nothing unless a listed undo key should be reversed; learning {'on' if not two.get('disabled') else 'off'}.",
    ]
    return '\n'.join(lines) + '\n'


def fmt_summary(s):
    rec = s['record']
    text = f"{rec['win']}-{rec['loss']}" + (f"-{rec['push']}" if rec['push'] else '') + f", {rec['units']:+.2f}u"
    if s.get('clv'):
        text += f", closing line value {s['clv']['mean']:+.2f} points (90% {s['clv']['low']:+.2f} to {s['clv']['high']:+.2f}, n {s['clv']['n']})"
    return text


def markdown(report):
    lines = [f"# What the kitchen learned, {report['at'][:10]}", '',
             f"{report['candidates']} recorded candidate rows, "
             f"{report.get('distinctCandidates', report['candidates'])} distinct game/side/player observations, "
             f"{report['graded']} graded. Closing line value is how far the "
             "market moved toward our side by kickoff; it is the first thing learning trusts.", '']
    lines += ['## Changes this week', '']
    visible_changes = report.get('changesToday') or report['changes']
    if visible_changes:
        for c in visible_changes:
            why = c['why'].rstrip('.')
            lines.append(f"- **{c['segment']}** {c['knob']}: {c['from']} to {c['to']}. {why[0].upper() + why[1:]}.")
    else:
        lines.append('- None. Not enough new evidence moved anything.')
    section = report.get('direction')
    if report.get('directionError'):
        lines += ['', '## Direction changes', '',
                  f"- The direction step failed this week ({report['directionError']}), so nothing changed direction. "
                  'Every other change above was still saved; the next weekly run tries again.']
    elif section is not None:
        import direction
        moves = section.get('moves') or []
        lines += ['', direction.markdown(section.get('applied') or [],
                                         [m for m in moves if not m.get('reportOnly')] if section.get('dry') else None,
                                         section.get('standing') or [],
                                         [m for m in moves if m.get('reportOnly')]).rstrip('\n')]
    lines += ['', '## Segments (published since their last change)', '']
    for s in report['segments']:
        state = 'higher-bar caution' if s['paused'] else f"min edge {s['minEdge']:g}"
        lines.append(f"- {s['segment']} ({state}): published {fmt_summary(s['published'])}; near misses {fmt_summary(s['nearMisses'])}")
    two = report.get('twoWay') or {}
    lines += ['', '## Two-way Autopilot learning', '']
    if two.get('disabled'):
        lines.append('- Kill switch is off; signals were observed but nothing moved.')
    for change in two.get('applied') or []:
        lines.append(f"- Applied {change.get('undoKey')}: {change.get('why')}.")
    for key, pending in sorted((two.get('pending') or {}).items()):
        lines.append(f"- Waiting for a second Tuesday: {key} ({pending.get('sentence')}).")
    if not (two.get('applied') or two.get('pending')):
        lines.append('- No clean two-way signal cleared its sample and confidence fence.')
    lines += ['', '## Player chances', '']
    for c in report['calibration']:
        if 'kAll' in c:
            lines.append(f"- {c['segment']}: {c['n']} graded projections; our favoured side came in {100 * c['hitRate']:.1f}% "
                         f"against a raw {100 * c['meanRaw']:.1f}%; tested shrink k {c['kTrain']:.2f} (previous: {c['current']}).")
        else:
            lines.append(f"- {c['segment']}: {c.get('note')}")
    lines += ['', '## What each rule refused', '']
    for rule, s in report['gates'].items():
        lines.append(f"- {rule}: {s['graded']} graded, {fmt_summary(s)}")
    lines += ['', '## The judge', '']
    for kind, s in report['judge'].items():
        lines.append(f"- {kind}: {s['graded']} graded, {fmt_summary(s)}")
    if report['researcher']:
        lines += ['', '## Sources the researcher cited', '']
        for domain, t in report['researcher'].items():
            lines.append(f"- {domain}: {t['verified']} of {t['facts']} checked out")
    if report['posts']:
        lines += ['', '## Posts', '']
        for kind, t in report['posts'].items():
            lines.append(f"- reason kind {kind}: {t['posts']} posts, {t['perThousand']} engagements per thousand views")
    times = report.get('postTimes') or {}
    if times.get('byKind') or times.get('byHour'):
        lines += ['', '## Which posts and which hours', '']
        for kind, t in (times.get('byKind') or {}).items():
            lines.append(f"- {kind}: {t['posts']} posts, {t['perThousand']} engagements per thousand views")
        for hour, t in (times.get('byHour') or {}).items():
            lines.append(f"- {hour}: {t['posts']} posts, {t['perThousand']} engagements per thousand views")
    if report.get('cardThemes'):
        lines += ['', '## Card themes by the same post category', '']
        for row in report['cardThemes']:
            caveat = ' (small sample)' if row['smallSample'] else ''
            lines.append(f"- {row['category']} / {row['theme']}: {row['posts']} posts, "
                         f"{row['perThousand']} engagements per thousand views{caveat}")
    matchups = report.get('matchups') or {}
    if matchups:
        lines += ['', '## Matchup-supported leans', '',
                  f"- {matchups.get('graded', 0)} graded, distinct matchup-supported observations. Reporting only; this changes no gate."]
        for sport, state in (matchups.get('coverage') or {}).items():
            lines.append(f"- {sport}: {state}.")
        for row in (matchups.get('groups') or []):
            rec = row['record']
            lines.append(f"- {row['league']} {row['position']} {row['direction']} {row['market']} vs {row['defenseTier']}: "
                         f"{rec['win']}-{rec['loss']}" + (f"-{rec['push']}" if rec['push'] else '') +
                         f", {rec['units']:+.2f}u (n {row['graded']}).")
    tickets = report.get('tickets') or {}
    if tickets:
        lines += ['', '## Released multi-leg tickets', '',
                  f"- {tickets.get('graded', 0)} released and graded tickets. Unreleased ideas are excluded."]
        for row in tickets.get('groups') or []:
            rec = row['record']
            units = f", {row['units']:+.2f}u on {row['unitsKnown']} with stored units" if row.get('unitsKnown') else ', units unavailable'
            lines.append(f"- {row['lane']} / {row['legs']}-leg / {row['construction']}: "
                         f"{rec['win']}-{rec['loss']}-{rec['push']}-{rec['void']}{units} (n {row['graded']}).")
    scorecard = report.get('engagementScorecard') or {}
    if scorecard.get('measuredPosts'):
        overall = scorecard['overall']
        lines += ['', '## Engagement scorecard', '',
                  f"- {scorecard['measuredPosts']} measured posts; {overall['interactions']} human interactions "
                  f"across {overall['impressions']} impressions; {overall['perThousand']} per thousand."]
        for kind, row in scorecard.get('byKind', {}).items():
            caveat = ' (small sample)' if row['smallSample'] else ''
            lines.append(f"- {kind}: {row['posts']} posts, {row['perThousand']} per thousand{caveat}")
    if report['model']:
        lines += ['', '## The number against the close (season to date)', '']
        for key, m in report['model'].items():
            lines.append(f"- {key}: {m['games']} games, total miss {m['ourTotalMiss']} vs the close's {m['closeTotalMiss']}")
    if report.get('marketReview'):
        lines += ['', market_review.markdown(report['marketReview'])]
    if report.get('resultsShadows'):
        lines += ['', '## Silent results shadows', '',
                  '- These observations changed no play, card, post, record, gate or request budget.']
        for row in report['resultsShadows']:
            evidence = row.get('evidence') or {}
            if row['proposal'] == 'R0':
                detail = f"{evidence.get('before')} raw rows, {evidence.get('after')} distinct"
            elif row['proposal'] == 'R3':
                detail = f"{len(evidence.get('markets') or [])} prop markets observed"
            elif row['proposal'] == 'R5':
                detail = f"{evidence.get('wouldHide', 0)} heavy alternates observed; default unchanged"
            else:
                detail = 'observation active; public behavior unchanged'
            lines.append(f"- {row['proposal']}: {detail}")
    return '\n'.join(lines) + '\n'


def backfill(now=None, root=learning.STORE):
    """Put every pick already published this season on the record, once, so learning starts from the real
    history instead of from zero. Numbers come from the pick as published; nothing published is changed."""
    import gates
    import pick_card
    import pricing as _pricing
    now = now or learning.now_utc()
    ctx = gates.Stores().as_of(now)
    known = {r['id'] for p in Path(root).glob('candidates-*.jsonl') for r in boxscores.read_store(p)}
    by_season = defaultdict(list)
    for key, pick in ctx.first.items():
        if key in known or pick.get('historicalImport'):
            continue
        game = ctx.games.get((pick.get('gameIds') or [None])[0]) or {}
        league = pick.get('league') or key.split('-')[0]
        season = game.get('season') or int(key.split('-')[1])
        odds = pick.get('odds')
        market = _pricing.market_of(pick) if pick.get('athleteId') else pick.get('market')
        by_season[season].append({
            'id': key, 'league': league, 'season': season, 'segment': learning.segment_of(dict(pick, league=league, market=market)),
            'kind': pick_card.play_kind(pick), 'title': pick.get('title'), 'marketType': pick.get('marketType'),
            'market': market, 'athleteId': pick.get('athleteId'),
            'direction': str(pick.get('direction') or '').lower() or None, 'line': pick.get('line'), 'odds': odds,
            'book': pick.get('book'), 'gameIds': pick.get('gameIds'), 'kickoff': game.get('kickoff'),
            'legs': len(pick['legs']) if pick.get('legs') else None, 'projection': pick.get('projection'),
            'breakEven': round(_pricing.break_even(int(odds)), 3) if isinstance(odds, (int, float)) and abs(odds) >= 100 else None,
            'confidence': pick.get('confidence'), 'favorite': pick.get('favorite') is True, 'decision': 'published',
            'rules': [], 'reason': None, 'decidedAt': pick.get('publishedAt'), 'backfill': True})
    return sum(learning.append('candidates', season, rows, root) for season, rows in by_season.items())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('command', choices=('grade', 'weekly', 'backfill', 'scorecard'))
    parser.add_argument('--dry', action='store_true', help='weekly: report only, change nothing')
    parser.add_argument('--output', help='scorecard: JSON output path')
    args = parser.parse_args(argv)
    if args.command == 'grade':
        print(f'{grade_pending()} graded')
        return 0
    if args.command == 'backfill':
        print(f'{backfill()} published picks put on the record; {grade_pending()} graded')
        return 0
    if args.command == 'scorecard':
        import x_post
        log_book = x_post.load_log()
        card = engagement_scorecard(log_book)
        dated = [str(row.get('metricsAt') or row.get('sentAt') or '') for row in log_book.get('posts', [])
                 if row.get('metrics')]
        card['asOf'] = max(dated, default=None)
        output = Path(args.output) if args.output else Path(learning.STORE) / 'engagement-scorecard.json'
        boxscores.write_json(output, card)
        print(f"{card['measuredPosts']} measured posts; {card['overall']['perThousand']} interactions per thousand; {output}")
        return 0
    report = weekly(dry=args.dry)
    print(markdown(report))
    return 0


if __name__ == '__main__':
    sys.exit(main())
