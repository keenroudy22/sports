import copy
import io
import json
import sys
import tempfile
import unittest
import urllib.parse
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import boxscores
import kalshi_capture as kc

FIXTURE = json.loads((Path(__file__).parent / 'fixtures' / 'kalshi' / 'listing-2026-11-29.json').read_text())
NOW = datetime(2026, 11, 29, 17, 0, tzinfo=timezone.utc)   # before every fixture kickoff


def market(series, ending):
    return copy.deepcopy(next(m for m in FIXTURE['pages'][series]['markets'] if m['ticker'].endswith(ending)))


def games(folder):
    folder = Path(folder)
    (folder / 'nfl.json').write_text(json.dumps(FIXTURE['nflSlate']))
    (folder / 'nba.json').write_text(json.dumps(FIXTURE['nbaSlate']))
    return kc.load_games(folder / 'nfl.json', folder / 'nba.json')


def rosters():
    return {(r['league'], r['team']): [tuple(p) for p in r['players']] for r in FIXTURE['rosters']}


class Pages:
    """A fake listing: serves the fixture pages, split into `per_page` rows with cursors."""

    def __init__(self, pages=None, per_page=None, endless=False):
        self.pages = copy.deepcopy(pages or FIXTURE['pages'])
        self.per_page, self.endless, self.urls = per_page, endless, []

    def __call__(self, url):
        self.urls.append(url)
        parsed = urllib.parse.urlparse(url)
        query = dict(urllib.parse.parse_qsl(parsed.query))
        assert f'{parsed.scheme}://{parsed.netloc}{parsed.path}' == kc.API
        rows = self.pages.get(query['series_ticker'], {'markets': []})['markets']
        start = int(query.get('cursor') or 0)
        if self.endless:
            return {'cursor': str(start + 1), 'markets': []}
        end = len(rows) if not self.per_page else start + self.per_page
        return {'cursor': str(end) if end < len(rows) else '', 'markets': rows[start:end]}


def summary():
    return {'skipped': Counter(), 'unmatchedEvents': set()}


def build(now=NOW, folder=None):
    with tempfile.TemporaryDirectory() as temp:
        slate = games(folder or temp)
    listings = {s: p['markets'] for s, p in FIXTURE['pages'].items()}
    found = summary()
    return {r['gameId']: r for r in kc.build_records(listings, slate, rosters(), now, found)}, found


