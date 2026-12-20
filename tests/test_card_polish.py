"""Card polish, Dec 16 (owner: graphics are slacking): the $50 WINS example, no PRICE FROM LEGS jargon, singular
counts, fuller light-day receipts, consistent NBA codes, and the holiday skin on every ticket family."""
import base64
import unittest.mock
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import social_style
import ticket_card
import ticket_cards
import ticket_kit

HAT = '#D7262F'
IMAGE = 'data:image/png;base64,' + base64.b64encode((ROOT / 'site' / 'kookn-mark.png').read_bytes()).decode('ascii')


def words(svg):
    return [''.join(node.itertext()) for node in ET.fromstring(svg).iter('{http://www.w3.org/2000/svg}text')]


def three_leg(**extra):
    pick = {'id': 'NBA-fun-polish', 'odds': 367, 'book': 'DraftKings', 'riskUnits': .25,
            'publishedAt': '2026-12-16T15:00:00Z', 'legs': [
                {'title': 'Anthony Davis 10+ rebounds', 'odds': -124, 'kickoff': '2026-12-17T00:00:00Z'},
                {'title': 'Isaiah Hartenstein 4+ assists', 'odds': -166, 'kickoff': '2026-12-17T00:30:00Z'},
                {'title': 'Ryan Rollins 4+ rebounds', 'odds': -175, 'kickoff': '2026-12-17T01:00:00Z'}]}
    pick.update(extra)
    return pick


FOUR = {'id': 'community:personal-ticket:four-on-the-floor-2026-12-15', 'league': 'CBB', 'personalTicket': True,
        'parlayType': 'community', 'odds': 534, 'book': 'Fanatics', 'publishedAt': '2026-12-15T18:39:31Z',
        'priceEstimated': True, 'legs': [
            {'gameId': 'CBB-1', 'title': 'Siena -3.5 at Monmouth', 'odds': -208, 'kickoff': '2026-12-15T22:00Z'},
            {'gameId': 'CBB-2', 'title': 'Delaware +10.5 at Duquesne', 'odds': -175, 'kickoff': '2026-12-16T00:00Z'},
            {'gameId': 'CBB-3', 'title': 'St. Thomas -4.5 vs. UC San Diego', 'odds': -147, 'kickoff': '2026-12-16T01:00Z'},
            {'gameId': 'CBB-4', 'title': 'Pacific +4.5 at New Mexico State', 'odds': -161, 'kickoff': '2026-12-16T01:30Z'}]}


