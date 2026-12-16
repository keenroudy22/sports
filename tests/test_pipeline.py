import sys
import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from refresh import Model, validate_report, retained_source, fetch_by_week
from urllib.error import HTTPError
from unittest.mock import patch
from io import BytesIO
import json

class PipelineTests(unittest.TestCase):
    def test_single_leg_climb_is_valid_but_other_single_leg_parlays_and_empty_climbs_are_not(self):
        g = self.game()
        p = dict(id='climb-single', title='Climb step 3', why='Verified matchup reason', risk='Game can miss',
                 sources=['https://example.com'], status='active', book='FanDuel', odds=-205,
                 quotedAt='2026-09-17T15:00:00Z', expiresAt='2026-09-17T17:00:00Z',
                 gameIds=[g['id']], cutoff='Exact quoted line', confidence=1, edge='Reviewed Climb',
                 parlayType='ladder', legs=[{'title':'Home -5.5'}], correlation='Only one game')
        r = dict(league='NFL', publishedAt='2026-09-17T16:00:00Z', parlays=[p])
        self.assertIs(validate_report(r, {g['id']:g}), r)
        p['parlayType']='longshot'
        with self.assertRaises(AssertionError): validate_report(r, {g['id']:g})
        p['parlayType']='ladder';p['legs']=[]
        with self.assertRaises(AssertionError): validate_report(r, {g['id']:g})

    def test_priced_game_pick_does_not_require_parlay_legs(self):
        g = self.game()
        p = dict(id='spread-1', title='Home -3.5', why='Independent price review', risk='Uncertain game',
                 sources=['https://example.com'], status='active', book='Book', odds=-110,
                 quotedAt='2026-09-17T15:00:00Z', expiresAt='2026-09-17T17:00:00Z',
                 gameIds=[g['id']], cutoff='-3.5 at -110', confidence=6, edge='Judgment',
                 marketType='spread', line=-3.5, direction='home')
        r = dict(league='NFL', publishedAt='2026-09-17T16:00:00Z', gamePicks=[p])
        self.assertIs(validate_report(r, {g['id']: g}), r)
        p['direction'] = 'over'
        with self.assertRaises(AssertionError):
            validate_report(r, {g['id']: g})

    def test_priced_moneyline_is_a_valid_straight_game_pick(self):
        g = self.game()
        p = dict(id='moneyline-1', title='Home moneyline', why='Two verified injuries favor home',
                 risk='The market is close', sources=['https://example.com'], status='active',
                 book='DraftKings', odds=-108, quotedAt='2026-09-17T15:00:00Z',
                 expiresAt='2026-09-17T17:00:00Z', gameIds=[g['id']], cutoff='-123',
                 confidence=2, edge='Positive expected value', marketType='moneyline',
                 line=0, direction='home')
        r = dict(league='NFL', publishedAt='2026-09-17T16:00:00Z', gamePicks=[p])
        self.assertIs(validate_report(r, {g['id']: g}), r)
        p['line'] = -1
        with self.assertRaises(AssertionError):
            validate_report(r, {g['id']: g})

    def game(self):
        return dict(id='NFL-1', league='NFL', season=2026, kickoff='2099-09-14T20:00:00Z', neutral=False,
                    home={'id':'H','score':30}, away={'id':'A','score':10}, source='https://www.espn.com')

    def test_no_market_or_future_result_in_untrained_prediction(self):
        m = Model('NFL')
        a = m.predict(self.game(), datetime.now(timezone.utc))
        g = self.game(); g['home']['score'] = 100
        b = m.predict(g, datetime.now(timezone.utc))
        self.assertEqual((a['home'],a['away']), (b['home'],b['away']))
        self.assertTrue(a['sparse'])

    def test_ratings_reward_strength_and_regress(self):
        m = Model('NFL'); m.train(self.game())
        self.assertGreater(m.ratings['H'],m.ratings['A'])
        old = m.ratings['H']; m.advance(2027)
        self.assertAlmostEqual(m.ratings['H'], old*.65)

    def test_missing_active_quote_rejected(self):
        r = dict(league='NFL',publishedAt='2026-09-14T12:00:00Z',props=[dict(id='x',title='test',why='test',risk='test',sources=['https://example.com'],status='active')])
        with self.assertRaises(AssertionError): validate_report(r, {})

    def test_overfilled_card_rejected(self):
        with self.assertRaises(AssertionError):
            validate_report(dict(league='NFL',publishedAt='2026-09-14T12:00:00Z',props=[dict(status='active')]*6), {})

    def test_a_settlement_may_settle_more_props_than_a_card_may_recommend(self):
        settled = dict(id='x', title='t', why='w', risk='r', sources=['https://example.com'], status='settled', result='win',
                       actual='6 receptions', settledAt='2026-09-21T04:00:00Z', odds=-110,
                       resultSource='https://www.espn.com/nfl/boxscore/_/gameId/1')
        r = dict(league='NFL', publishedAt='2026-09-21T04:05:00Z', props=[dict(settled, id=f'x{i}') for i in range(6)])
        self.assertIs(validate_report(r, {}), r, 'the cap counts new picks, not revisions')

    def test_late_analyst_score_rejected(self):
        g=self.game(); g['kickoff']='2026-09-13T20:00:00Z'
        r=dict(league='NFL',publishedAt='2026-09-14T12:00:00Z',scores=[dict(gameId=g['id'],home=20,away=10,why='test',confidence=3,sources=['https://example.com'])])
        with self.assertRaises(AssertionError): validate_report(r,{g['id']:g})

    def test_unverified_settlement_rejected(self):
        p=dict(id='x',title='test',why='test',risk='test',sources=['https://example.com'],status='settled',result='win')
        with self.assertRaises(AssertionError):
            validate_report(dict(league='NFL',publishedAt='2026-09-14T12:00:00Z',props=[p]),{})

    def test_historical_score_unknown_confidence_allowed(self):
        g=self.game()
        r=dict(league='NFL',publishedAt='2026-09-14T12:00:00Z',historicalImport=True,scores=[dict(gameId=g['id'],home=20,away=10,why='Screenshot import',sources=['https://example.com'])])
        self.assertIs(validate_report(r,{g['id']:g}),r)

    def test_historical_import_cannot_publish_active_pick(self):
        g=self.game()
        p=dict(id='x',title='test',why='test',risk='test',sources=['https://example.com'],status='active',book='Book',odds=-110,quotedAt='2026-09-14T11:00:00Z',expiresAt='2099-09-14T20:00:00Z',gameIds=[g['id']],cutoff='-120',confidence=5,edge='test',projection=10)
        r=dict(league='NFL',publishedAt='2026-09-14T12:00:00Z',historicalImport=True,props=[p])
        with self.assertRaisesRegex(AssertionError,'Historical import'):
            validate_report(r,{g['id']:g})

    def test_risky_props_and_verified_recent_form_are_allowed(self):
        g=self.game()
        p=dict(id='risky',title='test',why='test',risk='Higher variance',sources=['https://example.com'],status='active',book='Book',odds=125,quotedAt='2026-09-14T11:00:00Z',expiresAt='2099-09-14T20:00:00Z',gameIds=[g['id']],cutoff='+110',confidence=4,edge='test',projection=10,position='WR',recentForm=dict(stat='Over 10 yards',source='https://example.com/log',last5=dict(hits=3,sample=5),last10=dict(hits=6,sample=10)))
        r=dict(league='NFL',publishedAt='2026-09-14T12:00:00Z',riskyProps=[p])
        self.assertIs(validate_report(r,{g['id']:g}),r)

    def test_source_failure_preserves_last_success_and_marks_attempt(self):
        at=datetime(2026,9,16,0,30,tzinfo=timezone.utc)
        source={'league':'NFL','retrievedAt':'2026-09-15T19:20:00Z','url':'https://example.com','fetchStatus':'ok'}
        error=HTTPError(source['url'],400,'Bad Request',{},None)
        self.addCleanup(error.close)
        retained=retained_source('NFL',error,{'NFL':source},{'NFL-1':self.game()},at)
        self.assertEqual(retained['retrievedAt'],source['retrievedAt'])
        self.assertEqual(retained['lastAttemptAt'],'2026-09-16T00:30:00Z')
        self.assertEqual(retained['fetchStatus'],'failed')
        self.assertEqual(source['fetchStatus'],'ok')
        with self.assertRaises(HTTPError): retained_source('CFB',error,{}, {},at)

    def test_week_feed_requires_every_saved_game(self):
        at=datetime(2026,9,16,0,30,tzinfo=timezone.utc)
        g=self.game();g.update(kickoff='2026-09-17T20:00:00Z',week=2)
        def response(url, timeout=45):
            return BytesIO(json.dumps({'events':[{'id':'1'}]}).encode())
        with patch('refresh.urlopen',side_effect=response):
            events, urls=fetch_by_week('NFL',2026,{g['id']:g},at,at.replace(day=30))
            self.assertEqual([e['id'] for e in events],['1'])
            self.assertEqual(len(urls),4, 'the saved week and three upcoming weeks cover the 14-day horizon')
            other=dict(g,id='NFL-2')
            with self.assertRaisesRegex(ValueError,'missing 1 saved games'):
                fetch_by_week('NFL',2026,{g['id']:g,other['id']:other},at,at.replace(day=30))

    def test_week_feed_discovers_the_next_week_instead_of_only_refetching_saved_games(self):
        at=datetime(2026,9,30,16,30,tzinfo=timezone.utc)
        old=self.game();old.update(kickoff='2026-09-28T00:15:00Z',week=3,seasonType=2)
        def response(url, timeout=45):
            week=int(url.split('week=')[1].split('&')[0])
            ids=['1'] if week == 3 else ['2'] if week == 4 else []
            return BytesIO(json.dumps({'events':[{'id': key} for key in ids]}).encode())
        with patch('refresh.urlopen',side_effect=response):
            events, urls=fetch_by_week('NFL',2026,{old['id']:old},at,at.replace(day=30) + timedelta(days=14))
        self.assertEqual({e['id'] for e in events},{'1','2'})
        self.assertTrue(any('week=4' in url for url in urls), 'Thursday week 4 is discovered before it was saved')

    def test_cfb_reconciles_only_missing_saved_games_on_their_eastern_date(self):
        at = datetime(2026,11,26,23,tzinfo=timezone.utc)
        game = dict(self.game(), id='CFB-1', league='CFB', season=2026, week=14,
                    kickoff='2026-12-05T01:00:00Z')
        saved = {g['id']: g for g in (game, dict(game, id='CFB-2'))}
        day_url = 'https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates=20261204&groups=90&limit=1000'
        def board(url):
            return {'events': [{'id':'2'}, {'id':'unrelated'}] if url == day_url else [{'id':'1'}]}
        with patch('refresh.scoreboard_json', side_effect=board):
            events, urls = fetch_by_week('CFB',2026,saved,at,at+timedelta(days=14))
            self.assertEqual({e['id'] for e in events}, {'1','2'})
            self.assertEqual(urls.count(day_url), 1)
            saved['CFB-3'] = dict(game, id='CFB-3')
            with self.assertRaisesRegex(ValueError, 'missing 1 saved games'):
                fetch_by_week('CFB',2026,saved,at,at+timedelta(days=14))

    def test_unassigned_future_game_does_not_block_previous_saturday_final(self):
        at = datetime(2026, 11, 28, 13, tzinfo=timezone.utc)
        old = dict(self.game(), id='CFB-1', league='CFB', season=2026, week=12,
                   kickoff='2026-11-22T00:30Z', state='pre', completed=False)
        shell = dict(old, id='CFB-2', week=15, kickoff='2026-12-12T02:00Z',
                     home={'id':'-1','abbreviation':'TBD'}, away={'id':'-2','abbreviation':'TBD'})
        def scoreboard(url):
            return {'events': [{'id':'1'}] if 'week=12&' in url else []}
        with patch('refresh.scoreboard_json', side_effect=scoreboard):
            events, _ = fetch_by_week('CFB', 2026, {'a':old,'b':shell}, at, at+timedelta(days=14))
            self.assertEqual(events, [{'id':'1'}])
            shell['home'] = {'id':'97','abbreviation':'LOU'}
            with self.assertRaisesRegex(ValueError, 'missing 1 saved games'):
                fetch_by_week('CFB', 2026, {'a':old,'b':shell}, at, at+timedelta(days=14))

    def test_week_feed_uses_the_latest_past_week_when_the_saved_window_is_empty(self):
        at=datetime(2026,9,30,16,30,tzinfo=timezone.utc)
        old=self.game();old.update(league='CFB',kickoff='2026-09-20T20:00:00Z',week=4,seasonType=2)
        def response(url, timeout=45):
            week=int(url.split('week=')[1].split('&')[0])
            return BytesIO(json.dumps({'events':[{'id':'2'}] if week == 5 else []}).encode())
        with patch('refresh.urlopen',side_effect=response):
            events, urls=fetch_by_week('CFB',2026,{old['id']:old},at,at + timedelta(days=14))
        self.assertEqual({e['id'] for e in events},{'2'})
        self.assertTrue(any('week=5' in url for url in urls), 'college week 5 is discovered from the prior saved week')

    def test_week_feed_reaches_bowl_games_after_the_regular_season(self):
        # Dec 15: the fallback asked only for seasontype=2, so no bowl game reached the slate or the captures.
        at = datetime(2026, 12, 16, 15, tzinfo=timezone.utc)
        last = dict(self.game(), id='CFB-1', league='CFB', season=2026, week=16, seasonType=2,
                    kickoff='2026-12-13T01:00Z', state='post', completed=True)
        def scoreboard(url):
            if 'seasontype=3&week=1&' in url:
                return {'events': [{'id': 'bowl'}]}
            return {'events': [{'id': '1'}] if 'week=16&' in url else []}
        with patch('refresh.scoreboard_json', side_effect=scoreboard):
            events, urls = fetch_by_week('CFB', 2026, {'a': last}, at, at + timedelta(days=14))
            self.assertIn('bowl', {e['id'] for e in events})
            post = [url for url in urls if 'seasontype=3' in url]
            self.assertEqual(len(post), 5)
            self.assertTrue(all('groups=80' in url for url in post))
            # A saved bowl (postseason week 1) must not drag the regular weeks back to week 1.
            bowl = dict(last, id='CFB-bowl', week=1, seasonType=3, kickoff='2026-12-20T01:00Z', state='pre', completed=False)
            events, urls = fetch_by_week('CFB', 2026, {'a': last, 'b': bowl}, at, at + timedelta(days=14))
            self.assertFalse(any('seasontype=2&week=1&' in url for url in urls))
            self.assertIn('bowl', {e['id'] for e in events})
        early = dict(last, week=6, kickoff='2026-10-04T01:00Z')
        with patch('refresh.scoreboard_json', side_effect=lambda url: {'events': [{'id': '1'}] if 'week=6&' in url else []}):
            _, urls = fetch_by_week('CFB', 2026, {'a': early}, datetime(2026, 10, 5, tzinfo=timezone.utc),
                                    datetime(2026, 10, 19, tzinfo=timezone.utc))
            self.assertFalse(any('seasontype=3' in url for url in urls), 'no postseason reads in October')

if __name__ == '__main__': unittest.main()
