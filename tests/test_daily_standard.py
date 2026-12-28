"""The owner's daily standard (Nov 30): Daily Double, daily parlay, lotto, exposure and checklist."""
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import daily_checklist
import gates
import staking
import stored_ticket as t

SATURDAY = datetime(2026, 12, 5, 16, 0, tzinfo=timezone.utc)      # 11 AM Eastern
MONDAY = datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc)


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def football(now, count, league='CFB'):
    """count games, each with one player who has a 2+ receptions alternate at -300."""
    kick = stamp(now + timedelta(hours=3))
    games, names, odds = {}, {}, {}
    for i in range(1, count + 1):
        key = f'{league}-{i}'
        games[key] = {'id': key, 'league': league, 'state': 'pre', 'kickoff': kick, 'season': 2026, 'week': 14}
        names[str(i)] = f'Player {i}'
        odds[key] = {'retrievedAt': stamp(now - timedelta(minutes=30)),
                     'books': {'draftkings': {'markets': {'rec': {f'Player {i}': {
                         'line': 4.5, 'over': -110, 'under': -110,
                         'alternates': [{'line': 1.5, 'over': -300}, {'line': 2.5, 'over': 120}]}}}}}}
    ctx = SimpleNamespace(now=now, games=games, names=names, prop_odds=odds, first={}, latest={})
    return ctx


REASON = 'He has cleared this number in every game in his current role this season.'


def spec(count, line=1.5):
    return {'book': 'DraftKings', 'why': 'Steady roles at low numbers across the slate today.',
            'risk': 'One quiet game from any player ends the ticket.',
            'legs': [{'gameId': f'CFB-{i}', 'athleteId': str(i), 'market': 'rec', 'line': line,
                      'direction': 'over', 'reason': REASON} for i in range(1, count + 1)]}


def lotto_spec(count=8, long=2):
    """A rulebook lotto (+1000 to +3000): `long` legs at the +120 alternate, the rest at -300."""
    s = spec(count)
    for leg in s['legs'][:long]:
        leg['line'] = 2.5
    return s


def build(s, ctx, now, style):
    with mock.patch.object(gates, 'admit', return_value=(True, [])):
        return t.build(s, ctx, now, style)


class DailyDouble(unittest.TestCase):
    def test_two_favorites_near_even_money(self):
        ctx = football(MONDAY, 2)
        pick, held = build(spec(2), ctx, MONDAY, 'daily-double')
        self.assertIsNone(held)
        self.assertEqual(pick['odds'], t.combined([-300, -300]))          # -129
        self.assertEqual((pick['parlayStyle'], pick['riskUnits'], pick['parlayType']), ('daily-double', .25, 'longshot'))
        self.assertIn('-dd-', pick['id'])
        self.assertEqual(pick['title'], 'Daily Double at DraftKings')
        self.assertTrue(gates.longshot_shape(pick, ctx).ok)

    def test_a_long_price_is_not_a_daily_double(self):
        ctx = football(MONDAY, 2)
        for i in ('1', '2'):   # two -150 legs multiply to +178
            ctx.prop_odds[f'CFB-{i}']['books']['draftkings']['markets']['rec'][f'Player {i}']['alternates'][0]['over'] = -150
        pick, held = build(spec(2), ctx, MONDAY, 'daily-double')
        self.assertIsNone(pick)
        self.assertIn('Daily Double prices -140 to +140', held)

    def test_two_solid_legs_not_a_near_lock_and_a_coin_flip(self):
        # Owner, Dec 5: "I'd much rather be two solid bets." A -450 leg next to a -108 leg is refused.
        ctx = football(MONDAY, 2)
        ctx.prop_odds['CFB-1']['books']['draftkings']['markets']['rec']['Player 1']['alternates'][0]['over'] = -450
        pick, held = build(spec(2), ctx, MONDAY, 'daily-double')
        self.assertIsNone(pick)
        self.assertIn('-350 to -150', held)
        self.assertIn('A Daily Double has 2 legs', build(spec(3), football(MONDAY, 3), MONDAY, 'daily-double')[1])

    def test_one_daily_double_a_day_counts_apart_from_the_parlay(self):
        ctx = football(MONDAY, 2)
        pick, _ = build(spec(2), ctx, MONDAY, 'daily-double')
        published = dict(pick, publishedAt=stamp(MONDAY))
        ctx.first = {pick['id']: published}
        ctx.latest = {}
        second = dict(pick, id='other')
        with mock.patch.object(gates, 'published_today', return_value=[(pick['id'], published)]):
            self.assertFalse(gates.longshot_one_per_day(second, ctx).ok)
            fun = dict(second, parlayStyle='stored-fun')
            self.assertTrue(gates.longshot_one_per_day(fun, ctx).ok)