class ExampleWinTests(unittest.TestCase):
    def test_the_example_is_profit_on_fifty_in_whole_dollars(self):
        self.assertEqual(ticket_kit.example_win(367), 184)          # was "$50 PAYS $234"
        self.assertEqual(ticket_kit.example_win(534), 267)
        self.assertEqual(ticket_kit.example_win(-120), 42)
        self.assertEqual(ticket_kit.example_win(2000, stake=25), 500)
        self.assertEqual(ticket_kit.example_line(367), ('$50 WINS', '$184', ''))
        self.assertEqual(ticket_kit.example_line(534, True), ('$50 WINS', '$267', ''))
        self.assertEqual(ticket_kit.example_line(300, past=True), ('$50 WON', '$150', ''))

    def test_rail_card_says_wins_profit_and_never_pays(self):
        text = words(ticket_card.fun_svg(three_leg(), {}, art=[{'kind': 'photo', 'uri': IMAGE}] * 3))
        self.assertIn('$50 WINS', text)
        self.assertIn('$184', text)
        self.assertFalse([w for w in text if 'PAYS' in w or 'PRICE FROM LEGS' in w or w == 'EST.'])
        self.assertEqual(social_style.privacy_issues('\n'.join(text)), [])

    def test_estimated_prices_say_est_on_the_example_line_on_every_ticket_shape(self):
        two_rails = ticket_card.fun_svg(FOUR, {}, art=[None] * 4)
        one_rail = ticket_card.fun_svg(three_leg(priceEstimated=True), {}, art=[None] * 3)
        slip = ticket_card.fun_svg(three_leg(priceEstimated=True, legs=[
            {'title': f'Player Number{i} {4 + i}+ rebounds', 'odds': -150, 'kickoff': '2026-12-17T00:00:00Z'}
            for i in range(7)], odds=1450), {}, art=[None] * 7)
        for svg in (two_rails, one_rail, slip):
            text = words(svg)
            self.assertIn('$50 WINS', text)
            self.assertNotIn('EST.', text)
            self.assertNotIn('PRICE FROM LEGS', ' '.join(text))
            self.assertEqual(social_style.privacy_issues('\n'.join(text)), [])
        self.assertIn('$267', words(two_rails))

    def test_four_on_the_floor_shows_the_example_but_other_personal_tickets_keep_my_card(self):
        text = words(ticket_card.fun_svg(FOUR, {}, art=[None] * 4))
        self.assertNotIn('MY CARD', text)
        self.assertIn('FOUR ON THE FLOOR', text)
        other = dict(FOUR, id='community:personal-ticket:cfb-four-2026-10-22')
        text = words(ticket_card.fun_svg(other, {}, art=[None] * 4))
        self.assertIn('MY CARD', text)
        self.assertFalse([w for w in text if '$' in w])

    def test_cooked_ticket_says_won_profit(self):
        data = ticket_card.fun_data(three_leg(), {}, art=[None] * 3)
        for leg in data['legs']:
            leg['made'] = 'HAD 11'
        data.update(settled='2026-12-17T05:00:00Z', lotto=False)
        text = words(ticket_cards.cooked_ticket_card(data).svg())
        self.assertIn('$50 WON $184', text)
        self.assertFalse([w for w in text if 'PAID' in w])

    def test_privacy_allows_only_the_exact_examples(self):
        for ok in ('$50 WINS $184', '$50 WINS\n$267\nEST.', '$25 WINS $1,000', '$50 WON $150', '$50 PAYS $234'):
            self.assertEqual(social_style.privacy_issues(ok), [], ok)
        for private in ('$40 WINS $201', '$50 WINS $184 and I bet $20', 'I won $500'):
            self.assertTrue(social_style.privacy_issues(private), private)


class OrderRailContextTests(unittest.TestCase):
    def test_four_on_the_floor_legs_print_opponent_and_tip_from_the_record(self):
        data = ticket_card.fun_data(FOUR, {}, art=[None] * 4)
        self.assertEqual([leg['short_title'] for leg in data['legs']],
                         ['Siena -3.5', 'Delaware +10.5', 'St. Thomas -4.5', 'Pacific +4.5'])
        self.assertEqual(data['legs'][0]['title'], 'Siena -3.5 at Monmouth')      # the full title is kept
        self.assertEqual(data['legs'][0]['context'], ('at Monmouth', '5:00 PM ET'))
        self.assertEqual(data['legs'][2]['context'][0], 'vs. UC San Diego')
        text = ' '.join(words(ticket_cards.rail_card(data).svg()))
        for exact in ('at Monmouth', 'at Duquesne', 'vs. UC San Diego', 'at New Mexico State', '−208', '−161'):
            self.assertIn(exact, text)

    def test_no_context_is_invented_without_a_stored_opponent_or_kickoff(self):
        title, context = ticket_card.leg_context({'title': 'Anthony Davis 10+ rebounds'})
        self.assertEqual((title, context), ('Anthony Davis 10+ rebounds', (None, None)))
        data = ticket_card.fun_data(dict(three_leg(), legs=[{k: v for k, v in leg.items() if k != 'kickoff'}
                                                            for leg in three_leg()['legs']]), {}, art=[None] * 3)
        self.assertFalse([leg for leg in data['legs'] if 'context' in leg])
        # a game total is never mistaken for a side with an opponent
        self.assertEqual(ticket_card.leg_context({'title': 'Packers at Buccaneers over 38.5'})[0],
                         'Packers at Buccaneers over 38.5')

    def test_opponent_comes_from_the_stored_game_for_team_and_player_legs(self):
        games = {'G': {'league': 'NBA', 'away': {'id': '26', 'abbreviation': 'UTAH', 'short': 'Jazz'},
                       'home': {'id': '4', 'abbreviation': 'CHI', 'short': 'Bulls'}}}
        self.assertEqual(ticket_card.leg_context({'title': 'Jazz +6.5', 'gameId': 'G'}, games)[1][0], 'at Bulls')
        neutral = {'G': dict(games['G'], neutralSite=True)}
        self.assertEqual(ticket_card.leg_context({'title': 'Jazz +6.5', 'gameId': 'G'}, neutral)[1][0], 'vs. Bulls')
        self.assertEqual(ticket_card.leg_context({'title': 'Coby White 3+ threes', 'gameId': 'G', 'athleteId': '9'},
                                                 games, {'9': '4'})[1][0], 'vs. Jazz')

    def test_every_rail_shape_with_context_passes_the_card_checks(self):
        for count in (2, 3, 4, 5, 6):
            legs = (FOUR['legs'] * 2)[:count]
            data = ticket_card.fun_data(dict(FOUR, legs=legs), {}, art=[None] * count)
            card = ticket_cards.rail_card(data)
            self.assertEqual(ticket_kit.qa(card, str(count)), [])


