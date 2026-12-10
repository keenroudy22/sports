import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site
from fakegames import game

ROOT = Path(__file__).resolve().parents[1]


class InGameProjectionTests(unittest.TestCase):
    def test_published_numbers_survive_rebuilds_and_only_match_the_original_fixture(self):
        start = datetime.now(timezone.utc).replace(hour=18, minute=0, second=0, microsecond=0)
        pre = start.replace(hour=17)
        game = {'id': 'CBB-1', 'kickoff': build_site.stamp(start),
                'teams': {'away': {'id': '1'}, 'home': {'id': '2'}}}
        projection = {'home': 78.1, 'away': 70.3, 'total': 148.4, 'winProb': .64}
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder) / 'projections.json'
            forecast = {'games': [dict(game, projection=projection)], 'generatedAt': build_site.stamp(pre)}
            build_site.keep_pregame_projections(forecast, {}, cache, pre)
            for status in ('in_progress', 'final'):
                overview = {'games': []}
                build_site.keep_pregame_projections(overview, {'games': [dict(game, status=status)]}, cache, start)
                saved, = overview['startedGames']
                self.assertEqual((saved['projection'], saved['projectedAt']), (projection, build_site.stamp(pre)))
            changed = dict(game, teams={'away': {'id': '3'}, 'home': {'id': '2'}})
            overview = {'games': []}
            build_site.keep_pregame_projections(overview, {'games': [changed]}, cache, start)
            self.assertNotIn('startedGames', overview)


class ContractBonusTests(unittest.TestCase):
    def test_only_sourced_bonus_fields_reach_the_matching_nfl_game(self):
        reports = json.loads((ROOT / 'data/nfl-contract-bonuses.json').read_text())
        game_id, (row,) = next(iter(reports.items()))
        card = {'id': game_id, 'league': 'NFL', 'kickoff': '2026-11-22T21:25Z',
                'home': {'id': '19'}, 'away': {'id': '30'}}
        self.assertEqual(build_site.contract_bonus_rows(card, {
            game_id: [dict(row, privateNote='omit', bonuses=[*row['bonuses'],
                      dict(row['bonuses'][0], amount=-1)]), dict(row, teamId='999'),
                      dict(row, termsSource='http://example.com'), dict(row, reportedOn='2026-11-23')]
        }), [row])
        self.assertEqual(build_site.contract_bonus_rows(dict(card, id='NFL-other'), reports), [])
        self.assertEqual(build_site.contract_bonus_rows(dict(card, league='CFB'), reports), [])

    def test_half_sacks_keep_precision_and_unlisted_players_have_no_profile(self):
        reports = json.loads((ROOT / 'data/nfl-contract-bonuses.json').read_text())
        game_id = 'NFL-401873084'
        hockenson, cashman = (dict(row) for row in reports[game_id])
        sacks, = cashman['bonuses']
        card = {'id': game_id, 'league': 'NFL', 'kickoff': '2026-11-29T18:00Z',
                'home': {'id': '16'}, 'away': {'id': '1'}}
        reports[game_id][1] = dict(cashman, bonuses=[
            sacks, dict(sacks, before=4.25), dict(sacks, label='Receptions'),
            dict(sacks, before=True), dict(sacks, target=float('inf')), dict(sacks, amount=1.5)
        ])
        self.assertEqual(build_site.contract_bonus_rows(card, reports, {hockenson['athleteId']}),
                         [hockenson, dict(cashman, playerPage=False)])

    def test_bonus_index_lists_snapshots_even_when_game_pages_age_out(self):
        reports = json.loads((ROOT / 'data/nfl-contract-bonuses.json').read_text())
        game_id, (report,) = next(iter(reports.items()))
        card = {'id': game_id, 'league': 'NFL', 'kickoff': '2026-11-22T21:25Z',
                'home': {'id': '19', 'abbreviation': 'NYG'}, 'away': {'id': '30', 'abbreviation': 'JAX'}}
        for pages in (set(), {game_id}):
            self.assertEqual(build_site.contract_bonus_index({game_id: card}, reports, pages),
                             [dict(report, matchup='JAX at NYG', team='NYG', kickoff=card['kickoff'],
                                   gameId=game_id, gamePage=bool(pages))])


class MatchupMarketPlayerTests(unittest.TestCase):
    def test_traded_player_uses_unique_pregame_depth_assignment(self):
        now = datetime(2026, 11, 17, 3, tzinfo=timezone.utc)
        fixture = {'league': 'NFL', 'kickoff': '2026-11-17T01:15Z',
                   'home': {'id': '33', 'abbreviation': 'BAL'},
                   'away': {'id': '24', 'abbreviation': 'LAC'}}
        athlete = '2578570'
        index = {athlete: [athlete, 'Jacoby Brissett', 'QB', '22', 'ARI', 'season history']}
        chart = {'status': 'ok', 'checkedAt': '2026-11-17T00:21:19Z',
                 'positions': [{'group': 'QB', 'players': [{'id': athlete, 'name': 'Jacoby Brissett'}]}]}
        entries = build_site.matchup_market_players({athlete}, index, fixture, {'33': chart}, now)
        self.assertEqual(entries, [[athlete, 'Jacoby Brissett', 'QB', '33', 'BAL']])
        self.assertEqual(index[athlete][3:], ['22', 'ARI', 'season history'])
        for unsafe in (dict(chart, checkedAt='2026-11-17T02:00Z'),
                       dict(chart, checkedAt='2026-11-14T23:00Z'), dict(chart, status='failed')):
            self.assertEqual(build_site.matchup_market_players({athlete}, index, fixture, {'33': unsafe}, now),
                             [index[athlete][:5]])
        self.assertEqual(build_site.matchup_market_players({athlete}, index, fixture,
                                                          {'33': chart, '22': chart}, now), [])

    def test_final_box_retains_matchup_team_after_the_depth_chart_refreshes(self):
        now = datetime(2026, 11, 17, 5, tzinfo=timezone.utc)
        fixture = {'id': 'NFL-401873065', 'league': 'NFL', 'state': 'post',
                   'kickoff': '2026-11-17T01:15Z',
                   'home': {'id': '33', 'abbreviation': 'BAL'},
                   'away': {'id': '24', 'abbreviation': 'LAC'}}
        athlete = '2578570'
        index = {athlete: [athlete, 'Jacoby Brissett', 'QB', '22', 'ARI']}
        chart = {'status': 'ok', 'checkedAt': '2026-11-17T04:46:13Z'}
        box = {'eventId': '401873065', 'league': 'NFL', 'retrievedAt': '2026-11-17T04:46:12Z',
               'players': [{'id': athlete, 'team': '33', 'name': 'Jacoby Brissett', 'pos': 'QB'}]}
        self.assertEqual(build_site.matchup_market_players({athlete}, index, fixture, {'33': chart}, now,
                                                          final_box=box),
                         [[athlete, 'Jacoby Brissett', 'QB', '33', 'BAL']])
        for rejected in (dict(box, eventId='401873066'), dict(box, retrievedAt='2026-11-17T05:01Z')):
            self.assertEqual(build_site.matchup_market_players({athlete}, index, fixture, {'33': chart}, now,
                                                              final_box=rejected), [index[athlete]])
        self.assertEqual(build_site.matchup_market_players(
            {athlete}, index, dict(fixture, state='in'), {'33': chart}, now, final_box=box), [index[athlete]])


class InjuryRoleTests(unittest.TestCase):
    def test_exact_ids_and_listed_order_never_guess_absent_players(self):
        now = datetime(2026, 10, 22, 12, tzinfo=timezone.utc)
        chart = {'status': 'ok', 'checkedAt': '2026-10-22T11:00:00Z', 'source': 'ESPN',
                 'rolePositions': [{'key': 'lg', 'players': [{'id': '1', 'order': 1}, {'id': '2', 'order': 2}]}]}
        players = [{'id': '1', 'name': 'Guard'}, {'id': '2', 'name': 'Backup'}, {'id': '3', 'name': 'Guard'}]
        rows = build_site.injury_roles(players, chart, now)
        self.assertEqual([r['depthRole'] for r in rows], ['starter', 'depth', 'unknown'])
        self.assertNotIn('depthRole', players[0])
        for change in ({'status': 'failed'}, {'checkedAt': '2026-10-19T11:00:00Z'},
                       {'checkedAt': '2026-10-23T11:00:00Z'}, {'checkedAt': None}):
            self.assertEqual({r['depthRole'] for r in build_site.injury_roles(players, {**chart, **change}, now)}, {'unknown'})
        self.assertEqual(build_site.injury_roles(players, None, now)[0]['depthRole'], 'unknown')


class ReaderWordsTests(unittest.TestCase):
    def test_public_copy_hides_old_private_clock_and_renames_climb_without_touching_numbers(self):
        saved = {'title': 'Ladder step 2: two legs at FanDuel',
                 'cutoff': 'UNDER 54.5 at -102 or better. Closed to new entries at 53 or lower.',
                 'entryNote': 'Closed to new entries at 11:45 AM ET: price moved.',
                 'legs': [{'title': 'Iowa over 17.5'}]}
        shown = build_site.reader_words(saved)
        self.assertEqual(shown['title'], '80/20 Climb step 2: two legs at FanDuel')
        self.assertEqual(shown['entryNote'], 'Off the card: price moved.')
        self.assertIn('Off the card at 53 or lower', shown['cutoff'])
        self.assertEqual(saved['title'], 'Ladder step 2: two legs at FanDuel', 'the stored record is immutable')


def slate_game(game_id, kickoff, state='pre', **market):
    return {'id': game_id, 'league': 'NFL', 'kickoff': kickoff, 'state': state, 'marketRetrievedAt': '2026-09-18T12:00:00Z',
            'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'},
            'market': {'provider': 'Draft Kings', 'spread': '-3.5', 'spreadOdds': '-112', 'spreadOpen': '-2.5',
                       'total': 44.5, 'totalOpen': 'o45.5', 'overOdds': '-108', 'underOdds': '-112', **market}}


class MatchupPayloadTests(unittest.TestCase):
    def test_slate_retains_price_terms_and_ranking_while_matchup_keeps_model_detail(self):
        card = {'id': 'NFL-1', 'v1': {'home': 21}, 'v2': {'publishedAt': 'now', 'range': [10, 30], 'model': 'v2.1'},
                'whyDiffer': {'text': 'Source comparison', 'drivers': ['evidence']},
                'marketRead': {'ourGap': {'margin': {'percentile': 94, 'gapsThisLargeVsClose': [12, 8], 'line': -3.5}}},
                'value': {'spread': {'side': 'home', 'line': -3.5, 'book': 'DraftKings', 'odds': -105,
                                     'observedAt': 'now', 'tier': 'lean', 'edge': 4, 'thin': False,
                                     'chance': .55, 'needs': .51}}}
        summary = build_site.slate_card(card)
        self.assertNotIn('v1', summary)
        self.assertEqual(summary['v2'], {'publishedAt': 'now'})
        self.assertEqual(summary['whyDiffer'], {'text': 'Source comparison'})
        self.assertEqual(summary['marketRead']['ourGap']['margin'], {'percentile': 94, 'gapsThisLargeVsClose': [12, 8]})
        self.assertEqual(summary['value']['spread'], {k: v for k, v in card['value']['spread'].items()
                                                      if k not in ('chance', 'needs')})
        self.assertIn('range', card['v2'])
        self.assertIn('chance', card['value']['spread'])

    def test_football_position_games_pair_workload_with_the_opposing_player_and_period(self):
        game = {'league': 'NFL', 'season': 2026, 'kickoff': '2026-11-20T01:15Z',
                'home': {'id': '1'}, 'away': {'id': '2'}}
        box = dict(game, eventId='9', seasonType=2, kickoff='2026-11-15T18:00Z',
                   away={'id': '3', 'abbreviation': 'VIS'}, quality={'plays': 'ok'},
                   players=[{'id': 'p', 'name': 'Receiver', 'pos': 'WR', 'team': '3',
                             'rec': 0, 'tgt': 2, 'pbpTgt': 3}])
        snaps = {'9': {'p': {'team': '3', 'snaps': 18, 'pct': .3},
                       'q': {'team': '3', 'pos': 'WR', 'name': 'Backup', 'snaps': 1, 'pct': .02}}}
        now = datetime(2026, 11, 19, tzinfo=timezone.utc)
        result = build_site.football_position_games(game, [box, dict(box, season=2025),
            dict(box, kickoff=game['kickoff']), dict(box, seasonType=1)], snaps, now)
        self.assertEqual(len(result['1']), 1)
        self.assertEqual(result['2'], [])
        players = result['1'][0]['players']
        self.assertEqual(players[0]['stats'], {'rec': 0, 'targets': 2, 'snaps': 18, 'snapPct': .3})
        self.assertEqual(players[1]['stats'], {'snaps': 1, 'snapPct': .02})
        box['players'][0].pop('tgt')
        for quality, targets in [('ok', 3), ('partial', None)]:
            box['quality']['plays'] = quality
            cfb = build_site.football_position_games(dict(game, league='CFB'), [box], snaps, now)
            stats = cfb['1'][0]['players'][0]['stats']
            self.assertNotIn('snaps', stats)
            self.assertEqual(stats.get('targets'), targets)

    def test_basketball_payload_keeps_only_the_two_teams_and_receipt_backed_market_terms(self):
        game = {'id': 'NBA-1', 'teams': {'home': {'id': '1'}, 'away': {'id': '2'}}}
        index = [['11', 'Home Player', 'G', '1'], ['22', 'Away Player', 'F', '2'],
                 ['33', 'Other Player', 'G', '3']]
        pick = {'league': 'NBA', 'gameId': 'NBA-1', 'posted': True, 'athleteId': '11',
                'market': 'pts', 'line': 19.5, 'book': 'DraftKings', 'direction': 'over', 'odds': -108}
        overview = {'games': [game], 'generatedAt': '2026-11-14T08:00Z', 'matchupPropEvents': ['1', '2']}
        with patch.object(build_site, 'write') as write:
            build_site.write_basketball_matchups('NBA', overview, {}, index,
                                                 [pick, dict(pick, posted=False), dict(pick, result='win')])
        path, payload = write.call_args.args
        self.assertEqual(path.parts[-2:], ('games', 'NBA-1.json'))
        self.assertEqual(payload['players'], index[:2])
        self.assertEqual(payload['picks'], [pick])
        self.assertEqual(payload['matchupPropEvents'], ['1'])