class ParsingTests(unittest.TestCase):
    def test_real_player_market_reads_its_ticker_title_and_strike(self):
        row = kc.parse_market(market('KXNFLRECYDS', 'NYJIWILLIAMS18-60'), 'KXNFLRECYDS')
        self.assertEqual((row['league'], row['stat'], row['name'], row['code'], row['threshold']),
                         ('NFL', 'recYds', 'Isaiah Williams', 'NYJIWILLIAMS18', 60))
        self.assertEqual((row['day'], row['teams'], row['event']), (date(2026, 11, 29), 'NYJMIA', 'KXNFLRECYDS-26NOV29NYJMIA'))
        self.assertEqual(row['rung'], {'threshold': 60, 'yesBid': 0.03, 'yesAsk': 0.06, 'yesBidSize': 1346.0,
                                       'yesAskSize': 446.0, 'volume': 1859.43, 'openInterest': 1859.43})

    def test_every_observed_market_parses_including_accents_and_suffixes(self):
        for series, page in FIXTURE['pages'].items():
            for item in page['markets']:
                kc.parse_market(item, series)
        self.assertEqual(kc.parse_market(market('KXNBAPTS', 'DENNJOKIC15-25'), 'KXNBAPTS')['name'], 'Nikola Jokić')
        self.assertEqual(kc.parse_market(market('KXNBA3PT', 'BOSHGONZALEZ28-2'), 'KXNBA3PT')['stat'], 'fg3m')

    def test_game_lines_use_the_ticker_number_as_at_least(self):
        spread = kc.parse_market(market('KXNFLSPREAD', 'KCLAR-LAR3'), 'KXNFLSPREAD')
        self.assertEqual((spread['stat'], spread['code'], spread['threshold'], spread['day']),
                         ('spread', 'LAR', 3, date(2026, 12, 3)))
        total = kc.parse_market(market('KXNBATOTAL', 'MINSAC-227'), 'KXNBATOTAL')
        self.assertEqual((total['stat'], total['code'], total['threshold']), ('total', None, 227))

    def test_inconsistent_or_unexpected_markets_are_refused(self):
        base = market('KXNFLRECYDS', 'NYJIWILLIAMS18-60')
        cases = {'strike': dict(base, floor_strike=60.5), 'shape': dict(base, strike_type='less'),
                 'status': dict(base, status='closed'), 'price': dict(base, yes_bid_dollars='1.20'),
                 'title': dict(base, title='Isaiah Williams: 50+ receiving yards')}
        cases['ticker'] = dict(base, event_ticker='KXNFLRECYDS-26FEB30NYJMIA',
                               ticker='KXNFLRECYDS-26FEB30NYJMIA-NYJIWILLIAMS18-60')
        missing = dict(base)
        del missing['open_interest_fp']
        cases['price '] = missing
        for reason, item in cases.items():
            with self.assertRaises(ValueError, msg=reason) as caught:
                kc.parse_market(item, 'KXNFLRECYDS')
            self.assertEqual(str(caught.exception), reason.strip())
        with self.assertRaises(ValueError):
            kc.parse_market(base, 'KXNFLREC')      # a receiving-yards title is not a receptions market
        with self.assertRaises(ValueError):
            kc.parse_market(dict(market('KXNFLTOTAL', 'KCLAR-45'), floor_strike=45.5), 'KXNFLTOTAL')

    def test_name_key_matches_book_spellings(self):
        self.assertEqual(kc.name_key('Nikola Jokić'), kc.name_key('Nikola Jokic'))
        self.assertEqual(kc.name_key('Kyle Pitts Sr.'), kc.name_key('Kyle Pitts'))
        self.assertEqual(kc.name_key('C.J. Stroud'), kc.name_key('CJ Stroud'))
        self.assertEqual(kc.name_key("Ja'Marr Chase"), kc.name_key('JaMarr Chase'))
        self.assertNotEqual(kc.name_key('Josh Allen'), kc.name_key('Josh Allen Jr Smith'))