class DailyParlay(unittest.TestCase):
    def test_the_parlay_is_favorites_at_plus_300_or_better(self):
        ctx = football(MONDAY, 5)
        pick, held = build(spec(2, line=2.5), ctx, MONDAY, 'fun')            # +120 legs are not favorites
        self.assertIsNone(pick)
        self.assertIn('leg range', held)
        pick, held = build(spec(3), ctx, MONDAY, 'fun')                      # three -300 legs: +137
        self.assertIn('+300 to +560', held)
        pick, held = build(spec(5), ctx, MONDAY, 'fun')                      # five legs: the rulebook says 3 or 4
        self.assertIsNone(pick)
        self.assertIn('3 to 4 legs', held)
        # Owner, Dec 1: the daily parlay tops out at +500; longer belongs to the lotto.
        long = football(MONDAY, 4)
        for record in long.prop_odds.values():                       # four -150 legs: about +672
            for player in record['books']['draftkings']['markets']['rec'].values():
                player['alternates'][0]['over'] = -150
        self.assertIn('+300 to +560', build(spec(4), long, MONDAY, 'fun')[1] or '')
        # Owner, Dec 5: every leg -115 or shorter, up to +560 (their +561 slip lost on a -137 leg).
        flip = football(MONDAY, 3)
        records = list(flip.prop_odds.values())
        for i, price in enumerate((-140, -130, -150)):
            records[i]['books']['draftkings']['markets']['rec'][f'Player {i + 1}']['alternates'][0]['over'] = price
        pick, held = build(spec(3), flip, MONDAY, 'fun')                       # -140, -130, -150: +432
        self.assertIsNone(held)
        self.assertEqual(pick['odds'], t.combined([-140, -130, -150]))
        records[1]['books']['draftkings']['markets']['rec']['Player 2']['alternates'][0]['over'] = -110
        self.assertIn('leg range', build(spec(3), flip, MONDAY, 'fun')[1] or '')

    def test_two_college_unders_and_a_favorite_make_the_parlay(self):
        # Dec 4: college rushing and passing unders made about 10% at -114 this season; cheap alternates lost money.
        ctx = football(MONDAY, 5)
        for i, market in ((1, 'rushYds'), (2, 'passYds'), (3, 'rushYds')):
            book = ctx.prop_odds[f'CFB-{i}']['books']['draftkings']['markets']
            book[market] = {f'Player {i}': {'line': 35.5, 'over': -114, 'under': -114}}

        def under(i, market):
            return {'gameId': f'CFB-{i}', 'athleteId': str(i), 'market': market, 'line': 35.5, 'direction': 'under',
                    'reason': 'This defense gives up the fewest yards in the league at his position.'}

        ticket = spec(4)
        ticket['legs'] = [under(1, 'rushYds'), under(2, 'passYds'), *spec(5)['legs'][3:4]]
        pick, held = build(ticket, ctx, MONDAY, 'fun')                         # -114, -114 and -300
        self.assertIsNone(held)
        self.assertEqual(pick['odds'], t.combined([-114, -114, -300]))
        ticket['legs'][2] = under(3, 'rushYds')                                # a third one is one too many
        self.assertIn('2 college unders', build(ticket, ctx, MONDAY, 'fun')[1] or '')
        ctx.prop_odds['CFB-2']['books']['draftkings']['markets']['passYds']['Player 2']['under'] = 125
        ticket['legs'][2] = spec(5)['legs'][3]
        self.assertIn('leg range', build(ticket, ctx, MONDAY, 'fun')[1] or '')
        ticket['legs'][1] = dict(under(2, 'passYds'), direction='over')        # only the under has paid
        self.assertIn('leg range', build(ticket, ctx, MONDAY, 'fun')[1] or '')
        nfl = football(MONDAY, 4, 'NFL')
        nfl.prop_odds['NFL-1']['books']['draftkings']['markets']['rushYds'] = {'Player 1': {'line': 35.5, 'over': -114, 'under': -114}}
        ticket = spec(4)
        for leg in ticket['legs']:
            leg['gameId'] = leg['gameId'].replace('CFB', 'NFL')
        ticket['legs'][0] = dict(under(1, 'rushYds'), gameId='NFL-1')
        self.assertIn('leg range', build(ticket, nfl, MONDAY, 'fun')[1] or '')