class LeagueInjuryIsolationTests(unittest.TestCase):
    def test_overlapping_espn_ids_keep_injuries_and_depth_charts_in_their_league(self):
        now = datetime(2026, 10, 10, 12, tzinfo=timezone.utc)
        for team_id in map(str, range(1, 35)):
            with self.subTest(team_id=team_id):
                nfl_player = {'id': 'nfl-player', 'name': 'NFL quarterback', 'position': 'QB', 'status': 'Out'}
                cfb_player = {'id': 'cfb-player', 'name': 'College quarterback', 'position': 'QB', 'status': 'Doubtful'}
                context = {'leagues': {league: {'teams': {team_id: {'players': [player]}}}
                                      for league, player in [('NFL', nfl_player), ('CFB', cfb_player)]}}
                injuries = build_site.league_injuries(context)
                nfl_chart = {'name': 'Pittsburgh Steelers', 'abbr': 'PIT', 'positions': []}
                for league, player in [('NFL', nfl_player), ('CFB', cfb_player)]:
                    match = dict(slate_game(f'{league}-test', '2026-10-10T22:00:00Z'), league=league, season=2026)
                    match['home']['id'] = team_id
                    card = {**match, 'completed': False}
                    detail = build_site.game_detail(card, match, None, [], [], [], [], {}, {}, {},
                                                   injuries[league], {team_id: nfl_chart}, [], {}, now, {})
                    home = detail['teams']['home']
                    self.assertEqual([p['name'] for p in home['injuries']], [player['name']])
                    self.assertEqual(home['depthChart'], nfl_chart if league == 'NFL' else None)
                    self.assertEqual(build_site.qb_news(home['injuries']), f"{player['name']} {player['status']}")

    def test_missing_college_context_never_borrows_nfl_injuries(self):
        context = {'leagues': {'NFL': {'teams': {'23': {'players': [
            {'id': '1', 'name': 'Aaron Rodgers', 'position': 'QB', 'status': 'Out'}]}}}}}
        injuries = build_site.league_injuries(context)
        self.assertEqual(injuries['CFB'], {})
        self.assertEqual(injuries['NFL']['23'][0]['name'], 'Aaron Rodgers')


class TodayHeroTests(unittest.TestCase):
    def test_active_community_tickets_are_today_only_rows(self):
        now = datetime(2026, 10, 15, 14, tzinfo=timezone.utc)
        payload = {'tickets': [
            {'id': 'live', 'status': 'active', 'kickoff': '2026-10-16T00:15:00Z'},
            {'id': 'past', 'status': 'active', 'kickoff': '2026-10-15T13:00:00Z'},
            {'id': 'held', 'status': 'withdrawn', 'kickoff': '2026-10-16T00:15:00Z'},
        ]}
        rows = build_site.active_community_tickets(payload, now)
        self.assertEqual([row['id'] for row in rows], ['live'])
        self.assertTrue(rows[0]['community'])

    def test_first_paint_uses_a_real_active_straight_and_not_a_fun_ticket(self):
        now = datetime(2026, 10, 7, 17, tzinfo=timezone.utc)
        rows = [
            {'id': 'fun', 'title': 'Fun ticket', 'parlayType': 'longshot', 'kickoff': '2026-10-07T22:00:00Z'},
            {'id': 'best', 'title': 'TK King over 49.5 receiving yards', 'kickoff': '2026-10-07T23:30:00Z',
             'book': 'DraftKings', 'odds': -102, 'featured': True},
            {'id': 'old', 'title': 'Already graded', 'result': 'win', 'kickoff': '2026-10-07T22:00:00Z'},
            {'id': 'expired', 'title': 'Expired quote', 'expiresAt': '2026-10-06T21:30:00Z',
             'entryNote': 'Closed to new entries after the line moved.',
             'kickoff': '2026-10-07T22:00:00Z'},
        ]
        hero = build_site.today_hero(rows, now)
        self.assertEqual([p['id'] for p in hero['bets']], ['best', 'expired'])
        self.assertEqual(hero['bets'][1]['entryNote'], 'Closed to new entries after the line moved.')
        self.assertEqual(hero['bets'][0]['odds'], -102)
        self.assertLess(len(json.dumps(hero)), build_site.HERO_BYTES)


class ModelReadTests(unittest.TestCase):
    def test_read_price_grade_matches_the_source_and_failed_edge_is_not_support(self):
        self.row['grade'].update(chance=.52, needs=.533, edge=-1.3)
        result = build_site.model_reads(self.game, self.snapshot, [self.row], self.now)[0]
        self.assertEqual((result['chance'], result['needs'], result['edge']), (.52, .533, -1.3))
        self.assertFalse(result['clearsPrice'])
        self.row['grade'].update(chance=.59, edge=5.7, view='lean')
        self.assertTrue(build_site.model_reads(self.game, self.snapshot, [self.row], self.now)[0]['clearsPrice'])

    def setUp(self):
        self.now = datetime(2026, 10, 4, 15, tzinfo=timezone.utc)
        self.game = dict(slate_game('NFL-test', '2026-10-05T00:20:00Z'), season=2026)
        self.snapshot = {'publishedAt': '2026-10-04T14:00:00Z'}
        self.row = {'id': 'p', 'gameId': 'NFL-test', 'state': 'open', 'athleteId': '1',
                    'title': 'Player over 25.5 receiving yards', 'stat': 'recYds', 'market': 'receiving yards',
                    'direction': 'over', 'line': 25.5, 'odds': -110, 'book': 'FanDuel',
                    'observedAt': '2026-10-04T14:00:00Z',
                    'grade': {'projection': 35.0, 'performanceCaution': True, 'performanceNeed': 5.0,
                              'calibrated': True, 'view': 'pass'}}

    def test_performance_caution_is_visible_but_not_a_favorite_below_the_higher_bar(self):
        reads = build_site.model_reads(self.game, self.snapshot, [self.row], self.now)
        self.assertEqual(len(reads), 1)
        self.assertIn('at least 5 adjusted points', reads[0]['warnings'][0])
        self.assertIn('9.5 receiving yards above', reads[0]['comparison'])
        self.assertIsNone(reads[0]['chance'])
        self.assertFalse(reads[0]['clearsPrice'])
        self.assertEqual(build_site.favorite_lines(self.game, self.snapshot, [self.row], self.now), [])

    def test_never_flip_a_quote_to_the_other_side(self):
        self.row['direction'] = 'under'
        self.assertEqual(build_site.model_reads(self.game, self.snapshot, [self.row], self.now), [])

    def test_stale_price_hidden_and_limited_role_omitted(self):
        self.row['observedAt'] = '2026-10-03T14:00:00Z'
        read = build_site.model_reads(self.game, self.snapshot, [self.row], self.now)[0]
        self.assertIsNone(read['odds'])
        self.assertTrue(any('Older' in w for w in read['warnings']))
        self.row['grade']['limited'] = True
        self.assertEqual(build_site.model_reads(self.game, self.snapshot, [self.row], self.now), [])

    def test_spread_sign_for_both_sides(self):
        row = dict(self.row, gameMarket=True, market='point spread', side='home', line=3.5,
                   grade={'projection': -1.4})
        self.assertIn('2.1 points', build_site.model_reads(self.game, self.snapshot, [row], self.now)[0]['comparison'])
        row.update(side='away', line=-3.5)
        self.assertEqual(build_site.model_reads(self.game, self.snapshot, [row], self.now), [])

    def test_no_current_recommendation_after_kickoff_or_without_snapshot(self):
        self.game['state'] = 'in'
        self.assertEqual(build_site.model_reads(self.game, self.snapshot, [self.row], self.now), [])
        self.assertEqual(build_site.model_reads(self.game, None, [self.row], self.now), [])

    def test_archive_uses_only_pregame_lines_and_forecasts(self):
        self.game['state'] = 'in'
        snapshot = dict(self.snapshot, players={'home': {'players': [
            {'id': '1', 'recYds': [35, 10, 60]}]}, 'away': {'players': []}})
        captures = [{'retrievedAt': '2026-10-04T14:00:00Z', 'lines': {'1': {'recYds': [25.5, 24.5]}}},
                    {'retrievedAt': '2026-10-05T01:00:00Z', 'lines': {'1': {'recYds': [40.5, 25.5]}}}]
        reads = build_site.archived_model_reads(self.game, snapshot, captures, {'1': 'Player'}, self.now)
        self.assertEqual(reads[0]['line'], 25.5)
        self.assertTrue(reads[0]['archived'])
        self.assertIsNone(reads[0]['odds'])
        self.assertIn('not a live line', reads[0]['warnings'][0])
        snapshot['publishedAt'] = '2026-10-05T01:00:00Z'
        self.assertEqual(build_site.archived_model_reads(self.game, snapshot, captures, {}, self.now), [])


