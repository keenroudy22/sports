import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import secret_santa_ticket as s

NOW = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def capture(name, market, line, over, under, alternates=()):
    return {'retrievedAt': stamp(NOW - timedelta(minutes=30)),
            'books': {'draftkings': {'markets': {market: {name: {
                'line': line, 'over': over, 'under': under,
                'alternates': [{'line': a, 'over': p} for a, p in alternates]}}}}}}


REVIEW = {'workload': 'Nineteen or more carries in each of his last three games in this role.',
          'availability': 'No designation on the final injury report.', 'matchup': 'Indoors against a soft run defense.',
          'countercase': 'An early deficit could cut his carries.', 'roleSource': 'https://www.espn.com/nfl/depth',
          'matchupSource': 'https://www.espn.com/nfl/stats', 'availabilitySource': 'https://www.espn.com/nfl/injuries'}


class SecretSantaTicket(unittest.TestCase):
    def setUp(self):
        kick = stamp(NOW + timedelta(hours=3))
        self.ctx = SimpleNamespace(
            now=NOW, names={'11': 'Ann Able', '22': 'Ben Bell'}, player_team={'11': '1', '22': '3'},
            games={'NFL-101': {'id': 'NFL-101', 'league': 'NFL', 'state': 'pre', 'kickoff': kick,
                               'home': {'id': '1', 'name': 'Falcons'}, 'away': {'id': '2', 'name': 'Vikings'}},
                   'NFL-102': {'id': 'NFL-102', 'league': 'NFL', 'state': 'pre', 'kickoff': kick,
                               'home': {'id': '3', 'name': 'Jets'}, 'away': {'id': '4', 'name': 'Dolphins'}}},
            prop_odds={'NFL-101': capture('Ann Able', 'rushYds', 74.5, -115, -105, [(59.5, -500)]),
                       'NFL-102': capture('Ben Bell', 'rec', 4.5, -110, -110, [(2.5, -600)])})
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.built = Path(temp.name) / 'secret-santa.json'
        self.built.write_text(json.dumps({'run': 3, 'balance': 3851, 'current': None, 'closed': False}))
        patcher = mock.patch.object(s, 'BUILT', self.built)
        patcher.start()
        self.addCleanup(patcher.stop)

    def spec(self, legs):
        return {'book': 'DraftKings', 'reason': 'Two featured roles at numbers well under what they usually reach.',
                'legs': legs}

    def leg(self, game, athlete, stat, line):
        return {'gameId': game, 'athleteId': athlete, 'stat': stat, 'side': 'over', 'line': line, 'review': REVIEW}

    def test_two_players_multiply_their_stored_prices(self):
        entry, held = s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5),
                                         self.leg('NFL-102', '22', 'rec', 2.5)]), self.ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual(entry['odds'], -250)                 # 1.2 x 1.1667 = 1.4 across two games
        self.assertNotIn('format', entry)
        self.assertEqual([leg['selection'] for leg in entry['legs']], ['Ann Able 60+ rushing yards', 'Ben Bell 3+ receptions'])
        self.assertEqual(entry['legs'][0]['teamId'], '1')
        self.assertTrue(entry['quoteVerified'] and entry['unboosted'])
        self.assertIn('multiplied', entry['quoteSource'])

    def test_the_step_carries_the_same_line_at_draftkings_as_a_button(self):
        entry, _ = s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5),
                                      self.leg('NFL-102', '22', 'rec', 2.5)]), self.ctx, NOW)
        url, asked = 'https://sportsbook.draftkings.com/?outcomes=0QA1%232_13L4Q1Q20+0QA3%234_13L4Q1Q20', []

        def link(play):
            asked.append(play)
            return url
        self.assertEqual(s.with_button(entry, link)['slipUrl'], url)
        self.assertEqual([(leg['player'], leg['stat'], leg['line']) for leg in asked[0]['legs']],
                         [('Ann Able', 'rushYds', 59.5), ('Ben Bell', 'rec', 2.5)])
        import slip_links
        self.assertEqual([leg['name'] for leg in slip_links.wanted(asked[0])], ['annable', 'benbell'])
        self.assertIs(s.with_button(entry, lambda play: None, lambda play: (None, None, None)), entry)

    def test_a_single_and_the_price_floor(self):
        entry, held = s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5)]), self.ctx, NOW)
        self.assertIn('-270 or better', held)                 # -500 alone is too short
        entry, held = s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 74.5)]), self.ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual((entry['format'], entry['odds']), ('single-player-rollover-v1', -115))

    def test_a_player_already_on_the_daily_card_is_refused(self):
        ticket = {'id': 'NFL-dd', 'legs': [{'gameId': 'NFL-101', 'athleteId': '11'}]}
        spec = self.spec([self.leg('NFL-101', '11', 'rushYds', 74.5)])
        self.ctx.risk_external = {'NFL-dd': ticket}
        entry, held = s.build(spec, self.ctx, NOW)
        self.assertIsNone(entry)
        self.assertIn('Ann Able: NFL-dd already has this player today', held)
        straight = {'id': 'NFL-single', 'gameIds': ['NFL-101'], 'athleteId': '11'}
        self.ctx.risk_external, self.ctx.first = {}, {'NFL-single': straight}
        self.assertIn('pick a different player for Secret Santa', s.build(spec, self.ctx, NOW)[1])
        self.ctx.first = {}
        self.assertIsNone(s.build(spec, self.ctx, NOW)[1])

    def test_open_step_same_game_and_unlisted_line_hold(self):
        self.built.write_text(json.dumps({'run': 3, 'balance': 3851, 'current': {'odds': -250}}))
        self.assertIn('still open', s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 74.5)]), self.ctx, NOW)[1])
        self.built.write_text(json.dumps({'run': 3, 'balance': 3851, 'current': None}))
        self.assertIn('different games', s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5)] * 2),
                                                 self.ctx, NOW)[1])
        self.assertIn('no stored price', s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 49.5)]), self.ctx, NOW)[1])


if __name__ == '__main__':
    unittest.main()
