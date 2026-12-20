"""Receipts: what the desk's plays did, one post the morning after each game day and one on Wednesday for the
week. Stdlib only.

The brand is that every play is graded in public, win or lose. So every morning after a game day, once every
play of that day is settled, the desk posts the receipt: each play with its result and the day's record, in the
same card frame as the plays. On Wednesday morning the week's receipt sums up the seven days before it by kind.
Together with the plays that makes a post every day of the season.

One record, the same on the site and on X (the owner's call, 2026-09-25): every play the desk published counts,
whether or not its post went out (a play pulled before its post stays in the record and is graded as posted),
apart from the Week 1 legs imported without prices. The record is wins and losses of the straight plays; fun
parlays get their own line. Straight-play units live on the site. A fun ticket's smaller stake is shown on the
receipt so nobody mistakes a 0.25u parlay for a full-unit straight play.

  python scripts/receipts.py [--now ISO]      print the receipts that are ready and their text
"""
import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gates
import pick_card
import post_windows
import record_scope
import result_display
import re
import x_post
from sports_refresh import eastern_date

MORNING = (9, 0)                  # Eastern: when a receipt posts
LATEST = (20, 0)                  # Eastern, the day after: a receipt not scheduled by then is stale and skipped
WEEKDAY = 2                       # Wednesday: the week's receipt
CARD_HISTORY_DAYS = 8             # Discord embeds and retrying publishers need recent generated URLs to survive
RESULTS_FIRST_EFFECTIVE = date(2026, 11, 15)
MORNING_RECAP_FIRST = date(2026, 11, 18)
UNEVEN_RECAP_FROM = date(2026, 12, 4)
WEEKLY_RESULTS_PAUSED_FROM = date(2026, 11, 25)
MARKS = {'win': '✅', 'loss': '❌', 'push': '➖', 'void': '➖'}
KIND_NAMES = {'player': 'Player props', 'team': 'Game lines', 'parlay': 'Fun parlays', 'ladder': '80/20 Climb'}


def served(log_book):
    """Ids of plays that reached X or Discord."""
    out = set()
    for p in log_book.get('posts', []):
        discord = p.get('discord') or {}
        if p.get('deletedAt') or (p.get('cancelledAt') and not confirmed_discord(discord)):
            continue
        if (p.get('kind') == 'buffer:play' and (p.get('sentAt') or (discord.get('state') == 'sent' and discord.get('sentAt')))) \
                or (p.get('kind') == 'pick' and p.get('postedAt')):
            out.add(p['id'])
    return out


def released_first(first, log_book, games=None):
    """Copy first publications with the shared delivery fact used by every public count."""
    released = served(log_book)
    out = {}
    for key, pick in first.items():
        item = dict(pick, posted=key in released)
        if games and not item.get('kickoff'):
            starts = [games[game_id].get('kickoff') for game_id in item.get('gameIds') or []
                      if games.get(game_id, {}).get('kickoff')]
            if starts:
                item['kickoff'] = min(starts)
        out[key] = item
    return out


def counted(first, latest=None):
    """Ids in the public record, using record_scope's shared release/count rule."""
    latest = latest or {}
    def priced(key, pick):
        return pick.get('odds') is not None or (latest.get(key) or {}).get('odds') is not None
    return {key for key, pick in first.items()
            if (not pick.get('historicalImport') or priced(key, pick)) and record_scope.counts_public(pick)}


def game_day(pick, games):
    """The Eastern date of a play's first kickoff: the day it was served."""
    starts = sorted(games[g]['kickoff'] for g in (pick.get('gameIds') or []) if g in games)
    return eastern_date(gates.when(starts[0])) if starts else None


def label(pick, games=None):
    """A play as its post named it: "Iowa/Michigan over 38.5", "5-leg lotto", "80/20 Climb step 2"."""
    if pick_card.play_kind(pick) == 'ladder':
        info = pick.get('ladder') or {}
        title = 'Climb' if info.get('fullRollover') else '80/20 Climb'
        name = f"{title} step {info.get('step', 1)}"
        # Modern public results omit private dollars. Keep historical receipts
        # stable; the separate Climb advancement card carries its approved units.
        import social_style
        try:
            modern = gates.when(pick.get('publishedAt')) >= social_style.PRIVACY_EFFECTIVE
        except (TypeError, ValueError):
            modern = False
        if modern:
            return name
        return f"{name} ({pick_card.dollars(info.get('stake'))} → {pick_card.dollars(info.get('payout'))})"
    if pick_card.play_kind(pick) == 'parlay':
        if pick.get('parlayStyle') == 'daily-double':
            return 'Daily Double'
        if pick.get('parlayStyle') == 'double-dip':
            return 'Double Dip'
        odds = pick.get('odds')
        return f"{len(pick.get('legs') or [])}-leg {'lotto' if isinstance(odds, (int, float)) and odds >= x_post.LOTTO else 'parlay'}"
    if pick.get('dailySelection'):
        return pick['dailySelection']
    return pick_card.short_title(pick, (games or {}).get((pick.get('gameIds') or [None])[0]))


def stake_text(pick):
    """The deliberately smaller fun-ticket stake, only when the stored play supplies one."""
    stake = pick.get('riskUnits')
    if not isinstance(stake, (int, float)):
        return ''
    return f'{stake:g}u'


LEG_GRADED = ('sourced-prop-ticket-v1', 'stored-price-ticket-v1')   # tickets settled leg by leg from official stats


def stores_leg_grades(pick):
    """Does this ticket's settlement save one grade per original leg (not the old 'legs: win, loss' text)?"""
    return pick.get('selectionMethod') in LEG_GRADED or pick.get('settlementBasis') == 'published-unit-stake-v1'


def leg_results(pick):
    """The settled result of each parlay leg from the immutable settlement text, when it was recorded."""
    if stores_leg_grades(pick):
        results = pick.get('settlementLegResults')
        if (isinstance(results, list) and len(results) == len(pick.get('legs') or [])
                and all(isinstance(result, str) and result in MARKS for result in results)):
            return results
    actual = str(pick.get('actual') or '')
    swept = re.fullmatch(r'all (\d+) legs won', actual.strip().lower())
    if swept and pick.get('result') == 'win' and int(swept.group(1)) == len(pick.get('legs') or []):
        return ['win'] * len(pick['legs'])           # the grader's own words for a clean sweep
    if not actual.lower().startswith('legs:'):
        return []
    results = [part.strip().lower() for part in actual.split(':', 1)[1].split(',')]
    return [result for result in results if result in MARKS]


def injury_detail(pick):
    """A compact, factual receipt note only when grading preserved a verified in-game injury report."""
    names = [str(name).strip() for name in pick.get('injuryPlayers') or [] if str(name).strip()]
    if not names:
        return ''
    if pick_card.play_kind(pick) != 'parlay':
        return 'left hurt'
    who = names[0] + (f' +{len(names) - 1}' if len(names) > 1 else '')
    return f'{who} left hurt'


def repriced_odds(pick):
    """Return the recorded winning settlement price only when the book changed it."""
    settled = pick.get('settledOdds')
    if (pick.get('settlementBasis') == 'observed-book-settlement'
            and pick.get('selectionMethod') == 'sourced-prop-ticket-v1'
            and pick.get('result') == 'win' and type(settled) in (int, float)
            and abs(settled) >= 100 and settled != pick.get('odds')):
        return int(settled)
    return None


def fun_final_price(pick):
    book = x_post.public_book(pick['book'])
    original = int(pick['odds'])
    settled = repriced_odds(pick)
    if settled is not None:
        return f'{book} · original {original:+d} · settled {settled:+d}'
    return f'{original:+d} {book}'


def result_detail(pick):
    """One factual line that makes a receipt worth reading without manufacturing a stat.

    Parlays say how many live legs hit, identify protected voids, and call out a one-leg miss. Straight plays use
    the preserved final result.
    """
    if pick.get('dailySelection'):
        return pick.get('dailyActual', '')
    injury = injury_detail(pick)
    if pick_card.play_kind(pick) == 'parlay':
        results = leg_results(pick)
        stake = stake_text(pick)
        pieces = [injury] if injury else []
        if stake:
            pieces.append(stake)
        if results:
            won = results.count('win')
            voided = results.count('void') + results.count('push')
            live = len(results) - voided
            if live:
                pieces.append(f'{won}/{live} live legs hit' if voided else f'{won}/{len(results)} legs hit')
            for mark, word in (('void', 'voided'), ('push', 'pushed')):
                count = results.count(mark)
                if count:
                    pieces.append(f"{count} leg{'s' if count != 1 else ''} {word}")
            settled_price = repriced_odds(pick)
            if settled_price is not None:
                pieces.append(f'settled at {settled_price:+d}')
            if pick.get('result') == 'loss' and results.count('loss') == 1:
                pieces.append('missed by one leg')
            elif pick.get('result') == 'win' and not voided:
                pieces.append('clean sweep')
        return ' · '.join(pieces)
    import result_display
    rich = result_display.detail(pick)
    if rich:
        return ' · '.join(part for part in (rich, injury) if part)
    actual = result_display.clean_actual(pick)
    actual = re.sub(r'^.*?:\s*(\d+(?:\.\d+)?)\s+(?:receptions?|carries|attempts?)$', r'had \1', actual)
    actual = re.sub(r'^all 2 legs won$', 'both legs hit', actual)
    return ' · '.join(part for part in (actual if actual.startswith('had ') else f'Final: {actual}' if actual else '', injury) if part)


