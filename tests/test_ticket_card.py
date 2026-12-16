"""Kitchen Ticket v2 preview: exact pick facts and ESPN art routing."""
import base64
import xml.etree.ElementTree as ET
import sys
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import pick_card
import ticket_card
import ticket_cards
import ticket_climb_map
import feed


GAME = {
    'league': 'CFB', 'kickoff': '2026-10-07T23:30:00Z',
    'away': {'id': '166', 'abbreviation': 'NMSU', 'school': 'New Mexico State',
             'color': '#7E141B', 'alternateColor': '#231F20'},
    'home': {'id': '2229', 'abbreviation': 'FIU', 'school': 'Florida International',
             'color': '#091F3F', 'alternateColor': '#C3993F'},
}
PROP = {
    'id': 'CFB-2026-W6-king-over-49-5-recyds-dk', 'title': 'TK King OVER 49.5 receiving yards',
    'athleteId': '4869443', 'market': 'recYds', 'direction': 'over', 'line': 49.5,
    'odds': -102, 'book': 'DraftKings', 'riskUnits': 1, 'projection': 61.2,
    'probabilityAtPublication': {'chance': .537, 'breakEven': .505, 'calibrated': True},
    'reasoning': {'history': 'Last 10 games: 5 of 10 over 49.5.'},
}