class PickTests(unittest.TestCase):
    def test_fitted_game_never_advertises_the_legacy_unchecked_worse_price(self):
        import pricing
        pick = {'marketType': 'spread', 'odds': -108,
                'cutoff': pricing.cutoff('spread', 'home', -10, -108),
                'probabilityAtPublication': {'chance': .523, 'calibrationMethod': 'neutral-centered-fitted'}}
        original = pick['cutoff']
        fields = build_site.cutoff_fields(pick)
        self.assertEqual(fields['cutoffOdds'], -108)
        self.assertIn('Price check applies at -108 or better at -10', fields['cutoff'])
        self.assertNotIn('-122', fields['cutoff'])
        self.assertEqual(pick['cutoff'], original)
        self.assertGreater(.523, pricing.break_even(-108))
        self.assertLess(.523, pricing.break_even(-122))

    def test_repaired_learned_prop_does_not_advertise_chasing_a_generic_price_tolerance(self):
        import pricing
        pick = {'odds': 102, 'cutoff': pricing.cutoff('rec', 'over', 5.5, 102),
                'probabilityAtPublication': {'chance': .511, 'calibrationMethod': 'neutral-centered-held-out'}}
        self.assertEqual(build_site.cutoff_fields(pick)['cutoffOdds'], 102)
        self.assertIn('Price check applies at +102 or better at 5.5', build_site.cutoff_fields(pick)['cutoff'])
        self.assertNotIn('-113', build_site.cutoff_fields(pick)['cutoff'])
        self.assertIn('-113', pick['cutoff'])  # original publication remains untouched
        self.assertGreater(.511, pricing.break_even(102))
        self.assertLess(.511, pricing.break_even(-112))

    def test_cutoff_display_is_parsed_from_the_posted_rule_and_qb_news_names_the_source(self):
        import pricing
        fields = build_site.cutoff_fields({'cutoff': pricing.cutoff('total', 'over', 49.5, -110)})
        self.assertEqual(fields, {'cutoffOdds': -124, 'cutoffLine': 49.5, 'cutoffBoundary': 51.0})
        self.assertIsNone(build_site.cutoff_fields({'cutoff': 'unknown'})['cutoffOdds'])
        self.assertEqual(build_site.qb_news([{'name':'Baker Mayfield','position':'QB','status':'Out'},
                                          {'name':'Other','position':'WR','status':'Out'}]), 'Baker Mayfield Out')

    def test_delivery_payload_is_whitelisted_and_cancellation_is_not_delivery(self):
        row = build_site.public_delivery({'dueAt': '2026-10-02T16:00:00Z', 'cancelledAt': '2026-10-02T15:00:00Z',
            'token': 'secret', 'discord': {'state': 'pending', 'sentAt': None, 'text': 'private'}})
        self.assertNotIn('xDue', row)
        self.assertTrue(row['cancelled'])
        self.assertIsNone(row['discordAt'])
        self.assertIsNone(row['restoredAt'])
        self.assertNotIn('secret', str(row))
        self.assertNotIn('private', str(row))

    def test_original_x_link_requires_a_sent_matching_public_status(self):
        now = build_site.instant('2026-11-13T15:00:00Z')
        original = {'kind': 'buffer:nba-trial', 'sentAt': '2026-11-13T14:00:00Z',
                    'link': 'https://twitter.com/1753110091912413184/status/2121249607384736117',
                    'tweetId': '2121249607384736117', 'bufferPostId': 'private'}
        self.assertEqual(build_site.original_x_post([original], now),
                         'https://x.com/keenkooks/status/2121249607384736117')
        for changes in (
            {'kind': 'buffer:cashed'}, {'sentAt': None}, {'sentAt': '2026-11-13T16:00:00Z'},
            {'cancelledAt': original['sentAt']}, {'deletedAt': original['sentAt']},
            {'tweetId': 'wrong'}, {'link': original['link'] + '?token=private'},
            {'link': original['link'].replace('twitter.com', 'other.example')},
            {'link': original['link'].replace('1753110091912413184', 'anotheraccount')},
        ):
            with self.subTest(changes=changes):
                self.assertIsNone(build_site.original_x_post([dict(original, **changes)], now))

    def test_book_pairs_keeps_both_books_two_sided_quotes_only(self):
        from unittest import mock
        row = {'athleteId': '9', 'stat': 'recYds', 'player': 'A Receiver', 'line': 40.5}
        quotes = [('draftkings', 40.5, -110, -110), ('FanDuel', 39.5, -115, -105), ('BetMGM', 40.5, -120, 100)]
        with mock.patch.object(build_site, 'price_quotes', return_value=quotes):
            self.assertEqual(build_site.book_pairs(row, {'books': {}}),
                             [{'book': 'DraftKings', 'line': 40.5, 'over': -110, 'under': -110},
                              {'book': 'FanDuel', 'line': 39.5, 'over': -115, 'under': -105}])
        with mock.patch.object(build_site, 'price_quotes', return_value=[('FanDuel', 39.5, -115, None)]):
            self.assertEqual(build_site.book_pairs(row, {'books': {}}), [], 'a one-sided quote is never a pair')
        self.assertEqual(build_site.book_pairs({**row, 'athleteId': None}, {'books': {}}), [])

    def test_market_move_reads_the_last_same_book_price_before_tip(self):
        now = build_site.instant('2026-11-30T23:00:00Z')
        pick = {'gameId': 'NBA-1', 'athleteId': '9', 'market': 'reb', 'book': 'DraftKings', 'direction': 'over',
                'line': 6.5, 'odds': -110, 'publishedAt': '2026-11-30T15:00:00Z', 'kickoff': '2026-11-30T22:00:00Z'}
        quote = lambda at, line, over: {'retrievedAt': at, 'line': line, 'over': over, 'under': -110}
        key = ('1', '9', 'reb', 'DraftKings')
        move = lambda quotes, **change: build_site.market_move(dict(pick, **change), {key: quotes}, now)
        self.assertEqual(move([quote('2026-11-30T15:10:00Z', 6.5, -140)]), None, 'under 30 minutes after posting says nothing')
        toward = move([quote('2026-11-30T16:00:00Z', 6.5, -115), quote('2026-11-30T20:00:00Z', 6.5, -130)])
        self.assertEqual((toward['moved'], toward['odds'], toward['minutesBefore']), ('toward', -130, 120), 'the last read before tip')
        self.assertEqual(move([quote('2026-11-30T20:00:00Z', 6.5, -111)])['moved'], 'flat')
        self.assertEqual(move([quote('2026-11-30T20:00:00Z', 6.5, -109)], odds=-111)['moved'], 'flat',
                         'a 0.45-point change is under the half-point bar even though it rounds to 0.5')
        self.assertEqual(move([quote('2026-11-30T20:00:00Z', 5.5, -110)])['moved'], 'against', 'the over line fell')
        self.assertEqual(move([quote('2026-11-30T20:00:00Z', 7.5, -110)])['moved'], 'toward')
        self.assertEqual(move([quote('2026-11-30T22:30:00Z', 7.5, -110)]), None, 'a price after tip never counts')
        self.assertIsNone(move([quote('2026-11-30T20:00:00Z', 7.5, -110)], kickoff='2026-12-01T01:00:00Z'),
                          'not before the game has started')

    def test_climb_break_is_dated_and_lifts_by_itself(self):
        # Owner, Dec 7: the Christmas Tasting Menu ended the break early.
        note = {'until': '2026-12-07', 'note': 'The Climb is on break. Back after Christmas.'}
        self.assertEqual(build_site.climb_break(build_site.instant('2026-11-30T19:00:00Z')), note)
        self.assertEqual(build_site.climb_break(build_site.instant('2026-12-07T04:59:00Z')), note, 'still Dec 6 in Eastern time')
        self.assertIsNone(build_site.climb_break(build_site.instant('2026-12-07T05:00:00Z')))

    def test_hoops_model_check_counts_the_side_and_total_against_the_close(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data' / 'model').mkdir(parents=True)
            rows = [  # model likes home by more than the line: home covers (win), home fails (loss)
                {'season': 2025, 'margin': 8, 'closeMargin': 5, 'actualMargin': 9, 'total': 210, 'closeTotal': 220, 'actualTotal': 230},
                {'season': 2026, 'margin': 8, 'closeMargin': 5, 'actualMargin': 2, 'total': 230, 'closeTotal': 220, 'actualTotal': 231},
                {'season': 2026, 'margin': 5.2, 'closeMargin': 5, 'actualMargin': 20, 'total': None, 'closeTotal': 220, 'actualTotal': 200},
                {'season': 2026, 'margin': -3, 'closeMargin': 5, 'actualMargin': 5, 'total': 220, 'closeTotal': 220, 'actualTotal': 230}]
            (root / 'data' / 'model' / 'hoops-backtest-nba.json').write_text(json.dumps({'rows': rows}))
            self.assertEqual(build_site.hoops_model_check('NBA', root),
                             {'basis': 'replayed', 'seasons': [2025, 2026], 'side': [1, 1], 'total': [1, 1],
                              'winner': [3, 1], 'upset': [0, 1]},
                             'under half a point of disagreement and pushes are not counted; every game picks a '
                             'winner, and only the -3 pick against a 5-point home favorite was an upset call')
            self.assertIsNone(build_site.hoops_model_check('CBB', root))

    def test_nba_results_require_real_delivery_and_keep_original_terms(self):
        import tempfile
        from unittest import mock
        now = datetime(2026, 11, 11, 14, tzinfo=timezone.utc)
        play = {'id': 'NBA-reviewed-1', 'type': 'publish', 'league': 'NBA', 'eventId': 'NBA-1',
                'player': 'Example Player', 'athleteId': '12', 'stat': 'pts', 'direction': 'over',
                'line': 7.5, 'odds': 101, 'book': 'DraftKings', 'riskUnits': 1,
                'kickoff': '2026-11-11T04:00:00Z', 'publishedAt': '2026-11-10T17:00:00Z',
                'settledAt': '2026-11-11T12:00:00Z', 'result': 'win', 'actual': 13,
                'season': 2027, 'seasonType': 2, 'selectionMethod': 'sourced-nba-primary-prop-v1',
                'retrievedAt': '2026-11-10T16:45:00Z',
                'sourceReview': {'why': 'Verified role.', 'countercase': 'Minutes can fall.', 'sources': [
                    {'url': 'https://www.nba.com/stats', 'fact': 'Played 30 minutes.', 'checkedAt': 'private clock'}]}}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data').mkdir()
            (root / 'data' / 'x-posted.json').write_text(json.dumps({'posts': [
                {'id': play['id'], 'kind': 'buffer:nba-trial', 'nbaPick': True,
                 'discord': {'state': 'sent', 'sentAt': '2026-11-10T17:20:00Z'},
                 'sentAt': '2026-11-10T17:35:00Z'}]}))
            with mock.patch('nba_trial_runtime.public_rows', return_value=[play]):
                [row] = build_site.nba_record_picks(now, root)
            self.assertEqual(row['displayTitle'], 'Example Player OVER 7.5 points')
            self.assertEqual(row['resultDetail'], '13 points · cleared by 5.5')
            self.assertEqual(row['sourceFacts'], [{'url': 'https://www.nba.com/stats', 'fact': 'Played 30 minutes.'}])
            self.assertEqual(row['delivery']['discordAt'], '2026-11-10T17:20:00Z')
            self.assertEqual(row['delivery']['xAt'], '2026-11-10T17:35:00Z')
            self.assertTrue(row['posted'])
            pending = dict(play, game={'teams': {'away': {'id': '1'}, 'home': {'id': '2'}}},
                           result=None, actual=None, settledAt=None)
            final = {'eventId': str(play['eventId']).removeprefix('NBA-'), 'state': 'post',
                     'kickoff': play['kickoff'], 'retrievedAt': '2026-11-11T08:00:00Z',
                     'away': {'id': '1'}, 'home': {'id': '2'}, 'awayScore': 108, 'homeScore': 112}
            with mock.patch('nba_trial_runtime.public_rows', return_value=[pending]):
                [ungraded] = build_site.nba_record_picks(now, root, team_finals=[final])
                [wrong] = build_site.nba_record_picks(now, root, team_finals=[dict(final, home={'id': '3'})])
            self.assertTrue(ungraded['gameFinal'])
            self.assertIsNone(ungraded['result'])
            self.assertIsNone(ungraded['actual'])
            self.assertEqual(ungraded['odds'], row['odds'])
            self.assertNotIn('gameFinal', wrong)

            (root / 'data' / 'x-posted.json').write_text('{"posts": []}')
            with mock.patch('nba_trial_runtime.public_rows', return_value=[play]):
                self.assertEqual(build_site.nba_record_picks(now, root), [])

    def test_cbb_results_require_real_delivery_and_keep_original_terms(self):
        import tempfile
        from unittest import mock
        now = datetime(2026, 11, 11, 14, tzinfo=timezone.utc)
        play = {'id': 'CBB-reviewed-1', 'type': 'publish', 'league': 'CBB', 'eventId': 'CBB-1',
                'gameIds': ['CBB-1'], 'marketType': 'spread', 'direction': 'away', 'line': 8.5,
                'odds': -112, 'book': 'DraftKings', 'riskUnits': 1,
                'kickoff': '2026-11-11T04:00:00Z', 'publishedAt': '2026-11-10T17:00:00Z',
                'settledAt': '2026-11-11T12:00:00Z', 'result': 'win', 'actual': 1, 'season': 2027,
                'selectionMethod': 'sourced-cbb-straight-v1', 'quote': {'checkedAt': '2026-11-10T16:45:00Z'},
                'game': {'id': 'CBB-1', 'season': 2027, 'seasonType': 'regular-season',
                         'teams': {'away': {'abbreviation': 'QUC'}, 'home': {'abbreviation': 'LMU'}}},
                'review': {'why': 'Verified continuity.', 'countercase': 'Road game.', 'sources': [
                    {'url': 'https://example.edu/stats', 'fact': 'Twelve offensive boards.'},
                    {'url': 'file:///private/notes', 'fact': 'Private evidence.'}]}}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data').mkdir()
            (root / 'data' / 'x-posted.json').write_text(json.dumps({'posts': [
                {'id': play['id'], 'kind': 'buffer:cbb-pick', 'cbbPick': True,
                 'discord': {'state': 'sent', 'sentAt': '2026-11-10T17:20:00Z'},
                 'sentAt': '2026-11-10T17:35:00Z'}]}))
            with mock.patch('cbb_picks.public_rows', return_value=[play]):
                [row] = build_site.cbb_record_picks(now, root)
            self.assertEqual(row['displayTitle'], 'QUC +8.5')
            self.assertEqual(row['resultDetail'], 'QUC scoring margin: +1 · cleared by 9.5')
            self.assertEqual(row['sourceFacts'], [{'url': 'https://example.edu/stats', 'fact': 'Twelve offensive boards.'}])
            self.assertEqual(row['delivery']['discordAt'], '2026-11-10T17:20:00Z')
            self.assertEqual(row['delivery']['xAt'], '2026-11-10T17:35:00Z')
            self.assertTrue(row['posted'])
            (root / 'data' / 'x-posted.json').write_text('{"posts": []}')
            with mock.patch('cbb_picks.public_rows', return_value=[play]):
                self.assertEqual(build_site.cbb_record_picks(now, root), [])

    def test_a_restored_delivery_is_open_on_the_site_without_erasing_the_audit_note(self):
        import tempfile
        from unittest import mock
        pick = {'id': 'step', 'title': 'Ladder step 3', 'gameIds': ['CFB-1'], 'status': 'active',
                'parlayType': 'ladder', 'legs': [{'title': 'A'}, {'title': 'B'}], 'publishedAt': '2026-10-03T13:00:00Z'}
        latest = {'step': dict(pick, status='expired', entryNote='Closed before its post went out: false alarm')}
        game = {'id': 'CFB-1', 'league': 'CFB', 'kickoff': '2026-10-03T20:00:00Z'}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data').mkdir()
            (root / 'data' / 'x-posted.json').write_text(json.dumps({'posts': [{
                'id': 'step', 'restoredAt': '2026-10-03T19:00:00Z', 'sentAt': '2026-10-03T19:05:00Z'}]}))
            with mock.patch.object(build_site, 'ROOT', root):
                [row] = build_site.board_picks({'step': pick}, latest, {'CFB-1': game}, {})
        self.assertEqual(row['status'], 'active')
        self.assertIsNone(row['entryNote'])
        self.assertEqual(row['delivery']['restoredAt'], '2026-10-03T19:00:00Z')

    def test_the_site_uses_the_same_safe_public_title_as_posts_and_cards(self):
        game = {'id': 'CFB-1', 'league': 'CFB', 'kickoff': '2026-09-26T22:30:00Z',
                'away': {'id': '2117', 'short': 'C Michigan', 'abbreviation': 'CMU', 'school': 'Central Michigan'},
                'home': {'id': '2390', 'short': 'Miami', 'abbreviation': 'MIA', 'school': 'Miami'}}
        pick = {'id': 'x', 'title': 'Central Michigan at Miami (FL) (FL) under 53.5', 'marketType': 'total',
                'gameIds': ['CFB-1'], 'historicalImport': True}
        [row] = build_site.board_picks({'x': pick}, {}, {'CFB-1': game}, {})
        self.assertEqual(row['displayTitle'], 'Central Michigan at Miami (FL) under 53.5')
        self.assertEqual(row['title'], pick['title'], 'the append-only published title remains untouched')

    def test_board_rows_keep_the_first_published_price(self):
        reports = [{'league': 'NFL', 'publishedAt': '2026-09-01T12:00:00Z',
                    'props': [{'id': 'a', 'odds': -110, 'line': 60.5, 'gameIds': ['NFL-1']}]},
                   {'league': 'NFL', 'publishedAt': '2026-09-02T12:00:00Z',
                    'props': [{'id': 'a', 'odds': 120, 'line': 58.5, 'result': 'win', 'actual': 71}]}]
        first, latest = build_site.first_publications(reports)
        rows = build_site.board_picks(first, latest, {'NFL-1': {'kickoff': '2026-09-03T17:00:00Z'}}, {})
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['odds'], rows[0]['line'], rows[0]['result'], rows[0]['actual']), (-110, 60.5, 'win', 71))
        self.assertEqual(rows[0]['publishedAt'], '2026-09-01T12:00:00Z')
        self.assertEqual(rows[0]['kickoff'], '2026-09-03T17:00:00Z')

    def test_board_rows_publish_frozen_display_fields_and_structured_copy(self):
        pick = {'id': 'x', 'league': 'NFL', 'title': 'Bills at Lions over 44.5', 'direction': 'over',
                'gameIds': ['NFL-1'], 'book': 'ESPN BET', 'odds': -110,
                'quotedAt': '2026-09-01T11:45:00Z', 'publishedAt': '2026-09-01T12:00:00Z',
                'probabilityAtPublication': {'chance': .55, 'breakEven': .524, 'calibrated': True},
                'why': 'Weather: calm indoors. Projection supports the over.', 'risk': 'A slow pace can hurt.'}
        [row] = build_site.board_picks({'x': pick}, {}, {'NFL-1': {'kickoff': '2026-09-03T17:00:00Z'}}, {})
        self.assertEqual(row['book'], 'ESPN BET')
        self.assertEqual(row['displayBook'], 'theScore Bet')
        self.assertEqual(row['marketType'], 'total')
        self.assertEqual(row['quoteAgeMinutes'], 15)
        self.assertEqual(row['fairOddsAtPublication'], -122)
        self.assertEqual(row['reasons'], ['Weather: calm indoors.', 'Projection supports the over.'])
        self.assertEqual(row['cautions'], ['A slow pace can hurt.'])
        self.assertEqual(row['recordAsOfPublication'], {'wins': 0, 'losses': 0, 'pushes': 0, 'voids': 0})

    def test_card_record_includes_priced_week_one_imports_like_the_site_headline(self):
        old = {'id': 'NFL-2026-W1-import', 'league': 'NFL', 'title': 'Old line', 'gameIds': [],
               'historicalImport': True, 'priceAssumed': True, 'odds': -115, 'result': 'win',
               'season': 2026, 'seasonType': 2, 'publishedAt': '2026-09-26T12:00:00Z'}
        new = {'id': 'NFL-2026-W4-new', 'league': 'NFL', 'title': 'Bills at Lions over 44.5',
               'gameIds': ['NFL-1'], 'odds': -110, 'season': 2026, 'seasonType': 2,
               'publishedAt': '2026-09-28T12:00:00Z'}
        rows = {row['id']: row for row in build_site.board_picks(
            {old['id']: old, new['id']: new}, {old['id']: {'result': 'win'}}, {'NFL-1': {'kickoff': '2026-09-29T00:00:00Z',
                                                              'league': 'NFL', 'season': 2026, 'seasonType': 2}}, {})}
        self.assertEqual(rows[new['id']]['recordAsOfPublication'],
                         {'wins': 1, 'losses': 0, 'pushes': 0, 'voids': 0})

    def test_board_rows_keep_season_stage_and_week_for_the_record_archive(self):
        pick = {'id': 'NFL-2026-W19-playoff', 'league': 'NFL', 'gameIds': ['NFL-1'],
                'publishedAt': '2027-01-10T12:00:00Z'}
        game = {'id': 'NFL-1', 'league': 'NFL', 'season': 2026, 'seasonType': 3, 'week': 1,
                'kickoff': '2027-01-10T18:00:00Z'}
        [row] = build_site.board_picks({'x': pick}, {}, {'NFL-1': game}, {})
        self.assertEqual((row['season'], row['seasonType'], row['week']), (2026, 3, 1))
        self.assertEqual(row['gameIds'], ['NFL-1'])
        manual = dict(pick, id='CFB-2025-W1-manual', gameIds=[])
        [row] = build_site.board_picks({'CFB-2025-W1-manual': manual}, {}, {}, {})
        self.assertEqual(row['season'], 2025, 'dated public ids keep manual historical imports in their season')

    def test_favorite_status_is_fixed_at_first_publication(self):
        reports = [{'league': 'NFL', 'publishedAt': '2026-09-01T12:00:00Z',
                    'props': [{'id': 'a', 'favorite': True}, {'id': 'b'}, {'id': 'w1-otton-rec'}]},
                   {'league': 'NFL', 'publishedAt': '2026-09-02T12:00:00Z',
                    'props': [{'id': 'a', 'favorite': False}, {'id': 'b', 'favorite': True}]}]
        rows = {r['id']: r for r in build_site.board_picks(*build_site.first_publications(reports), {}, {})}
        self.assertEqual({k: r['favorite'] for k, r in rows.items()}, {'a': True, 'b': False, 'w1-otton-rec': True})

    def test_the_published_record_keeps_week_one_favorites_and_the_flag(self):
        reports = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((ROOT / 'research').glob('*.json'))]
        rows = build_site.board_picks(*build_site.first_publications(reports), {}, {})
        favorites = {r['id'] for r in rows if r['favorite']}
        self.assertTrue(build_site.FAVORITES_BEFORE_FLAG <= favorites, 'the five Week 1 favorites predate the flag')
        self.assertIn('NFL-2026-W2-gibbs-over-29-5-recyd-dk', favorites)
        self.assertNotIn('NFL-2026-W2-det-buf-volume-fun-sgp-dk', favorites, 'favorite: false stays false')