def result_line(pick, games=None):
    """The compact public receipt row, with the result first and a useful second line when one exists."""
    main = f"{MARKS[pick['result']]} {pick.get('dailyCaptionSelection') or label(pick, games)}"
    detail = result_detail(pick)
    return f'{main} · {detail}' if detail else main


def record_text(summary):
    """Wins and losses (and pushes), as the site shows them. No units: followers never see a stake."""
    return f"{summary['win']}-{summary['loss']}" + (f"-{summary['push']}" if summary['push'] else '')


def season_as_of(first, latest, at):
    """The same current-season/current-stage straight headline the website showed at ``at``."""
    return record_scope.merged_summary(first, latest, at)


def accounting(rows):
    """Price provenance, without changing outcomes or advertising straight stakes on X."""
    straight = [r for r in rows if pick_card.play_kind(r) not in ('parlay', 'ladder') and record_scope.is_headline(r)]
    captured = [r for r in straight if not r.get('priceAssumed') and isinstance(r.get('odds'), (int, float))]
    assumed = [r for r in straight if r.get('priceAssumed')]
    return {'captured': record_text(x_post.summarize(captured)) if captured else None,
            'assumed': record_text(x_post.summarize(assumed)) if assumed else None,
            'promotionalCredits': sum(bool(r.get('earlyExit')) for r in straight),
            'note': 'Historical assumed prices kept separate; promotional credits are not wins.'}


def headline(rows):
    """The results-post record: every released straight lane; tickets and Climb stay separate."""
    straight = [r for r in rows if pick_card.play_kind(r) not in ('parlay', 'ladder')]
    if straight:
        return record_text(x_post.summarize(straight))
    fun = [r for r in rows if pick_card.play_kind(r) == 'parlay']
    if fun:
        return f"Fun parlay{'s' if len(fun) != 1 else ''} {record_text(x_post.summarize(fun))}"
    return f"80/20 Climb {record_text(x_post.summarize(rows))}"


def by_kind(rows):
    """[(name, record)] for each kind of play among the rows: player props, game lines, fun parlays."""
    out = []
    for kind in ('player', 'team', 'parlay', 'ladder'):
        group = [r for r in rows if pick_card.play_kind(r) == kind]
        if group:
            out.append((KIND_NAMES[kind], record_text(x_post.summarize(group))))
    return out


def kind_line(name, rec, rows):
    """A category line; fun parlays name their stored smaller stake instead of looking like full-unit plays."""
    if name != KIND_NAMES['parlay']:
        return f'{name} {rec}'
    stakes = {stake_text(r) for r in rows if pick_card.play_kind(r) == 'parlay' and stake_text(r)}
    if len(stakes) == 1:
        stake = next(iter(stakes))
        count = len([r for r in rows if pick_card.play_kind(r) == 'parlay'])
        return f"{name} {rec} · {stake}{' each' if count > 1 else ''}"
    return f'{name} {rec}'


def morning(day):
    return datetime(day.year, day.month, day.day, MORNING[0], MORNING[1], tzinfo=gates.EASTERN).astimezone(timezone.utc)


def daily_morning(day):
    """Owner's earlier full-slate recap; historical/weekly clocks stay intact."""
    if day > MORNING_RECAP_FIRST:
        at = datetime(day.year, day.month, day.day, 6, 45, tzinfo=gates.EASTERN).astimezone(timezone.utc)
        # Uneven from Dec 4 (owner: nobody should be able to set a clock by us); still before any new play.
        return at + post_windows.uneven(f'recap:{day.isoformat()}', 24) if day >= UNEVEN_RECAP_FROM else at
    if day >= date(2026, 11, 9):
        return datetime(day.year, day.month, day.day, 8, 0, tzinfo=gates.EASTERN).astimezone(timezone.utc)
    return morning(day)


def plays_between(first, latest, games, ids, start, end):
    """Served plays whose game day falls in [start, end], merged with their latest revision."""
    rows = []
    for key in ids:
        if key not in first:
            continue
        pick = dict(first[key], **latest.get(key, {}))
        day = game_day(pick, games)
        if day and start <= day <= end:
            rows.append(pick)
    order = {'player': 0, 'team': 1, 'ladder': 2, 'parlay': 3}           # the order the plays posted in
    return sorted(rows, key=lambda p: (game_day(p, games), order[pick_card.play_kind(p)], str(p.get('title'))))


def settled(rows):
    return bool(rows) and all(r.get('result') in MARKS for r in rows)


def leagues(rows):
    found = {str(r.get('id', '')).split('-')[0] for r in rows}
    return ' '.join(x_post.TAGS.get(l, '#' + l) for l in ('NFL', 'CFB', 'NBA', 'CBB') if l in found)


def fit(lines, head, tail, head_sep='\n\n'):
    """Drop rows from the end until the post fits, saying how many were left off."""
    rows = list(lines)
    while True:
        more = len(lines) - len(rows)
        body = rows + ([f'and {more} more on the site'] if more else [])
        text = head_sep.join(part for part in (head, '\n'.join(body)) if part)
        text = '\n\n'.join(part for part in (text, tail) if part)
        if x_post.tweet_length(text) <= x_post.LIMIT or not rows:
            return text
        rows.pop()


def recap_fits(text):
    """The outgoing receipt caption, age line included, stays inside X's weighted limit."""
    from social_copy import x_ticket_copy
    return x_post.tweet_length(x_ticket_copy(text, 'receipt')) <= x_post.LIMIT


def fit_result_rows(rows, head, tail, games=None, *, final_caption=False):
    """Keep every miss visible before shortening a win on a daily recap."""
    from social_copy import x_ticket_copy
    def fits(text):
        outgoing = x_ticket_copy(text, 'receipt') if final_caption else text
        return x_post.tweet_length(outgoing) <= x_post.LIMIT
    full = [result_line(row, games) for row in rows]
    text = '\n'.join((head, *full)) + ('\n\n' + tail if tail else '')
    if fits(text):
        return text
    # Margins and explanatory detail go first. The attached receipt still holds
    # every full row; X never shows a win while concealing a loss for length.
    short = [f"{MARKS[row['result']]} {row.get('dailyCaptionSelection') or label(row, games)}" for row in rows]
    kept = list(range(len(rows)))
    while True:
        omitted = [rows[index]['result'] for index in range(len(rows)) if index not in kept]
        suffix = []
        if omitted:
            suffix.append(f"+{omitted.count('win')} wins, {omitted.count('loss')} losses on card")
        text = '\n'.join((head, *(short[index] for index in kept), *suffix)) + ('\n\n' + tail if tail else '')
        if fits(text) or not kept:
            return text
        wins = [index for index in kept if rows[index]['result'] == 'win']
        kept.remove(wins[-1] if wins else kept[-1])


def unit_fun_rows(as_of, day=None, log_book=None, root=None):
    """Receipt-backed fun tickets with public unit stakes."""
    import community_record
    import nba_fun_record
    root = community_record.ROOT if root is None else root
    effective = datetime(2026, 11, 16, tzinfo=timezone.utc)
    if as_of < effective:
        return []
    originals = community_record.read(root/'data/community.json', {'tickets': []})['tickets']
    supported = {row['id'] for row in originals if row.get('riskUnits') == .25
                 and row.get('legs') and all(isinstance(leg, dict) for leg in row['legs'])}
    delivered = {p.get('id') for p in (log_book or {}).get('posts', [])
                 if p.get('sentAt') and p.get('tweetId') and p.get('link')
                 and not p.get('cancelledAt') and not p.get('deletedAt')
                 and gates.when(p['sentAt']) <= as_of}
    out = []
    for row in community_record.build(root):
        if (row['id'] not in supported or row['id'] not in delivered
                or not effective <= gates.when(row['publishedAt']) <= as_of
                or day is not None and eastern_date(gates.when(row['kickoff'])) != day):
            continue
        if row.get('settledAt') and gates.when(row['settledAt']) > as_of:
            row = dict(row, result=None, units=None)
        out.append(row)
    out.extend(row for row in nba_fun_record.public_rows(root, (log_book or {}).get('posts', []), as_of)
               if day is None or eastern_date(gates.when(row['kickoff'])) == day)
    return out


def nba_daily_rows(day, as_of, log_book, start=None):
    """Delivered NBA straights on ``day``, or from ``start`` through ``day``."""
    if day < date(2026, 11, 10) or as_of is None:
        return []
    import nba_trial_runtime
    import nba_prop_release
    delivered = set()
    for entry in log_book.get('posts', []):
        if entry.get('kind') != 'buffer:nba-trial' or entry.get('nbaPick') is not True:
            continue
        discord = entry.get('discord') or {}
        clocks = [entry.get('sentAt')]
        if discord.get('state') == 'sent':
            clocks.append(discord.get('sentAt'))
        if any(clock and gates.when(clock) <= as_of for clock in clocks):
            delivered.add(entry['id'])

    published = []
    for play in nba_trial_runtime.public_rows():
        if (play['id'] not in delivered or play.get('marketType') != 'player'
                or not (start or day) <= eastern_date(gates.when(play['kickoff'])) <= day
                or gates.when(play['publishedAt']) > as_of):
            continue
        # Keep the actual grade separate from the immutable offered terms.
        row = dict(play, posted=True, dailySelection=nba_prop_release.selection(play))
        if not row.get('settledAt') or gates.when(row['settledAt']) > as_of:
            row.pop('result', None)
        if row.get('result') and row.get('actual') is not None:
            words = nba_prop_release.STATS[row['stat']]
            row['dailyActual'] = f"Final: {row['actual']:g} {words[:-1] if row['actual'] == 1 else words}"
        published.append(row)
    return published