class MappingTests(unittest.TestCase):
    def test_events_map_by_eastern_date_and_kalshi_team_codes(self):
        with tempfile.TemporaryDirectory() as temp:
            slate = games(temp)
        found = lambda league, day, block: (kc.match_event(league, day, block, slate) or [{}])[0].get('id')
        self.assertEqual(found('NFL', date(2026, 11, 29), 'TENJAC'), 'NFL-401873090')     # JAX is JAC
        self.assertEqual(found('NFL', date(2026, 11, 29), 'LVCLE'), 'NFL-401873086')      # 01:20Z kickoff, Eastern Nov 29
        self.assertEqual(found('NFL', date(2026, 12, 3), 'KCLAR'), 'NFL-401873096')
        self.assertEqual(found('NBA', date(2026, 11, 29), 'BOSSAS'), 'NBA-401910052')     # SA is SAS
        self.assertIsNone(found('NFL', date(2026, 11, 29), 'JACTEN'))                     # never reversed
        self.assertIsNone(found('NFL', date(2026, 11, 30), 'TENJAC'))                     # wrong date
        self.assertIsNone(found('NBA', date(2026, 11, 29), 'TENJAC'))                     # wrong league

    def test_players_map_only_when_exactly_one_rostered_teammate_matches(self):
        people = {('NFL', '20'): [('1', 'Isaiah Williams')], ('NFL', '15'): [('2', 'Isaiah Williams')]}
        self.assertEqual(kc.athlete_for('Isaiah Williams', ['20'], people, 'NFL'), '1')
        self.assertIsNone(kc.athlete_for('Isaiah Williams', ['20', '15'], people, 'NFL'))
        people[('NFL', '20')].append(('3', 'Isaiah Williams Jr.'))
        self.assertIsNone(kc.athlete_for('Isaiah Williams', ['20'], people, 'NFL'))
        self.assertIsNone(kc.athlete_for('Isaiah Williams', ['20'], people, 'NBA'))

    def test_records_carry_ids_team_from_the_ticker_and_unmatched_names_stay_names(self):
        records, _ = build()
        nyj = records['NFL-401873089']
        self.assertEqual(nyj['players']['Isaiah Williams'],
                         {'athleteId': '4569371', 'team': 'NYJ', 'code': 'NYJIWILLIAMS18'})
        self.assertEqual(records['NFL-401873090']['players']['LeQuint Allen Jr.']['team'], 'JAX')
        self.assertEqual(records['NBA-401910057']['players']['Nikola Jokić']['athleteId'], '3112335')
        people = rosters()
        people[('NFL', '20')] = [p for p in people[('NFL', '20')] if p[1] != 'Braelon Allen']
        with tempfile.TemporaryDirectory() as temp:
            slate = games(temp)
        listings = {s: p['markets'] for s, p in FIXTURE['pages'].items()}
        nyj = {r['gameId']: r for r in kc.build_records(listings, slate, people, NOW, summary())}['NFL-401873089']
        self.assertEqual(nyj['players']['Braelon Allen'], {'athleteId': None, 'team': 'NYJ', 'code': 'NYJBALLEN0'})
        self.assertIn('Braelon Allen', nyj['markets']['recYds'])

    def test_started_and_unlisted_games_are_not_recorded(self):
        records, found = build(now=datetime(2026, 11, 29, 18, 30, tzinfo=timezone.utc))
        self.assertNotIn('NFL-401873089', records)            # NYJ @ MIA kicked off at 18:00Z
        self.assertIn('NFL-401873096', records)               # KC @ LAR is Thursday
        self.assertIn('NBA-401910057', records)
        self.assertGreater(found['skipped']['NFL started'], 0)
        pages = copy.deepcopy(FIXTURE['pages'])
        moved = pages['KXNFLTOTAL']['markets'][0]
        moved['event_ticker'] = 'KXNFLTOTAL-26NOV29BUFDAL'
        moved['ticker'] = 'KXNFLTOTAL-26NOV29BUFDAL-' + moved['ticker'].rsplit('-', 1)[1]
        with tempfile.TemporaryDirectory() as temp:
            slate = games(temp)
        found = summary()
        kc.build_records({s: p['markets'] for s, p in pages.items()}, slate, rosters(), NOW, found)
        self.assertEqual(found['unmatchedEvents'], {'KXNFLTOTAL-26NOV29BUFDAL'})