class GameLineTests(unittest.TestCase):
    now = datetime(2026, 9, 19, 12, tzinfo=timezone.utc)

    def test_each_row_carries_the_price_quoted_for_that_side(self):
        rows = {r['id']: r for r in build_site.game_market_lines({'games': [slate_game('NFL-1', '2026-09-20T17:00:00Z')]},
                                                                  self.now)}
        self.assertEqual(sorted(rows), ['game-NFL-1-over', 'game-NFL-1-spread', 'game-NFL-1-under'])
        self.assertEqual((rows['game-NFL-1-spread']['title'], rows['game-NFL-1-spread']['odds']), ('ATL -3.5', -112))
        self.assertEqual((rows['game-NFL-1-over']['title'], rows['game-NFL-1-over']['odds']), ('CAR @ ATL over 44.5', -108))
        self.assertEqual((rows['game-NFL-1-under']['direction'], rows['game-NFL-1-under']['odds']), ('under', -112))

    def test_a_fresh_multi_book_capture_prices_every_side_at_its_best_book(self):
        game = slate_game('NFL-1', '2026-09-20T17:00:00Z')
        record = {'retrievedAt': '2026-09-19T11:00:00Z', 'books': {
            'draftkings': {'spread': {'home': -3.5, 'homePrice': -112, 'awayPrice': -108}, 'total': {'line': 44.5, 'over': -108, 'under': -112}},
            'fanduel': {'spread': {'home': -3.0, 'homePrice': -115, 'awayPrice': -105}, 'total': {'line': 44.5, 'over': -105, 'under': -115}}}}
        rows = {r['id']: r for r in build_site.game_market_lines({'games': [game]}, self.now, {'NFL-1': record})}
        self.assertEqual(sorted(rows), ['game-NFL-1-away', 'game-NFL-1-home', 'game-NFL-1-over', 'game-NFL-1-under'])
        self.assertEqual((rows['game-NFL-1-home']['title'], rows['game-NFL-1-home']['book'], rows['game-NFL-1-home']['odds']), ('ATL -3', 'FanDuel', -115))
        self.assertEqual((rows['game-NFL-1-away']['title'], rows['game-NFL-1-away']['book'], rows['game-NFL-1-away']['odds']), ('CAR +3.5', 'DraftKings', -108))
        self.assertEqual((rows['game-NFL-1-over']['book'], rows['game-NFL-1-over']['odds']), ('FanDuel', -105))
        self.assertEqual(len(rows['game-NFL-1-home']['books']), 2)
        self.assertEqual([rows[k]['side'] for k in ('game-NFL-1-home', 'game-NFL-1-away', 'game-NFL-1-over')], ['home', 'away', None])
        stale = dict(record, retrievedAt='2026-09-18T11:00:00Z')
        old = {r['id'] for r in build_site.game_market_lines({'games': [game]}, self.now, {'NFL-1': stale})}
        self.assertEqual(old, {'game-NFL-1-spread', 'game-NFL-1-over', 'game-NFL-1-under'}, 'a day-old capture falls back to the feed')

    def test_archived_main_spread_fills_missing_schedule_odds(self):
        game = slate_game('NFL-1', '2026-09-20T17:00:00Z', spread=None, total=None)
        observed = '2026-09-19T11:20:00Z'
        spread = {'main': True, 'home': -3.5, 'homePrice': -112, 'awayPrice': -108, 'observedAt': observed}
        captures = {'NFL-1': {'gameId': 'NFL-1', 'kickoff': game['kickoff'],
                              'books': {'draftkings': {'gameMarkets': {'schemaVersion': 1, 'spread': spread}}}}}
        rows = build_site.game_market_lines({'games': [game]}, self.now, prop_captures=captures)
        by_side = {row['side']: row for row in rows}
        self.assertEqual(set(by_side), {'home', 'away'})
        self.assertEqual((by_side['home']['line'], by_side['away']['line']), (-3.5, 3.5))
        for side, price, opposite in [('home', -112, -108), ('away', -108, -112)]:
            row = by_side[side]
            self.assertEqual((row['odds'], row['oppositeOdds'], row['observedAt'], row['book']),
                             (price, opposite, observed, 'DraftKings'))
        for change in ({'observedAt': '2026-09-19T07:59:59Z'}, {'main': False}, {'awayPrice': None}):
            with self.subTest(change=change):
                markets = captures['NFL-1']['books']['draftkings']['gameMarkets']
                markets['spread'] = dict(spread, **change)
                self.assertEqual(build_site.game_market_lines({'games': [game]}, self.now,
                                                              prop_captures=captures), [])

    def test_started_games_and_games_without_a_line_are_left_out(self):
        games = [slate_game('NFL-1', '2026-09-19T11:00:00Z'), slate_game('NFL-2', '2026-09-20T17:00:00Z', state='in'),
                 slate_game('NFL-3', '2026-09-20T17:00:00Z', spread=None, total=None)]
        self.assertEqual(build_site.game_market_lines({'games': games}, self.now), [])

    def test_public_four_hour_cutoff_allows_fresh_feed_to_replace_stale_multibook(self):
        game = slate_game('NFL-1', '2026-09-20T17:00:00Z')
        game['marketRetrievedAt'] = '2026-09-19T11:55:00Z'
        record = {'retrievedAt': '2026-09-19T08:00:00Z', 'books': {
            'draftkings': {'spread': {'home': -2.5, 'homePrice': -110, 'awayPrice': -110},
                          'total': {'line': 40.5, 'over': -110, 'under': -110}}}}
        current = build_site.game_market_lines({'games':[game]}, self.now, {'NFL-1':record})
        self.assertIn('game-NFL-1-away', {r['id'] for r in current}, 'exactly four hours remains eligible')
        for timestamp in ('2026-09-19T07:59:59Z', '2026-09-19T13:00:00Z', 'bad timestamp', None):
            with self.subTest(timestamp=timestamp):
                rows = build_site.public_lines(build_site.game_market_lines({'games':[game]}, self.now,
                    {'NFL-1':dict(record,retrievedAt=timestamp)}), self.now)
                spread = next(r for r in rows if r['market']=='point spread')
                self.assertEqual((spread['line'],spread['odds'],spread['observedAt']),
                                 (-3.5,-112,game['marketRetrievedAt']))
                self.assertEqual(spread['freshness'],'fresh')
                self.assertNotIn('books',spread,'stale prices must not be relabeled with the feed timestamp')
                self.assertFalse(any(r.get('side')=='away' for r in rows),'never invent the unquoted away price')


class DepthRoleUsageTests(unittest.TestCase):
    def test_second_back_usage_comes_from_each_games_actual_snap_order(self):
        records = [
            {'eventId': '1', 'league': 'NFL', 'season': 2026, 'seasonType': 2, 'kickoff': '2026-09-01T17:00:00Z',
             'teams': {'23': {}, '5': {}}, 'players': [
                 {'id': 'a', 'team': '23', 'name': 'Lead One', 'pos': 'RB', 'car': 10, 'tgt': 2, 'rzCar': 2, 'i10Car': 1, 'rushTD': 1},
                 {'id': 'b', 'team': '23', 'name': 'Second One', 'pos': 'RB', 'car': 5, 'tgt': 3}]},
            {'eventId': '2', 'league': 'NFL', 'season': 2026, 'seasonType': 2, 'kickoff': '2026-09-08T17:00:00Z',
             'teams': {'23': {}, '6': {}}, 'players': [
                 {'id': 'a', 'team': '23', 'name': 'Lead One', 'pos': 'RB', 'car': 12, 'tgt': 2},
                 {'id': 'c', 'team': '23', 'name': 'Next Up', 'pos': 'RB', 'car': 7, 'tgt': 1, 'rzCar': 1}]},
        ]
        snaps = {
            '1': {'a': {'id': 'a', 'team': '23', 'pos': 'RB', 'name': 'Lead One', 'snaps': 42, 'pct': .70},
                  'b': {'id': 'b', 'team': '23', 'pos': 'RB', 'name': 'Second One', 'snaps': 18, 'pct': .30}},
            '2': {'a': {'id': 'a', 'team': '23', 'pos': 'RB', 'name': 'Lead One', 'snaps': 36, 'pct': .60},
                  'c': {'id': 'c', 'team': '23', 'pos': 'RB', 'name': 'Next Up', 'snaps': 24, 'pct': .40}},
        }
        usage = build_site.depth_role_usage(records, snaps, '23', 'RB', 2, '2026-09-15T17:00:00Z', 2026, 'c')
        self.assertEqual((usage['role'], usage['definition']), ('RB2', 'No. 2 RB by offensive snaps in each game'))
        self.assertEqual(usage['roleUsage'], {'games': 2, 'snapPct': .35, 'volume': {'car': 6.0, 'tgt': 2.0},
            'redZone': 1, 'redZoneGames': 1, 'inside10': None, 'touchdowns': None,
            'coverage': {'car': 2, 'tgt': 2, 'rzCar': 1, 'i10Car': 0, 'rushTD': 0, 'recTD': 0},
            'redZoneObserved': 1, 'touchdownObserved': 0})
        self.assertEqual(usage['playerUsage']['redZoneObserved'], 1)
        self.assertIsNone(usage['playerUsage']['inside10'], 'missing play-by-play is not zero')
        self.assertEqual(usage['playerUsage']['volume'], {'car': 7.0, 'tgt': 1.0})

    def test_role_usage_never_looks_past_the_game_being_built(self):
        records = [{'eventId': 'late', 'league': 'NFL', 'season': 2026, 'seasonType': 2,
                    'kickoff': '2026-09-20T17:00:00Z', 'teams': {'23': {}, '5': {}}, 'players': []}]
        snaps = {'late': {'x': {'id': 'x', 'team': '23', 'pos': 'RB', 'snaps': 30, 'pct': .5},
                          'y': {'id': 'y', 'team': '23', 'pos': 'RB', 'snaps': 20, 'pct': .3}}}
        self.assertIsNone(build_site.depth_role_usage(records, snaps, '23', 'RB', 2,
                                                       '2026-09-20T17:00:00Z', 2026, 'y'))