def cbb_daily_rows(day, as_of, log_book, start=None):
    """Carry released CBB originals and their grades into the full daily card."""
    if day < date(2026, 11, 17) or as_of is None:
        return []
    import cbb_picks
    delivered = set()
    for entry in log_book.get('posts', []):
        if entry.get('kind') != 'buffer:cbb-pick' or entry.get('cbbPick') is not True:
            continue
        discord = entry.get('discord') or {}
        x_time = (entry.get('sentAt') if entry.get('tweetId') and entry.get('link')
                  and not entry.get('cancelledAt') and not entry.get('deletedAt') else None)
        discord_time = discord.get('sentAt') if discord.get('state') == 'sent' and discord.get('messageId') else None
        if any(clock and gates.when(clock) <= as_of for clock in (x_time, discord_time)):
            delivered.add(entry['id'])
    published = []
    for play in cbb_picks.public_rows():
        if (play['id'] not in delivered
                or not (start or day) <= eastern_date(gates.when(play['kickoff'])) <= day
                or gates.when(play['publishedAt']) > as_of):
            continue
        teams = play['game']['teams']
        selection = cbb_picks.selection(play)
        schools = {}
        for side, team in teams.items():
            short = team.get('shortName') or team.get('name') or team['abbreviation']
            full = team.get('name') or ''
            if short.endswith(' St') and full.startswith(short[:-2] + 'State'):
                short = short[:-2] + 'State'
            if short == 'Jax State' and full.startswith('Jacksonville State'):
                short = 'Jacksonville State'
            schools[side] = short
        if play['marketType'] == 'total':
            public_selection = f"{schools['away']}/{schools['home']} {selection}"
            selection = f"{teams['away']['abbreviation']}/{teams['home']['abbreviation']} {selection}"
        else:
            public_selection = f"{schools[play['direction']]} {play['line']:+g}"
        row = dict(play, posted=True, dailySelection=selection, dailyCaptionSelection=public_selection)
        if not row.get('settledAt') or gates.when(row['settledAt']) > as_of:
            row.pop('result', None)
        if row.get('result') and row.get('actual') is not None:
            row['dailyActual'] = cbb_picks.result_detail(row)
        published.append(row)
    return published


PARLAY_WIN_POSTS_FROM = datetime(2026, 11, 19, 7, 29, tzinfo=gates.EASTERN)
COMPLETE_CARD_FROM = date(2026, 11, 20)


def daily_scope(day, rows):
    if day < result_display.STRAIGHTS_RECAP_FROM:
        return rows
    return [row for row in rows if pick_card.play_kind(row) in ('team', 'player')
            and record_scope.is_headline(row)]


def quiet_parlay_result(pick):
    """Non-winning new parlays stay in the ledger and unit totals. Corrections remain deliverable."""
    return (pick_card.play_kind(pick) == 'parlay' and pick.get('result') in ('loss', 'push', 'void')
            and not pick.get('correctedAt') and bool(pick.get('settledAt'))
            and gates.when(pick['settledAt']) >= PARLAY_WIN_POSTS_FROM)


def daily_climb_row(row, include_units=True):
    """Keep the outcome and leg grades, with unit conversion for historical cards only."""
    if pick_card.play_kind(row) != 'ladder':
        return row
    results = leg_results(row)
    detail = (f"{results.count('win')}/{len(results)} legs hit" if results
              else f"{len(row['legs'])}/{len(row['legs'])} legs hit" if row.get('result') == 'win' and row.get('legs') else '')
    if not include_units:
        public = {key: value for key, value in row.items() if key not in ('units', 'riskUnits')}
        return dict(public, dailyActual=detail)
    info = row.get('ladder') or {}
    stake, returned = info.get('stake'), info.get('payout')
    result = row.get('result')
    if not isinstance(stake, (int, float)) or (result == 'win' and not isinstance(returned, (int, float))):
        return row
    from staking import OWNER_UNIT
    net = returned - stake if result == 'win' else -stake if result == 'loss' else 0
    return dict(row, units=net / OWNER_UNIT, dailyActual=detail)


# Owner, Dec 2: date the recaps and let people see how the card is doing. The running record starts where the
# site's "since" view starts and prints on every recap, winning or losing; it never replaces the season record.
DATED_RECAP_FROM = date(2026, 12, 2)
RUNNING_FROM = date(2026, 11, 29)


def running_record(through, first, latest, games, ids, as_of, log_book):
    """Graded straights from RUNNING_FROM through ``through``, from the same rows each daily recap counts."""
    if as_of is None or through < RUNNING_FROM:
        return None
    rows = plays_between(first, latest, games, ids, RUNNING_FROM, through)
    rows += nba_daily_rows(through, as_of, log_book or {}, start=RUNNING_FROM)
    rows += cbb_daily_rows(through, as_of, log_book or {}, start=RUNNING_FROM)
    rows = [row for row in daily_scope(through, rows) if row.get('result') in MARKS]
    if not rows:
        return None
    summary = x_post.summarize(rows)
    return {'since': f'{RUNNING_FROM:%b} {RUNNING_FROM.day}', 'record': record_text(summary),
            'units': summary['units']}


def running_line(running):
    return f"Since {running['since']}: {running['record']} ({running['units']:+.2f}u)"


def day_receipt(day, first, latest, games, ids, as_of=None, log_book=None):
    basketball = nba_daily_rows(day, as_of, log_book or {}) + cbb_daily_rows(day, as_of, log_book or {})
    fun_rows = (unit_fun_rows(as_of, day=day, log_book=log_book or {})
                if as_of and day < result_display.STRAIGHTS_RECAP_FROM else [])
    rows = daily_scope(day, plays_between(first, latest, games, ids, day, day) + basketball + fun_rows)
    if not settled(rows):
        return None
    complete = day >= COMPLETE_CARD_FROM
    recap_only = day >= result_display.DAILY_RECAP_ONLY_FROM
    if complete:
        rows = [daily_climb_row(row, include_units=not recap_only) for row in rows]
        rows.sort(key=lambda row: {'team': 0, 'player': 0, 'parlay': 1, 'ladder': 2}[pick_card.play_kind(row)])
    shown = rows if complete else [row for row in rows if not quiet_parlay_result(row)]
    if not shown:
        return None
    name = f'{day:%A}'
    due = daily_morning(day + timedelta(days=1))
    late = as_of is not None and as_of > due + timedelta(minutes=30)
    opener = f"Late, but here's {name}.\n\n" if late else ''
    head = f"{opener}{name}: {headline(rows)}."
    tail, running = leagues(rows), None
    straight = [r for r in rows if pick_card.play_kind(r) not in ('parlay', 'ladder') and record_scope.is_headline(r)]
    fun = [r for r in rows if pick_card.play_kind(r) == 'parlay']
    climb = [r for r in rows if pick_card.play_kind(r) == 'ladder']
    if complete:
        summary_all = x_post.summarize(rows)
        sweep = recap_only and summary_all['win'] >= 2 and summary_all['win'] == len(rows)
        head = f"{name} recap 🍳 {record_text(summary_all)} {'SWEEP 🔥' if sweep else 'overall'}"
        parts = []
        for category, plays in (('Straights', straight), ('Parlays', fun), ('Climb', climb)):
            if plays:
                summary = x_post.summarize(plays)
                suffix = '' if recap_only and category == 'Climb' else f" ({summary['units']:+.2f}u)"
                parts.append(f"{category} {record_text(summary)}{suffix}")
        if day >= result_display.STRAIGHTS_RECAP_FROM:
            summary = x_post.summarize(straight)
            head = f"{name} recap 🍳 {record_text(summary)} on straights" + (' SWEEP 🔥' if sweep else '')
            parts = [f"Straights {summary['units']:+.2f}u"]
            if day >= DATED_RECAP_FROM:
                head = (f"{day:%a %b} {day.day} recap 🍳 {record_text(summary)} on straights "
                        f"({summary['units']:+.2f}u)" + (' SWEEP 🔥' if sweep else ''))
                running = running_record(day, first, latest, games, ids, as_of, log_book)
                parts = [running_line(running)] if running else []
        elif recap_only:
            head = f"{name} recap 🍳 {record_text(x_post.summarize(straight))} on straights"
            net = x_post.summarize(straight + fun)['units']
            parts.append(f"Net {net:+.2f}u")
        else:
            parts.append(f"Net {summary_all['units']:+.2f}u")
        tail = ' · '.join(parts)
    if day == date(2026, 11, 19):
        shown = [dict(r, dailyCaptionSelection='+696 Houston Texans parlay')
                 if r['id'] == 'NFL-2026-11-19-prop-ticket-3ba30e34b6ea9820' else r for r in shown]
        head = f"Thursday recap 🍳 {headline(rows)} on straights"
        tail = (f"Straights {x_post.summarize(straight)['units']:+g}u · "
                f"Parlays {record_text(x_post.summarize(fun))} · "
                f"Full card {x_post.summarize(rows)['units']:+g}u")
    text = fit_result_rows(shown, head, tail.strip(), games, final_caption=recap_only)
    if day >= result_display.STRAIGHTS_RECAP_FROM:
        # Owner, Dec 1: people search players and teams on X, and the card's
        # names are invisible to search. Name every straight in the words when
        # the complete list fits; misses always stay visible. Otherwise keep
        # the short summary: the verified card carries every original straight.
        named = fit_result_rows(straight, head, tail.strip(), games, final_caption=True) if straight else ''
        summary_text = head + '\n' + tail.strip() + '\n\nFull straight breakdown on the card.'
        text = named if named and recap_fits(named) else summary_text
    card = f'receipt-day-{day.isoformat()}' + ('-all-sports' if basketball or fun_rows else '')
    if complete and (climb or fun):
        card += '-complete'
    if day == date(2026, 11, 19) and any(r['id'] == 'NFL-2026-11-19-prop-ticket-22d1525ad2ff09f4' for r in fun):
        # The first image was published for the incomplete recap. Wait for the
        # rebuilt card to be hosted under its own URL before sending recovery.
        card += '-complete'
    return {'key': f'receipt:day:{day.isoformat()}', 'card': card, 'kind': 'receipt',
            'title': headline(rows), 'label': 'FINAL',
            'when': f'{day:%A, %b %-d}',
            **({'running': running} if running else {}),
            # Every straight, for the swipe version of this recap on X.
            **({'railRows': straight} if day >= DATED_RECAP_FROM else {}),
            # Retained art keeps the record followers saw when the receipt became
            # due, even when its image is rebuilt several days later.
            'season': record_scope.text(season_as_of(first, latest, due)),
            'summary': {'straight': record_text(x_post.summarize(straight)) if straight else None,
                        'fun': record_text(x_post.summarize(fun)) if fun else None},
            'accounting': accounting(rows),
            # Stable identities let health recognize a complete daily recap as
            # result delivery without parsing prose or demanding duplicate Finals.
            'pickIds': [r['id'] for r in rows],
            **({'dailyRows': rows} if basketball or fun_rows or (complete and (climb or fun)) or len(shown) < len(rows) else {}),
            'rows': [(r['result'], label(r, games), result_detail(r), pick_card.play_kind(r)) for r in shown], 'text': text,
            'due': due,
            'stale': datetime(day.year, day.month, day.day, LATEST[0], LATEST[1], tzinfo=gates.EASTERN).astimezone(timezone.utc) + timedelta(days=1)}