class LadderTests(unittest.TestCase):
    def test_record_shape(self):
        records, _ = build()
        record = records['NFL-401873089']
        self.assertEqual(set(record), {'league', 'gameId', 'season', 'kickoff', 'retrievedAt', 'source', 'sourceUrl',
                                       'kalshiEvent', 'series', 'players', 'markets', 'hash'})
        self.assertEqual((record['league'], record['season'], record['kickoff'], record['source'], record['kalshiEvent']),
                         ('NFL', 2026, '2026-11-29T18:00Z', 'kalshi', 'NYJMIA'))
        self.assertEqual(record['series'], ['KXNFLPASSYDS', 'KXNFLREC', 'KXNFLRECYDS', 'KXNFLRSHYDS',
                                            'KXNFLSPREAD', 'KXNFLTOTAL'])
        self.assertEqual(sorted(record['markets']), ['rec', 'recYds'])
        ladder = record['markets']['recYds']['Isaiah Williams']
        self.assertEqual([r['threshold'] for r in ladder], [10, 15, 20, 25, 30, 40, 50, 60])
        self.assertEqual(set(ladder[0]), {'threshold', 'yesBid', 'yesAsk', 'yesBidSize', 'yesAskSize',
                                          'volume', 'openInterest'})
        self.assertEqual(record['hash'], boxscores.content_hash(record))
        self.assertEqual(records['NBA-401910057']['season'], 2027)

    def test_game_lines_key_spreads_by_our_abbreviation_and_totals_by_game(self):
        records, _ = build()
        lar = records['NFL-401873096']['markets']
        self.assertEqual(sorted(lar), ['spread', 'total'])
        self.assertEqual(sorted(lar['spread']), ['KC', 'LAR'])
        self.assertEqual([r['threshold'] for r in lar['total']['game']], [42, 43, 44, 45, 46, 47])
        self.assertEqual(sorted(records['NBA-401910060']['markets']['spread']), ['MIN', 'SAC'])
        self.assertEqual(records['NBA-401910060']['players'], {})

    def test_two_different_quotes_for_one_rung_keep_neither(self):
        pages = copy.deepcopy(FIXTURE['pages'])
        twin = dict(market('KXNFLRECYDS', 'NYJIWILLIAMS18-30'), yes_bid_dollars='0.1000')
        pages['KXNFLRECYDS']['markets'].append(twin)
        with tempfile.TemporaryDirectory() as temp:
            slate = games(temp)
        found = summary()
        record = {r['gameId']: r for r in kc.build_records({s: p['markets'] for s, p in pages.items()},
                                                           slate, rosters(), NOW, found)}['NFL-401873089']
        self.assertNotIn(30, [r['threshold'] for r in record['markets']['recYds']['Isaiah Williams']])
        self.assertEqual(found['skipped']['NFL conflicting rung'], 1)


def rung(threshold, bid, ask, bid_size=100.0, ask_size=100.0):
    return {'threshold': threshold, 'yesBid': bid, 'yesAsk': ask, 'yesBidSize': bid_size, 'yesAskSize': ask_size,
            'volume': 0.0, 'openInterest': 0.0}


def record_of(ladder, stat='recYds', name='Test Player', athlete='99'):
    return {'players': {name: {'athleteId': athlete, 'team': 'NYJ', 'code': 'NYJTPLAYER1'}},
            'markets': {stat: {name: ladder}}}