class ReviewFixTests(unittest.TestCase):
    """Gemini review of fe3bb47ab."""

    def test_personal_ticket_without_stake_never_prints_dollars_even_without_social_units(self):
        pick = dict(three_leg(), personalTicket=True, riskUnits=None, publishedAt='2026-10-01T15:00:00Z')
        data = ticket_card.fun_data(pick, {}, art=[None] * 3)
        self.assertTrue(data['personal_no_stake'])
        for social in (True, False):
            for card in (ticket_cards.rail_card(dict(data, social_units=social)),
                         ticket_cards.ticket_card(dict(data, social_units=social, legs=data['legs'] * 3))):
                text = words(card.svg())
                self.assertIn('MY CARD', text)
                self.assertFalse([w for w in text if '$' in w], social)
        # Four on the Floor keeps its example by the owner's direction
        four = ticket_card.fun_data(FOUR, {}, art=[None] * 4)
        self.assertTrue(four['personal_no_stake'])
        self.assertIn('$50 WINS', words(ticket_cards.rail_card(dict(four, social_units=False)).svg()))

    def test_a_hidden_example_never_prices_bad_odds(self):
        data = ticket_card.fun_data(dict(three_leg(), personalTicket=True, riskUnits=None), {}, art=[None] * 3)
        ticket_cards.rail_card(dict(data, odds=0, social_units=False)).svg()             # 0 would raise if priced
        ticket_cards.ticket_card(dict(data, odds=0, legs=data['legs'] * 3)).svg()
        with unittest.mock.patch.object(ticket_kit, 'example_line', side_effect=AssertionError('priced')):
            ticket_cards.rail_card(data).svg()
            ticket_cards.ticket_card(dict(data, legs=data['legs'] * 3)).svg()

    def test_list_renderers_keep_the_opponent_in_the_title(self):
        legs = [dict(leg, odds=-150) for leg in FOUR['legs']] * 2           # eight legs: the slip list
        data = ticket_card.fun_data(dict(FOUR, legs=legs), {}, art=[None] * 8)
        text = ' '.join(words(ticket_cards.ticket_card(data).svg()))
        self.assertIn('Monmouth', text)
        self.assertIn('New Mexico State', text)

    def test_an_opponent_that_cannot_fit_stays_in_the_title(self):
        leg = {'title': 'Siena -3.5 at A Very Long Opponent Name Indeed University Of Somewhere',
               'short_title': 'Siena -3.5',
               'context': ('at A Very Long Opponent Name Indeed University Of Somewhere', '5:00 PM ET')}
        title, lines = ticket_cards._rail_leg(leg, 370)
        self.assertEqual(title, leg['title'])
        self.assertEqual(lines, ['5:00 PM ET'])
        ok = dict(leg, title='Siena -3.5 at Monmouth', context=('at Monmouth', '5:00 PM ET'))
        self.assertEqual(ticket_cards._rail_leg(ok, 370), ('Siena -3.5', ['at Monmouth · 5:00 PM ET']))

    def test_team_codes_ignore_league_case_and_reach_the_hero_badge(self):
        self.assertEqual(ticket_card.team_code({'abbreviation': 'UTAH'}, 'nba', 'X'), 'UTA')
        self.assertEqual(ticket_card.team_code({'abbreviation': 'UTAH'}, None, 'X'), 'UTAH')
        games = {'G': {'league': 'NBA', 'away': {'id': '26', 'abbreviation': 'UTAH'}, 'home': {'id': '4', 'abbreviation': 'CHI'}}}
        pick = {'id': 'nba-fun-x', 'odds': 150, 'book': 'DraftKings', 'riskUnits': .25,
                'legs': [{'title': 'Lauri Markkanen 8+ rebounds', 'odds': -150, 'gameId': 'G', 'athleteId': '7'}]}
        data = ticket_card.fun_data(pick, games, {'7': '26'}, art=[{'kind': 'photo', 'uri': IMAGE}])
        self.assertEqual(data['hero_team_name'], 'UTA')

    def test_example_profit_is_exact_and_rounds_half_up(self):
        self.assertEqual(ticket_kit.example_win(103), 52)                  # $51.50 exactly
        self.assertEqual(ticket_kit.example_win(-200), 25)
        self.assertEqual(ticket_kit.example_win(-400), 13)                 # $12.50
        self.assertEqual(ticket_kit.example_line(150, stake=50.0)[0], '$50 WINS')
        with self.assertRaises(ValueError):
            ticket_kit.example_win(0)

    def test_naive_kickoffs_are_skipped_not_converted(self):
        pick = dict(three_leg(), legs=[dict(leg, kickoff='2026-12-17T00:00:00') for leg in three_leg()['legs']])
        data = ticket_card.fun_data(pick, {}, art=[None] * 3)
        self.assertFalse([leg for leg in data['legs'] if 'context' in leg])

    def test_result_stamp_takes_the_light_day_size(self):
        card = ticket_kit.Card()
        svg = ticket_kit.result_stamp(card, 968, 500, 'hit', w=200, h=76, size=46)
        self.assertIn('width="200"', svg)
        self.assertIn('height="76"', svg)