class TicketCardTests(unittest.TestCase):
    def test_end_zone_combined_calls_and_workload_fit_the_printed_margins(self):
        choice = {'kind': 'end-zone', 'title': 'END-ZONE WORK', 'rows': [
            {'title': 'Christian McCaffrey', 'metric': '17 red-zone opportunities',
             'price': '9 inside the 10', 'tdLean': True, 'firstTdDart': True},
            {'title': 'George Kittle', 'metric': '6 red-zone opportunities', 'price': '4 inside the 10'},
            {'title': 'Rachaad White', 'metric': '6 red-zone opportunities', 'price': '3 inside the 10'},
            {'title': 'Kaytron Allen', 'metric': '4 red-zone opportunities', 'price': '2 inside the 10'},
        ]}
        svg = ticket_card.research_list_svg(choice)
        self.assertIn('ANYTIME TD LEAN + FIRST TD DART</text>', svg)
        self.assertIn('17 red-zone opportunities</text>', svg)
        self.assertNotIn('DART · 17', svg)

    def test_final_long_box_score_detail_is_shortened_or_wrapped_never_rejected(self):
        data = {'headline': '1-1', 'day': '2026-10-10', 'net_units': -0.09, 'rows': [
            {'result': 'hit', 'title': 'Nyck Harbor OVER 3.5 receptions',
             'detail': '4 catches on 8 targets · cleared by 0.5', 'unit_text': '+0.91u'},
            {'result': 'miss', 'title': 'A very long player name UNDER 249.5 passing yards',
             'detail': '9 of 22, 104 yards with a deliberately verbose factual note · missed by 145.5',
             'unit_text': '-1.00u'},
        ]}
        svg = ticket_cards.final_card(data).svg()
        self.assertIn('4 catches · cleared by 0.5', svg)
        self.assertIn('deliberately', svg)
        self.assertIn('deliberately verbose factual', svg)
        self.assertIn('missed by 145.5', svg)          # wrapped, never cut (a light day wraps at a bigger size)
        self.assertNotIn('4 catches on 8 targets', svg)

    def test_tnf_end_zone_research_uses_kitchen_ticket_without_a_bet_claim(self):
        choice = {'game': 'BUCS AT COWBOYS · THU 8:15 PM', 'rows': [
            {'title': 'Javonte Williams', 'athleteId': '4429111',
             'metric': '21 red-zone opportunities', 'price': '12 inside the 10'},
            {'title': 'CeeDee Lamb', 'athleteId': '4241389',
             'metric': '6 red-zone opportunities', 'price': '3 inside the 10'}]}
        calls = []
        def photo(url):
            calls.append(url)
            return self.image
        svg = ticket_card.end_zone_svg(choice, fetch=photo)
        for exact in ('END-ZONE WORK', 'BUCS AT COWBOYS', 'Javonte Williams',
                      '21 red-zone opportunities', 'INSIDE THE 10',
                      'RESEARCH · NOT A BET', 'keenkooks.com'):
            self.assertIn(exact, svg)
        self.assertIn('width="1080" height="1350"', svg)
        self.assertIn('>12</text>', svg)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all('/headshots/nfl/players/full/' in url for url in calls))
        for forbidden in ('>BEST BET<', 'ORDER UP', '1-800-', 'SEASON 35', '4869443:'):
            self.assertNotIn(forbidden, svg)
        with self.assertRaises(ValueError):
            ticket_card.end_zone_svg({'game': choice['game'], 'rows': [
                dict(choice['rows'][0], metric='unknown')]}, fetch=photo)

    def test_all_research_families_share_the_kitchen_ticket_list(self):
        base = {'title': 'TRENDS', 'kicker': 'OPPONENT-ADJUSTED', 'rows': [
            {'title': 'Javonte Williams over 24.5 receiving yards', 'price': '-110 FanDuel',
             'metric': '7/10 this season', 'detail': 'Falcons #24 against RB receiving',
             'hits': 7, 'games': 10},
            {'title': 'Derrick Henry over 49.5 rushing yards', 'price': '-115 DraftKings',
             'metric': '8/10 this season', 'detail': 'Falcons #21 against RB rushing',
             'hits': 8, 'games': 10},
        ]}
        for kind in ('season', 'matchup', 'upset', 'spread-dog', 'end-zone'):
            with self.subTest(kind=kind):
                svg = ticket_card.research_list_svg(dict(base, kind=kind), art={0: self.image})
                for exact in ('RESEARCH', 'TRENDS', 'RESEARCH · NOT A BET',
                              'keenkooks.com', 'width="1080" height="1350"'):
                    self.assertIn(exact, svg)
                self.assertNotIn('SLATE RESEARCH', svg)
                self.assertNotIn('>BEST BET<', svg)

    def test_research_header_has_no_duplicate_portraits_and_names_the_number(self):
        rows = [
            {'subject': 'Omarion Hampton', 'line': 'OVER 41.5 RUSH YDS', 'right': '9/10',
             'art': 'hampton'},
            {'subject': 'Omarion Hampton', 'line': 'OVER 11.5 CARRIES', 'right': '9/10',
             'art': 'hampton'},
            {'subject': "Tre' Harris", 'line': 'UNDER 4.5 CATCHES', 'right': '9/10',
             'art': 'harris'},
        ]
        calls = []
        def thumb(card, art, cx, cy, radius, ring=None):
            calls.append((art, radius))
            return '<g/>'
        with patch('ticket_cards.kit.face_thumb', side_effect=thumb):
            svg = ticket_cards.research_list_card({'title': 'MATCHUP TRENDS', 'right_label': 'HIT RATE',
                                                   'rows': rows}).svg()
        self.assertEqual([art for art, radius in calls if radius == 46], [])
        self.assertEqual([art for art, radius in calls if radius == 34],
                         ['hampton', 'hampton', 'harris'])
        self.assertIn('HIT RATE', svg)
        self.assertNotIn('>PROOF<', svg)

    def test_research_number_labels_are_plain_english(self):
        end_zone = {'kind': 'end-zone', 'title': 'END-ZONE WORK', 'rows': [
            {'title': 'Caden Creel', 'metric': '21 red-zone opportunities', 'price': '9 inside the 10', 'tdLean': True},
            {'title': 'Devonte Lyons', 'metric': '9 red-zone opportunities', 'price': '6 inside the 10'},
        ]}
        trends = {'kind': 'matchup', 'title': 'MATCHUP TRENDS', 'rows': [
            {'title': 'Player One over 49.5 receiving yards', 'price': '-110 DraftKings',
             'metric': '7/10 exact-line trend', 'detail': 'Defense allows 58 yards', 'hits': 7, 'games': 10},
            {'title': 'Player Two under 4.5 catches', 'price': '-115 FanDuel',
             'metric': '8/10 exact-line trend', 'detail': 'Defense ranks #5', 'hits': 8, 'games': 10},
        ]}
        end_zone_svg = ticket_card.research_list_svg(end_zone)
        self.assertIn('INSIDE THE 10', end_zone_svg)
        self.assertIn('ANYTIME TD LEAN', end_zone_svg)
        self.assertIn('HIT RATE', ticket_card.research_list_svg(trends))

    @classmethod
    def setUpClass(cls):
        cls.image = ('data:image/png;base64,' + base64.b64encode((ROOT / 'site' / 'kookn-mark.png').read_bytes()).decode('ascii'))
        cls.logo = ('data:image/png;base64,' + base64.b64encode((ROOT / 'site' / 'kookn-chef.png').read_bytes()).decode('ascii'))

    def test_player_photo_comes_from_espn_id_and_survives_one_failed_fetch(self):
        calls = []
        def fetch(url):
            calls.append(url)
            return None if len(calls) == 1 else self.image
        art = pick_card.artwork(PROP, GAME, fetch=fetch, player_side='away')
        self.assertEqual(art['kind'], 'photo')
        self.assertEqual(calls, [pick_card.HEADSHOT.format(sport='college-football', athlete='4869443')] * 2)

    def test_owner_tiers_show_exact_stake_and_do_not_fall_back_to_hot_plate(self):
        import html
        for lane, stake, label in [('best_bet', 1, 'BEST BET'), ('chef_pick', 2, "CHEF'S PICK")]:
            pick = dict(PROP, lane=lane, riskUnits=stake, selectionPolicy='2026-10-19-1u-2u')
            svg = html.unescape(ticket_card.straight_svg(pick, GAME, featured=True, player_side='away',
                art={'kind': 'photo', 'uri': self.image}, fetch=lambda _: self.logo))
            self.assertIn(label, svg)
            self.assertIn(f'{stake}u', svg)
            self.assertNotIn('HOT PLATE (POTD)', svg)

    def test_real_prop_shape_shows_exact_price_units_and_photo_without_season_or_helpline(self):
        import daily_potd
        import html
        import ticket_cards
        data = ticket_card.straight_data(PROP, GAME, player_side='away',
                                         art={'kind': 'photo', 'uri': self.image}, fetch=lambda _: self.logo)
        daily = ticket_cards.play_card(dict(data, seriesLabel=daily_potd.LABEL.upper()))
        self.assertIn(daily_potd.LABEL.upper(), html.unescape(daily.svg()))
        self.assertEqual(data['team'], 'NMSU')
        self.assertEqual(data['photo'], self.image)
        svg = ticket_card.straight_svg(PROP, GAME, player_side='away',
                                       art={'kind': 'photo', 'uri': self.image}, fetch=lambda _: self.logo)
        for exact in ('OVER 49.5', 'DRAFTKINGS', '1u', 'keenkooks.com',
                      'ORDER UP'):
            self.assertIn(exact, svg)
        self.assertNotIn('53.7%', svg)
        self.assertNotIn('50.5%', svg)
        self.assertNotIn('LAST 10 GAMES: 5 OF 10', svg, '50% history does not support a 50.5%-needed side')
        self.assertNotIn('>WHY<', svg)
        self.assertNotIn('BEST BETS THIS SEASON', svg)
        self.assertNotIn('1-800-', svg)
        self.assertEqual(svg.count(self.image), 1, 'the headshot is embedded once and reused')

    def test_why_requires_supporting_saved_evidence(self):
        self.assertIsNone(ticket_card.supporting_reason(PROP))
        strong = dict(PROP, reasoning={'history': 'Last 10 games: 7 of 10 over 49.5.'})
        self.assertEqual(ticket_card.supporting_reason(strong), 'Last 10 games: 7 of 10 over 49.5.')
        opposite = dict(PROP, reasoning={'history': 'Last 10 games: 8 of 10 under 49.5.'})
        self.assertIsNone(ticket_card.supporting_reason(opposite))
        thin = dict(PROP, reasoning={'history': 'Last 4 games: 4 of 4 over 49.5.'})
        self.assertIsNone(ticket_card.supporting_reason(thin))

    def test_featured_card_uses_hot_plate_potd_chip(self):
        svg = ticket_card.straight_svg(PROP, GAME, featured=True, player_side='away',
                                       art={'kind': 'photo', 'uri': self.image}, fetch=lambda _: self.logo)
        self.assertIn('HOT PLATE (POTD)', svg)
        self.assertNotIn('>BEST BET<', svg)

    def test_multi_line_ticket_shows_every_leg_not_one_hero(self):
        """Owner, Nov 30: the giant chef face said nothing about the ticket. A multi-leg ticket shows its own legs'
        art (each on its own ticket); no single leg becomes the hero, and the chef stays only without any art."""
        lotto = {'id': 'community:personal-ticket:test', 'odds': 900,
                 'book': 'FanDuel', 'riskUnits': .25, 'legs': [
                     {'title': 'Wake Forest moneyline', 'odds': -200, 'kickoff': '2026-10-17T16:00:00Z'},
                     {'title': 'Pittsburgh moneyline', 'odds': -180, 'kickoff': '2026-10-17T19:30:00Z'},
                 ]}
        art = [{'kind': 'logos', 'uris': [self.image, self.logo]},
               {'kind': 'logos', 'uris': [self.image, self.logo]}]
        data = ticket_card.fun_data(lotto, {}, art=art)
        self.assertIsNone(data['hero_logo'])
        self.assertIsNone(data['photo'])
        self.assertEqual([face[0] for face in data['faces']], ['logos', 'logos'])
        bare = ticket_card.fun_data(lotto, {}, art=[None, None])
        self.assertTrue(bare['photo'].startswith('data:image/png;base64,'))
        self.assertEqual(bare['faces'], [])

    def test_parlay_cards_show_props_and_prices_and_an_example_payout_not_units(self):
        """Owner, Nov 30: "We dont need to put units... Just props odds etc." and "maybe just put like 50 pays x". Rulebook: "$50 WINS $X", X the profit."""
        ticket = {'id': 'NBA-fun-test', 'odds': 402, 'book': 'DraftKings', 'riskUnits': .25, 'legs': [
            {'title': 'Anthony Davis 10+ rebounds', 'odds': -124, 'kickoff': '2026-12-01T00:00:00Z'},
            {'title': 'Isaiah Hartenstein 4+ assists', 'odds': -166, 'kickoff': '2026-12-01T00:30:00Z'},
            {'title': 'Ryan Rollins 4+ rebounds', 'odds': -136, 'kickoff': '2026-12-01T01:00:00Z'}]}
        art = [{'kind': 'photo', 'uri': self.image}] * 3
        svg = ticket_card.fun_svg(ticket, {}, art=art)
        texts = ' '.join(''.join(node.itertext()) for node in ET.fromstring(svg).iter('{http://www.w3.org/2000/svg}text'))
        for word in ('+402', '$50 WINS', '$201', '10+', 'REBOUNDS', 'ASSISTS', '−124', '−166', '−136'):
            self.assertIn(word, texts)
        self.assertNotIn('0.25u', texts)
        self.assertNotIn('pays 0.25u', texts)
        self.assertTrue(ticket_cards.rail_fits([{'title': leg['title']} for leg in ticket['legs']]))
        self.assertFalse(ticket_cards.rail_fits([{'title': f'Player {i} 10+ rebounds'} for i in range(8)]))

    def test_fallback_card_uses_confident_full_send_voice_and_half_unit_never_best_bet(self):
        gut = dict(PROP, lane='gut_call', riskUnits=.5)
        data = ticket_card.straight_data(gut, GAME, player_side='away',
                                         art={'kind': 'photo', 'uri': self.image}, fetch=lambda _: self.logo)
        self.assertEqual(data['seriesLabel'], 'FULL SEND')
        svg = ticket_card.straight_svg(gut, GAME, player_side='away',
                                       art={'kind': 'photo', 'uri': self.image}, fetch=lambda _: self.logo)
        self.assertIn('FULL SEND', svg)
        self.assertNotIn('GUT CALL', svg)
        self.assertIn('0.5u', svg)
        self.assertNotIn('>BEST BET<', svg)

    def test_plus_money_card_keeps_chance_private_and_shows_model_vs_book_number(self):
        plus = dict(PROP, lane='gut_call', riskUnits=.5, odds=180, projection=61.2,
                    probabilityAtPublication={'chance': .41, 'breakEven': .357, 'calibrated': True})
        svg = ticket_card.straight_svg(plus, GAME, player_side='away',
                                       art={'kind': 'photo', 'uri': self.image}, fetch=lambda _: self.logo)
        self.assertNotIn('BOOK SAYS', svg)
        self.assertIn('49.5', svg)
        self.assertNotIn('I HAVE IT AT', svg)
        self.assertNotIn('>61</text>', svg)
        self.assertNotIn('41.0%', svg)
        self.assertNotIn('35.7%', svg)

    def test_game_line_uses_both_team_logos_not_a_player_photo(self):
        pick = dict(PROP, athleteId=None, market=None, marketType='total',
                    title='NMSU at FIU over 46.5', line=46.5, odds=-110)
        data = ticket_card.straight_data(pick, GAME, fetch=lambda _: self.image)
        self.assertEqual(data['kind'], 'game')
        self.assertEqual((data['away_logo'], data['home_logo']), (self.image, self.image))
        svg = ticket_card.straight_svg(pick, GAME, fetch=lambda _: self.image)
        self.assertIn('TOTAL', svg)
        self.assertIn('OVER 46.5', svg)

    def test_long_moneyline_name_falls_back_to_team_code_and_renders(self):
        game = {
            'league': 'NFL', 'kickoff': '2026-10-19T00:20:00Z',
            'away': {'id': '6', 'abbreviation': 'DAL', 'name': 'Dallas Cowboys'},
            'home': {'id': '9', 'abbreviation': 'GB', 'name': 'Green Bay Packers'},
        }
        pick = {'id': 'NFL-2026-W6-dal-gb-ml-home-0-dk', 'title': 'Packers MONEYLINE',
                'marketType': 'moneyline', 'direction': 'home', 'line': 0,
                'odds': -112, 'book': 'DraftKings', 'riskUnits': .5,
                'projection': .60}
        data = ticket_card.straight_data(pick, game, fetch=lambda _: self.image)
        self.assertEqual(data['side'], 'GB TO WIN')
        svg = ticket_card.straight_svg(pick, game, fetch=lambda _: self.image)
        self.assertIn('GB TO WIN', svg)
        self.assertNotIn('PACKERS MONEYLINE', svg)
        self.assertNotIn('BOOK SAYS', svg)
        self.assertNotIn('I HAVE IT AT', svg)

    def test_away_moneyline_card_uses_the_selected_away_team(self):
        game = {
            'league': 'CFB', 'kickoff': '2026-11-14T17:00:00Z',
            'away': {'id': '154', 'abbreviation': 'WAKE', 'name': 'Wake Forest'},
            'home': {'id': '2567', 'abbreviation': 'SMU', 'name': 'SMU'},
        }
        pick = {'id': 'CFB-2026-W11-wake-smu-ml-away-0-dk',
                'title': 'Wake Forest MONEYLINE', 'marketType': 'moneyline',
                'direction': 'away', 'line': 0, 'odds': -102,
                'book': 'DraftKings', 'riskUnits': 1}
        data = ticket_card.straight_data(pick, game, fetch=lambda _: self.image)
        self.assertEqual(data['team'], 'WAKE')
        self.assertEqual(data['side'], 'WAKE TO WIN')
        self.assertEqual(data['team_logo'], self.image)
        svg = ticket_card.straight_svg(pick, game, fetch=lambda _: self.image)
        self.assertIn('WAKE TO WIN', svg)
        self.assertNotIn('SMU TO WIN', svg)

    def test_climb_map_uses_ledger_rows_and_labels_the_future_plan(self):
        first = {'r1': {'id': 'r1', 'parlayType': 'ladder', 'publishedAt': '2026-10-01T15:00:00Z',
                        'ladder': {'run': 1, 'step': 1, 'stake': 50, 'payout': 81, 'banked': 0},
                        'odds': -160}}
        latest = {'r1': {'result': 'win', 'settledAt': '2026-10-02T02:00:00Z'}}
        data = ticket_climb_map.from_ledger(first, latest)
        self.assertEqual(data['rows'][0]['bet'], 50)
        self.assertEqual(data['rows'][0]['cashes'], 81)
        self.assertEqual(data['rows'][0]['bank'], 16)
        self.assertEqual(data['rows'][0]['ride'], 65)
        self.assertFalse(data['rows'][0]['planned'])
        self.assertTrue(data['rows'][1]['planned'])
        svg = ticket_climb_map.climb_map(data).svg()
        self.assertIn('The plan at a typical −160 a step.', svg)
        self.assertNotIn('1-800-', svg)

    def test_moneyline_final_names_selection_and_score_margin(self):
        pick = dict(PROP, athleteId=None, title='FIU MONEYLINE', marketType='moneyline', market=None,
                    direction='home', line=0, result='win', actualValue=10,
                    actual='New Mexico State 10, FIU 20', units=0.62)
        data = ticket_card.cooked_data(pick, GAME, art={}, fetch=lambda _: self.logo)
        self.assertNotEqual(data['side'], 'HOME')
        self.assertEqual(data['line'], '')
        self.assertEqual(data['final_label'], 'FINAL · SCORING MARGIN')
        self.assertEqual(data['score_detail'], pick['actual'])
        loss = dict(pick, result='loss', actualValue=-35, units=-1)
        data = ticket_card.burnt_data(loss, GAME, art={}, fetch=lambda _: self.logo)
        self.assertEqual(data['units_lost'], -1)
        self.assertEqual(data['margin'], '35')

    def test_cooked_uses_recorded_units_and_player_team_badge(self):
        game = dict(GAME, players=[{'id': PROP['athleteId'], 'team': GAME['away']['id']}])
        won = dict(PROP, result='win', actualValue=64, units=1.02)
        data = ticket_card.cooked_data(won, game, art={'kind': 'photo', 'uri': self.image},
                                       fetch=lambda url: url)
        self.assertIn('/166.png', data['team_logo'])
        self.assertEqual(data['units_won'], 1.02)
        self.assertEqual(data['margin'], '14.5')
        svg = ticket_card.cooked_svg(won, game, art={'kind': 'photo', 'uri': self.image},
                                     fetch=lambda _: self.logo)
        self.assertIn('+1.02u WON', svg)
        self.assertNotIn('SEASON', svg)

    def test_burnt_near_miss_uses_the_reviewed_red_ticket_and_recorded_margin(self):
        game = dict(GAME, players=[{'id': PROP['athleteId'], 'team': GAME['away']['id']}])
        missed = dict(PROP, result='loss', actualValue=48, units=-1.0)
        svg = ticket_card.burnt_svg(missed, game, art={'kind': 'photo', 'uri': self.image},
                                    fetch=lambda _: self.logo)
        for text in ('BURNT', 'MISSED BY 1.5', '−1.00u', 'keenkooks.com'):
            self.assertIn(text, svg)
        self.assertNotIn('SEASON', svg)

    def test_final_has_every_result_and_same_units_as_record(self):
        rows = [dict(PROP, marketType='prop', result='win', actual='TK King: 64 receiving yards', odds=100, units=1.0),
                dict(PROP, id='other', title='Other Player UNDER 4.5 receptions', result='loss',
                     marketType='prop', market='rec', line=4.5, actual='Other Player: 6 receptions', units=-1.0)]
        data = ticket_card.final_data(rows, '2026-10-03')
        self.assertEqual(data['headline'], '1-1')
        self.assertEqual([row['unit_text'] for row in data['rows']], ['+1.00u', '-1.00u'])
        self.assertEqual(data['net_units'], 0)
        self.assertEqual(data['rows'][0]['detail'], '64 rec yds · cleared by 14.5')
        self.assertEqual(data['rows'][1]['detail'], '6 recs · missed by 1.5')
        svg = ticket_card.final_svg(rows, '2026-10-03')
        self.assertIn('HIT', svg)
        self.assertIn('MISS', svg)
        self.assertIn('NET +0.00u', svg)

    def test_final_total_detail_has_score_and_margin_without_double_space(self):
        pick = {'id': 'navy-total', 'title': 'Navy at Air Force over 46.5', 'marketType': 'total',
                'line': 46.5, 'direction': 'over', 'result': 'loss', 'actual': 'Navy 9, Air Force 14',
                'units': -1.0}
        row = ticket_card.final_data([pick], '2026-10-03')['rows'][0]
        self.assertEqual(row['detail'], 'Final: Navy 9, Air Force 14 · missed by 23.5')
        self.assertNotIn('  ', row['title'])

    def test_missing_espn_photo_retries_then_warns_in_desk_log(self):
        calls = []
        def fetch(url):
            calls.append(url)
            return None if '/headshots/' in url else self.logo
        art = pick_card.artwork(PROP, GAME, fetch=fetch, player_side='away')
        self.assertEqual(art['fallback'], 'no-headshot')
        self.assertEqual(len([url for url in calls if '/headshots/' in url]), 2)
        messages = []
        with TemporaryDirectory() as folder, patch.object(pick_card, 'chrome_path', return_value='chrome'), \
                patch.object(pick_card, 'artwork', return_value=art), \
                patch.object(pick_card, 'modern_svg', return_value='<svg/>'), \
                patch.object(pick_card, 'render'):
            feed.render_cards([{'guid': 'photo-test', 'pick': PROP, 'game': GAME, 'side': 'away'}],
                              folder, log=messages.append)
        self.assertTrue(any('headshot unavailable after retry' in message for message in messages))

    def test_ticket_cutover_requires_offset_and_keeps_older_art(self):
        self.assertEqual(pick_card.TICKET_FROM, '2026-10-08T12:00:00-04:00')
        with patch.object(pick_card, 'TICKET_FROM', '2026-10-08T11:00:00-04:00'):
            self.assertFalse(pick_card.ticket_enabled({'publishedAt': '2026-10-08T14:59:59Z'}))
            self.assertTrue(pick_card.ticket_enabled({'publishedAt': '2026-10-08T15:00:00Z'}))
            self.assertEqual(pick_card.card_theme(item={'publishedAt': '2026-10-08T15:00:00Z'}), 'ticket')
            self.assertEqual(pick_card.card_theme(item={'publishedAt': '2026-10-08T14:59:59Z'}), 'legacy')
        with patch.object(pick_card, 'TICKET_FROM', '2026-10-08'):
            self.assertFalse(pick_card.ticket_enabled({'publishedAt': '2026-10-09T12:00:00Z'}))

    def test_feed_routes_new_straight_and_leaves_old_attachment_unchanged(self):
        recent = dict(PROP, publishedAt='2026-10-08T15:01:00Z')
        old = dict(PROP, publishedAt='2026-10-08T14:59:00Z')
        with TemporaryDirectory() as folder, patch.object(pick_card, 'TICKET_FROM', '2026-10-08T11:00:00-04:00'), \
                patch.object(pick_card, 'chrome_path', return_value='chrome'), \
                patch.object(pick_card, 'artwork', return_value={'kind': 'photo', 'uri': self.image}), \
                patch.object(pick_card, 'render') as render, \
                patch.object(ticket_card, 'straight_svg', return_value='<svg data-theme="ticket"/>') as kitchen, \
                patch.object(pick_card, 'modern_svg', return_value='<svg data-theme="legacy"/>') as old_svg:
            feed.render_cards([{'guid': 'new', 'pick': recent, 'game': GAME, 'side': 'away'},
                               {'guid': 'old', 'pick': old, 'game': GAME, 'side': 'away'}], folder)
            self.assertEqual(kitchen.call_count, 1)
            self.assertEqual(old_svg.call_count, 1)
            self.assertEqual(render.call_args_list[0].args[0], '<svg data-theme="ticket"/>')
            self.assertEqual(render.call_args_list[1].args[0], '<svg data-theme="legacy"/>')
            existing = Path(folder) / 'existing.png'
            existing.write_bytes(feed.PNG + b'posted-art')
            feed.render_cards([{'guid': 'existing', 'pick': recent, 'game': GAME, 'side': 'away'}], folder,
                              posted_keys={'existing'})
            self.assertEqual(existing.read_bytes(), feed.PNG + b'posted-art')
            self.assertEqual(render.call_count, 2)

            # An unposted legacy preview must become the new ticket when its publication time qualifies.
            preview = Path(folder) / 'preview.png'
            preview.write_bytes(b'old preview')
            feed.render_cards([{'guid': 'preview', 'pick': recent, 'game': GAME, 'side': 'away'}], folder)
            self.assertEqual(render.call_count, 3)
            self.assertEqual(render.call_args.args[0], '<svg data-theme="ticket"/>')

    def test_pre_cutover_unposted_card_refreshes_but_posted_bytes_do_not(self):
        old = dict(PROP, publishedAt='2026-10-08T14:00:00Z')
        at = datetime(2026, 10, 8, 17, 0, tzinfo=timezone.utc)
        with TemporaryDirectory() as folder, patch.object(pick_card, 'TICKET_FROM', '2026-10-08T12:00:00-04:00'), \
                patch.object(pick_card, 'chrome_path', return_value='chrome'), \
                patch.object(pick_card, 'artwork', return_value={'kind': 'photo', 'uri': self.image}), \
                patch.object(ticket_card, 'straight_svg', return_value='<svg data-kookn-theme="ticket"/>') as kitchen, \
                patch.object(pick_card, 'render') as render:
            stale = Path(folder) / 'unposted.png'
            stale.write_bytes(b'legacy preview')
            sent = Path(folder) / 'posted.png'
            sent.write_bytes(feed.PNG + b'original posted attachment')
            feed.render_cards([{'guid': 'unposted', 'pick': old, 'game': GAME, 'side': 'away'},
                               {'guid': 'posted', 'pick': old, 'game': GAME, 'side': 'away'}],
                              folder, render_time=at, posted_keys={'posted'})
            kitchen.assert_called_once()
            render.assert_called_once()
            self.assertEqual(sent.read_bytes(), feed.PNG + b'original posted attachment')

    def test_settled_climb_uses_result_time_and_real_leg_marks(self):
        pick = {'id': 'rung', 'parlayType': 'ladder', 'publishedAt': '2026-10-08T14:00:00Z',
                'settledAt': '2026-10-08T16:00:00Z', 'result': 'win', 'actual': 'all 2 legs won',
                'odds': -160, 'book': 'FanDuel', 'ladder': {'run': 1, 'step': 2, 'stake': 75,
                'payout': 120, 'banked': 16, 'bankThisWin': 24, 'nextStake': 96},
                'legs': [{'title': 'Team A +3.5', 'odds': -110}, {'title': 'Over 42.5', 'odds': -110}]}
        with TemporaryDirectory() as folder, patch.object(pick_card, 'TICKET_FROM', '2026-10-08T11:00:00-04:00'), \
                patch.object(pick_card, 'chrome_path', return_value='chrome'), \
                patch.object(ticket_card, 'climb_result_svg', return_value='<svg data-theme="ticket"/>') as result_svg, \
                patch.object(pick_card, 'render') as render:
            feed.render_cards([{'guid': 'rung-result', 'ladderResult': pick}], folder, games={})
            result_svg.assert_called_once()
            self.assertEqual(render.call_args.args[0], '<svg data-theme="ticket"/>')
        with patch.object(ticket_card, 'climb_data', return_value={'legs': [{'title': 'A', 'odds': -110},
                {'title': 'B', 'odds': -110}], 'banked': 16, 'bank_this': 24, 'next_stake': 96,
                'goal': 1000, 'run': 1, 'step': 2, 'stake': 75, 'payout': 120, 'odds': -160,
                'book': 'FanDuel'}), patch.object(ticket_card.ticket_cards, 'climb_card') as card:
            card.return_value.svg.return_value = '<svg/>'
            ticket_card.climb_result_svg(pick, {})
            self.assertEqual(card.call_args.args[0]['leg_results'], {0: 'hit', 1: 'hit'})
            self.assertEqual(card.call_args.args[0]['banked'], 40)