class GradeTests(unittest.TestCase):
    snapshot = {'gameId': 'CFB-1', 'league': 'CFB', 'model': 'v2.0', 'publishedAt': '2026-09-19T10:00:00Z', 'margin': 5.0, 'total': 30.0,
                'sd': {'margin': 13.0, 'total': 12.0}, 'range80': {'margin': [-11.7, 21.7], 'total': [25.6, 56.4]},
                'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5]}]}}}

    def line(self, **extra):
        return {'state': 'open', 'odds': -110, 'line': 44.5, 'gameMarket': True, 'market': 'total points',
                'direction': 'under', **extra}

    def test_review_regrades_the_other_books_exact_total_and_price(self):
        row = self.line(league='CFB', book='DraftKings', oppositeOdds=-110)
        row['grade'] = build_site.grade_line(row, self.snapshot, False)
        quote = {'book': 'FanDuel', 'line': 30.5, 'odds': -115, 'oppositeOdds': -105}
        row['books'] = [quote]
        build_site.review_book_quotes(row, self.snapshot, {}, {})
        expected = build_site.grade_line(dict(row, **quote), self.snapshot, False)
        self.assertTrue(quote['reviewGrade']['pricePaired'])
        self.assertEqual(quote['reviewGrade']['edge'], expected['edge'])
        self.assertNotEqual(quote['reviewGrade']['edge'], row['grade']['edge'])

    def test_a_game_line_is_graded_with_the_desk_arithmetic(self):
        grade = build_site.grade_line(self.line(), self.snapshot, thin=False)
        self.assertEqual(grade['tier'], 'strong')
        self.assertGreater(grade['chance'], grade['needs'])
        self.assertEqual(grade['needs'], round(110 / 210, 3))
        spread = build_site.grade_line(self.line(market='point spread', line=-2.5, direction=None), self.snapshot, False)
        self.assertGreater(spread['chance'], 0.5, 'v2 has the home side by 5 against -2.5')
        self.assertLess(grade['chance'], grade['raw'], 'the shown chance is the calibrated one')
        self.assertTrue(grade['calibrated'])
        self.assertEqual(grade['fairOdds'], build_site.fair_american(grade['chance']))
        import pricing
        priced=pricing.calibrated_game(pricing.price(self.snapshot,'total','under',44.5,-110))
        self.assertEqual(grade['ev'], priced['evPerUnit'])
        self.assertEqual(grade['chanceDisplay'], grade['chance'])
        self.assertEqual(grade['range80'], [25.6, 56.4])

    def test_public_line_fields_drop_unknown_books_and_exclude_comparison_only_prices(self):
        now = datetime(2026, 9, 19, 13, tzinfo=timezone.utc)
        rows = build_site.public_lines([
            {'id': 'missing', 'book': 'Book unavailable'},
            {'id': 'x', 'book': 'ESPN BET', 'line': 44.5, 'odds': -110, 'observedAt': '2026-09-19T12:30:00Z',
             'books': [{'book': 'Hard Rock Bet', 'line': 44.5, 'odds': 105},
                       {'book': 'FanDuel', 'line': 44.5, 'odds': -105}]},
        ], now)
        self.assertEqual([row['id'] for row in rows], ['x'])
        self.assertEqual((rows[0]['book'], rows[0]['ageMinutes'], rows[0]['freshness']),
                         ('ESPN BET', 30, 'fresh'))
        self.assertNotIn('displayBook', rows[0])
        self.assertEqual(rows[0]['bestSameLine'], {'book': 'FanDuel', 'odds': -105})
        self.assertNotIn('displayBook', rows[0]['books'][0])

    def test_an_away_spread_row_is_graded_as_the_away_side(self):
        home = build_site.grade_line(self.line(market='point spread', line=-2.5, direction=None), self.snapshot, False)
        away = build_site.grade_line(self.line(market='point spread', line=2.5, direction=None, side='away'), self.snapshot, False)
        self.assertLess(away['raw'], 0.5, 'v2 has the home side by 5, so the visitor at +2.5 is the wrong side')
        self.assertAlmostEqual(home['raw'] + away['raw'], 1.0, places=2)
        self.assertEqual(away['tier'], 'pass')

    def test_a_game_page_gets_every_priced_main_line_the_board_likes_with_hit_rates(self):
        now = datetime(2026, 9, 19, 13, tzinfo=timezone.utc)
        game = {'id': 'NFL-1', 'league': 'NFL', 'season': 2026, 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.0, 100.0]}]},
                                'away': {'players': []}}}
        lines = [
            {'id': 'prop-1', 'gameId': 'NFL-1', 'state': 'open', 'gameMarket': False,
             'title': 'Player Ten over 55.5 receiving yards', 'player': 'Player Ten', 'athleteId': '10',
             'position': 'WR', 'stat': 'recYds', 'market': 'receiving yards', 'direction': 'over', 'line': 55.5,
             'odds': -110, 'book': 'FanDuel', 'observedAt': '2026-09-19T12:40:00Z',
             'grade': {'view': 'lean', 'chance': .58, 'needs': .524, 'edge': 5.6, 'projection': 70.0,
                       'calibrated': True, 'thin': False, 'limited': False}},
            {'id': 'prop-2', 'gameId': 'NFL-1', 'state': 'open', 'gameMarket': False,
             'title': 'Player Ten over 5.5 receptions', 'player': 'Player Ten', 'athleteId': '10',
             'position': 'WR', 'stat': 'rec', 'market': 'receptions', 'direction': 'over', 'line': 5.5,
             'odds': +120, 'book': 'DraftKings', 'observedAt': '2026-09-19T12:40:00Z',
             'grade': {'view': 'lean', 'chance': .50, 'needs': .455, 'edge': 4.5, 'projection': 6.2,
                       'calibrated': True, 'thin': False, 'limited': False}},
        ]
        history = {'10': [
            {'kickoff': '2026-09-01T17:00:00Z', 'season': 2026, 'seasonType': 2,
             'stats': {'recYds': 40, 'rec': 4}},
            {'kickoff': '2026-09-08T17:00:00Z', 'season': 2026, 'seasonType': 2,
             'stats': {'recYds': 60, 'rec': 6}},
            {'kickoff': '2026-09-15T17:00:00Z', 'season': 2026, 'seasonType': 2,
             'stats': {'recYds': 70, 'rec': 7}},
        ]}
        rows = build_site.favorite_lines(game, snapshot, lines, now, history)
        self.assertEqual([row['title'] for row in rows],
                         ['Player Ten over 55.5 receiving yards', 'Player Ten over 5.5 receptions'])
        self.assertEqual(rows[0]['line'], 55.5, 'the listed favorite is the main value line, not an alternate')
        self.assertFalse(rows[0]['alternate'])
        self.assertEqual(rows[0]['sourceId'], 'prop-1')
        self.assertEqual(rows[0]['team'], '1')
        self.assertEqual(rows[0]['teamAbbr'], 'ATL')
        self.assertEqual(rows[0]['opponent'], '2')
        self.assertEqual(rows[0]['opponentAbbr'], 'CAR')
        self.assertEqual(rows[0]['position'], 'WR')
        self.assertEqual(rows[0]['stat'], 'recYds')
        self.assertEqual(rows[0]['history'], {'last': {'hits': 2, 'games': 3, 'rate': 67,
                                                       'values': [40, 60, 70]},
                                              'season': {'hits': 2, 'games': 3, 'rate': 67,
                                                         'values': [40, 60, 70]}})

    def test_favorites_do_not_force_a_thin_role_or_an_unpriced_read(self):
        now = datetime(2026, 9, 19, 13, tzinfo=timezone.utc)
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.0, 100.0]}]},
                                'away': {'players': []}}}
        base = {'id': 'prop-1', 'gameId': 'NFL-1', 'state': 'open', 'gameMarket': False,
                'title': 'Player Ten over 55.5 receiving yards', 'athleteId': '10', 'stat': 'recYds',
                'market': 'receiving yards', 'direction': 'over', 'line': 55.5, 'odds': -110,
                'book': 'FanDuel', 'observedAt': '2026-09-19T12:40:00Z',
                'grade': {'view': 'lean', 'chance': .58, 'needs': .524, 'edge': 5.6, 'projection': 70.0,
                          'thin': True, 'limited': False}}
        self.assertEqual(build_site.favorite_lines(game, snapshot, [base], now), [])
        stale = dict(base, observedAt='2026-09-18T12:00:00Z', grade=dict(base['grade'], thin=False))
        self.assertEqual(build_site.favorite_lines(game, snapshot, [stale], now), [])
        unpriced = dict(base, odds=None, grade=dict(base['grade'], thin=False))
        self.assertEqual(build_site.favorite_lines(game, snapshot, [unpriced], now), [])

    def test_a_safe_fresh_line_below_the_official_bar_is_labeled_research_only(self):
        now = datetime(2026, 9, 19, 13, tzinfo=timezone.utc)
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z'}
        row = {'id': 'side-1', 'gameId': 'NFL-1', 'state': 'open', 'gameMarket': True,
               'title': 'Atlanta +2.5', 'market': 'point spread', 'direction': 'home', 'line': 2.5,
               'odds': -110, 'book': 'DraftKings', 'observedAt': '2026-09-19T12:40:00Z',
               'grade': {'tier': 'pass', 'chance': .54, 'needs': .524, 'edge': 1.6, 'projection': -1.0,
                         'calibrated': True, 'thin': False, 'limited': False}}
        rows = build_site.favorite_lines(game, snapshot, [row], now)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['belowBar'])
        self.assertEqual(rows[0]['holdReason'], 'Positive value, but below the official-play bar.')

        losing = dict(row, id='side-2', grade=dict(row['grade'], chance=.51, edge=-1.4))
        rows = build_site.favorite_lines(game, snapshot, [losing], now)
        self.assertEqual(rows[0]['holdReason'], 'The price needs more wins than my number gives it.')

    def test_a_thin_sample_never_reads_strong_and_closed_or_unpriced_lines_get_no_grade(self):
        self.assertEqual(build_site.grade_line(self.line(), self.snapshot, thin=True)['tier'], 'lean')
        self.assertIsNone(build_site.grade_line(self.line(state='closed'), self.snapshot, False))
        self.assertIsNone(build_site.grade_line(self.line(odds=None), self.snapshot, False))
        self.assertIsNone(build_site.grade_line(self.line(), None, False))

    def test_a_prop_needs_a_v2_projection_for_that_player(self):
        prop = {'state': 'open', 'odds': -115, 'line': 55.5, 'direction': 'OVER', 'athleteId': '10',
                'title': 'Player Ten OVER 55.5 receiving yards'}
        self.assertEqual(build_site.grade_line(prop, self.snapshot, False)['projection'], 70.0)
        self.assertIsNone(build_site.grade_line(dict(prop, athleteId='99'), self.snapshot, False))

    def test_projection_sheet_values_keep_the_best_real_price_and_its_gate_state(self):
        lines = [
            {'gameId': 'NFL-1', 'gameMarket': True, 'state': 'open', 'market': 'point spread', 'side': 'home',
             'line': -3.5, 'odds': -110, 'book': 'DraftKings', 'observedAt': '2026-09-19T12:00:00Z',
             'grade': {'chance': .54, 'needs': .524, 'edge': 1.6, 'tier': 'pass', 'thin': False}},
            {'gameId': 'NFL-1', 'gameMarket': True, 'state': 'open', 'market': 'point spread', 'side': 'away',
             'line': 4.0, 'odds': -105, 'book': 'FanDuel', 'observedAt': '2026-09-19T12:00:00Z',
             'grade': {'chance': .56, 'needs': .512, 'edge': 4.8, 'tier': 'lean',
                       'performanceCaution': True, 'performanceNeed': 3.0, 'thin': False}},
            {'gameId': 'NFL-1', 'gameMarket': True, 'state': 'open', 'market': 'total points', 'direction': 'under',
             'line': 44.5, 'odds': 100, 'book': 'BetMGM', 'observedAt': '2026-09-19T12:00:00Z',
             'grade': {'chance': .55, 'needs': .5, 'edge': 5.0, 'tier': 'strong', 'thin': False}},
            {'gameId': 'NFL-1', 'gameMarket': True, 'state': 'open', 'market': 'total points', 'direction': 'over',
             'line': 43.5, 'odds': -120, 'book': 'Caesars', 'grade': None},
        ]
        values = build_site.sheet_values(lines, datetime(2026, 9, 19, 18, tzinfo=timezone.utc))['NFL-1']
        self.assertEqual((values['spread']['side'], values['spread']['odds'], values['spread']['book']),
                         ('away', -105, 'FanDuel'))
        self.assertTrue(values['spread']['performanceCaution'])
        self.assertEqual(values['spread']['performanceNeed'], 3.0)
        self.assertEqual((values['total']['side'], values['total']['line'], values['total']['edge']),
                         ('under', 44.5, 5.0))
        self.assertEqual(build_site.sheet_values(lines, datetime(2026, 9, 20, 1, tzinfo=timezone.utc)), {},
                         'a price older than twelve hours cannot earn a sheet highlight')