def week_receipt(wednesday, first, latest, games, ids, as_of=None):
    start, end = wednesday - timedelta(days=7), wednesday - timedelta(days=1)
    rows = plays_between(first, latest, games, ids, start, end)
    if not settled(rows):
        return None
    if not rows:
        return None
    kinds = by_kind(rows)
    # The dates keep two weeks with the same record from posting the same words; one kind of play shows only the total.
    head = f"The week ({start:%b} {start.day} to {end:%b} {end.day}): {headline(rows)}"
    tail = leagues(rows)
    detail_rows = [kind_line(name, rec, rows) for name, rec in kinds]
    text = fit(detail_rows if len(kinds) > 1 else [], head, tail.strip(), head_sep='\n')
    straight = [r for r in rows if pick_card.play_kind(r) not in ('parlay', 'ladder') and record_scope.is_headline(r)]
    fun = [r for r in rows if pick_card.play_kind(r) == 'parlay']
    due = morning(wednesday)
    return {'key': f'receipt:week:{end.isoformat()}', 'card': f'receipt-week-{end.isoformat()}', 'kind': 'receipt',
            'title': headline(rows), 'label': 'LAST 7 DAYS', 'when': f'{start:%b %-d} to {end:%b %-d}',
            'season': record_scope.text(season_as_of(first, latest, due)),
            'summary': {'straight': record_text(x_post.summarize(straight)) if straight else None,
                        'fun': record_text(x_post.summarize(fun)) if fun else None},
            'accounting': accounting(rows),
            'rows': [(None, kind_line(name, rec, rows), '', name.lower()) for name, rec in kinds], 'text': text, 'due': due,
            'stale': datetime(wednesday.year, wednesday.month, wednesday.day, LATEST[0], LATEST[1], tzinfo=gates.EASTERN).astimezone(timezone.utc)}


def ready(first, latest, games, log_book, now):
    """Return settled receipts still inside their social publishing window."""
    first = released_first(first, log_book, games)
    ids = counted(first, latest)
    today = eastern_date(now)
    out = []
    for back in (2, 1):
        receipt = day_receipt(today - timedelta(days=back), first, latest, games, ids, now, log_book)
        if receipt:
            out.append(receipt)
    if today.weekday() == WEEKDAY and today < WEEKLY_RESULTS_PAUSED_FROM:
        receipt = week_receipt(today, first, latest, games, ids, now)
        if receipt:
            out.append(receipt)
    import daily_straight_card
    return [daily_straight_card.link_final(r, log_book, latest, games) for r in out if r['stale'] > now]


def is_new_play(guid, kind):
    """Individual picks and the combined pregame card share the result barrier."""
    return (str(kind).removeprefix('buffer:') in ('play', 'nba-trial', 'cbb-pick', 'community')
            or str(guid).startswith('receipt:card:'))


def waits_for_morning_results(guid, kind, delivery_day):
    """Individual Finals and the daily recap can clear the morning release gate."""
    if delivery_day < MORNING_RECAP_FIRST:
        return is_new_play(guid, kind)
    kind = str(kind).removeprefix('buffer:')
    if kind == 'cashed':
        return False
    if kind == 'receipt' and str(guid).startswith(('receipt:day:', 'receipt:nba:', 'receipt:cbb:')):
        return False
    return True


def confirmed_x(entry):
    link = str(entry.get('link') or entry.get('sentUrl') or '')
    permalink = re.fullmatch(
        r'https://(?:www\.)?(?:x|twitter)\.com/(?:[A-Za-z0-9_]+|i/web)/status/(\d{8,30})/?(?:[?#].*)?',
        link)
    return bool(entry.get('sentAt') and permalink and permalink[1] == str(entry.get('tweetId') or ''))


def confirmed_discord(entry):
    return bool(entry.get('state') == 'sent' and entry.get('sentAt')
                and re.fullmatch(r'\d{8,30}', str(entry.get('messageId') or '')))


def prior_individual_results_hold(rows, log_book, channel):
    """A recap or a queued Final is not evidence of individual result delivery."""
    import buffer_post
    posts = [p for p in log_book.get('posts', [])
             if not p.get('cancelledAt') and not p.get('deletedAt')]
    for row in rows:
        key = row['id']
        originals = [p for p in posts if p.get('id') == key]
        nba_fun = row.get('family') == 'NBA-alts'
        discord_originals = ([p for p in log_book.get('posts', []) if p.get('id') == key]
                             if nba_fun else originals)
        # A historical original with a recorded tweet ID still needs its Final,
        # even when its old receipt omitted the permalink.
        x_required = channel in ('all', 'x') and any(
            p.get('sentAt') and re.fullmatch(r'\d{8,30}', str(p.get('tweetId') or '')) for p in originals)
        discord_required = channel in ('all', 'discord') and any(
            (p.get('discord') or {}).get('state') == 'sent' for p in discord_originals)
        if not x_required and not discord_required:
            continue
        if row.get('result') not in MARKS:
            return f"prior slate's {key} is waiting for its final grade"
        if quiet_parlay_result(row):
            continue
        finals = [p for p in posts if buffer_post.quote_source_id(p.get('id')) == key]
        if nba_fun:
            final_id = nba_fun_final_id(row)
            finals = [p for p in finals if p.get('id') == final_id]
        if x_required and not any(confirmed_x(p) for p in finals):
            return f"prior slate's individual Final for {key} has no confirmed X Sent receipt"
        mirrors = [(p.get('discord') or {}) for p in finals]
        mirrors += [(p.get('discord') or {}).get('result') or {} for p in discord_originals]
        if nba_fun:
            mirrors = [m for m in mirrors if not m.get('finalId') or m['finalId'] == final_id]
        if discord_required and not any(confirmed_discord(p) for p in mirrors):
            return f"prior slate's individual Final for {key} has no confirmed Discord message receipt"
    return None


def current_results_hold(log_book, now):
    """Shared final check for direct scheduling and attended recovery; no feeds."""
    if eastern_date(now) < date(2026, 11, 16):
        return None
    ctx = gates.Stores().as_of(now)
    return prior_day_results_hold(ctx.first, ctx.latest, ctx.games, log_book, now)


RESULTS_FIRST_CUTOFF_FROM = date(2026, 11, 29)
RESULTS_FIRST_CUTOFF_HOUR = 10
# Owner, Dec 19: "we gotta get them out sooner". That morning a ready play sat behind the recap's card from 7:25 and
# lost four yards of line. From Dec 20 the recap only has until 7:15, just past its latest scheduled minute (7:09).
RESULTS_FIRST_EARLY_CUTOFF_FROM = date(2026, 12, 20)
RESULTS_FIRST_EARLY_CUTOFF = (7, 15)