class HolidaySkinTests(unittest.TestCase):
    def test_a_bare_slate_day_is_read_as_its_own_eastern_date(self):
        self.assertEqual(ticket_kit.holiday('2026-12-15'), 'christmas')
        self.assertIsNone(ticket_kit.holiday('2026-11-30'))
        self.assertIsNone(ticket_kit.holiday('2026-12-05T12:00:00'))        # a zoneless time still stays plain

    def test_order_rail_wears_the_hat_with_a_date_only_publish_stamp(self):
        legs = [{'title': 'Siena -3.5', 'odds': -208, 'art': None}, {'title': 'Delaware +10.5', 'odds': -175, 'art': None}]
        card = ticket_cards.rail_card({'legs': legs, 'odds': 200, 'book': 'Fanatics', 'date': 'DEC 15',
                                       'social_units': True, 'price_estimated': True, 'parlayStyle': 'cbb-four',
                                       'published': '2026-12-15'}).svg()
        self.assertIn(HAT, card)
        self.assertIn('FOUR ON THE FLOOR', words(card))

    def test_three_college_legs_are_a_three_point_play(self):
        data = ticket_card.fun_data(dict(FOUR, id='community:personal-ticket:three-point-play-2026-12-21', legs=FOUR['legs'][:3]), {}, art=[None] * 3)
        self.assertEqual(data['parlayStyle'], 'cbb-three')
        self.assertTrue(ticket_cards.shows_example(data))
        self.assertIn('THREE-POINT PLAY', words(ticket_cards.ticket_card(data).svg()))

    def test_the_day_receipt_wears_the_hat_in_december_only(self):
        def final(day):
            return ticket_cards.final_card({'headline': '1-0', 'day': day, 'net_units': .91, 'rows': [
                {'result': 'hit', 'title': 'Nyck Harbor OVER 3.5 receptions', 'detail': '5 catches', 'unit_text': '+0.91u'}]}).svg()
        self.assertIn(HAT, final('2026-12-15'))
        self.assertNotIn(HAT, final('2026-11-29'))