class PropRowTests(unittest.TestCase):
    def test_player_lines_become_board_rows_with_the_models_lean(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5]}]}, 'away': None}}
        capture = {'retrievedAt': '2026-09-19T12:05:00Z', 'source': 'https://example.test/props',
                   'lines': {'10': {'recYds': [55.5, 57.5], 'recLong': [18.5, 18.5]}, '99': {'rec': [3.5, 3.5]}}}
        now = datetime(2026, 9, 19, 13, tzinfo=timezone.utc)
        rows = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]}, {'10': 'Player Ten'},
                                    {'10': 3, '99': 1}, {}, now)
        by_id = {r['id']: r for r in rows}
        self.assertEqual(sorted(by_id), ['prop-NFL-1-10-recYds', 'prop-NFL-1-99-rec'], 'recLong has no projection market')
        row = by_id['prop-NFL-1-10-recYds']
        self.assertEqual((row['title'], row['state'], row['odds'], row['position']), ('Player Ten over 55.5 receiving yards', 'unpriced', None, 'WR'))
        self.assertEqual(row['grade']['tier'], 'lean')
        self.assertGreater(row['grade']['chance'], 0.6)
        self.assertIsNone(row['grade']['needs'])
        self.assertFalse(row['grade']['calibrated'])
        other = by_id['prop-NFL-1-99-rec']
        self.assertIsNone(other['grade'])
        self.assertEqual(other['gradeNote'], 'no v2 projection for this player')

    def test_a_priced_player_line_takes_the_best_book_and_is_graded_against_it(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5]}]}, 'away': None}}
        capture = {'retrievedAt': '2026-09-19T12:05:00Z', 'source': 'https://example.test/props',
                   'lines': {'10': {'recYds': [55.5, 57.5]}}}
        prices = {'NFL-1': {'retrievedAt': '2026-09-19T12:40:00Z', 'source': 'https://example.test/odds', 'books': {
            'draftkings': {'markets': {'recYds': {'Player Ten Jr.': {'line': 55.5, 'over': -115, 'under': -105}}}},
            'fanduel': {'markets': {'recYds': {'Player Ten': {'line': 54.5, 'over': -118, 'under': -104}}}}}}}
        rows = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]}, {'10': 'Player Ten'},
                                    {'10': 3}, {}, datetime(2026, 9, 19, 13, tzinfo=timezone.utc), prices)
        row = rows[0]
        self.assertEqual((row['state'], row['book'], row['line'], row['odds']), ('open', 'FanDuel', 54.5, -118),
                         'the over takes the lowest number on offer')
        self.assertEqual(row['title'], 'Player Ten over 54.5 receiving yards')
        self.assertEqual(len(row['books']), 2, 'a suffix does not hide the same player at another book')
        self.assertEqual(row['grade']['needs'], round(118 / 218, 3), 'a price means the chance has something to beat')
        self.assertGreater(row['grade']['edge'], 0)
        self.assertEqual(row['grade']['tier'], 'pass', 'raw-only value is not a calibrated lean')
        self.assertEqual(row['observedAt'], '2026-09-19T12:40:00Z', 'the row is as fresh as the price on it')

    def test_prop_price_shopping_never_crosses_the_projection_and_reverses_the_lean(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'BUF'}, 'away': {'id': '2', 'abbreviation': 'MIN'}}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.1', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'receptions': [3.9, 1.0, 7.0]}]},
                                'away': None}}
        capture = {'retrievedAt': '2026-09-19T12:05:00Z', 'source': 'https://example.test/props',
                   'lines': {'10': {'rec': [3.5, 3.5]}}}
        prices = {'NFL-1': {'retrievedAt': '2026-09-19T12:40:00Z', 'source': 'https://example.test/odds', 'books': {
            'draftkings': {'markets': {'rec': {'Player Ten': {'line': 3.5, 'over': -144, 'under': 110}}}},
            'betmgm': {'markets': {'rec': {'Player Ten': {'line': 4.5, 'over': 145, 'under': -190}}}}}}}
        row = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]},
                                   {'10': 'Player Ten'}, {'10': 7}, {},
                                   datetime(2026, 9, 19, 13, tzinfo=timezone.utc), prices,
                                   calibration={'NFL': (0.11, 0.0)})[0]
        self.assertEqual((row['direction'], row['line'], row['book'], row['odds']),
                         ('over', 3.5, 'DraftKings', -144))
        self.assertEqual(row['books'], [{'book': 'DraftKings', 'line': 3.5, 'odds': -144}],
                         'the plus-money 4.5 is above the 3.9 projection, so it cannot represent the Over lean')
        self.assertEqual((row['grade']['view'], row['grade']['chanceDisplay']), ('pass', None),
                         'a rejected candidate remains gradeable but exposes no public betting probability')

    def test_the_board_shows_the_calibrated_chance_the_desk_acts_on(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5]}]}, 'away': None}}
        capture = {'retrievedAt': '2026-09-19T12:05:00Z', 'source': 'https://example.test/props',
                   'lines': {'10': {'recYds': [55.5, 57.5]}}}
        prices = {'NFL-1': {'retrievedAt': '2026-09-19T12:40:00Z', 'source': 'https://example.test/odds', 'books': {
            'fanduel': {'markets': {'recYds': {'Player Ten': {'line': 54.5, 'over': -118, 'under': -104}}}}}}}
        args = ({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]}, {'10': 'Player Ten'}, {'10': 3}, {},
                datetime(2026, 9, 19, 13, tzinfo=timezone.utc), prices)
        raw = build_site.prop_rows(*args)[0]['grade']
        shrunk = build_site.prop_rows(*args, calibration={'NFL': (0.13, 0.0)})[0]['grade']
        self.assertAlmostEqual(shrunk['chance'], round(0.5 + 0.13 * (raw['raw'] - 0.5), 3), places=3)
        self.assertTrue(shrunk['calibrated'])
        self.assertEqual(shrunk['raw'], raw['raw'], 'the raw number is kept beside it')
        self.assertLess(shrunk['edge'], 0, 'shrunk toward a coin flip, it no longer clears -118')
        self.assertEqual((raw['view'], shrunk['view']), ('pass', 'pass'), 'raw-only and negative learned value both fail')
        self.assertEqual(shrunk['tier'], 'pass')
        self.assertEqual(shrunk['rawTier'], 'lean', 'the desk still records its refusal for learning')
        gentle = build_site.prop_rows(*args, calibration={'NFL': (0.9, 0.0)})[0]['grade']
        self.assertEqual(gentle['view'], 'lean', 'a calibrated chance that still clears the price stays a lean')
        self.assertEqual(build_site.prop_rows(*args, calibration={'CFB': (0.13, 0.0)})[0]['grade']['chance'], raw['chance'],
                         'another league\'s calibration does not apply')

    def test_college_player_lines_come_from_the_priced_feed_and_are_graded_before_they_are_played(self):
        game = {'id': 'CFB-1', 'league': 'CFB', 'state': 'pre', 'kickoff': '2026-10-03T16:00:00Z',
                'home': {'id': '1', 'abbreviation': 'MICH'}, 'away': {'id': '2', 'abbreviation': 'IOWA'}}
        snapshot = {'gameId': 'CFB-1', 'league': 'CFB', 'model': 'v2.0', 'publishedAt': '2026-10-02T12:00:00Z', 'kickoff': game['kickoff'],
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5]}]}, 'away': None}}
        record = {'gameId': 'CFB-1', 'retrievedAt': '2026-10-03T12:00:00Z', 'source': 'x', 'books': {
            'fanduel': {'markets': {'recYds': {'Player Ten': {'line': 56.5, 'over': -110, 'under': -110}}}},
            'draftkings': {'markets': {'recYds': {'Player Ten Jr.': {'line': 55.5, 'over': -115, 'under': -105}},
                                       'rec': {'Nobody Known': {'line': 3.5, 'over': -110, 'under': -110}}}}}}
        captures = build_site.feed_captures({'CFB-1': [record]}, {'CFB-1': game}, {'CFB-1': [snapshot]}, {'10': 'Player Ten'})
        self.assertEqual(captures['CFB-1'][0]['lines'], {'10': {'recYds': [55.5, None]}}, "DraftKings' main number, matched by name")
        self.assertEqual(captures['CFB-1'][0]['provider'], 'DraftKings')
        rows = build_site.prop_rows(captures, {'CFB-1': game}, {'CFB-1': [snapshot]}, {'10': 'Player Ten'}, {'10': 3}, {},
                                    datetime(2026, 10, 3, 13, tzinfo=timezone.utc), {'CFB-1': record})
        grade = rows[0]['grade']
        self.assertEqual((rows[0]['state'], rows[0]['league']), ('open', 'CFB'))
        self.assertEqual((grade['tier'], grade['view'], grade.get('unproven')), ('pass', 'pass', True),
                         'the desk judges it (and learning grades it); the site says it is graded before it is played')
        calibrated = build_site.prop_rows(captures, {'CFB-1': game}, {'CFB-1': [snapshot]}, {'10': 'Player Ten'}, {'10': 3}, {},
                                          datetime(2026, 10, 3, 13, tzinfo=timezone.utc), {'CFB-1': record}, calibration={'CFB': (0.9, 0.0)})
        self.assertNotIn('unproven', calibrated[0]['grade'])

    def test_a_role_settled_last_season_is_not_thin_on_one_game(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5]}]}, 'away': None}}
        capture = {'retrievedAt': '2026-09-19T12:05:00Z', 'source': 'https://example.test/props', 'lines': {'10': {'recYds': [55.5, 55.5]}}}
        now = datetime(2026, 9, 19, 13, tzinfo=timezone.utc)
        veteran = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]}, {'10': 'Player Ten'}, {'10': 1}, {}, now,
                                       None, {('10', '1')})
        self.assertEqual(veteran[0]['grade']['tier'], 'lean', 'sixteen games in this role last season settle it')
        self.assertFalse(veteran[0]['grade']['thin'])
        moved = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]}, {'10': 'Player Ten'}, {'10': 1}, {}, now,
                                     None, {('10', '9')})
        self.assertTrue(moved[0]['grade']['thin'], 'the same player on a new team is a new role')

    def test_a_price_is_taken_at_the_number_the_feed_shows(self):
        record = {'retrievedAt': '2026-09-21T09:00:00Z', 'source': 'https://example.test/odds', 'books': {
            'draftkings': {'markets': {'cmp': {'Jaxson Dart': {'line': 34.5, 'over': -114, 'under': -113,
                                                              'alternates': [{'line': 19.5, 'over': -125, 'under': -102}]}}}}}}
        self.assertEqual(build_site.price_quotes(record, 'cmp', 'Jaxson Dart', 19.5), [('draftkings', 19.5, -125, -102)],
                         "the rung matching the feed's number is the one priced")
        self.assertEqual(build_site.price_quotes(record, 'cmp', 'Jaxson Dart', 24.5), [('draftkings', 34.5, -114, -113)],
                         'with no matching rung the book keeps its own number')
        self.assertEqual(build_site.price_quotes(record, 'cmp', 'Nobody', 19.5), [])

    def test_a_questionable_player_never_reads_as_a_lean(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        player = {'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5], 'limited': True}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [player]}, 'away': None}}
        capture = {'retrievedAt': '2026-09-19T12:05:00Z', 'source': 'https://example.test/props', 'lines': {'10': {'recYds': [55.5, 55.5]}}}
        now = datetime(2026, 9, 19, 13, tzinfo=timezone.utc)
        row = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]}, {'10': 'Player Ten'}, {'10': 5}, {}, now)[0]
        self.assertTrue(row['grade']['limited'])
        self.assertEqual(row['grade']['tier'], 'pass', 'five games of role does not outrank a questionable tag')
        healthy = dict(snapshot, players={'home': {'players': [{k: v for k, v in player.items() if k != 'limited'}]}, 'away': None})
        ok = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [healthy]}, {'10': 'Player Ten'}, {'10': 5}, {}, now)[0]
        self.assertEqual(ok['grade']['tier'], 'lean')

    def test_a_prop_row_names_the_stat_behind_its_market(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'gameId': 'NFL-1', 'league': 'NFL', 'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5]}]}, 'away': None}}
        capture = {'retrievedAt': '2026-09-19T12:05:00Z', 'source': 'https://example.test/props', 'lines': {'10': {'recYds': [55.5, 55.5]}}}
        now = datetime(2026, 9, 19, 13, tzinfo=timezone.utc)
        rows = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]}, {'10': 'Player Ten'}, {'10': 3}, {}, now)
        self.assertEqual(rows[0]['stat'], 'recYds', 'the site reads the stat off the row, never off the words')
        self.assertEqual(rows[0]['market'], 'receiving yards')

    def test_a_thin_sample_prop_stays_grey(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': '2026-09-20T17:00:00Z',
                'home': {'id': '1', 'abbreviation': 'ATL'}, 'away': {'id': '2', 'abbreviation': 'CAR'}}
        snapshot = {'model': 'v2.0', 'publishedAt': '2026-09-19T12:00:00Z',
                    'players': {'home': {'players': [{'id': '10', 'pos': 'RB', 'carries': [7.0, 3.0, 11.0]}]}, 'away': None}}
        capture = {'retrievedAt': '2026-09-19T12:05:00Z', 'source': 'https://example.test/props', 'lines': {'10': {'car': [13.5, 13.5]}}}
        rows = build_site.prop_rows({'NFL-1': [capture]}, {'NFL-1': game}, {'NFL-1': [snapshot]}, {}, {'10': 1}, {},
                                    datetime(2026, 9, 19, 13, tzinfo=timezone.utc))
        self.assertEqual(rows[0]['direction'], 'under')
        self.assertGreater(rows[0]['grade']['chance'], 0.9)
        self.assertEqual(rows[0]['grade']['tier'], 'pass', 'one game this season cannot set a role')
        self.assertTrue(rows[0]['grade']['thin'])


class ForecastTests(unittest.TestCase):
    def test_model_strength_ranks_put_best_offense_and_defense_first(self):
        ranks = build_site.rating_ranks({'A': {'off': 4.0, 'def': 1.5},
                                         'B': {'off': -1.0, 'def': -3.0},
                                         'C': {'off': 4.0, 'def': 0.0}})
        self.assertEqual(ranks['A'], {'offense': 1, 'defense': 3, 'teams': 3})
        self.assertEqual(ranks['B'], {'offense': 3, 'defense': 1, 'teams': 3})
        self.assertEqual(ranks['C'], {'offense': 1, 'defense': 2, 'teams': 3}, 'ties share first place')

    def test_game_card_keeps_each_teams_current_model_ranks(self):
        game = dict(slate_game('NFL-test', '2026-10-05T00:20:00Z'), season=2026)
        strength = {'1': {'offense': 8, 'defense': 20, 'teams': 32},
                    '2': {'offense': 14, 'defense': 4, 'teams': 32}}
        card = build_site.game_card(game, {}, None, {}, {}, strength=strength)
        self.assertEqual(card['home']['strength'], strength['1'])
        self.assertEqual(card['away']['strength'], strength['2'])

    def test_a_snapshot_published_after_kickoff_is_never_the_forecast(self):
        snaps = [{'publishedAt': '2026-09-20T12:00:00Z'}, {'publishedAt': '2026-09-20T16:30:00Z'}]
        self.assertEqual(build_site.pregame(snaps, '2026-09-20T17:00:00Z'), snaps)
        self.assertEqual(build_site.pregame(snaps, '2026-09-20T16:00:00Z'), snaps[:1])
        self.assertEqual(build_site.pregame(snaps, '2026-09-20T11:00:00Z'), [])

    def test_lean_is_model_margin_against_the_market_margin(self):
        market = {'spread': -3.0, 'total': 44.5}
        self.assertEqual(build_site.lean({'margin': 5.0, 'total': 42.0}, market), {'spread': 2.0, 'side': 'home', 'total': -2.5})
        with_chance = build_site.lean({'margin': 5.0, 'total': 42.0}, market, 'CFB', {'margin': 16.31, 'total': 16.18})
        self.assertGreater(with_chance['spreadChance'], 0.5)
        self.assertLess(with_chance['spreadChance'], 0.55, 'a 2-point gap is worth little after calibration')
        self.assertGreater(with_chance['totalChance'], 0.5)
        nfl = build_site.lean({'margin': 5.0, 'total': 42.0}, market, 'NFL', {'margin': 13.21, 'total': 12.79})
        self.assertEqual(nfl['spreadChance'], 0.5, 'NFL spreads carry no information after calibration')
        self.assertEqual(build_site.lean({'margin': 1.0, 'total': 44.5}, market)['side'], 'away')
        self.assertIsNone(build_site.lean({'margin': 1.0, 'total': 44.5}, None))
        self.assertIsNone(build_site.lean({'margin': 3.0, 'total': 44.5}, market)['side'])
        cautious = build_site.lean({'margin': 5.0, 'total': 42.0}, market, 'NFL', {'margin': 13.21, 'total': 12.79}, {'NFL/total'})
        self.assertTrue(cautious['totalCaution'], 'poor performance is a visible higher-bar caution')
        self.assertNotIn('spreadCaution', cautious)
        self.assertEqual(cautious['totalChance'], nfl['totalChance'], 'the number is kept; only the label changes')