def results_first_cutoff(day):
    return RESULTS_FIRST_EARLY_CUTOFF if day >= RESULTS_FIRST_EARLY_CUTOFF_FROM else (RESULTS_FIRST_CUTOFF_HOUR, 0)


def prior_day_results_hold(first, latest, games, log_book, now, channel='all', cutoff=True):
    """Explain why today's plays must wait for yesterday's complete recap.

    The owner requires the public story to stay chronological: the prior card's
    results reach both X and Discord before a new day's plays. Research,
    watchlists and grading continue while this gate is closed. A partial or
    stale receipt cannot clear it; the receipt must name every released play
    from that game day and carry a confirmed channel receipt.
    `cutoff=False` reports on the recap itself, after it has stopped holding plays.
    """
    today = eastern_date(now)
    if today < RESULTS_FIRST_EFFECTIVE:
        return None
    # Owner rulebook, Nov 29: the recap goes first, but a stuck recap never
    # blocks the day's plays after the cutoff (7:15 Eastern since Dec 20). Recovery keeps running.
    local = now.astimezone(ZoneInfo('America/New_York'))
    if cutoff and today >= RESULTS_FIRST_CUTOFF_FROM and (local.hour, local.minute) >= results_first_cutoff(today):
        return None
    day = today - timedelta(days=1)
    public_first = released_first(first, log_book, games)
    ids = counted(public_first, latest)
    rows = plays_between(public_first, latest, games, ids, day, day)
    rows += nba_daily_rows(day, now, log_book)
    rows += cbb_daily_rows(day, now, log_book)
    if day < result_display.STRAIGHTS_RECAP_FROM:
        rows += unit_fun_rows(now, day=day, log_book=log_book)
    rows = daily_scope(day, rows)
    recap_only = day >= result_display.DAILY_RECAP_ONLY_FROM
    if date(2026, 11, 16) <= today and not recap_only:
        import cbb_picks
        cbb = [p for p in cbb_picks.public_rows()
               if p.get('kickoff') and eastern_date(gates.when(p['kickoff'])) == day]
        row_ids = {row['id'] for row in rows}
        hold = prior_individual_results_hold(rows + [row for row in cbb if row['id'] not in row_ids], log_book, channel)
        if hold:
            return hold
    expected = {row['id'] for row in rows}
    if not expected or (not recap_only and all(quiet_parlay_result(row) for row in rows)):
        return None
    if recap_only and not settled(rows):
        return f"yesterday's receipt:day:{day.isoformat()} is waiting for the complete graded card on {channel}"
    key = f'receipt:day:{day.isoformat()}'
    for entry in reversed(log_book.get('posts', [])):
        if entry.get('id') != key or entry.get('cancelledAt') or entry.get('deletedAt'):
            continue
        if set(entry.get('resultPickIds') or []) != expected:
            continue
        x_sent = confirmed_x(entry)
        discord_sent = confirmed_discord(entry.get('discord') or {})
        if channel == 'x' and x_sent:
            return None
        if channel == 'discord' and discord_sent:
            return None
        if channel == 'all' and x_sent and discord_sent:
            return None
    receipt = day_receipt(day, public_first, latest, games, ids, now, log_book)
    state = 'ready but not delivered' if receipt else 'waiting for the complete graded card'
    return f"yesterday's {key} is {state} on {channel}"


def card_history(first, latest, games, now, days=CARD_HISTORY_DAYS, log_book=None):
    """Recently settled receipt cards, even after their posting window.

    Discord now uploads cards, but this short public history also repairs an embed when Discord had to fall back
    to the image URL and gives Buffer a stable retry window.
    """
    if log_book is None:
        try:
            log_book = x_post.load_log()
        except (OSError, ValueError):
            log_book = {}
    first = released_first(first, log_book, games)
    ids = counted(first, latest)
    today = eastern_date(now)
    out = []
    for back in range(days + 1):
        day = today - timedelta(days=back)
        receipt = day_receipt(day, first, latest, games, ids, now, log_book)
        if receipt:
            out.append(receipt)
        if day.weekday() == WEEKDAY:
            receipt = week_receipt(day, first, latest, games, ids, now)
            if receipt:
                out.append(receipt)
    import daily_straight_card
    return [daily_straight_card.link_final(r, log_book or {}, latest, games) for r in out]


# ------------------------------------------------------------------ the rest of the day's posts

HOUSE_CARDS = x_post.SITE + 'img/'           # historical house-card URLs remain live for older posts
BOOK_FROM, BOOK_AT, BOOK_UNTIL = (17, 0), (18, 0), (21, 0)   # Eastern: the book fills a day that had nothing else


def at(day, hm):
    return datetime(day.year, day.month, day.day, hm[0], hm[1], tzinfo=gates.EASTERN).astimezone(timezone.utc)


def todays_plays(first, latest, games, now):
    """Open, postable plays whose first game is today, Eastern."""
    import feed
    today = eastern_date(now)
    out = []
    for key, pick in first.items():
        merged = dict(pick, **latest.get(key, {}))
        if pick.get('historicalImport') or not feed.postable(merged) or merged.get('result') or merged.get('entryNote'):
            continue
        if (merged.get('status') or 'active') != 'active':
            continue
        if game_day(merged, games) == today:
            out.append(merged)
    return out


def book(first, latest, games, log_book, now):
    """A day with nothing else on it gets the book: the season record of every play, graded through yesterday so
    the numbers hold all day."""
    today = eastern_date(now)
    if now < at(today, BOOK_FROM):
        return None
    for entry in log_book.get('posts', []):
        if entry.get('cancelledAt') or entry.get('deletedAt') or not entry.get('dueAt'):
            continue
        if eastern_date(gates.when(entry['dueAt'])) == today:
            return None                    # the day already has a post
    rows = [r for r in plays_between(first, latest, games, counted(first, latest), datetime(2000, 1, 1).date(), today - timedelta(days=1))
            if r.get('result') in MARKS]
    if not rows:
        return None
    lines = [kind_line(name, rec, rows) for name, rec in by_kind(rows)]
    if len(lines) < 2:
        lines = []                         # one kind only: its line would repeat the season's
    through = today - timedelta(days=1)
    # The day it is graded through is named, so two quiet days in a row never post the same text (X refuses a
    # repeated post, and the same words twice read like a bot).
    head = f"Season through {through:%b} {through.day}: {headline(rows)}"
    tail = leagues(rows)
    return {'key': f'book:day:{today.isoformat()}', 'card': HOUSE_CARDS + 'kitchen-book-neon.png', 'kind': 'book',
            'text': fit(lines, head, tail.strip(), head_sep='\n'), 'due': max(at(today, BOOK_AT), now + timedelta(minutes=2)),
            'stale': at(today, BOOK_UNTIL)}


CASHED_FRESH = timedelta(hours=3)          # normal live reaction window
RESULT_RECOVERY_FRESH = timedelta(hours=72)  # recovery matches the monitored individual-Final window
LADDER_CASHED_FRESH = timedelta(hours=24)  # the Climb is a continuing story; an overnight final advances next morning
LADDER_MORNING = (9, 5)                    # a result first verified during quiet hours joins the morning sweep
QUIET = ((1, 0), (9, 0))                   # Eastern: after 1:00 AM, the morning receipt carries those wins
HANDLE = 'keenkooks'


def ladder_result_card_key(key, corrected_at=None):
    name = f'ladder-result-{key}'
    if corrected_at:
        import hashlib
        name += '-correction-' + hashlib.sha256(corrected_at.encode()).hexdigest()[:10]
    return name


def mirrored_final(key):
    return str(key).startswith(('cashed:', 'burnt:', 'ladder-loss:NBA-', 'ladder-push:NBA-', 'ladder-void:NBA-'))


def near_miss(pick):
    """The owner-approved honest bad-beat band; a normal loss stays on the Final only."""
    if str(pick.get('result') or '').lower() != 'loss':
        return False
    value, line = pick.get('actualValue'), pick.get('line')
    if not isinstance(value, (int, float)) or not isinstance(line, (int, float)):
        return False
    miss = result_display.line_distance(pick, value)
    market = str(pick.get('market') or '')
    if market in ('recYds', 'rushYds', 'passYds'):
        return miss <= 3
    if market in ('rec', 'car', 'att', 'cmp'):
        # Half-point count markets settle on whole-number stats. A 1.5 margin
        # is one outcome beyond the winning threshold (for example UNDER
        # 14.5 finishing on 16), which is the owner's "one catch" band.
        return miss <= 1.5
    if str(pick.get('marketType') or '').lower() in ('spread', 'total'):
        return miss <= 2
    return False


def result_card_key(pick):
    base = f"{'cooked' if pick.get('result') == 'win' else 'burnt'}-{pick['id']}"
    if pick.get('settlementBasis') == 'published-unit-stake-v1':
        base = base.replace(':', '-')
    if pick.get('correctedAt'):
        import hashlib
        base += '-correction-' + hashlib.sha256(str(pick['correctedAt']).encode()).hexdigest()[:10]
    return f'{base}-ticket' if has_fun_final(pick) else base


def nba_fun_final_id(pick):
    prefix = 'cashed' if pick.get('result') == 'win' else 'burnt'
    if pick.get('parlayType') == 'ladder' and pick.get('result') != 'win':
        prefix = f"ladder-{pick['result']}"
    key = f'{prefix}:{pick["id"]}'
    if pick.get('correctedAt'):
        import hashlib
        key += ':' + hashlib.sha256(pick['correctedAt'].encode()).hexdigest()[:10]
    return key