class TastingMenuCardTests(unittest.TestCase):
    """Owner, Dec 9: event graphics, not just words. A course prints as a holiday menu."""

    def course(self, **info):
        ladder = {'run': 6, 'step': 1, 'stake': 50, 'payout': 73.81, 'banked': 0, 'bankThisWin': 0,
                  'nextStake': 73.81, 'totalAfter': 73.81, 'goal': 500, 'finish': 1000, 'fullRollover': True,
                  'course': 'Amuse-bouche'}
        ladder.update(info)
        return {'id': 'NBA-2026-ladder-1210-c6s1-fd', 'parlayType': 'ladder', 'publishedAt': '2026-12-10T15:00:00Z',
                'odds': -205, 'book': 'FanDuel', 'ladder': ladder, 'gameIds': [],
                'legs': [{'title': 'Celtics +12.5', 'odds': -400}, {'title': 'Over 205.5', 'odds': -180}]}

    def data(self, **kw):
        return {'course': 'Amuse-bouche', 'step': 1, 'stake': 50, 'payout': 73.81, 'banked': 0,
                'full_rollover': True, **kw}

    def test_menu_checks_off_served_courses_and_prices_only_the_fixed_targets(self):
        rows = ticket_cards.menu_courses(self.data(course='Salad', step=3, stake=161.2))
        self.assertEqual([r[0] for r in rows], ['Amuse-bouche', 'Soup', 'Salad', 'Fish', 'Main', 'Dessert', 'Nightcap'])
        self.assertEqual([r[1] for r in rows], ['served', 'served', 'tonight', 'future', 'future', 'future', 'future'])
        self.assertEqual([r[2] for r in rows], ['', '', '', '', '', '$500', '$1,000'])

    def test_a_miss_sends_the_course_back_and_ends_the_menu(self):
        rows = ticket_cards.menu_courses(self.data(course='Soup', step=2, stake=73.81, result='loss'))
        self.assertEqual([r[1] for r in rows][:3], ['served', 'sent-back', 'off'])

    def test_dessert_and_after_dinner_courses(self):
        rows = ticket_cards.menu_courses(self.data(course='Dessert', step=6, stake=350.4, result='win'))
        self.assertEqual(rows[-2][:2], ('Dessert', 'served'))
        self.assertEqual(len(rows), 7)
        rows = ticket_cards.menu_courses(self.data(course='Petit fours', step=8, stake=764.3))
        self.assertEqual([r[0] for r in rows], ['Dinner through Dessert', 'Coffee', 'Petit fours', 'Nightcap'])
        self.assertEqual([r[1] for r in rows], ['served', 'served', 'tonight', 'future'])

    def test_course_rungs_print_the_menu_and_other_rungs_keep_the_climb_ticket(self):
        svg = ticket_card.climb_svg(self.course(), {})
        self.assertIn('CHRISTMAS TASTING MENU', svg)
        self.assertIn('AMUSE-BOUCHE', svg)
        self.assertIn('$50 TONIGHT', svg)
        one_leg = self.course()
        one_leg['legs'] = one_leg['legs'][:1]
        self.assertIn('ONE SHOT. A MISS ENDS THE MENU.', ticket_card.climb_svg(one_leg, {}))
        self.assertNotIn('80/20', svg)
        plain = self.course()
        plain['ladder'].pop('course')
        self.assertNotIn('TASTING MENU', ticket_card.climb_svg(plain, {}))

    def test_every_course_state_passes_the_card_checks(self):
        for info, result, actual in (({}, None, None), ({}, 'win', 'legs: win, win'),
                                     ({'step': 3, 'stake': 161.2, 'payout': 238.1, 'course': 'Salad'}, 'loss', 'legs: win, loss'),
                                     ({'step': 6, 'stake': 350.4, 'payout': 517.6, 'course': 'Dessert'}, 'win', 'legs: win, win'),
                                     ({'step': 7, 'stake': 517.6, 'payout': 764.3, 'course': 'Coffee'}, None, None),
                                     ({}, 'push', 'legs: push, win')):
            pick = self.course(**info)
            if result:
                pick.update(result=result, actual=actual)
                svg = ticket_card.climb_result_svg(pick, {})
            else:
                svg = ticket_card.climb_svg(pick, {})
            ET.fromstring(svg)   # climb_svg/climb_result_svg already raise on any QA problem
        self.assertIn('SENT BACK', ticket_card.climb_result_svg(dict(self.course(), result='loss', actual='legs: loss, win'), {}))