class DayReceiptTests(unittest.TestCase):
    @staticmethod
    def rows(n):
        return [{'result': 'hit' if i % 2 == 0 else 'miss', 'title': f'Player Name{i} OVER {3.5 + i} receptions',
                 'detail': f'{5 + i} catches · cleared by 1.5', 'unit_text': '+0.91u' if i % 2 == 0 else '-1.00u'}
                for i in range(n)]

    def card(self, n, **extra):
        return ticket_cards.final_card(dict({'headline': 'X', 'day': '2026-12-15', 'net_units': .5,
                                             'rows': self.rows(n), 'row_label': 'BEST BETS'}, **extra))

    def test_counts_are_singular_for_one(self):
        self.assertEqual(ticket_cards.count_label(1, 'BEST BETS'), '1 BEST BET')
        self.assertEqual(ticket_cards.count_label(2, 'BEST BETS'), '2 BEST BETS')
        self.assertEqual(ticket_cards.count_label(1, 'PLAYS'), '1 PLAY')
        one = ' '.join(words(self.card(1).svg()))
        self.assertIn('1 BEST BET ·', one)
        self.assertNotIn('1 BEST BETS', one)
        self.assertIn('2 BEST BETS ·', ' '.join(words(self.card(2).svg())))
        self.assertIn('1 PLAY ·', ' '.join(words(self.card(1, row_label='PLAYS').svg())))

    def test_light_days_print_bigger_rows_on_a_shorter_receipt(self):
        one, three, eight = self.card(1), self.card(3), self.card(8)
        self.assertEqual(one.h, 1080)                          # a square, never less
        self.assertLess(three.h, 1350)
        self.assertGreaterEqual(eight.h, 1350)
        size = {c: max(node['size'] for node in c.texts if node['text'].startswith('OVER')) for c in (one, eight)}
        self.assertGreater(size[one], size[eight])
        for card in (one, three, eight):
            self.assertEqual(ticket_kit.qa(card, 'final'), [])

    def test_daily_final_subheading_is_singular_for_one_play(self):
        import inspect
        self.assertIn('count_label(len(rows), "PLAYS")', inspect.getsource(ticket_card.daily_result_svg))


class TeamCodeTests(unittest.TestCase):
    GAME = {'league': 'NBA', 'kickoff': '2026-12-17T01:00:00Z',
            'away': {'id': '26', 'abbreviation': 'UTAH', 'short': 'Jazz'},
            'home': {'id': '4', 'abbreviation': 'CHI', 'short': 'Bulls'},
            'players': [{'id': '4433136', 'team': '26'}]}
    PROP = {'id': 'NBA-2026-12-16-markkanen-under-8-5-reb-dk', 'title': 'Lauri Markkanen UNDER 8.5 rebounds',
            'athleteId': '4433136', 'market': 'reb', 'direction': 'under', 'line': 8.5, 'odds': -115,
            'book': 'DraftKings', 'riskUnits': 1, 'publishedAt': '2026-12-16T15:00:00Z'}

    def test_nba_matchup_uses_three_letter_codes_on_both_sides(self):
        data = ticket_card.straight_data(self.PROP, self.GAME, player_side='away',
                                         art={'kind': 'photo', 'uri': IMAGE}, fetch=lambda _: IMAGE)
        self.assertEqual((data['away'], data['home'], data['team']), ('UTA', 'CHI', 'UTA'))
        svg = ticket_card.straight_svg(self.PROP, self.GAME, player_side='away',
                                       art={'kind': 'photo', 'uri': IMAGE}, fetch=lambda _: IMAGE)
        self.assertIn('UTA at CHI', words(svg))
        self.assertNotIn('UTAH at CHI', words(svg))

    def test_college_codes_are_left_alone(self):
        self.assertEqual(ticket_card.team_code({'abbreviation': 'UTAH'}, 'CFB', 'AWAY'), 'UTAH')
        self.assertEqual(ticket_card.team_code({'abbreviation': 'GS'}, 'NBA', 'AWAY'), 'GSW')
        self.assertEqual(ticket_card.team_code({}, 'NBA', 'HOME'), 'HOME')


if __name__ == '__main__':
    unittest.main()