class TableTests(unittest.TestCase):
    def wr(self, pid, team, rec, yds):
        return {'id': pid, 'team': team, 'name': f'Player {pid}', 'pos': 'WR', 'rec': rec, 'recYds': yds, 'tgt': rec + 2}

    def test_player_rows_keep_the_log_layout_and_home_flags(self):
        records = [game('1', datetime(2025, 9, 7, 17, tzinfo=timezone.utc), 'A', 'B', 24, 17, players=[self.wr('10', 'A', 5, 70)]),
                   game('2', datetime(2025, 9, 14, 17, tzinfo=timezone.utc), 'B', 'A', 20, 13, players=[self.wr('10', 'A', 3, 30)]),
                   game('3', datetime(2025, 9, 21, 17, tzinfo=timezone.utc), 'A', 'C', 21, 20, neutral=True,
                        players=[self.wr('10', 'A', 8, 101)])]
        trend = {'league': 'NFL', 'athleteId': '10', 'gameId': 'NFL-next', 'kickoff': '2025-10-01T17:00:00Z',
                 'kind': 'main', 'stat': 'recYds', 'line': 49.5, 'direction': 'over',
                 'dvp': {'rank': 22, 'of': 32}, 'vsQuality': {'bottom10': {'hits': 2, 'games': 3}},
                 'opponentAdjustment': {'supports': True}, 'includesPriorSeason': False}
        index, shards, leaders, season = build_site.build_players('NFL', records, {'3': {'10': (61, 0.92)}},
                                                                  {('NFL', 'A'): {'abbr': 'AAA'}}, [trend])
        self.assertEqual(index, [['10', 'Player 10', 'WR', 'A', 'AAA', '2025-09-21', 3]])
        self.assertEqual(season, 2025)
        self.assertEqual(leaders['recYds'], [['10', 'Player 10', 'AAA', 201.0, 3]], 'the season leader board adds the stored games')
        self.assertEqual(leaders['passYds'], [], 'a stat nobody recorded has no leaders')
        rows = shards[10 % build_site.SHARDS['NFL']]['10']['rows']
        keys = list(build_site.LOG_KEYS)
        self.assertEqual([r[:8] for r in rows], [['1', '2025-09-07', 2025, 1, 2, 'A', 'B', 1],
                                                 ['2', '2025-09-14', 2025, 1, 2, 'A', 'B', 0],
                                                 ['3', '2025-09-21', 2025, 1, 2, 'A', 'C', -1]])
        self.assertEqual([r[8 + keys.index('recYds')] for r in rows], [70, 30, 101])
        self.assertEqual(rows[2][8 + keys.index('snaps')], 61)
        self.assertIsNone(rows[0][8 + keys.index('snapPct')], 'no snap count is unknown, not zero')
        self.assertEqual(shards[10 % build_site.SHARDS['NFL']]['10']['upcomingTrends'][0]['dvp']['rank'], 22)

    def test_player_profile_survives_when_the_latest_feed_row_omits_the_name(self):
        older = game('1', datetime(2026, 9, 7, 17, tzinfo=timezone.utc), 'A', 'B', 24, 17,
                     players=[self.wr('10', 'A', 5, 70)])
        latest = game('2', datetime(2026, 9, 14, 17, tzinfo=timezone.utc), 'B', 'A', 20, 13,
                      players=[{'id': '10', 'team': 'A', 'pos': 'WR', 'rec': 3, 'recYds': 30}])
        index, shards, _, _ = build_site.build_players('NFL', [older, latest], {},
                                                       {('NFL', 'A'): {'abbr': 'AAA'}})
        self.assertEqual(index[0][0:6], ['10', 'Player 10', 'WR', 'A', 'AAA', '2026-09-14'])
        self.assertEqual(len(shards[10 % build_site.SHARDS['NFL']]['10']['rows']), 2)

    def test_player_coverage_rejects_a_chart_link_without_a_profile(self):
        charts = {'players': [{'id': '10', 'rows': [{'date': '2026-09-07'}]},
                              {'id': '11', 'rows': []}]}
        with self.assertRaisesRegex(RuntimeError, r'NFL player coverage missing 1 linked profiles: 10'):
            build_site.validate_player_coverage('NFL', charts, [], {})
        self.assertEqual(build_site.validate_player_coverage(
            'NFL', charts, [['10', 'Player 10']], {10: {'10': {}}}), 1)

    def test_unnamed_current_player_keeps_stats_under_an_explicit_id_label(self):
        record = game('1', datetime(2026, 9, 7, 17, tzinfo=timezone.utc), 'A', 'B', 24, 17,
                      players=[{'id': '10', 'team': 'A', 'pos': 'WR', 'rec': 2, 'recYds': 19}])
        index, shards, _, _ = build_site.build_players('NFL', [record], {},
                                                       {('NFL', 'A'): {'abbr': 'AAA'}})
        self.assertEqual(index[0][0:3], ['10', 'Player 10', 'WR'])
        self.assertEqual(shards[10 % build_site.SHARDS['NFL']]['10']['rows'][0][0], '1')

    def test_player_charts_keep_all_stats_for_upcoming_roles_in_a_compact_payload(self):
        now = datetime(2026, 10, 4, 15, tzinfo=timezone.utc)
        upcoming = dict(slate_game('NFL-next', '2026-10-05T00:20:00Z'), season=2026)
        upcoming['home'].update(name='Falcons')
        upcoming['away'].update(name='Panthers')
        snapshot = {'model': 'v2.0', 'publishedAt': '2026-10-04T14:00:00Z', 'players': {
            'home': {'players': [{'id': '10', 'name': 'Player Ten', 'pos': 'WR',
                                  'receptions': [4.2, 1, 8], 'recYds': [61.5, 10, 110]}]},
            'away': {'players': []}}}
        logs = {'10': [
            {'kickoff': '2026-09-20T17:00:00Z', 'season': 2026, 'seasonType': 2, 'opp': '9', 'home': True,
             'team': '1', 'name': 'Player Ten', 'pos': 'WR',
             'stats': {'rec': 5, 'recYds': 72, 'recTD': 1, 'rzTgt': 2}},
            {'kickoff': '2025-09-20T17:00:00Z', 'season': 2025, 'seasonType': 2, 'opp': '8', 'home': False,
             'team': '1', 'name': 'Player Ten', 'pos': 'WR', 'stats': {'rec': 9, 'recYds': 140}}],
                '11': [{'kickoff': '2026-09-20T17:00:00Z', 'season': 2026, 'seasonType': 2, 'opp': '9', 'home': True,
                        'team': '1', 'name': 'Kicker Eleven', 'pos': 'PK', 'stats': {'fgm': 2, 'fga': 3, 'xpm': 3, 'kPts': 9}}]}
        line = {'gameId': 'NFL-next', 'athleteId': '10', 'stat': 'recYds', 'state': 'open', 'line': 59.5,
                'odds': -110, 'book': 'FanDuel', 'direction': 'over', 'observedAt': '2026-10-04T14:00:00Z'}
        payload = build_site.build_player_charts('NFL', [upcoming], {'NFL-next': [snapshot]}, logs, 2026, [line], now)
        self.assertEqual(len(payload['games']), 1)
        self.assertEqual(len(payload['players']), 2)
        player = next(p for p in payload['players'] if p['id'] == '10')
        self.assertEqual(player['projection'], {'rec': 4.2, 'recYds': 61.5})
        self.assertEqual(player['lines']['recYds']['line'], 59.5)
        self.assertEqual(player['rows'][0]['stats']['recTD'], 1, 'touchdowns and role stats stay available')
        self.assertEqual(player['rows'][0]['stats']['rzTgt'], 2)
        self.assertEqual(len(player['rows']), 1, 'prior seasons do not enter the current chart')
        kicker = next(p for p in payload['players'] if p['id'] == '11')
        self.assertEqual(kicker['rows'][0]['stats']['kPts'], 9, 'unprojected kickers still reach the all-stat chart')

    def test_kvb_charts_keep_history_only_for_each_players_qualifying_markets(self):
        now = datetime(2026, 10, 4, 15, tzinfo=timezone.utc)
        charts = {'players': [
            {'gameId': 'NFL-next', 'id': '10', 'side': 'home', 'rows': [
                {'date': '2026-09-13', 'stats': {'recYds': 80}},
                {'date': '2026-09-20', 'stats': {'rec': 5, 'recYds': 72, 'recTD': 1, 'rzTgt': 2}},
                {'date': '2026-09-27', 'stats': {'rec': 0, 'recYds': 0}}]},
            {'gameId': 'NFL-next', 'id': '11', 'side': 'away', 'rows': [
                {'date': '2026-09-20', 'stats': {'rushYds': 90, 'rushTD': 2}}]},
        ]}
        lines = [
            {'gameId': 'NFL-next', 'athleteId': '10', 'stat': 'rec', 'state': 'open', 'line': 3.5,
             'direction': 'over', 'grade': {'calibrated': True, 'projection': 4.2, 'edge': 1.2, 'tier': 'pass'}},
            {'gameId': 'NFL-next', 'athleteId': '11', 'stat': 'rushYds', 'state': 'open', 'line': 70.5,
             'direction': 'over', 'grade': {'calibrated': True, 'projection': 80, 'edge': 7, 'tier': 'lean',
                                            'performanceCaution': True}},
        ]
        payload = build_site.build_kvb_charts(charts, lines, [], now)
        self.assertEqual([p['id'] for p in payload['players']], ['10'])
        self.assertEqual(payload['players'][0]['rows'], [
            {'date': '2026-09-20', 'stats': {'rec': 5}},
            {'date': '2026-09-27', 'stats': {'rec': 0}},
        ])

    def test_kvb_charts_always_keep_an_open_official_prop(self):
        now = datetime(2026, 10, 4, 15, tzinfo=timezone.utc)
        charts = {'players': [{'gameId': 'NFL-next', 'id': '11', 'side': 'away', 'rows': [
            {'date': '2026-09-20', 'stats': {'rushYds': 90}}]}]}
        lines = [{'gameId': 'NFL-next', 'athleteId': '11', 'stat': 'rushYds', 'state': 'open', 'line': 70.5,
                  'direction': 'over', 'grade': {'performanceCaution': True}}]
        picks = [{'gameId': 'NFL-next', 'athleteId': '11', 'kickoff': '2026-10-05T00:20:00Z', 'league': 'NFL'}]
        payload = build_site.build_kvb_charts(charts, lines, picks, now)
        self.assertEqual([p['id'] for p in payload['players']], ['11'])

    def test_dates_are_eastern_calendar_dates(self):
        self.assertEqual(build_site.day('2026-09-18T00:15Z'), '2026-09-17')
        self.assertEqual(build_site.day('2026-12-01T01:15Z'), '2026-11-30')
        self.assertEqual(build_site.day('2026-09-13T17:00Z'), '2026-09-13')

    def test_defense_table_averages_regular_season_games_allowed(self):
        logs = {'A': [{'season': 2026, 'seasonType': 1, 'allowed': {'WR': {'recYds': 500}}},
                      {'season': 2026, 'seasonType': 2, 'allowed': {'WR': {'recYds': 150, 'rec': 12}, 'QB': {'rushTD': 2}}},
                      {'season': 2026, 'seasonType': 2, 'allowed': {'WR': {'recYds': 90, 'rec': 8}, 'QB': {'rushTD': 1}}},
                      {'season': 2025, 'seasonType': 2, 'allowed': {'WR': {'recYds': 10}}}]}
        table = build_site.defense_table('NFL', logs, 2026)
        self.assertEqual(table['A']['g'], 2)
        self.assertEqual((table['A']['WR']['recYds'], table['A']['WR']['rec']), (120.0, 10.0))
        self.assertIsNone(table['A']['QB']['att'], 'unobserved is not a zero-yard/attempt game')
        self.assertEqual(table['A']['coverage']['QB']['att'], 0)
        self.assertEqual(table['A']['coverage']['WR']['recYds'], 2)
        self.assertEqual(table['A']['QB']['rushTD'], 1.5)
        self.assertEqual(build_site.defense_table('NFL', logs, 2026, last=1)['A']['WR']['recYds'], 90.0)
        self.assertEqual(build_site.defense_table('NFL', logs, 2024), {})

    def test_defense_missing_values_do_not_inflate_a_defenses_rank(self):
        logs = {'A': [
            {'season': 2026, 'seasonType': 2, 'allowed': {'WR': {'recYds': 0}}},
            {'season': 2026, 'seasonType': 2, 'allowed': {'WR': {'recYds': 100}}},
            {'season': 2026, 'seasonType': 2, 'allowed': {'WR': {}}},
            {'season': 2026, 'seasonType': 2, 'allowed': {'WR': {'recYds': None}}},
            {'season': 2026, 'seasonType': 2, 'allowed': {'WR': {'recYds': float('nan')}}},
        ]}
        row = build_site.defense_table('NFL', logs, 2026)['A']
        self.assertEqual(row['g'], 5)
        self.assertEqual(row['WR']['recYds'], 50.0)
        self.assertEqual(row['coverage']['WR']['recYds'], 2)
        self.assertIsNone(row['TE']['recYds'])

    def test_chart_season_is_complete_and_excludes_future_or_unknown_stats(self):
        now = datetime(2026, 10, 4, 15, tzinfo=timezone.utc)
        upcoming = dict(slate_game('NFL-next', '2026-10-05T00:20:00Z'), season=2026)
        snapshot = {'model': 'v2.0', 'publishedAt': '2026-10-04T14:00:00Z', 'players': {
            'home': {'players': [{'id': '10', 'name': 'Player Ten', 'pos': 'WR'}]}, 'away': {'players': []}}}
        rows = [{'kickoff': f'2026-09-{day:02}T17:00:00Z', 'season': 2026, 'seasonType': 2,
                 'team': '1', 'opp': '2', 'home': False, 'name': 'Player Ten', 'pos': 'WR',
                 'stats': {'recYds': day - 2, 'rec': None, 'recTD': float('nan')}} for day in range(1, 23)]
        rows.append(dict(rows[0], kickoff='2026-10-05T17:00:00Z', stats={'recYds': 999}))
        payload = build_site.build_player_charts('NFL', [upcoming], {'NFL-next': [snapshot]},
                                                 {'10': list(reversed(rows))}, 2026, [], now)
        history = payload['players'][0]['rows']
        self.assertEqual(len(history), 22, 'Season must not silently mean last 20')
        self.assertEqual(history[0]['stats'], {'recYds': -1})
        self.assertEqual(history[1]['stats'], {'recYds': 0})
        self.assertEqual(history[-1]['stats'], {'recYds': 20})