class WeekendSlateParlays(unittest.TestCase):
    """Owner, Dec 1: "Saturdays and Sundays I love early, midday and late slate parlays." """
    def ticket(self, hours, day=5):
        base = datetime(2026, 12, day, tzinfo=timezone.utc)
        legs = [{'kickoff': stamp(base + timedelta(hours=h))} for h in hours]
        return {'parlayStyle': 'stored-fun', 'legs': legs}

    def test_windows_follow_eastern_kickoffs_on_weekends_only(self):
        self.assertEqual(gates.weekend_parlay_window(self.ticket([17, 17])), 'early')        # noon ET
        self.assertEqual(gates.weekend_parlay_window(self.ticket([20.5, 21])), 'midday')     # 3:30 PM ET
        self.assertEqual(gates.weekend_parlay_window(self.ticket([24.5, 25])), 'late')       # 7:30 PM ET
        self.assertEqual(gates.weekend_parlay_window(self.ticket([25, 21])), 'midday')       # 4 PM into the night
        self.assertIsNone(gates.weekend_parlay_window(self.ticket([17, 17], day=8)))         # a Tuesday
        self.assertIsNone(gates.weekend_parlay_window(dict(self.ticket([17]), parlayStyle='stored-lotto')))

    def test_one_parlay_per_window(self):
        now = datetime(2026, 12, 12, 16, tzinfo=timezone.utc)
        early = dict(self.ticket([17, 17], day=12), id='early', publishedAt=stamp(now))
        ctx = SimpleNamespace(now=now, first={'early': early}, latest={})
        with mock.patch.object(gates, 'published_today', return_value=[('early', early)]), \
                mock.patch('stored_ticket.overlap_refusal', return_value=None):
            self.assertTrue(gates.longshot_one_per_day(dict(self.ticket([20.5], day=12), id='mid'), ctx).ok)
            self.assertTrue(gates.longshot_one_per_day(dict(self.ticket([24.5], day=12), id='late'), ctx).ok)
            second_early = gates.longshot_one_per_day(dict(self.ticket([17.5], day=12), id='early2'), ctx)
            self.assertFalse(second_early.ok)
            self.assertIn('early-slate parlay', second_early.reason)
            self.assertTrue(gates.longshot_one_per_day(dict(self.ticket([21, 25], day=12), id='into-the-night'), ctx).ok)
            self.assertFalse(gates.longshot_one_per_day(dict(self.ticket([17, 24.5], day=12), id='all-day'), ctx).ok)

    def test_the_owners_one_time_redo_day_takes_a_second_ticket_per_window(self):
        """Owner, Dec 5: "This is a one time thing for me. Lets rebuild what you do." """
        import stored_ticket
        now = datetime(2026, 12, 5, 16, tzinfo=timezone.utc)
        early = dict(self.ticket([17, 17]), id='early', publishedAt=stamp(now))
        ctx = SimpleNamespace(now=now, first={'early': early}, latest={})
        with mock.patch.object(gates, 'published_today', return_value=[('early', early)]), \
                mock.patch('stored_ticket.overlap_refusal', return_value=None):
            self.assertTrue(gates.longshot_one_per_day(dict(self.ticket([17.5]), id='early2'), ctx).ok)
        third = SimpleNamespace(now=now, first={}, latest={})
        both = [('early', early), ('early2', dict(early, id='early2'))]
        with mock.patch.object(gates, 'published_today', return_value=both), \
                mock.patch('stored_ticket.overlap_refusal', return_value=None):
            self.assertFalse(gates.longshot_one_per_day(dict(self.ticket([17.5]), id='early3'), third).ok)
        self.assertTrue(stored_ticket.redo_day(self.ticket([17])))
        self.assertFalse(stored_ticket.redo_day(self.ticket([17], day=12)), 'one day only')
        self.assertFalse(stored_ticket.redo_day(dict(self.ticket([17]), parlayStyle='stored-lotto')))

    def test_the_redo_day_lets_a_fun_ticket_repeat_another_tickets_game_line_but_not_a_player(self):
        import stored_ticket
        now = datetime(2026, 12, 5, 16, tzinfo=timezone.utc)
        kick = stamp(datetime(2026, 12, 5, 17, tzinfo=timezone.utc))
        lotto = {'parlayStyle': 'stored-lotto', 'legs': [{'gameId': 'CFB-1', 'marketType': 'moneyline', 'kickoff': kick},
                                                         {'gameId': 'CFB-2', 'athleteId': '9', 'kickoff': kick}]}
        straight = {'gameId': 'CFB-3', 'marketType': 'spread'}
        ctx = SimpleNamespace(now=now, first={'lotto': lotto, 'straight': straight}, latest={}, risk_external={})
        line = {'id': 'new', 'parlayStyle': 'stored-fun', 'legs': [{'gameId': 'CFB-1', 'marketType': 'moneyline', 'kickoff': kick}]}
        self.assertIsNone(stored_ticket.overlap_refusal(line, ctx))
        player = dict(line, legs=[{'gameId': 'CFB-2', 'athleteId': '9', 'kickoff': kick}])
        self.assertIn('this player', stored_ticket.overlap_refusal(player, ctx))
        beside_straight = dict(line, legs=[{'gameId': 'CFB-3', 'marketType': 'spread', 'kickoff': kick}])
        # Owner, Dec 16: a game line beside a straight or on another ticket is allowed on any day.
        self.assertIsNone(stored_ticket.overlap_refusal(beside_straight, ctx))
        later = dict(line, legs=[dict(line['legs'][0], kickoff=stamp(datetime(2026, 12, 12, 17, tzinfo=timezone.utc)))])
        self.assertIsNone(stored_ticket.overlap_refusal(later, ctx))
        self.assertIn('this game line', stored_ticket.overlap_refusal(later, ctx, lines=True))

    def test_the_caption_names_the_slate(self):
        import x_post
        pick = {'odds': 412, 'book': 'DraftKings', 'parlayStyle': 'stored-fun', 'slateWindow': 'early'}
        self.assertEqual(x_post.parlay_head(pick, 'CFB'), "🍳 +412 CFB early-slate Chef's Special (DraftKings)")
        self.assertEqual(x_post.parlay_head(dict(pick, slateWindow=None), 'CFB'), "🎰 +412 Chef's Special (DraftKings)")