class FairOverTests(unittest.TestCase):
    def test_real_ladder_reads_the_matching_rung_and_interpolates_between(self):
        record = build()[0]['NFL-401873089']
        self.assertEqual(kc.fair_over(record, 'recYds', 'Isaiah Williams', 24.5), 0.265)       # the 25+ rung
        self.assertEqual(kc.fair_over(record, 'recYds', 'Isaiah Williams', 27.5), 0.238)       # 28: 3/5 from 25 to 30
        self.assertEqual(kc.fair_under(record, 'recYds', 'Isaiah Williams', 27.5), 0.762)
        self.assertEqual(kc.fair_over(record, 'recYds', 'Isaiah Williams', 9.5), 0.545)
        self.assertEqual(kc.fair_over(record, 'recYds', 'Isaiah Williams', 59.5), 0.045)

    def test_never_extrapolates_beyond_usable_thresholds(self):
        record = build()[0]['NFL-401873089']
        self.assertIsNone(kc.fair_over(record, 'recYds', 'Isaiah Williams', 8.5))
        self.assertIsNone(kc.fair_over(record, 'recYds', 'Isaiah Williams', 64.5))
        self.assertIsNone(kc.fair_under(record, 'recYds', 'Isaiah Williams', 64.5))

    def test_wide_or_one_sided_rungs_are_not_evidence(self):
        ladder = [rung(10, .60, .62), rung(20, .30, .40), rung(30, .20, .22, bid_size=0)]
        record = record_of(ladder)
        self.assertEqual(kc.fair_over(record, 'recYds', 'Test Player', 9.5), 0.61)
        self.assertIsNone(kc.fair_over(record, 'recYds', 'Test Player', 19.5), 'a 0.10 spread is not usable')
        self.assertIsNone(kc.fair_over(record, 'recYds', 'Test Player', 29.5), 'no bid size')
        self.assertIsNone(kc.fair_over(record, 'recYds', 'Test Player', 14.5), 'only one usable rung')
        exact = record_of([rung(10, .60, .66), rung(20, .30, .37)])
        self.assertEqual(kc.fair_over(exact, 'recYds', 'Test Player', 9.5), 0.63, 'a 0.06 spread still counts')
        self.assertIsNone(kc.fair_over(exact, 'recYds', 'Test Player', 19.5))
        self.assertIsNone(kc.fair_over(record_of([rung(10, .62, .60)]), 'recYds', 'Test Player', 9.5), 'crossed')

    def test_small_violations_are_pooled_and_contradictions_refused(self):
        pooled = record_of([rung(10, .50, .52), rung(15, .52, .54), rung(20, .30, .32)])
        self.assertEqual(kc.fair_over(pooled, 'recYds', 'Test Player', 9.5), 0.52)
        self.assertEqual(kc.fair_over(pooled, 'recYds', 'Test Player', 14.5), 0.52)
        self.assertEqual(kc.fair_over(pooled, 'recYds', 'Test Player', 17.5), 0.394)      # 18: 3/5 from .52 to .31
        values = [kc.fair_over(pooled, 'recYds', 'Test Player', x + .5) for x in range(9, 20)]
        self.assertEqual(values, sorted(values, reverse=True))
        contradicted = record_of([rung(10, .30, .32), rung(15, .60, .62), rung(20, .10, .12)])
        self.assertIsNone(kc.fair_over(contradicted, 'recYds', 'Test Player', 9.5))

    def test_lines_players_and_whole_numbers(self):
        record = record_of([rung(3, .60, .62), rung(4, .40, .42), rung(5, .20, .22)], stat='spread', name='LAR')
        self.assertEqual(kc.fair_over(record, 'spread', 'LAR', 3), 0.41, 'over 3 needs at least 4')
        self.assertEqual(kc.fair_over(record, 'spread', 'LAR', 4), 0.21, 'over 4 needs at least 5')
        self.assertEqual(kc.fair_under(record, 'spread', 'LAR', 4), 0.59, 'under 4 is at most 3; exactly 4 pushes')
        self.assertEqual(kc.fair_over(record, 'spread', 'LAR', 3.5) + kc.fair_under(record, 'spread', 'LAR', 3.5), 1)
        for line in (3.25, 'x', float('nan'), None):
            self.assertIsNone(kc.fair_over(record, 'spread', 'LAR', line))
            self.assertIsNone(kc.fair_under(record, 'spread', 'LAR', line))
        real = build()[0]
        nba = real['NBA-401910057']
        self.assertEqual(kc.fair_over(nba, 'pts', '3112335', 24.5), kc.fair_over(nba, 'pts', 'Nikola Jokić', 24.5))
        self.assertEqual(kc.fair_over(nba, 'pts', 'Nikola Jokic', 24.5), 0.515)               # ESPN spelling
        self.assertIsNone(kc.fair_over(nba, 'reb', 'Nobody Here', 9.5))
        self.assertIsNone(kc.fair_over(nba, 'ast', 'Nikola Jokić', 9.5))
        self.assertIsNone(kc.fair_over(None, 'pts', 'Nikola Jokić', 24.5))


