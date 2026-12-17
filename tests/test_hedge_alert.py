import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import arbs  # noqa: E402
import hedge_alert as h  # noqa: E402
import stored_ticket  # noqa: E402

NOW = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)


def summary(state, home=('2', 60), away=('30', 50), players=(), period=4, clock='5:00', names=('Home', 'Away')):
    return {'header': {'competitions': [{
        'status': {'period': period, 'displayClock': clock,
                   'type': {'state': state, 'completed': state == 'post', 'shortDetail': 'Q4'}},
        'competitors': [{'homeAway': 'home', 'score': str(home[1]),
                         'team': {'id': home[0], 'location': names[0]}},
                        {'homeAway': 'away', 'score': str(away[1]),
                         'team': {'id': away[0], 'location': names[1]}}]}]},
        'boxscore': {'players': [{'statistics': [{'keys': ['points', 'rebounds', 'assists'],
                                                  'athletes': [{'athlete': {'id': pid}, 'stats': stats}
                                                               for pid, stats in players]}]}]}}


def ticket(legs):
    return {'type': 'publish', 'id': 'T1', 'title': '3-leg lotto at DraftKings', 'odds': 1200,
            'firstKickoff': '2026-12-17T00:00:00Z', 'legs': legs}


LEGS = [
    {'gameId': 'NBA-1', 'marketType': 'spread', 'team': '2', 'line': -4.5, 'direction': 'home', 'title': 'Celtics -4.5'},
    {'gameId': 'NBA-2', 'market': 'reb', 'athleteId': '9', 'line': 8.5, 'direction': 'over', 'title': 'Towns 9+ rebounds'},
    {'gameId': 'NBA-3', 'market': 'pts', 'athleteId': '7', 'line': 17.5, 'direction': 'over', 'title': 'Randle 18+ points'},
]