class PayloadSplitTests(unittest.TestCase):
    def test_large_trend_day_splits_without_losing_rows_or_history(self):
        import tempfile
        from unittest import mock
        rows = [{'league': 'CFB', 'season': 2026, 'athleteId': str(i), 'stat': 'recYds',
                 'kickoff': '2026-10-10T16:00:00Z', 'kind': 'milestone', 'line': 10,
                 'history': [{'date': '2026-09-01', 'value': 10, 'proof': 'x' * 4000}]} for i in range(600)]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(build_site, 'OUT', Path(folder)):
            build_site.write_trends(rows, datetime(2026, 10, 7, tzinfo=timezone.utc))
            index = json.loads((Path(folder) / 'trends/index.json').read_text())
            self.assertGreater(len(index['files']), 1)
            payloads = [json.loads((Path(folder) / 'trends' / f['file']).read_text()) for f in index['files']]
            self.assertEqual(sum(len(p['rows']) for p in payloads), 600)
            self.assertEqual(sum(len(p['histories']) for p in payloads), 600)
            self.assertTrue(all((Path(folder) / 'trends' / f['file']).stat().st_size <= 1024 * 1024 for f in index['files']))

    def test_trend_history_is_stored_once_per_player_stat(self):
        history = [{'date': '2026-09-01', 'value': 10}]
        payload = build_site.trend_payload([
            {'league': 'NFL', 'season': 2026, 'athleteId': '1', 'stat': 'rec', 'line': 2.5, 'history': history},
            {'league': 'NFL', 'season': 2026, 'athleteId': '1', 'stat': 'rec', 'line': 3.5, 'history': history},
        ])
        self.assertEqual(len(payload['histories']), 1)
        self.assertEqual(payload['rows'][0]['contextKey'], payload['rows'][1]['contextKey'])
        self.assertEqual(payload['contexts'][payload['rows'][0]['contextKey']]['stat'], 'rec')
        self.assertNotIn('history', payload['rows'][0])

    def test_today_keeps_open_and_last_72_hours(self):
        now = datetime(2026, 10, 6, 12, tzinfo=timezone.utc)
        rows = [{'id': 'open'},
                {'id': 'recent', 'result': 'win', 'settledAt': '2026-10-04T12:00:00Z'},
                {'id': 'old', 'result': 'loss', 'settledAt': '2026-10-01T12:00:00Z'}]
        self.assertEqual([row['id'] for row in build_site.recent_picks(rows, now)], ['open', 'recent'])


    def test_today_leaves_dossier_on_source_row_without_changing_visible_terms(self):
        now = datetime(2026, 10, 6, 12, tzinfo=timezone.utc)
        visible = {'id': 'recent', 'result': 'loss', 'settledAt': '2026-10-06T10:00:00Z',
                   'odds': -115, 'line': 4.5, 'book': 'DraftKings', 'units': -1,
                   'delivery': {'x': 'https://x.com/example/status/123'}}
        dossier = {'reasons': [{'text': 'Original evidence'}]}
        source = dict(visible, dossier=dossier)
        self.assertEqual(build_site.recent_picks([source], now), [visible])
        self.assertEqual(source, dict(visible, dossier=dossier))

    def test_public_prices_keep_only_the_displayed_projection_fields(self):
        pick = {'probabilityAtPublication': {
            'chance': .56, 'breakEven': .524, 'calibrated': True, 'edgePoints': 3.6,
            'rawChance': .71, 'calibrationMethod': 'internal', 'calibrationN': 100}}
        self.assertEqual(build_site.public_probability(pick),
                         {'chance': .56, 'breakEven': .524, 'calibrated': True, 'edgePoints': 3.6})
        line = {'book': 'FanDuel', 'marketWindow': 'internal', 'roleHold': 'qb',
                'grade': {'projection': 51.2, 'raw': .71, 'model': 'internal', 'performanceNeed': 5}}
        self.assertEqual(build_site.reader_line(line),
                         {'book': 'FanDuel', 'roleHold': 'qb', 'grade': {'projection': 51.2}})
        self.assertEqual(pick['probabilityAtPublication']['rawChance'], .71)
        self.assertEqual(line['grade']['raw'], .71)


class MoneylineCutoffDisplayTests(unittest.TestCase):
    def test_zero_moneyline_placeholder_is_not_a_point_spread_cutoff(self):
        fields=build_site.cutoff_fields({'marketType':'moneyline','odds':130,
            'cutoff':'AWAY 0 at +130 or better; off the card at -0.5 or lower, or at +115 or worse at 0.'})
        self.assertEqual(fields['cutoffOdds'],116)
        self.assertIsNone(fields['cutoffBoundary'])


if __name__ == '__main__':
    unittest.main()


class QuarterTrendsTests(unittest.TestCase):
    def test_observed_current_season_only_no_quote_or_projection(self):
        now = datetime(2026, 10, 29, 18, tzinfo=timezone.utc)
        charts = {'season': 2026, 'games': [{'id':'next','kickoff':'2026-10-30T00:00:00Z',
            'away':{'id':'1','abbreviation':'CAR'},'home':{'id':'2','abbreviation':'GB'}}],
            'players':[{'id':'7','name':'QB','gameId':'next','side':'away','underReview':['att'],'rows':[{'date':'2026-10-19'},{'date':'2026-10-25'}]}]}
        record = {'league':'NFL','season':2026,'seasonType':2,'eventId':'old',
            'kickoff':'2026-10-20T00:00:00Z','firstQuarter':{'7':{'passYds':0,'cmp':3}}}
        records = [record, {**record,'season':2025}, {**record,'seasonType':1},
            {**record,'kickoff':'2026-11-01T00:00:00Z'},
            {**record,'eventId':'future-capture','quarterCapturedAt':'2026-10-30T00:00:00Z'}]
        rows=build_site.quarter_trends(charts, records, now)
        self.assertEqual({r['stat'] for r in rows}, {'passYds','cmp'})
        self.assertEqual(rows[0]['history'], [{'date':'2026-10-19','value':0},{'date':'2026-10-25','value':None}])
        self.assertTrue(all(r['period']=='1Q' and r['kind']=='milestone' for r in rows))
        self.assertTrue(all(r['quarterRoleCaution'] for r in rows))
        charts['players'][0]['underReview']=['car']
        self.assertFalse(any(r['quarterRoleCaution'] for r in build_site.quarter_trends(charts, records, now)),
                         'a rushing-volume caution must not contaminate passing trends')
        self.assertTrue(all(not set(r)&{'odds','book','projection','priceClears'} for r in rows))
        self.assertEqual(build_site.quarter_trends({**charts,'games':[]},records,now), [])


    def test_quarter_manifest_is_invisible_to_previous_full_game_app(self):
        from tempfile import TemporaryDirectory
        now=datetime(2026,10,29,18,tzinfo=timezone.utc)
        row={'league':'NFL','kickoff':'2026-10-30T00:00:00Z','kind':'milestone',
             'athleteId':'1','stat':'rec','line':1,'history':[{'date':'2026-10-20','value':1}]}
        with TemporaryDirectory() as folder, patch.object(build_site,'OUT',Path(folder)):
            build_site.write_trends([row,{**row,'period':'1Q'}],now)
            full=json.loads((Path(folder)/'trends/index.json').read_text())
            quarter=json.loads((Path(folder)/'trends/quarter-index.json').read_text())
            self.assertEqual(len(full['files']),1)
            self.assertEqual(len(quarter['files']),1)
            self.assertEqual(full['files'][0]['period'],'full')
            self.assertEqual(quarter['files'][0]['period'],'1Q')
            self.assertNotEqual(full['files'][0]['file'],quarter['files'][0]['file'])


class BasketballPlayerDirectoryTests(unittest.TestCase):
    def games(self, count=5, minute_values=None):
        minute_values = minute_values or [28, 30, 32, 31, 29]
        rows = []
        for i in range(count):
            rows.append({'league':'CBB','season':2027,'seasonType':2,'eventId':f'CBB-{100+i}',
                'kickoff':f'2026-11-{i+1:02d}T20:00:00Z','teams':{
                    '1':{'abbr':'AAA','home':True,'score':80},'2':{'abbr':'BBB','home':False,'score':70}},
                'players':[{'id':'101','name':'Test Guard','team':'1','pos':'G','dnp':False,
                    'stats':{'min':minute_values[i],'pts':10+i,'reb':4,'ast':3,'pra':17+i,'pa':13+i,'pr':14+i,'ra':7,'fg3m':2}}]})
        return rows

    def test_cbb_directory_keeps_the_projection_and_minutes_without_model_weights(self):
        index, shards, season = build_site.build_basketball_players(self.games(), 'CBB')
        projection = shards[101 % build_site.SHARDS['CBB']]['101']['projection']
        self.assertEqual((season, index[0][1], projection['status'], projection['games']),
                         (2027, 'Test Guard', 'ready', 5))
        self.assertGreater(projection['values']['pts'], 10)
        self.assertAlmostEqual(projection['minutes'], 30.7)
        self.assertNotIn('method', projection)
        self.assertEqual(index[0][7]['values'], projection['values'])

    def test_chart_shards_include_the_same_team_and_season_as_the_directory(self):
        index, shards, season = build_site.build_basketball_players(self.games(), 'CBB')
        with patch.object(build_site, 'write') as write:
            build_site.write_player_shards('CBB', index, shards, season, build_site.NBA_LOG_KEYS)
        path, payload = write.call_args.args
        self.assertEqual(path.parts[-3:], ('players', 'CBB', '37.json'))
        self.assertEqual(payload['season'], 2027)
        self.assertEqual(payload['directory'], {'101': index[0][3:5]})
        self.assertEqual(payload['players'], shards[37])

    def test_cbb_projection_holds_thin_and_labels_volatile_roles(self):
        index, thin, _ = build_site.build_basketball_players(self.games(2), 'CBB')
        self.assertIsNone(index[0][7])
        self.assertEqual(index[0][8], [28, 30])
        self.assertEqual(thin[101 % build_site.SHARDS['CBB']]['101']['projection']['status'], 'held')
        _, shards, _ = build_site.build_basketball_players(self.games(minute_values=[12,31,10,34,11]), 'CBB')
        self.assertEqual(shards[101 % build_site.SHARDS['CBB']]['101']['projection']['status'], 'early')

    def test_cbb_does_not_call_last_season_a_current_projection(self):
        old = self.games()
        for game in old:
            game['season'] = 2026
        current = self.games(1)
        current[0]['players'][0]['id'] = '202'
        current[0]['players'][0]['name'] = 'Current Guard'
        index, shards, season = build_site.build_basketball_players(old + current, 'CBB')
        projection = shards[101 % build_site.SHARDS['CBB']]['101']['projection']
        self.assertEqual((season, projection['status'], projection['games']), (2027, 'held', 0))
        self.assertIsNone(next(row[7] for row in index if row[0] == '101'))


class QuarterDefenseTests(unittest.TestCase):
    def records(self):
        rows=[]
        for pair in range(16):
            a,b=str(pair*2),str(pair*2+1)
            for day in range(1,6):
                players=[{'id':team,'team':team,'pos':'RB','rec':10,'recYds':999} for team in (a,b)]
                rows.append({'league':'NFL','season':2026,'seasonType':2,'eventId':f'{pair}-{day}',
                    'kickoff':f'2026-10-0{day}T18:00:00Z','retrievedAt':'2026-10-06T18:00:00Z',
                    'home':{'id':a},'away':{'id':b},'players':players,
                    'firstQuarter':{a:{'rec':1,'recYds':10+int(b)},b:{'rec':1,'recYds':10+int(a)}}})
        return rows

    def test_game_denominator_position_rank_ties_and_no_full_game_fallback(self):
        now=datetime(2026,10,29,18,tzinfo=timezone.utc)
        records=self.records()
        rows=build_site.quarter_defenses(records+records,2026,now)
        low,high=rows[('0','RB','recYds')],rows[('31','RB','recYds')]
        self.assertEqual((low['average'],low['rank'],low['games']),(10,1,5))
        self.assertEqual((high['average'],high['rank'],high['of']),(41,32,32))
        self.assertTrue(high['supports'])
        self.assertFalse(low['supports'])
        self.assertEqual(rows[('31','RB','rec')]['rank'],1,'tied means do not create a favorable rank')
        self.assertEqual(rows[('31','WR','recYds')]['average'],0,'complete family proves no credited WR receiving')
        self.assertFalse(rows[('31','WR','recYds')]['supports'])
        self.assertNotIn(('0','RB','rushYds'),rows,'no receiving-to-rushing fallback')

    def test_missing_unknown_and_future_evidence_hold_ranking(self):
        now=datetime(2026,10,29,18,tzinfo=timezone.utc)
        for change in ('missing','unknown','future','no-clock','preseason'):
            records=self.records()
            record=records[0]
            if change=='missing':record['firstQuarter']['1'].pop('recYds')
            elif change=='unknown':record['players'][1]['pos']=None
            elif change=='future':record['retrievedAt']='2026-10-30T00:00:00Z'
            elif change=='no-clock':record.pop('retrievedAt')
            else:record['seasonType']=1
            rows=build_site.quarter_defenses(records,2026,now)
            self.assertNotIn(('0','RB','recYds'),rows,change)
            self.assertIsNone(rows[('31','RB','recYds')]['rank'],change)
            self.assertFalse(rows[('31','RB','recYds')]['supports'],change)