def neutral_straight(pick):
    """Football pushes have a recorded final value; an explicit void may lack a stat."""
    return (pick.get('league') in ('NFL', 'CFB') and pick_card.play_kind(pick) in ('player', 'team')
            and (pick.get('result') == 'void' or
                 pick.get('result') == 'push' and isinstance(pick.get('actualValue'), (int, float))))


def supports_neutral_fun_final(pick):
    return pick.get('family') == 'NBA-alts' or pick.get('selectionMethod') == 'sourced-prop-ticket-v1'


def has_fun_final(pick):
    """A fun ticket needs a stored grade for every original leg."""
    legs = pick.get('legs') or []
    if stores_leg_grades(pick):
        return pick_card.play_kind(pick) == 'parlay' and bool(legs) and len(leg_results(pick)) == len(legs)
    actual = str(pick.get('actual') or '')
    parts = [part.strip().lower() for part in actual.partition(':')[2].split(',')]
    if pick_card.play_kind(pick) == 'parlay' and legs and re.fullmatch(r'all \d+ legs won', actual.strip().lower()):
        return len(leg_results(pick)) == len(legs)   # a clean sweep gets the COOKED card (owner, Dec 5)
    return (pick_card.play_kind(pick) == 'parlay' and bool(legs)
            and actual.lower().startswith('legs:') and len(parts) == len(legs)
            and all(part in MARKS for part in parts))


def result_cards(first, latest, games, now, log_book=None, days=CARD_HISTORY_DAYS):
    """Cooked/Burnt cards still needed by a fresh or already-recorded result post.

    This intentionally does not backfill art for old text-only reactions. Posted
    attachments are immutable, and a historical result must never acquire new art
    merely because the site was rebuilt.
    """
    cutoff = now - timedelta(days=days)
    unit_rows = {row['id']: row for row in unit_fun_rows(now, log_book=log_book or {})}
    first = dict(first, **unit_rows)
    posted, originals, text_only = {}, set(), set()
    for entry in (log_book or {}).get('posts', []):
        key = str(entry.get('id') or '')
        if (unit_rows.get(key, {}).get('family') == 'NBA-alts'
                and (entry.get('discord') or {}).get('state') == 'sent'):
            originals.add(key)
        if (entry.get('kind') == 'buffer:play' and confirmed_discord(entry.get('discord') or {})
                and key in first and neutral_straight(dict(first[key], **latest.get(key, {})))):
            originals.add(key)
        if ((entry.get('kind') == 'buffer:play' or entry.get('id') in unit_rows)
                and entry.get('tweetId') and entry.get('sentAt')
                and not entry.get('cancelledAt') and not entry.get('deletedAt')):
            originals.add(key)
        if (key.startswith(('cashed:', 'burnt:')) and entry.get('sentAt')
                and not (entry.get('card') or entry.get('cardKey'))):
            text_only.add(key.split(':', 1)[1])
        if key.startswith(('cashed:', 'burnt:')) and (entry.get('card') or entry.get('cardKey')) \
                and not entry.get('cancelledAt') and not entry.get('deletedAt'):
            from buffer_post import quote_source_id
            source_id = quote_source_id(key)
            posted[source_id] = entry.get('cardKey')
            originals.add(source_id)  # an already-recorded card is durable proof of the historical route
    out = []
    for key, original in first.items():
        pick = dict(original, **latest.get(key, {}))
        fun_final = has_fun_final(pick) and key not in text_only
        has_straight_art = pick_card.play_kind(pick) in ('player', 'team')
        if key not in originals or not pick.get('settledAt') or not (fun_final or has_straight_art):
            continue
        if pick.get('result') not in ('win', 'loss') and not neutral_straight(pick) and not (fun_final and supports_neutral_fun_final(pick)
                                                              and pick.get('result') in MARKS):
            continue
        try:
            settled = gates.when(pick['settledAt'])
            if settled < cutoff or (key not in posted and settled < now - RESULT_RECOVERY_FRESH):
                continue
        except (TypeError, ValueError):
            continue
        game = games.get((pick.get('gameIds') or [None])[0])
        if fun_final or (game and (neutral_straight(pick) or isinstance(pick.get('actualValue'), (int, float)))):
            if pick.get('family') == 'NBA-alts':
                out.append({'card': result_card_key(pick), 'pick': pick, 'game': game})
            else:
                out.append({'card': posted.get(key) or result_card_key(pick), 'pick': pick, 'game': game})
            if pick.get('family') != 'NBA-alts' and pick.get('correctedAt') and posted.get(key):
                out.append({'card': result_card_key(pick), 'pick': pick, 'game': game})
    return out


def ladder_result_cards(first, latest, now, days=CARD_HISTORY_DAYS):
    """Recently settled Climb rungs whose result graphics must remain live for Buffer and Discord."""
    cutoff = now - timedelta(days=days)
    out = []
    for key, original in first.items():
        pick = dict(original, **latest.get(key, {}))
        if pick_card.play_kind(pick) != 'ladder' or not pick.get('result') or not pick.get('settledAt'):
            continue
        try:
            if gates.when(pick['settledAt']) < cutoff:
                continue
        except (TypeError, ValueError):
            continue
        out.append({'card': ladder_result_card_key(key, pick.get('correctedAt')), 'pick': pick})
    return out


def win_reaction(pick, games=None):
    """Owner-written win copy selected only from the stored result and settled margin."""
    import hashlib
    import result_display
    play = label(pick, games)
    stat = result_display.stat_line(pick)
    direction = str(pick.get('direction') or '').lower()
    value, line = pick.get('actualValue'), pick.get('line')
    market_type = pick.get('marketType')
    if market_type == 'spread' and (detail := result_display.spread_detail(pick)):
        return f'✅ {play}. {detail}.'
    if market_type == 'total' and not stat:
        scores = re.findall(r'\b(\d{1,3})\b', result_display.clean_actual(pick))
        return f"✅ {play}. Went {scores[-2]}-{scores[-1]}." if len(scores) >= 2 else f'✅ {play}.'
    if not stat:
        return f'✅ {play}.'
    if pick.get('lateCrossing') or str(pick.get('crossedAt') or '').lower() in ('4', 'q4', '4th'):
        return f'Took till the 4th. ✅ {play}. He had {stat}.'
    if direction == 'under':
        return f'✅ {play}. He had {stat}.'
    margin = abs(float(value) - float(line)) if isinstance(value, (int, float)) and isinstance(line, (int, float)) else None
    if margin is not None and (margin >= 10 or (line and margin / abs(float(line)) >= .40)):
        return f'Not close. ✅ {play}. He had {stat}.'
    if margin is not None and line and margin / abs(float(line)) <= .10:
        return f'Sweated that one. ✅ {play}. Finished with {stat}.'
    opener = ('CASH IT.', 'There we go.')[int(hashlib.sha1(str(pick.get('id')).encode()).hexdigest(), 16) % 2]
    return f'{opener} ✅ {play}. He had {stat}.'


def burnt_reaction(pick, games=None):
    """Plain, factual near-miss copy; overtime is named only when stored play-by-play proves it."""
    import result_display
    play = label(pick, games)
    overtime = result_display.overtime_detail(pick)
    if overtime:
        return f'{play}. {overtime}. Pain.'
    detail = result_display.detail(pick)
    if not detail and isinstance(pick.get('actualValue'), (int, float)) and isinstance(pick.get('line'), (int, float)):
        detail = f"missed by {result_display.line_distance(pick, pick['actualValue']):g}"
    return f'{play}. {detail}. Pain.' if detail else f'{play}. One short. Pain.'