class Lotto(unittest.TestCase):
    """Owner, Dec 3: "I LOVE lottos like 1-3k odds randomly. And especially on big slate football days." """
    def test_eight_legs_on_a_saturday(self):
        ctx = football(SATURDAY, 8)
        pick, held = build(lotto_spec(), ctx, SATURDAY, 'lotto')
        self.assertIsNone(held)
        self.assertEqual(pick['parlayStyle'], 'stored-lotto')
        self.assertEqual(len(pick['legs']), 8)
        self.assertTrue(1000 <= pick['odds'] <= 3000)
        self.assertTrue(gates.longshot_shape(pick, ctx).ok)
        import x_post
        self.assertEqual(x_post.parlay_head(pick, 'CFB'), f"🎰 {pick['odds']:+d} CFB full-slate lotto (DraftKings)")

    def test_a_lotto_can_have_a_name_and_nothing_else_can(self):
        import x_post
        ctx = football(SATURDAY, 8)
        pick, held = build(dict(lotto_spec(), name='Trophy Case'), ctx, SATURDAY, 'lotto')
        self.assertIsNone(held)
        self.assertEqual(x_post.parlay_head(pick, 'CFB'), f"🎰 {pick['odds']:+d} Trophy Case lotto (DraftKings)")
        self.assertIn('-leg lotto', pick['title'], 'the records keep the plain title')
        self.assertIn('takes a name', build(dict(spec(8, line=2.5), name='GUARANTEED 100%'), ctx, SATURDAY, 'lotto')[1])
        self.assertIn('takes a name', build(dict(spec(4), name='Trophy Case'), ctx, SATURDAY, 'fun')[1])

    def test_any_day_works_and_four_legs_is_a_parlay(self):
        import x_post
        monday = football(MONDAY, 8)
        pick, held = build(lotto_spec(), monday, MONDAY, 'lotto')
        self.assertIsNone(held)
        self.assertTrue(gates.longshot_shape(pick, monday).ok)
        self.assertEqual(x_post.parlay_head(pick, 'CFB'), f"🎰 {pick['odds']:+d} CFB lotto (DraftKings)")
        self.assertEqual(x_post.parlay_head(pick, ''), f"🎰 {pick['odds']:+d} lotto (DraftKings)")
        self.assertIn('5 to 16 legs', build(spec(4, line=2.5), monday, MONDAY, 'lotto')[1])

    def test_short_price_is_not_a_lotto(self):
        ctx = football(SATURDAY, 8)
        held = build(spec(8), ctx, SATURDAY, 'lotto')[1]                       # eight legs at -300 = +896
        self.assertIn('+1000 to +3000', held)


