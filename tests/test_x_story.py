import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import story_digest
import x_story

NOW = datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc)
TEXT = ("Pistons are without Cade Cunningham and Jalen Duren tonight.\n\n"
        "Books already moved Paul Reed's rebounds from 7.5 to 6.5. I'm watching his minutes.\n\n21+ only")
FACTS = [{'claim': 'Cade Cunningham and Jalen Duren are listed Out', 'source': 'https://ak-static.cms.nba.com/x.pdf'},
         {'claim': 'Paul Reed rebounds moved from 7.5 to 6.5 at FanDuel', 'source': 'https://www.espn.com/nba/player/_/id/1'}]


class XStory(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.conf = Path(temp.name)

    def spec(self, **change):
        return dict({'subject': 'Paul Reed', 'angle': 'injury ripple', 'text': TEXT, 'facts': FACTS}, **change)

    def test_a_backed_story_queues_and_becomes_a_house_post(self):
        story, held = x_story.queue(self.spec(), self.conf, NOW)
        self.assertIsNone(held)
        self.assertEqual(story['key'], 'story:2026-12-02:1')
        posts = x_story.posts(self.conf, {'posts': []}, NOW)
        self.assertEqual([(p['key'], p['kind'], p['card']) for p in posts], [('story:2026-12-02:1', 'story', None)])
        self.assertEqual(x_story.posts(self.conf, {'posts': [{'id': 'story:2026-12-02:1'}]}, NOW), [])
        self.assertEqual(x_story.posts(self.conf, {'posts': []}, NOW + timedelta(hours=7)), [])

    def test_numbers_need_facts_and_text_rules_hold(self):
        loose = self.spec(text=TEXT.replace('6.5', '5.5'))
        self.assertIn('Numbers not backed', x_story.queue(loose, self.conf, NOW)[1])
        self.assertIn('21+ only', x_story.queue(self.spec(text=TEXT.replace('\n\n21+ only', '')), self.conf, NOW)[1])
        self.assertIn('no links', x_story.queue(self.spec(text=TEXT.replace("I'm watching", 'https://x.co')), self.conf, NOW)[1])
        self.assertIn('https source', x_story.queue(self.spec(facts=[{'claim': 'no source here at all'}]), self.conf, NOW)[1])

    def test_three_a_day_and_one_per_subject(self):
        x_story.queue(self.spec(), self.conf, NOW)
        self.assertIn('already had a story', x_story.queue(self.spec(), self.conf, NOW)[1])
        x_story.queue(self.spec(subject='Pistons'), self.conf, NOW)
        x_story.queue(self.spec(subject='Reed again'), self.conf, NOW)
        self.assertIn('cap is 3', x_story.queue(self.spec(subject='Fourth'), self.conf, NOW)[1])


class Digest(unittest.TestCase):
    def test_streak_counts_from_the_latest_game(self):
        self.assertEqual(story_digest.streak([10, 30, 26, 27, 31], 25.5, 'over'), 4)
        self.assertEqual(story_digest.streak([30, 20], 25.5, 'under'), 1)
        self.assertEqual(story_digest.streak([30, 20], 25.5, 'over'), 0)


if __name__ == '__main__':
    unittest.main()
