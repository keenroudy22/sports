import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import community_record as record


class CommunityRecordTests(unittest.TestCase):
    def test_actual_cash_at_fifty_dollars_per_unit_never_uses_original_voided_odds(self):
        self.assertEqual(record.accounting({'result':'win','stakeDollars':10,'returnDollars':159.30,'unitDollars':50})['units'], 2.986)
        paid = record.accounting({'result':'win','stakeDollars':15,'returnDollars':83.65,'unitDollars':50,'odds':654})
        self.assertEqual(paid['units'],1.373);self.assertEqual(paid['riskUnits'],.3)
        self.assertEqual(record.accounting({'result':'loss','stakeDollars':5,'returnDollars':0,'unitDollars':50})['units'],-.1)
        self.assertEqual(record.accounting({'result':'void','stakeDollars':5,'returnDollars':5,'unitDollars':50})['units'],0)
        for changes in ({'returnDollars':None},{'unitDollars':0},{'stakeDollars':True},{'returnDollars':-1},{'returnDollars':10}):
            with self.assertRaises(ValueError):
                record.accounting({'result':'win','stakeDollars':10,'returnDollars':159.30,'unitDollars':50}|changes)

    def test_pregame_once_separate_no_fabricated_units_and_append_correction(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'data').mkdir()
            ticket = {'id': 'ticket', 'title': 'Two-leg ticket', 'league': 'NFL', 'odds': 654,
                      'kickoff': '2026-10-20T00:16:00Z', 'legs': ['A', 'B']}
            (root/'data/community.json').write_text(json.dumps({'tickets': [ticket]}))
            post = {'id': 'ticket', 'sentAt': '2026-10-19T17:00:00Z', 'link': 'https://x.com/a/status/1'}
            (root/'data/x-posted.json').write_text(json.dumps({'posts': [post, post]}))
            journal = root/'data/community-results.jsonl'
            win = {'id': 'ticket', 'result': 'win', 'settledAt': '2026-10-20T12:00:00Z', 'source': 'verified final', 'note': 'One leg voided; adjusted price unknown'}
            self.assertTrue(record.append(win, journal)); self.assertFalse(record.append(win, journal))
            rows = record.build(root)
            self.assertEqual(len(rows), 1); self.assertEqual(rows[0]['result'], 'win')
            self.assertEqual(rows[0]['lane'], 'personal'); self.assertTrue(rows[0]['accountingUnknown'])
            self.assertIsNone(rows[0]['units']); self.assertIsNone(rows[0]['riskUnits'])
            loss = dict(win, result='loss', settledAt='2026-10-20T13:00:00Z')
            record.append(loss, journal)
            self.assertEqual(record.build(root)[0]['result'], 'loss')
            self.assertEqual(len(journal.read_text().splitlines()), 2)
            record.append(dict(win, result='push', cashout=True, settledAt='2026-10-20T14:00:00Z',
                               stakeDollars=10, returnDollars=10, unitDollars=50), journal)
            cashout = record.build(root)[0]
            self.assertTrue(cashout['cashout'])
            self.assertEqual(cashout['units'], 0)
            (root/'data/x-posted.json').write_text(json.dumps({'posts': [dict(post, sentAt='2026-10-20T03:00:00Z')]}))
            self.assertEqual(record.build(root), [])

    def test_open_unit_ticket_shows_its_legs_and_an_older_one_only_their_words(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'data').mkdir()
            leg = {'gameId': 'NFL-1', 'athleteId': '1', 'player': 'A Back', 'title': 'A Back 50+ rushing yards', 'secret': 'x'}
            ticket = {'id': 'six', 'title': 'Six', 'league': 'NFL', 'odds': 321, 'riskUnits': .25,
                      'kickoff': '2026-12-04T01:15:00Z', 'legs': [leg, leg]}
            (root/'data/community.json').write_text(json.dumps({'tickets': [ticket, dict(ticket, id='old', riskUnits=None)]}))
            (root/'data/x-posted.json').write_text(json.dumps({'posts': [
                {'id': key, 'sentAt': '2026-12-03T21:00:00Z', 'link': 'https://x.com/a/status/1'} for key in ('six', 'old')]}))
            six, old = record.build(root)
            self.assertEqual(six['legs'][0], {k: v for k, v in leg.items() if k != 'secret'})
            self.assertEqual(six['riskUnits'], .25)
            self.assertEqual(old['legs'][0], {'title': leg['title']})

    def test_an_older_receipt_never_undoes_a_newer_correction(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'data').mkdir()
            ticket = {'id': 'ticket', 'title': 'Two-leg ticket', 'league': 'NFL', 'odds': 654,
                      'kickoff': '2026-10-20T00:16:00Z', 'legs': ['A', 'B']}
            (root/'data/community.json').write_text(json.dumps({'tickets': [ticket]}))
            post = {'id': 'ticket', 'sentAt': '2026-10-19T17:00:00Z', 'link': 'https://x.com/a/status/1'}
            (root/'data/x-posted.json').write_text(json.dumps({'posts': [post]}))
            journal = root/'data/community-results.jsonl'
            win = {'id': 'ticket', 'result': 'win', 'settledAt': '2026-10-20T01:00:00Z', 'source': 'verified final'}
            record.append(win, journal)
            record.append(dict(win, result='loss', settledAt='2026-10-20T02:00:00Z'), journal)
            with self.assertRaisesRegex(ValueError, 'newer than the standing settlement'):
                record.append(dict(win, note='resubmitted receipt'), journal)
            self.assertEqual(record.build(root)[0]['result'], 'loss')
            # Even a stale row already in a journal cannot win the projection.
            with journal.open('a') as stream:
                stream.write(json.dumps(dict(win, note='stale')) + '\n')
            self.assertEqual(record.build(root)[0]['result'], 'loss')
            self.assertEqual(record.latest_results([dict(win, n=1), dict(win, n=2)])['ticket']['n'], 2)

    def test_community_seasons_match_the_official_league_season(self):
        from datetime import datetime, timezone
        at = lambda text: datetime.fromisoformat(text).replace(tzinfo=timezone.utc)
        self.assertEqual(record.league_season('NBA', at('2026-12-10T00:30:00')), 2027)
        self.assertEqual(record.league_season('CBB', at('2027-02-10T00:30:00')), 2027)
        self.assertEqual(record.league_season('NBA', at('2027-04-10T00:30:00')), 2027)
        self.assertEqual(record.league_season('NFL', at('2027-01-17T18:00:00')), 2026)
        self.assertEqual(record.league_season('CFB', at('2026-12-12T20:00:00')), 2026)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'data').mkdir()
            ticket = {'id': 'nba', 'title': 'NBA ticket', 'league': 'NBA', 'odds': 300,
                      'kickoff': '2026-12-10T00:30:00Z', 'legs': ['A', 'B']}
            (root/'data/community.json').write_text(json.dumps({'tickets': [ticket]}))
            (root/'data/x-posted.json').write_text(json.dumps({'posts': [
                {'id': 'nba', 'sentAt': '2026-12-09T20:00:00Z', 'link': 'https://x.com/a/status/1'}]}))
            self.assertEqual(record.build(root)[0]['season'], 2027)

    def test_incomplete_settlement_rejected(self):
        with self.assertRaises(ValueError):
            record.append({'id': 'x', 'result': 'win'})

    def test_personal_straight_keeps_market_and_no_stake_is_inferred(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root / 'data').mkdir()
            ticket = {'id': 'personal-side', 'title': 'James Madison -11.5', 'league': 'CFB',
                      'kind': 'spreads', 'odds': -115, 'personalTicket': True,
                      'kickoff': '2026-10-22T23:00:00Z', 'legs': ['James Madison -11.5']}
            (root / 'data/community.json').write_text(json.dumps({'tickets': [ticket]}))
            post = {'id': ticket['id'], 'sentAt': '2026-10-22T17:00:00Z', 'link': 'https://x.com/a/status/2'}
            (root / 'data/x-posted.json').write_text(json.dumps({'posts': [post]}))
            row = record.build(root)[0]
            self.assertEqual(row['kind'], 'spreads')
            self.assertEqual(row['lane'], 'personal')
            self.assertIsNone(row['riskUnits'])
            self.assertIsNone(row['units'])
            self.assertNotIn('stakeDollars', row)
            # Older one-leg personal darts were stored in the parlay namespace;
            # retain their original prop classification when adding new sides.
            ticket['kind'] = 'parlays'
            (root / 'data/community.json').write_text(json.dumps({'tickets': [ticket]}))
            self.assertEqual(record.build(root)[0]['kind'], 'props')

    def test_site_first_ticket_shows_before_x_and_keeps_its_original_publication(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'data').mkdir()
            legs = [{'gameId': 'CBB-1', 'title': 'A -2.5', 'line': -2.5, 'odds': -175, 'market': 'spread'},
                    {'gameId': 'CBB-2', 'title': 'B +4.5', 'line': 4.5, 'odds': -200, 'market': 'spread'}]
            key = 'community:personal-ticket:four-on-the-floor-2026-12-16'
            ticket = {'id': key, 'title': 'Four on the Floor', 'league': 'CBB', 'odds': 480, 'personalTicket': True,
                      'kickoff': '2026-12-16T23:00Z', 'publishedAt': '2026-12-16T15:00:00Z', 'legs': legs,
                      'priceEstimated': True}   # Dec 20: this flag stopped two site builds
            (root/'data/community.json').write_text(json.dumps({'tickets': [ticket]}))
            (root/'data/x-posted.json').write_text(json.dumps({'posts': []}))
            (root/'data/community-settlements.jsonl').write_text('')
            self.assertEqual(record.source_privacy_issues(root), [])
            [row] = record.build(root)
            self.assertEqual(row['publishedAt'], '2026-12-16T15:00:00Z')
            self.assertNotIn('priceEstimated', row)
            self.assertTrue(row['posted']); self.assertEqual(row['delivery'], {})
            self.assertEqual(row['season'], 2027); self.assertIsNone(row['result'])
            # The X post arrives later: its link fills delivery, the site time stays the original publication.
            post = {'id': key, 'sentAt': '2026-12-16T15:40:00Z', 'link': 'https://x.com/a/status/2'}
            late = dict(post, sentAt='2026-12-17T01:00:00Z', link='https://x.com/a/status/3')
            (root/'data/x-posted.json').write_text(json.dumps({'posts': [late, post]}))
            [row] = record.build(root)
            self.assertEqual(row['publishedAt'], '2026-12-16T15:00:00Z')
            self.assertEqual(row['delivery'], {'xAt': '2026-12-16T15:40:00Z', 'link': 'https://x.com/a/status/2'})
            # Grading is unchanged: the standing settlement attaches the same way.
            (root/'data/community-settlements.jsonl').write_text(json.dumps({
                'id': key, 'result': 'loss', 'settledAt': '2026-12-17T05:00:00Z', 'cashout': False,
                'publicNote': 'Three of four covered.', 'accountingUnknown': True, 'units': None,
                'riskUnits': None}) + '\n')
            [row] = record.build(root)
            self.assertEqual((row['result'], row['entryNote']), ('loss', 'Three of four covered.'))

    def test_ticket_without_or_with_a_late_site_stamp_still_needs_a_pregame_x_post(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'data').mkdir()
            base = {'id': 't', 'title': 'Ticket', 'league': 'CBB', 'odds': 400, 'kickoff': '2026-12-16T23:00Z',
                    'legs': ['A', 'B']}
            post = {'id': 't', 'sentAt': '2026-12-16T18:00:00Z', 'link': 'https://x.com/a/status/1'}
            for ticket in (base, dict(base, publishedAt='2026-12-16T23:30:00Z'), dict(base, publishedAt='soon')):
                (root/'data/community.json').write_text(json.dumps({'tickets': [ticket]}))
                (root/'data/x-posted.json').write_text(json.dumps({'posts': []}))
                self.assertEqual(record.build(root), [])
                (root/'data/x-posted.json').write_text(json.dumps({'posts': [post]}))
                [row] = record.build(root)
                self.assertEqual(row['publishedAt'], '2026-12-16T18:00:00Z')
                self.assertEqual(row['delivery'], {'xAt': '2026-12-16T18:00:00Z', 'link': 'https://x.com/a/status/1'})
            # An X post earlier than a later site stamp stays the first publication.
            (root/'data/community.json').write_text(json.dumps({'tickets': [dict(base, publishedAt='2026-12-16T20:00:00Z')]}))
            self.assertEqual(record.build(root)[0]['publishedAt'], '2026-12-16T18:00:00Z')