class LottoCaption(unittest.TestCase):
    """Every lotto has to fit one X post, or the release worker holds it at the caption guard."""
    NAMES = ['Jaxon Smith-Njigba', 'Amon-Ra St. Brown', 'Christian McCaffrey', 'Bijan Robinson', 'Brock Bowers',
             'Chase Brown', 'Trey McBride', 'Kyren Williams', 'Jonathan Taylor', 'Rome Odunze', 'Tyler Warren', 'Zay Flowers']

    def draft(self, names):
        import social_copy
        import x_post
        legs = [{'id': f'l{i}', 'gameId': f'NFL-{i}', 'athleteId': str(i), 'player': name, 'market': 'recYds',
                 'direction': 'over', 'line': 49.5, 'odds': -200, 'book': 'DraftKings',
                 'title': f'{name} 50+ receiving yards', 'kickoff': '2026-12-06T18:00:00Z'} for i, name in enumerate(names)]
        pick = {'id': 'NFL-2026-12-06-lotto-x', 'parlayType': 'longshot', 'parlayStyle': 'stored-lotto',
                'selectionMethod': t.METHOD, 'odds': 2450, 'book': 'DraftKings', 'riskUnits': .25, 'legs': legs,
                'title': f'{len(legs)}-leg lotto at DraftKings', 'publishedAt': '2026-12-06T14:00:00Z'}
        text = x_post.draft(pick, history=[])
        self.assertEqual(x_post.guard(text, pick), [])
        self.assertLessEqual(x_post.tweet_length(social_copy.x_ticket_copy(text, 'play', pick['id'], pick)), x_post.LIMIT)
        return text

    def test_five_legs_keep_full_names(self):
        self.assertIn('Jaxon Smith-Njigba 50+ rec yds', self.draft(self.NAMES[:5]))

    def test_eight_legs_use_last_names_and_keep_every_leg(self):
        text = self.draft(self.NAMES[:8])
        self.assertIn('\nSmith-Njigba 50+ rec yds', text)
        self.assertEqual(text.count('50+ rec yds'), 8)
        self.assertNotIn('on the card', text)

    def test_twelve_legs_say_the_card_has_the_rest(self):
        text = self.draft(self.NAMES)
        self.assertIn("Every leg's on the card.", text)
        self.assertGreaterEqual(text.count('50+ rec yds'), 7)

    def test_two_players_with_one_last_name_keep_their_first_names(self):
        text = self.draft(['Chase Brown', 'A.J. Brown', *self.NAMES[:6]])
        self.assertIn('\nChase Brown 50+', text)
        self.assertIn('\nA.J. Brown 50+', text)


