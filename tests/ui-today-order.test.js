import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const app = fs.readFileSync(new URL('../site/app.js', import.meta.url), 'utf8');
const css = fs.readFileSync(new URL('../site/app.css', import.meta.url), 'utf8');
const body = (start, end) => { const a = app.indexOf(start), b = app.indexOf(end, a); assert.ok(a >= 0 && b > a, start); return app.slice(a, b); };

test('Today leads with the card, then every game, then results; stale research sections are gone (owner, Nov 30)', () => {
  const view = body('VIEWS.today = async', '/* ---------- a single best bet');
  const results = view.slice(view.indexOf('const results = ['));
  const at = s => { const i = results.indexOf(s); assert.ok(i >= 0, s); return i; };
  const order = ['leftovers(', "ktSec('pulled'", "ktSec('off-card'", "ktSec('fun'", 'proof, COMMUNITY'].map(at);
  assert.deepEqual(order, order.slice().sort((a, b) => a - b), 'the last game day, pulled and off-card plays, other tickets, the season line, then Discord');
  assert.match(view, /<div>\$\{gameList\}\$\{results\}<\/div><\/div>`/, 'every game precedes the results column');
  for (const gone of ['prepList(', "ktSec('upsets'", "ktSec('sports'", 'today-more', 'kvb.home', 'favoriteLook(', 'morningBrief', "maybe('sports.json')"])
    assert.ok(!view.includes(gone), `${gone} left Today`);
  const top = body('const todayTop =', 'const firstPaint =');
  const t = s => { const i = top.indexOf(s); assert.ok(i >= 0, s); return i; };
  const card = ["kitchenGroup('chef'", '${postedSummary || (currentBets.length', "kitchenGroup('double'", "kitchenGroup('parlays'", 'climbBlock(climb, ladder)', 'rail(later,'].map(t);
  assert.deepEqual(card, card.slice().sort((a, b) => a - b), "Chef's Pick, straights, Daily Double, parlays, the Climb, then explicitly labeled later plays");
  assert.doesNotMatch(top, /today-tools|\$\{market\}|\$\{favorite\}/);
});

test('Off the card is the line-moved state only: its own visible section, never on the rail', () => {
  const view = body('VIEWS.today = async', '/* ---------- a single best bet');
  assert.match(view, /const offCard = p => C\.pickState\(p, now\)\.word === 'Line moved'/);
  assert.match(view, /const todays = sched\.today\.filter\(p => straight\(p\) && !offCard\(p\)\)/);
  assert.match(view, /const later = sched\.upcoming\.filter\(p => straight\(p\) && !offCard\(p\)\)/);
  assert.match(view, /off\.length \? ktSec\('off-card', `Off the card · \$\{off\.length\}`/);
  assert.doesNotMatch(view, /onboard|statusRows/);
});

test('Today keeps the footer below the fold while the first view loads, and uses both columns on a wide screen', () => {
  assert.match(css, /main#view\s*\{\s*min-height:\s*calc\(100svh\s*-\s*160px\)/);
  assert.match(css, /@media \(min-width: 1000px\) \{ \.kt-today \{ display: grid; grid-template-columns: minmax\(0, 440px\) minmax\(0, 1fr\)/);
  assert.doesNotMatch(css, /kt-fold/, 'the fold styles left with the fold');
});

test('Today\'s restored rows meet the 14 px floor and research rows stack on a phone (research board untouched)', () => {
  assert.match(css, /\.kt-kind \{ font: 500 14px/);
  assert.match(css, /\.kt-cd \{ font: 500 14px/);
  assert.match(css, /\.pc-meta \{[^}]*font-size: 14px/);
  assert.match(css, /\.pc-mid span \{ font-size: 14px/);
  assert.match(css, /\.kt-worth \.row-title > div > span, [^{]*\.kt-worth \.row-fair \{ font-size: 14px; \}/);
  assert.match(css, /\.kt-worth \.row-main \{ grid-template-columns: minmax\(0, 1fr\) auto; grid-template-areas: 'title title' 'price price' 'meter meter' 'edge fair';/, 'stacked at every width (the right column is narrow at 1440)');
  assert.match(css, /\.kt-worth \.lbl \{ position: static;/, 'labels stay visible beside the numbers');
});

test('the Climb stub has breathing room below the first ticket', () => {
  assert.match(css, /\.kt-climb\s*\{\s*margin-top:\s*32px\s*;/);
  assert.match(css, /\.kt-stub \{[^}]*border-radius: 15px;[^}]*background: linear-gradient/, 'the Climb is a flat dashboard card, not a paper receipt');
});