def cashed(first, latest, games, log_book, now, fresh_window=None):
    """A win or owner-defined near miss that went out on X gets its reviewed result card and quotes the original.
    Every Climb result is its own continuing-story post: a win advances it, a loss
    shows what stayed banked and starts the next climb at $50, and a push keeps the rung open. The result card remains
    eligible through the next morning, so a late final cannot silently miss the story. Ordinary losses still wait for
    the honest morning receipt."""
    local = now.astimezone(gates.EASTERN)
    minute = local.hour * 60 + local.minute
    quiet = QUIET[0][0] * 60 + QUIET[0][1] <= minute < QUIET[1][0] * 60 + QUIET[1][1]
    unit_rows = {row['id']: row for row in unit_fun_rows(now, log_book=log_book)}
    first = dict(first, **unit_rows)
    out = []
    for entry in log_book.get('posts', []):
        key = entry.get('id')
        if ((entry.get('kind') != 'buffer:play' and key not in unit_rows) or not entry.get('tweetId')
                or entry.get('cancelledAt') or entry.get('deletedAt') or key not in first):
            continue
        pick = dict(first[key], **latest.get(key, {}))
        result = str(pick.get('result') or '').lower()
        starts = [games[g]['kickoff'] for g in pick.get('gameIds') or [] if games.get(g, {}).get('kickoff')]
        if quiet_parlay_result(pick) or result_display.individual_final_suppressed(pick, min(starts, default=None)):
            continue
        ladder = pick_card.play_kind(pick) == 'ladder'
        fun_final = has_fun_final(pick)
        nba_fun = pick.get('family') == 'NBA-alts' and (fun_final or ladder)
        neutral = neutral_straight(pick)
        if not pick.get('settledAt') or (result not in ('win', 'loss') and not ladder and not neutral
                and not (result in ('push', 'void') and supports_neutral_fun_final(pick) and fun_final)):
            continue
        settled_at = gates.when(pick['settledAt'])
        fresh = LADDER_CASHED_FRESH if ladder else (fresh_window or CASHED_FRESH)
        if not now - fresh < settled_at <= now:
            continue
        parlay = pick_card.play_kind(pick) == 'parlay'
        price = f"({int(pick['odds']):+d}, {pick.get('book')})"
        head = win_reaction(pick, games)
        what = ''
        if parlay:
            head, what = f"✅ {int(pick['odds']):+d} {label(pick, games)} cashed ({pick.get('book')})", ''
            if repriced_odds(pick) is not None:
                head = f"✅ My {label(pick, games)} cashed. {fun_final_price(pick)}."
            elif result == 'win':
                head = cooked_head(pick, games) or head
            what = cashed_legs(pick, head)
        card = (result_card_key(pick) if neutral or fun_final or (not ladder and isinstance(pick.get('actualValue'), (int, float))
                and pick_card.play_kind(pick) in ('player', 'team')) else None)
        post_key = f'cashed:{key}'
        due = now
        if ladder:
            head, what = ladder_result(pick)
            card = ladder_result_card_key(key, pick.get('correctedAt'))
            if result != 'win':
                post_key = f'ladder-{result}:{key}'
            # A late game verified before the owner's 1:00 AM cutoff is still
            # a live result and goes out now. Only a result first seen during
            # quiet hours waits for the morning sweep.
            if quiet:
                due = at(eastern_date(now), LADDER_MORNING)
        elif result == 'loss':
            post_key = f'burnt:{key}'
            head = (f'❌ {price} {label(pick, games)}. {result_detail(pick)}.'
                    if fun_final else burnt_reaction(pick, games))
        if neutral:
            post_key = f'burnt:{key}'
            outcome = 'PUSH' if result == 'push' else 'VOID'
            actual = result_display.clean_actual(pick)
            head = f"➖ {outcome} · {label(pick, games)} {price}. Net 0.00u."
            what = actual
        if fun_final and result in ('push', 'void'):
            head = f'➖ {price} {label(pick, games)} {result}. {result_detail(pick)}.'
            post_key = f'burnt:{key}'
        if nba_fun:
            post_key = nba_fun_final_id(pick)
            if pick.get('correctedAt'):
                head = 'Correction\n' + head
        if quiet and not ladder:
            # Quiet hours hold delivery, not admission. Queue a fresh morning
            # result before the play batch takes every slot until it expires.
            due = at(eastern_date(now), LADDER_MORNING)
            if due >= settled_at + fresh:
                continue
        league = str(key).split('-')[0]
        tag = x_post.TAGS.get(league, '')
        # Buffer attaches the confirmed original tweet as native quote metadata.
        # Keeping the URL out of the caption is an owner requirement.
        text = '\n'.join(x for x in (head, what, tag) if x)
        out.append({'key': post_key, 'kind': 'cashed', 'card': card, 'text': text, 'due': due,
                    'stale': settled_at + fresh})
    return out


def cooked_head(pick, games=None):
    """The first line when every leg of a ticket hit (owner, Dec 3: "more hype when we hit parlays").

    Empty unless each original leg has a stored win, so a ticket that cashed with a void or pushed leg keeps
    the plain line that says what happened.
    """
    marks = leg_results(pick)
    legs = pick.get('legs') or []
    if pick.get('result') != 'win' or not legs or len(marks) != len(legs) or any(mark != 'win' for mark in marks):
        return ''
    name = label(pick, games)
    name = 'parlay' if name.endswith('-leg parlay') else 'lotto' if name.endswith('-leg lotto') else name
    # Owner, Dec 5: "You gotta go hype that parlay up WAY MORE."
    # Owner, Dec 19: "hype those up like 25 or 50 wins x. Whatever you put on the [p]lay." The card's own example.
    return (f"COOKED 🔥🍳 {int(pick['odds']):+d} {name.upper()} CASHED, {len(legs)} for {len(legs)} ({pick.get('book')})"
            f"\n{example_won(pick)} 💸")


def example_won(pick):
    """'$50 WON $182': the same example stake its ticket card printed, as profit."""
    import ticket_cards
    import ticket_kit
    lead, won, _ = ticket_kit.example_line(
        pick['odds'], past=True,
        stake=ticket_cards.example_stake({'parlayStyle': pick.get('parlayStyle'), 'lotto': label(pick).endswith('lotto')}))
    return f'{lead} {won}'


COOKED_CLOSER = 'Who cashed with me? 💰'


def leg_made(pick, index):
    """'had 26' for a settled player leg, 'won by 7' for a side that won; empty when the final was not saved."""
    legs, actuals = pick.get('legs') or [], pick.get('settlementLegActuals')
    if not isinstance(actuals, list) or len(actuals) != len(legs) or not isinstance(legs[index], dict):
        return ''
    leg, actual = legs[index], actuals[index]
    if type(actual) not in (int, float):
        return ''
    if leg.get('athleteId'):
        return f'had {actual:g}'
    return f'won by {actual:g}' if leg.get('marketType') in ('moneyline', 'spread') and actual > 0 else ''


def cashed_legs(pick, head):
    """Name each leg of a cashed ticket in the words, as searchable as the card (owner, Dec 1).

    A void or pushed leg is marked as removed. Each winning leg says what the player finished with when that
    fits X; otherwise the legs go out by name alone. Empty when a leg has no saved title or the plain list
    would not fit; the card still shows every leg.
    """
    legs = pick.get('legs') or []
    results = pick.get('settlementLegResults')
    if not isinstance(results, list) or len(results) != len(legs):
        results = [None] * len(legs)
    cooked = str(head or '').startswith('COOKED')
    lines, finals = [], []
    for index, (leg, result) in enumerate(zip(legs, results)):
        title = leg.get('title') if isinstance(leg, dict) else leg if isinstance(leg, str) else None
        if not title or not str(title).strip():
            return ''
        mark = '➖ ' if result in ('void', 'push') else '✅ ' if cooked else ''
        lines.append(f"{mark}{str(title).strip()}")
        made = leg_made(pick, index) if result == 'win' else ''
        finals.append(f"{lines[-1]} ({made})" if made else lines[-1])
    tag = x_post.TAGS.get(str(pick.get('league') or pick.get('id', '')).split('-')[0], '')
    options = ('\n'.join(finals), '\n'.join(lines))
    if cooked:
        options = tuple(f'{what}\n\n{COOKED_CLOSER}' for what in options) + options
    for what in dict.fromkeys(options):
        if lines and recap_fits('\n'.join(x for x in (head, what, tag) if x)):
            return what
    return ''