class HedgeAlertTest(unittest.TestCase):
    def run_with(self, games, rows):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data' / 'nba-fun').mkdir(parents=True)
            (root / 'data' / 'nba-fun' / 'tickets.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
            sent = []
            fetch = lambda url: games[url.rsplit('=', 1)[1]]  # noqa: E731
            state = root / 'state.json'
            keys = h.run(now=NOW, root=root, state_path=state, fetch=fetch, log=lambda *_: None,
                         notify=lambda t, m: sent.append((t, m)), watch_path=root / 'none.json',
                         owner_path=root / 'owner.json')
            again = h.run(now=NOW, root=root, state_path=state, fetch=fetch, log=lambda *_: None,
                          notify=lambda t, m: sent.append((t, m)), watch_path=root / 'none.json',
                         owner_path=root / 'owner.json')
            return keys, again, sent

    def test_pings_once_when_one_leg_is_left(self):
        games = {'1': summary('post', home=('2', 110), away=('30', 100)),
                 '2': summary('in', players=[('9', ['10', '11', '2'])]),
                 '3': summary('in', players=[('7', ['12', '5', '3'])])}
        keys, again, sent = self.run_with(games, [ticket(LEGS)])
        self.assertEqual(keys, ['T1'])
        self.assertEqual(again, [])
        self.assertEqual(len(sent), 1)
        self.assertIn('2 of 3 legs in', sent[0][1])
        self.assertIn('Randle 18+ points', sent[0][1])
        self.assertIn('$20.00 returns $260.00', sent[0][1])

    def test_silent_when_a_leg_lost_or_two_are_open(self):
        lost = {'1': summary('post', home=('2', 101), away=('30', 100)),
                '2': summary('in', players=[('9', ['10', '11', '2'])]),
                '3': summary('in', players=[('7', ['12', '5', '3'])])}
        self.assertEqual(self.run_with(lost, [ticket(LEGS)])[0], [])
        open_two = {'1': summary('in'), '2': summary('in', players=[('9', ['10', '11', '2'])]),
                    '3': summary('pre')}
        self.assertEqual(self.run_with(open_two, [ticket(LEGS)])[0], [])

    def test_settled_and_single_leg_tickets_are_skipped(self):
        games = {'1': summary('post', home=('2', 110), away=('30', 100)),
                 '2': summary('in', players=[('9', ['10', '11', '2'])]),
                 '3': summary('in', players=[('7', ['12', '5', '3'])])}
        rows = [ticket(LEGS), {'type': 'settle', 'id': 'T1', 'result': 'win'}]
        self.assertEqual(self.run_with(games, rows)[0], [])
        single = dict(ticket(LEGS[:1]), id='T2')
        self.assertEqual(self.run_with(games, [single])[0], [])

    def test_text_legs_are_skipped_not_fatal(self):
        self.assertEqual(h.open_tickets([dict(ticket(LEGS), legs=['Celtics -4.5', 'Towns 9+'])], NOW), [])

    def test_under_leg(self):
        leg = {'gameId': 'NBA-3', 'market': 'pts', 'athleteId': '7', 'line': 17.5, 'direction': 'under'}
        self.assertEqual(h.leg_status(leg, h.game_state(summary('in', players=[('7', ['18', '1', '1'])])))[0], 'lost')
        self.assertEqual(h.leg_status(leg, h.game_state(summary('post', players=[('7', ['12', '1', '1'])])))[0], 'won')

    def test_pushes_are_not_losses_or_wins(self):
        over = {'gameId': 'NBA-2', 'market': 'pts', 'athleteId': '7', 'line': 18, 'direction': 'over'}
        under = dict(over, direction='under')
        final = h.game_state(summary('post', players=[('7', ['18', '1', '1'])]))
        self.assertEqual(h.leg_status(over, final)[0], 'push')
        self.assertEqual(h.leg_status(under, final)[0], 'push')
        spread = {'gameId': 'NBA-1', 'marketType': 'spread', 'team': '2', 'line': -10}
        self.assertEqual(h.leg_status(spread, h.game_state(summary('post', home=('2', 110), away=('30', 100))))[0],
                         'push')

    def test_late_leg_keeps_the_ticket_in_window(self):
        legs = [dict(LEGS[0], kickoff='2026-12-16T17:00:00Z'), dict(LEGS[1], kickoff='2026-12-17T02:00:00Z')]
        row = dict(ticket(legs), firstKickoff='2026-12-16T17:00:00Z')
        self.assertEqual([r['id'] for r in h.open_tickets([row], NOW)], ['T1'])

    def test_football_tracker_states(self):
        watch = {'picks': {'a': {'pickId': 'P', 'state': 'final-win'}, 'b': {'pickId': 'P', 'state': 'live'},
                           'c': {'pickId': 'Q', 'state': 'final-loss'}, 'd': {'pickId': 'Q', 'state': 'live'}}}
        self.assertEqual([p for p, _, _ in h.football_candidates(watch)], ['P'])


FOUR = {'id': 'community:four-on-the-floor', 'title': 'Four on the Floor', 'odds': 451, 'status': 'active',
        'kickoff': '2026-12-17T00:00:00Z',
        'legs': [{'gameId': 'CBB-1', 'title': 'Columbia -8.5 vs. Norfolk State', 'line': -8.5, 'market': 'spread',
                  'kickoff': '2026-12-17T00:00:00Z'},
                 {'gameId': 'CBB-2', 'title': 'Bellarmine +2.5 at Southern Indiana', 'line': 2.5, 'market': 'spread',
                  'kickoff': '2026-12-17T01:00:00Z'}]}


class CommunityAndOwnerTicketTest(unittest.TestCase):
    def run_four(self, bellarmine, owner=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            (root / 'data' / 'community.json').write_text(json.dumps({'tickets': [FOUR]}))
            if owner:
                (root / 'owner.json').write_text(json.dumps({'tickets': [owner]}))
            games = {'1': summary('post', home=('5', 89), away=('6', 77), names=('Columbia', 'Norfolk State')),
                     '2': bellarmine}
            sent = []
            keys = h.run(now=NOW, root=root, state_path=root / 's.json', log=lambda *_: None,
                         fetch=lambda url: games[url.rsplit('=', 1)[1]], notify=lambda t, m: sent.append((t, m)),
                         watch_path=root / 'none.json', owner_path=root / 'owner.json')
            return keys, sent

    def test_big_second_half_lead_on_the_last_leg_says_lock(self):
        game = summary('in', home=('7', 39), away=('8', 48), period=2, clock='11:58',
                       names=('Southern Indiana', 'Bellarmine'))
        keys, sent = self.run_four(game)
        self.assertEqual(keys, ['community:four-on-the-floor', 'community:four-on-the-floor:lock'])
        self.assertIn('covering by 11.5', sent[1][1])

    def test_late_slip_says_take_the_cash_out(self):
        game = summary('in', home=('7', 60), away=('8', 56), period=2, clock='4:10',
                       names=('Southern Indiana', 'Bellarmine'))
        keys, sent = self.run_four(game)
        self.assertEqual(keys, ['community:four-on-the-floor', 'community:four-on-the-floor:slip'])

    def test_first_half_lead_is_not_a_lock_yet(self):
        game = summary('in', home=('7', 20), away=('8', 35), period=1, clock='3:00',
                       names=('Southern Indiana', 'Bellarmine'))
        self.assertEqual(self.run_four(game)[0], ['community:four-on-the-floor'])

    def test_owner_ticket_uses_real_stake_and_payout(self):
        owner = dict(FOUR, stake=50, toPay=291.67)      # the same bet as the community ticket: one ping, real money
        game = summary('in', home=('7', 39), away=('8', 48), period=2, clock='11:58',
                       names=('Southern Indiana', 'Bellarmine'))
        keys, sent = self.run_four(game, owner=owner)
        self.assertEqual(keys, ['community:four-on-the-floor', 'community:four-on-the-floor:lock'])
        self.assertIn('$50.00 returns $291.67', sent[0][1])
        self.assertIn('It pays $291.67', sent[1][1])


class OwnerDec16Test(unittest.TestCase):
    def test_arb_phone_ping_only_for_draftkings_and_fanduel(self):
        self.assertTrue(arbs.fd_dk({'first': {'bookKey': 'draftkings'}, 'second': {'bookKey': 'fanduel'}}))
        self.assertFalse(arbs.fd_dk({'first': {'bookKey': 'draftkings'}, 'second': {'bookKey': 'betmgm'}}))

    def test_lotto_leg_may_reach_minus_650(self):
        self.assertEqual(stored_ticket.STYLES['lotto']['legPrice'], (-650, 400))


if __name__ == '__main__':
    unittest.main()