class LottoCard(unittest.TestCase):
    """The 7+ leg card once failed its own size check on the stored-price note, so a full-slate lotto could not post."""
    def test_every_lotto_size_draws(self):
        import ticket_cards
        import ticket_kit
        for count in (5, 6, 7, 8, 12, 16):
            legs = [{'title': f'{name} 50+ receiving yards', 'odds': -200, 'art': None}
                    for name in (LottoCaption.NAMES * 2)[:count]]
            card = ticket_cards.ticket_card({
                'odds': 2450, 'book': 'DraftKings', 'date': 'SUN DEC 6', 'units': .25, 'social_units': True,
                'parlayStyle': 'stored-lotto', 'price_estimated': True, 'legs': legs, 'faces': [],
                'hero_team': ticket_cards.HOUSE, 'published': '2026-12-06T14:00:00Z'})
            self.assertEqual(ticket_kit.qa(card, str(count)), [])
            words = card.svg()
            self.assertIn('LOTTO', words)
            self.assertNotIn('PRICE FROM LEGS', words)       # reader-facing jargon
            self.assertNotIn('EST.', words)  # owner, Dec 19: "No need for EST ever"
            self.assertNotIn('CHEF’S SPECIAL', words)


class Exposure(unittest.TestCase):
    def test_an_ordinary_day_holds_the_standard_card(self):
        tuesday = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
        self.assertEqual(staking.limit(date(2026, 12, 1), {}, tuesday), 7)
        self.assertEqual(staking.limit(date(2026, 12, 5), {}, SATURDAY), 8)
        before = datetime(2026, 11, 29, 15, tzinfo=timezone.utc)
        self.assertEqual(staking.limit(date(2026, 11, 26), {}, before), 5)