class BudgetTests(unittest.TestCase):
    def clock(self):
        state = {'now': 0.0, 'starts': []}
        def sleep(seconds):
            state['now'] += seconds
        def clock():
            return state['now']
        return state, sleep, clock

    def test_requests_are_bounded_paced_and_first_pages_come_first(self):
        state, sleep, clock = self.clock()
        pages = Pages(endless=True)
        def fetch(url):
            state['starts'].append(state['now'])
            state['now'] += 0.2
            return pages(url)
        budget = kc.Budget(50, fetch=fetch, sleep=sleep, clock=clock)
        complete, outcome = kc.read_series(budget, list(kc.SERIES), log=lambda *_: None)
        self.assertEqual(budget.requests, kc.MAX_REQUESTS, 'asking for 50 still stops at the hard ceiling')
        self.assertEqual(complete, {}, 'a series with unread pages is left out')
        self.assertEqual(set(outcome.values()), {'partial'})
        self.assertTrue(all(b - a >= kc.INTERVAL - 1e-9 for a, b in zip(state['starts'], state['starts'][1:])))
        first = [dict(urllib.parse.parse_qsl(urllib.parse.urlparse(u).query)) for u in pages.urls[:len(kc.SERIES)]]
        self.assertEqual([q['series_ticker'] for q in first], list(kc.SERIES))
        self.assertTrue(all('cursor' not in q and q['status'] == 'open' and q['limit'] == '1000' for q in first))

    def test_pagination_completes_and_a_truncated_series_is_dropped(self):
        _, sleep, clock = self.clock()
        budget = kc.Budget(fetch=Pages(per_page=5), sleep=sleep, clock=clock)
        complete, outcome = kc.read_series(budget, ['KXNFLRECYDS', 'KXNBATOTAL'], log=lambda *_: None)
        self.assertEqual(outcome, {'KXNFLRECYDS': 'complete', 'KXNBATOTAL': 'complete'})
        self.assertEqual([m['ticker'] for m in complete['KXNFLRECYDS']],
                         [m['ticker'] for m in FIXTURE['pages']['KXNFLRECYDS']['markets']])
        self.assertEqual(budget.requests, 3 + 1)
        budget = kc.Budget(3, fetch=Pages(per_page=5), sleep=sleep, clock=clock)
        complete, outcome = kc.read_series(budget, ['KXNFLRECYDS', 'KXNBATOTAL'], log=lambda *_: None)
        self.assertEqual(outcome, {'KXNFLRECYDS': 'partial', 'KXNBATOTAL': 'complete'})
        self.assertEqual(list(complete), ['KXNBATOTAL'])

    def test_failures_and_rate_limits(self):
        _, sleep, clock = self.clock()
        pages = Pages()
        def fetch(url):
            if 'KXNFLREC&' in url + '&':
                raise OSError('down')
            return pages(url)
        complete, outcome = kc.read_series(kc.Budget(fetch=fetch, sleep=sleep, clock=clock),
                                           ['KXNFLREC', 'KXNFLRECYDS'], log=lambda *_: None)
        self.assertEqual(outcome, {'KXNFLREC': 'failed', 'KXNFLRECYDS': 'complete'})
        self.assertEqual(list(complete), ['KXNFLRECYDS'])
        def limited(url):
            raise kc.RateLimited('HTTP 429')
        budget = kc.Budget(fetch=limited, sleep=sleep, clock=clock)
        complete, outcome = kc.read_series(budget, ['KXNFLREC', 'KXNFLRECYDS'], log=lambda *_: None)
        self.assertEqual((complete, budget.requests), ({}, 1), 'a 429 stops every later request')
        self.assertEqual(outcome, {'KXNFLREC': 'unread', 'KXNFLRECYDS': 'unread'})

    def test_http_reads_only_the_public_listing_with_a_generic_agent(self):
        seen = []
        class Response(io.BytesIO):
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
        def urlopen(request, timeout):
            seen.append(request)
            return Response(b'{"cursor": "", "markets": []}')
        _, sleep, clock = self.clock()
        with patch.object(kc.urllib.request, 'urlopen', urlopen):
            kc.Budget(sleep=sleep, clock=clock)({'series_ticker': 'KXNBAPTS', 'status': 'open', 'limit': 1000})
        request = seen[0]
        self.assertTrue(request.full_url.startswith(kc.API + '?'))
        agent = request.get_header('User-agent')
        self.assertTrue(agent.startswith('Mozilla/5.0'))
        for private in ('keen', 'roudy', 'kook', '@', 'http'):
            self.assertNotIn(private, agent.lower())