def ladder_result(pick):
    """(head, body) for one settled rung: advance, restart with the bank protected, or keep riding."""
    import social_units
    info = pick.get('ladder') or {}
    if social_units.hide_climb_amounts(pick):
        result = pick.get('result') or 'win'
        mark = MARKS[result]
        title = f"{mark} Climb #{info.get('run', 1)} · Step {info.get('step', 1)}"
        status = {'win': 'Cashed', 'loss': 'Stopped here', 'push': 'Push', 'void': 'Void'}[result]
        return f'{title} · {status}', daily_climb_row(pick, include_units=False)['dailyActual']
    full = info.get('fullRollover')
    from ticket_kit import money as dollar_amount
    money = dollar_amount if full else social_units.climb if social_units.active(pick) else pick_card.dollars
    cast = float if full else int
    name = 'Climb' if full else '80/20 Climb'
    result = str(pick.get('result') or 'win').lower()
    returned = cast(info.get('payout') or 0)
    bank_this = int(info.get('bankThisWin') if info.get('bankThisWin') is not None else round(returned * 0.20))
    banked_after = int(info.get('bankedAfter') if info.get('bankedAfter') is not None else (info.get('banked') or 0) + bank_this)
    next_stake = cast(info.get('nextStake') if info.get('nextStake') is not None else returned - bank_this)
    total = cast(info.get('totalAfter') if info.get('totalAfter') is not None else banked_after + next_stake)
    stake, won = money(info.get('stake')), money(returned)
    heading = f"{money(info['start'])} to {money(info['goal'])} Climb\n" if full else ''
    slow = social_units.low_slow(info)
    if result == 'win' and (pick.get('settlementCorrection') or {}).get('closesRun'):
        # Owner-approved correction to a win for a run the owner had already closed (Dec 16): say so, never "rides on".
        what = (f"Christmas Tasting Menu course {info.get('step', 1)}" + (f" ({info['course']})" if info.get('course') else '')
                if info.get('course') else f"Climb #{info.get('run', 1)} step {info.get('step', 1)}")
        return (f"Correction: {what} won, {won} back, after the official stats were corrected.",
                'That run stays closed where it stood; the live challenge carries on.')
    if slow and result == 'win':
        # Owner, Dec 11: Low & Slow, the Christmas roast. Each win is an oven hour; $1,000 is Done.
        if total >= (info.get('finish') or info.get('goal') or 1000):
            return (f"🔥 LOW & SLOW IS DONE: {money(info.get('start', 50))} → {money(total)} in {info.get('step', 1)} hours",
                    "The Christmas roast came out of the oven. Every hour on the record.")
        return (f"🔥 Low & Slow hour {info.get('step', 1)} cooked ✅ {won} back.",
                f"The whole return rides into hour {info.get('step', 1) + 1}. Next stop: {money(info.get('finish') or 1000)}.")
    if result == 'win' and info.get('course') == 'Dessert' and total < (info.get('finish') or 1000):
        return (f"🍰 DESSERT IS SERVED: {money(info.get('start', 50))} → {money(total)} in {info.get('step', 1)} courses",
                f"We don't stop at dessert. The whole return rides on to {money(info.get('finish') or 1000)}.")
    if result == 'win' and total >= (info.get('finish') or info.get('goal') or 1000):
        return (f"{heading}🪜 {name} complete: {money(info.get('start', 50))} → {money(total)} in {info.get('step', 1)} steps",
                '' if full else f"{money(banked_after)} banked along the way.")
    if result == 'win':
        return (f"{heading}Step {info.get('step', 1)} cashed ✅ {won} back.",
                (f"Full return rides on step {info.get('step', 1) + 1}." if full else
                 f"{money(bank_this)} to the bank, {money(next_stake)} rides on step {info.get('step', 1) + 1}."))
    if result == 'loss':
        marks = leg_results(pick)
        legs = pick.get('legs') or []
        saved_marks = pick.get('settlementLegResults')
        if pick.get('league') == 'NBA' and isinstance(saved_marks, list) and len(saved_marks) == len(legs):
            marks = saved_marks  # A decisive loss can settle while another game is still open.
        miss = next((leg for index, leg in enumerate(legs) if index < len(marks) and marks[index] == 'loss'), None)
        if miss and pick.get('league') == 'NBA':
            index = marks.index('loss')
            actuals = pick.get('settlementLegActuals') or []
            actual = actuals[index] if index < len(actuals) else None
            detail = ''
            if type(actual) in (int, float):
                if miss.get('athleteId'):
                    import prop_ticket_review
                    stat = prop_ticket_review.STATS['NBA'].get(miss.get('market'), '')
                    detail = f'finished with {actual:g} {stat}'.rstrip()
                elif miss.get('marketType') in ('spread', 'moneyline'):
                    detail = f'won by {actual:g}' if actual > 0 else f'lost by {abs(actual):g}' if actual < 0 else 'tied'
            title = miss.get('title') or 'One leg missed'
            miss_line = f'{title} ({detail}).' if detail else f'{title}.'
        elif miss:
            import result_display
            stat = result_display.stat_line(dict(miss, result='loss'))
            player = (miss.get('player') or result_display.player_name(miss)) if miss.get('athleteId') else ''
            needed = pick_card.plain_number(miss.get('line')) if isinstance(miss.get('line'), (int, float)) else None
            miss_line = ' '.join(part for part in (player, stat or pick_card.short_leg(miss.get('title'))) if part)
            if needed:
                miss_line += f", needed {needed}"
            miss_line += '.'
        else:
            miss_line = 'One leg missed.'
        if slow:
            return f"Low & Slow burnt at hour {info.get('step', 1)}. One shot, and it is over.", miss_line
        if info.get('course'):
            return f"The Christmas Tasting Menu ended at course {info['step']}: {info['course']}.", miss_line
        head = f"{heading}The climb stopped at step {info.get('step', 1)}. {miss_line} Back to {money(info.get('start', 50))}."
        body = f"{money(info['banked'])} stays in the bank." if info.get('banked', 0) else ''
        return head, body
    bank = f" {money(info.get('banked'))} stays in the bank." if info.get('banked', 0) else ''
    return (f"{heading}➖ {name} step {info.get('step', 1)} {result}", f"{stake} rides the same step.{bank}")


def ladder_cashed(pick):
    """Compatibility name for callers and old tests; all rung outcomes now use ladder_result()."""
    return ladder_result(pick)


def house_posts(first, latest, games, log_book, now, log=print):
    """Approved receipts, research and the owner's weekly projection sheet."""
    first = released_first(first, log_book, games)
    out = [dict(r, kind='receipt') for r in ready(first, latest, games, log_book, now)]
    import daily_straight_card
    combined = daily_straight_card.proposal(first, latest, games, log_book, now)
    if combined:
        out.append(combined)
    extra = book(first, latest, games, log_book, now)
    if extra and extra['stale'] > now:
        out.append(extra)
    out += cashed(first, latest, games, log_book, now)
    if eastern_date(now) >= RESEARCH_RETIRED_FROM:
        # Owner, Nov 30: the projection sheets, team-trend cards and "numbers" posts drew about 30 to 90
        # views and read as random. The every-game list replaces them; plays and tickets carry the day.
        return out + growth_posts(first, latest, games, log_book, now, log)
    import research_posts
    import morning_brief
    morning=morning_brief.post(now)
    import sheet
    projection = sheet.post(games, now)
    posted_ids = {row.get('id') for row in log_book.get('posts', [])
                  if not row.get('cancelledAt') and not row.get('deletedAt')}
    if projection and projection['key'] not in posted_ids:
        out.append(projection)
    research = research_posts.post(games, now, log=log)  # one stale-safe editorial research card at most
    # The Wednesday-night TNF preview consumes Thursday's research slot, not
    # Wednesday's ordinary slate research slot.
    research_already = research_posts.already_posted(log_book, research.get('countsFor', eastern_date(now))
                                                     if research else eastern_date(now))
    if morning and morning['stale'] > now and not research_posts.already_posted(log_book,eastern_date(now)):
        out.append(morning)
    elif research and research['stale'] > now and not research_already:
        out.append(research)
    import sports_posts
    sports = sports_posts.post(now)
    if sports:
        out.append(sports)
    import nba_editorial
    out += nba_editorial.posts(now)
    return out + growth_posts(first, latest, games, log_book, now, log)


RESEARCH_RETIRED_FROM = date(2026, 11, 30)


def growth_posts(first, latest, games, log_book, now, log=print):
    """The daily hub post, the evening card, the Prep List and the weekly market receipt."""
    out = []
    # Owner, Nov 29: the daily Today's Menu hub post, after the recap.
    import todays_menu
    try:
        menu = todays_menu.post(first, latest, games, log_book, now)
    except (OSError, KeyError, TypeError, ValueError) as error:
        menu = None
        log(f"Today's Menu unavailable ({type(error).__name__}: {error})")
    if menu:
        out.append(menu)
    # Owner, Dec 2: the recap posts when few people are on X. One evening post repeats the day's posted
    # straights with the running record.
    import tonights_card
    try:
        tonight = tonights_card.post(first, latest, games, log_book, now)
    except (OSError, KeyError, TypeError, ValueError) as error:
        tonight = None
        log(f"Tonight's card unavailable ({type(error).__name__}: {error})")
    if tonight:
        out.append(tonight)
    # Owner, Dec 2: the pinned welcome post, refreshed on listed days with the dated record.
    import welcome_post
    try:
        welcome = welcome_post.post(first, latest, games, log_book, now)
    except (OSError, KeyError, TypeError, ValueError) as error:
        welcome = None
        log(f'Welcome post unavailable ({type(error).__name__}: {error})')
    if welcome:
        out.append(welcome)
    # Owner, Nov 30: the every-game NBA list, until Dec 2. Owner, Dec 2, on the job-change posts that replaced it: "if we
    # arent taking that bet then why would we post it?" The desk reads prep_list.py when it picks; nothing posts from it.
    import every_game
    import prep_list
    try:
        listing = every_game.post(log_book, now) if eastern_date(now) < prep_list.FROM else None
    except (OSError, KeyError, TypeError, ValueError) as error:
        listing = None
        log(f'NBA list unavailable ({type(error).__name__}: {error})')
    if listing:
        out.append(listing)
    # Owner, Dec 1: Monday's market receipt, did the price move our way after we posted.
    import close_receipt
    try:
        receipt = close_receipt.post(log_book, now)
    except (OSError, KeyError, TypeError, ValueError) as error:
        receipt = None
        log(f'Market receipt unavailable ({type(error).__name__}: {error})')
    if receipt:
        out.append(receipt)
    # Owner, Nov 30: stories the X editor wrote from the desk's own numbers.
    import x_story
    try:
        out += x_story.posts(x_story.conf(), log_book, now)
    except (OSError, KeyError, TypeError, ValueError) as error:
        log(f'X stories unavailable ({type(error).__name__}: {error})')
    return out


def guard(receipt):
    problems = x_post.x_style(receipt['text'])
    if x_post.tweet_length(receipt['text']) > x_post.LIMIT:
        problems.append(f"{x_post.tweet_length(receipt['text'])} characters")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--now', help='UTC instant; default now')
    args = parser.parse_args(argv)
    now = gates.when(args.now) if args.now else datetime.now(timezone.utc)
    ctx = gates.Stores().as_of(now)
    found = ready(ctx.first, ctx.latest, ctx.games, x_post.load_log(), now)
    for receipt in found:
        print(f"{receipt['key']}  due {receipt['due'].astimezone(gates.EASTERN):%a %-I:%M %p} ET  card {receipt['card']}.png")
        print(receipt['text'] + '\n')
    if not found:
        print('no receipt is ready')
    return 0


if __name__ == '__main__':
    sys.exit(main())
