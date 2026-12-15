"""Dec 13: a nine-leg player lotto was held twice by quarterback news about other players.

Its legs were saved with names but no athlete IDs, so the news check read each one as a team
bet (any starting-quarterback news holds a team bet) and the grader could not have found the
players. A player leg turns only on that player's own news."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run
import stored_ticket as t

GAME = {'id': 'NFL-401873110', 'league': 'NFL', 'home': {'id': '5', 'abbreviation': 'CLE'},
        'away': {'id': '1', 'abbreviation': 'ATL'}}


def ctx():
    return SimpleNamespace(names={'4685720': 'KC Concepcion', '9': 'Andy Dalton', '77': 'KC Concepcion'},
                           player_team={'4685720': '5', '9': '1', '77': '30'}, games={GAME['id']: GAME},
                           passers={}, starters={})


class RosterId(unittest.TestCase):
    def test_a_name_resolves_to_the_one_player_in_this_game(self):
        self.assertEqual(t.roster_id('KC Concepcion', GAME, ctx()), '4685720')

    def test_an_unknown_or_ambiguous_name_is_not_guessed(self):
        self.assertEqual(t.roster_id('Nobody Here', GAME, ctx()), '')
        both = ctx()
        both.player_team['77'] = '1'
        self.assertEqual(t.roster_id('KC Concepcion', GAME, both), '')
        self.assertEqual(t.roster_id(None, GAME, ctx()), '')

    def test_a_player_leg_without_any_roster_match_is_refused(self):
        legs = [{'gameId': GAME['id'], 'player': 'Nobody Here', 'market': 'rec', 'line': 2.5,
                 'direction': 'over', 'reason': 'x'}]
        priced, held = t.price_legs(legs, 'DraftKings', ctx(), None)
        self.assertIsNone(priced)
        self.assertIn('give the athleteId', held)


class PlayerLegNews(unittest.TestCase):
    def setUp(self):
        self.ctx = ctx()
        self.qb = {'id': 'web-1', 'kind': 'injury', 'position': 'QB', 'verified': True,
                   'entities': ['Andy Dalton', 'Michael Penix Jr.'],
                   'claim': 'Andy Dalton will start at quarterback for Atlanta after Michael Penix Jr. was placed on IR.'}
        self.own = {'id': 'injury-5-4685720', 'kind': 'injury', 'entities': ['KC Concepcion'],
                    'claim': 'KC Concepcion (WR, CLE) is listed Out'}

    def leg(self, athlete):
        return run.leg_single({'id': 'stored-x', 'title': 'KC Concepcion 3+ receptions', 'gameId': GAME['id'],
                               'athleteId': athlete, 'player': 'KC Concepcion', 'market': 'rec',
                               'direction': 'over', 'line': 2.5, 'odds': -273}, {'id': 'NFL-lotto', 'legs': []})

    def test_quarterback_news_does_not_hold_a_receiver_leg_saved_without_an_id(self):
        single = self.leg('')
        self.assertFalse(run.stored_ticket_news(single, self.qb, GAME, self.ctx))
        self.assertTrue(run.stored_ticket_news(single, self.own, GAME, self.ctx))

    def test_the_same_with_the_id(self):
        single = self.leg('4685720')
        self.assertFalse(run.stored_ticket_news(single, self.qb, GAME, self.ctx))
        self.assertTrue(run.stored_ticket_news(single, self.own, GAME, self.ctx))

    def test_a_team_leg_still_turns_on_quarterback_news(self):
        single = run.leg_single({'id': 'stored-team', 'title': 'Browns +3.5', 'gameId': GAME['id'],
                                 'marketType': 'spread', 'side': 'home', 'line': 3.5, 'odds': -150},
                                {'id': 'NFL-fun', 'legs': []})
        self.assertTrue(run.stored_ticket_news(single, self.qb, GAME, self.ctx))


class OldQuarterbackListing(unittest.TestCase):
    def setUp(self):
        import gates
        self.ctx = ctx()
        self.ctx.names.update({'11': 'Tyler Shough', '12': 'Spencer Rattler'})
        self.ctx.passers = {gates.team_key('NFL', '5'): ['11', '12', '12']}
        self.team_leg = run.leg_single({'id': 'stored-team', 'title': 'Browns +3.5', 'gameId': GAME['id'],
                                        'marketType': 'spread', 'side': 'home', 'line': 3.5, 'odds': -150},
                                       {'id': 'NFL-fun', 'legs': []})

    def listing(self, name):
        pid = {'Tyler Shough': '11', 'Spencer Rattler': '12'}[name]
        return {'id': f'injury-5-{pid}', 'kind': 'injury', 'position': 'QB', 'team': '5', 'entities': [name],
                'claim': f'{name} (QB) is listed Out', 'verified': True}

    def test_a_quarterback_who_did_not_start_last_game_is_old_news(self):
        self.assertFalse(run.stored_ticket_news(self.team_leg, self.listing('Tyler Shough'), GAME, self.ctx))

    def test_the_current_starter_listed_out_still_holds(self):
        self.assertTrue(run.stored_ticket_news(self.team_leg, self.listing('Spencer Rattler'), GAME, self.ctx))

    def test_a_starter_back_from_one_missed_game_still_holds(self):
        import gates
        self.ctx.passers = {gates.team_key('NFL', '5'): ['11', '11', '12']}
        self.assertTrue(run.stored_ticket_news(self.team_leg, self.listing('Tyler Shough'), GAME, self.ctx))

    def test_a_player_leg_saved_without_an_id_is_still_held_by_its_own_listing(self):
        single = run.leg_single({'id': 'stored-x', 'title': 'KC Concepcion 3+ receptions', 'gameId': GAME['id'],
                                 'athleteId': '', 'player': 'KC Concepcion', 'market': 'rec',
                                 'direction': 'over', 'line': 2.5}, {'id': 'NFL-lotto', 'legs': []})
        own = {'id': 'injury-5-4685720', 'kind': 'injury', 'entities': ['KC Concepcion'], 'status': 'Out',
               'claim': 'KC Concepcion (WR, CLE) is listed Out', 'verified': True}
        self.assertIn('typed injury report', run.release_pull_reason(single, [own]) or '')

    def test_with_no_passer_history_quarterback_news_still_holds(self):
        self.ctx.passers = {}
        self.assertTrue(run.stored_ticket_news(self.team_leg, self.listing('Tyler Shough'), GAME, self.ctx))


if __name__ == '__main__':
    unittest.main()