class LowAndSlowCardTests(unittest.TestCase):
    """Owner, Dec 11: Low & Slow gets its own roast card: a dial meat thermometer climbing from $50 to DONE."""

    def cook(self, legs=2, **info):
        ladder = {'run': 7, 'step': 1, 'stake': 50, 'payout': 61.9, 'banked': 0, 'bankThisWin': 0, 'nextStake': 61.9,
                  'totalAfter': 61.9, 'start': 50, 'goal': 1000, 'finish': 1000, 'fullRollover': True,
                  'course': 'Hour 1'}
        ladder.update(info)
        return {'id': 'NFL-2026-W15-ladder-1212-c7s1-dk', 'parlayType': 'ladder', 'publishedAt': '2026-12-12T15:00:00Z',
                'odds': -420, 'book': 'DraftKings', 'ladder': ladder, 'gameIds': [],
                'legs': [{'title': 'Bills moneyline', 'odds': -240}, {'title': 'Lions -1.5', 'odds': -180}][:legs]}

    def test_cook_cards_render_and_pass_the_style_checks(self):
        import social_style
        for info, legs, result, actual in (({}, 2, None, None), ({}, 1, None, None),
                                           ({'step': 6, 'stake': 171.4, 'payout': 212.21, 'course': 'Hour 6'}, 1, 'win', 'legs: win'),
                                           ({}, 2, 'loss', 'legs: win, loss'), ({}, 2, 'push', 'legs: push, win'),
                                           ({'step': 13, 'stake': 812.5, 'payout': 1005.95, 'totalAfter': 1005.95,
                                             'course': 'Done'}, 2, 'win', 'legs: win, win'),
                                           ({'step': 16, 'stake': 600, 'payout': 742.86, 'course': 'Hour 16'}, 2, None, None)):
            pick = self.cook(legs, **info)
            if result:
                pick.update(result=result, actual=actual, settledAt='2026-12-12T23:00:00Z')
                svg = ticket_card.climb_result_svg(pick, {})
            else:
                svg = ticket_card.climb_svg(pick, {})
            ET.fromstring(svg)   # climb_svg/climb_result_svg already raise on any QA problem
            self.assertEqual(social_style.issues(svg, graphic=True, challenge=social_style.challenge_amounts(pick)), [],
                             (info, result))
            self.assertIn('LOW &amp; SLOW', svg)
            self.assertNotIn('TASTING MENU', svg)
        svg = ticket_card.climb_svg(self.cook(), {})
        for words in ('HOUR 1', 'THE CHRISTMAS ROAST', 'RIDING TONIGHT', '$61.90', '$1,000', 'DONE', 'ONE SHOT. BURNT ENDS IT.'):
            self.assertIn(words, svg)
        self.assertIn('BURNT', ticket_card.climb_result_svg(dict(self.cook(), result='loss', actual='legs: loss, win'), {}))

    def test_no_lime_or_bright_green_fill(self):
        import re
        import ticket_kit
        svg = ticket_card.climb_svg(self.cook(), {})
        for color in set(re.findall(r'fill="(#[0-9A-Fa-f]{6})"', svg)):
            if color.upper() in (ticket_kit.GREEN.upper(),):
                continue                              # the shared footer link keeps the house green text
            self.assertFalse(ticket_kit.greenish(color) and ticket_kit.luminance(color) > 0.3, color)
        for color in ticket_cards.ROAST_PANEL:
            self.assertFalse(ticket_kit.greenish(color) or ticket_kit.banned_hue(color), color)

    def test_thermometer_climbs_on_a_doubling_scale(self):
        self.assertEqual(ticket_cards.roast_fraction(50), 0)
        self.assertEqual(ticket_cards.roast_fraction(1000), 1)
        self.assertEqual(ticket_cards.roast_fraction(5000), 1)
        self.assertLess(ticket_cards.roast_fraction(100), ticket_cards.roast_fraction(400))

    def test_hour_pips_mark_cooked_tonight_and_burnt(self):
        import ticket_kit
        card = ticket_kit.Card()
        svg = ticket_cards.hour_pips(card, 3, 'loss', 900)
        self.assertEqual([t['text'] for t in card.texts], [str(i) for i in range(1, 15)])
        self.assertEqual(svg.count(ticket_cards.CHECK), 2)
        self.assertEqual(svg.count(ticket_cards.CROSS), 1)

    def test_the_tasting_menu_still_prints_its_menu(self):
        course = TastingMenuCardTests.course(self)
        svg = ticket_card.climb_svg(course, {})
        self.assertIn('CHRISTMAS TASTING MENU', svg)
        self.assertNotIn('LOW &amp; SLOW', svg)


if __name__ == '__main__':
    unittest.main()