class StoreTests(unittest.TestCase):
    def capture(self, root, pages=None, now=NOW, dry_run=False):
        with tempfile.TemporaryDirectory() as temp:
            slate = games(temp)
        return kc.capture(now, fetch=pages or Pages(), sleep=lambda s: None, clock=lambda: 0.0, games=slate,
                          rosters=rosters(), root=root, dry_run=dry_run, log=lambda *_: None)

    def test_appends_once_skips_unchanged_and_keeps_every_earlier_line(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'kalshi'
            first = self.capture(root)
            self.assertEqual(first['requests'], len(kc.SERIES))
            self.assertEqual(first['written'], len(first['records']))
            self.assertEqual(sorted(p.name for p in root.iterdir()), ['ledger.json', 'nba-2027.jsonl', 'nfl-2026.jsonl'])
            self.assertEqual(boxscores.verify(root), [])
            ledger = json.loads((root / 'ledger.json').read_text())
            self.assertEqual(ledger, boxscores.ledger(root))
            before = {p.name: p.read_bytes() for p in root.glob('*.jsonl')}
            again = self.capture(root, now=NOW.replace(minute=30))
            self.assertEqual((again['written'], again['unchanged']), (0, len(first['records'])))
            self.assertEqual({p.name: p.read_bytes() for p in root.glob('*.jsonl')}, before)
            pages = copy.deepcopy(FIXTURE['pages'])
            for item in pages['KXNBAPTS']['markets']:
                if item['ticker'].endswith('DENNJOKIC15-25'):
                    item['yes_ask_dollars'] = '0.5300'
            moved = self.capture(root, pages=Pages(pages), now=NOW.replace(minute=45))
            self.assertEqual(moved['written'], 1)
            after = (root / 'nba-2027.jsonl').read_bytes()
            self.assertTrue(after.startswith(before['nba-2027.jsonl']))
            newest = boxscores.read_store(root / 'nba-2027.jsonl')[-1]
            self.assertEqual((newest['gameId'], newest['retrievedAt']), ('NBA-401910057', '2026-11-29T17:45:00Z'))
            self.assertEqual((root / 'nfl-2026.jsonl').read_bytes(), before['nfl-2026.jsonl'])
            self.assertEqual(boxscores.verify(root), [])

    def test_refuses_a_changed_store_and_a_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'kalshi'
            dry = self.capture(root, dry_run=True)
            self.assertTrue(dry['records'])
            self.assertFalse(root.exists())
            text = kc.describe(dry, True)
            self.assertIn('NFL: 5 games matched', text)
            self.assertIn('nothing written', text)
            self.capture(root)
            path = root / 'nfl-2026.jsonl'
            path.write_text(path.read_text().replace('"yesBid":0.03', '"yesBid":0.04', 1))
            pages = Pages()
            with self.assertRaises(SystemExit):
                self.capture(root, pages=pages, now=NOW.replace(minute=30))
            self.assertEqual(pages.urls, [], 'the store is checked before any request')

    def test_command_line_dry_run_passes_through(self):
        calls = []
        def capture(now, dry_run=False):
            calls.append(dry_run)
            return {'requests': 0, 'series': {}, 'records': [], 'written': 0, 'unchanged': 0,
                    'skipped': Counter(), 'unmatchedEvents': set()}
        with patch.object(kc, 'capture', capture), patch('sys.stdout', new_callable=io.StringIO) as out:
            kc.main(['--dry-run'])
        self.assertEqual(calls, [True])
        self.assertIn('nothing written', out.getvalue())


if __name__ == '__main__':
    unittest.main()