class Checklist(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(daily_checklist.kind_of({'title': 'A over 4.5'}), 'straight')
        self.assertEqual(daily_checklist.kind_of({'parlayType': 'ladder', 'legs': [{}]}), 'ladder')
        self.assertEqual(daily_checklist.kind_of({'legs': [{}], 'parlayStyle': 'daily-double'}), 'daily-double')
        self.assertEqual(daily_checklist.kind_of({'legs': [{}], 'parlayStyle': 'stored-lotto'}), 'lotto')
        self.assertEqual(daily_checklist.kind_of({'legs': [{}], 'parlayStyle': 'stored-fun'}), 'parlay')
        self.assertIsNone(daily_checklist.kind_of({'personalTicket': True}))

    def test_five_straights_is_the_whole_day(self):
        # Owner, Nov 30: "5 straights a day." A primetime play takes one of the five; a sixth is refused.
        kick = '2026-12-03T01:15:00Z'                       # Wednesday Dec 2, 8:15 PM Eastern
        now = datetime(2026, 12, 2, 22, tzinfo=timezone.utc)
        rows = {f's{i}': {'title': f'P{i} over 4.5', 'kickoff': kick} for i in range(5)}
        rows['dd'] = {'legs': [{}], 'parlayStyle': 'daily-double', 'kickoff': kick}
        rows['pulled'] = {'title': 'Withdrawn', 'kickoff': kick, 'withdrawn': True}
        rows['tomorrow'] = {'title': 'Q over 1.5', 'kickoff': '2026-12-04T01:15:00Z'}
        loaded = (None, {}, rows, {})
        sixth = {'id': 'nfl-mnf', 'kickoff': kick}
        self.assertIn('five a day', daily_checklist.cap_refusal(sixth, now, loaded))
        self.assertIsNone(daily_checklist.cap_refusal({'id': 's4', 'kickoff': kick}, now, loaded))  # same play again
        self.assertIsNone(daily_checklist.cap_refusal({'id': 'x', 'kickoff': '2026-12-04T01:15:00Z'}, now, loaded))
        del rows['s4']
        self.assertIsNone(daily_checklist.cap_refusal(sixth, now, loaded))
        # Days before the rule keep their posted cards; nothing is rewritten.
        old = {f'o{i}': {'title': 'P over', 'kickoff': '2026-12-01T01:15:00Z'} for i in range(6)}
        self.assertIsNone(daily_checklist.cap_refusal({'id': 'n', 'kickoff': '2026-12-01T01:15:00Z'}, now,
                                                      (None, {}, old, {})))

    def test_a_full_card_says_stop(self):
        report = {'day': '2026-12-02', 'at': stamp(SATURDAY), 'slate': {'NBA': 8},
                  'firstStart': stamp(SATURDAY + timedelta(hours=1)),
                  'card': {'straight': [{'title': f'P{i}', 'odds': -110} for i in range(5)], 'daily-double': [],
                           'parlay': [], 'lotto': [], 'ladder': []},
                  'chef': True, 'climb': {'run': 6, 'step': 1, 'stake': 50, 'state': 'paused'},
                  'weekend': False, 'recapHold': None, 'needed': []}
        self.assertIn('do not add a sixth', daily_checklist.text(report))

    def test_never_asks_to_fill_five(self):
        play = {'title': 'A over 4.5', 'odds': -110}
        self.assertEqual(daily_checklist.straights_needed({'straight': [play]}, True), [])
        blank = daily_checklist.straights_needed({'straight': []}, False)
        self.assertIn('not blank', blank[0])
        self.assertIn('otherwise none', blank[1])

    def test_text_lists_what_is_still_needed(self):
        report = {'day': '2026-12-05', 'at': stamp(SATURDAY), 'slate': {'CFB': 9, 'NBA': 3},
                  'firstStart': stamp(SATURDAY + timedelta(hours=1)),
                  'card': {'straight': [{'title': 'A over 4.5', 'odds': -110}], 'daily-double': [], 'parlay': [],
                           'lotto': [], 'ladder': []},
                  'chef': False, 'climb': {'run': 6, 'step': 1, 'stake': 50, 'state': 'due today'},
                  'weekend': True, 'recapHold': None,
                  'needed': ['the weekend full-slate lotto']}
        text = daily_checklist.text(report)
        self.assertIn('Straights 1/5: A over 4.5 -110', text)
        self.assertIn('first start 12:00 PM ET', text)
        self.assertIn("Yesterday's recap: done", text)
        self.assertIn('  - the weekend full-slate lotto', text)

    def test_the_climb_is_optional(self):
        ctx = SimpleNamespace(first={'step': {'parlayType': 'ladder', 'publishedAt': '2026-12-03T15:00:00Z'}},
                              latest={})
        state = {'open': False, 'run': 6, 'step': 2, 'stake': 90}
        with mock.patch('ladder.state', return_value=state):
            later = daily_checklist.climb_status(ctx, date(2026, 12, 9), True, SATURDAY)
            self.assertFalse(later['needed'])
            self.assertIn('optional', later['state'])
        with mock.patch('ladder.state', return_value=dict(state, open=True)):
            self.assertIn('open', daily_checklist.climb_status(ctx, date(2026, 12, 9), True, SATURDAY)['state'])

    def test_a_frozen_site_says_so(self):
        # Dec 3: a failed hosted build froze keenkooks.com for hours and nothing told the desk.
        now = SATURDAY
        stuck = daily_checklist.site_line(now, now - timedelta(hours=5), now - timedelta(hours=2))
        self.assertIn('WEBSITE IS STUCK', stuck)
        self.assertIn('up to date', daily_checklist.site_line(now, now - timedelta(hours=1), now - timedelta(hours=2)))
        self.assertIn('could not read', daily_checklist.site_line(now, None, now))
        self.assertIn('WEBSITE IS STUCK', daily_checklist.text({
            'day': '2026-12-05', 'slate': {}, 'card': {k: [] for k in ('straight', 'daily-double', 'parlay', 'lotto', 'ladder')},
            'chef': False, 'climb': {'run': 1, 'step': 1, 'stake': 50, 'state': 'optional'}, 'recapHold': None,
            'needed': [], 'site': stuck}))


if __name__ == '__main__':
    unittest.main()
