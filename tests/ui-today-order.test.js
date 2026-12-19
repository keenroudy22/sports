import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const app = fs.readFileSync(new URL('../site/app.js', import.meta.url), 'utf8');
const css = fs.readFileSync(new URL('../site/app.css', import.meta.url), 'utf8');
const body = (start, end) => { const a = app.indexOf(start), b = app.indexOf(end, a); assert.ok(a >= 0 && b > a, start); return app.slice(a, b); };

test('Today leads with the record and the card, then every game, then results; research sections are gone (owner, Nov 30 and Dec 3)', () => {
  const view = body('VIEWS.today = async', '/* ---------- a single best bet');
  const results = view.slice(view.indexOf('const results = ['));
  const at = s => { const i = results.indexOf(s); assert.ok(i >= 0, s); return i; };
  const order = ['leftovers(', "ktSec('pulled'", "ktSec('off-card'", "ktSec('fun'", 'COMMUNITY'].map(at);
  assert.deepEqual(order, order.slice().sort((a, b) => a - b), 'the last game day, pulled and off-card plays, other tickets, then Discord');
  assert.match(view, /<div class="kt-today"><div>\$\{todayTop\([\s\S]*?\)\}<\/div>\s*<div>\$\{gameList\}\$\{results\}<\/div><\/div>`/, 'the card, then every game, then the results');
  for (const gone of ['prepList(', "ktSec('upsets'", "ktSec('sports'", 'today-more', 'kvb.home', 'favoriteLook(', 'morningBrief', "maybe('sports.json')"])
    assert.ok(!view.includes(gone), `${gone} left Today`);
  const top = body('const todayTop =', 'const firstPaint =');
  const t = s => { const i = top.indexOf(s); assert.ok(i >= 0, s); return i; };
  const card = ['recordStrip(last, since, season)', "playCards(cards, { id: 'today-card'", 'Already settled today', 'Upcoming best bets'].map(t);
  assert.deepEqual(card, card.slice().sort((a, b) => a - b), "the record, today's plays, what already settled, then explicitly labeled later plays");
  assert.match(top, /C\.isLadder\(p\) \? 4 : C\.isParlay\(p\) \? p\.parlayStyle === 'daily-double' \? 2 : p\.parlayStyle === 'double-dip' \? 2\.5 : 3 : isChefPick\(p\) \? 0 : 1/, "Chef's Pick, straights, Daily Double, Double Dip, parlays, then the Climb");
  assert.doesNotMatch(top, /today-tools|\$\{market\}|\$\{favorite\}|kitchenGroup|climbBlock/);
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
  assert.match(css, /@media \(min-width: 1000px\) \{ \.kt-today \{ display: grid; grid-template-columns: minmax\(0, 520px\) minmax\(0, 1fr\)/);
  assert.doesNotMatch(css, /kt-fold/, 'the fold styles left with the fold');
});

test('every line of a play card meets the 14 px floor, wraps on a phone and gives a thumb-sized action', () => {
  const size = rule => { const m = css.match(new RegExp(`(?:^|[}\\n] ?)${rule.replace(/[.*+?^${}()|[\]\\>]/g, '\\$&')} \\{([^}]*)\\}`)); assert.ok(m, rule);
    const px = m[1].match(/(?:font-size: |font: \d+ )(\d+)px/); assert.ok(px, `${rule} sets a size`); return Number(px[1]); };
  for (const rule of ['.pk-top', '.pk-bet h2', '.pk-bet strong', '.pk-bet em', '.pk-bet small', '.pk-price b', '.pk-price small', '.pk-legs li', '.pk-legs li b', '.pk-why', '.pk-more summary', '.pk-more li',
    '.pk-now', '.pk-foot > a', '.kt-strip figcaption', '.kt-kind', '.kt-cd', '.pc-meta']) assert.ok(size(rule) >= 14, `${rule} is ${size(rule)}px`);
  assert.ok(size('.pk-bet strong') > size('.pk-bet h2') && size('.pk-price b') >= size('.pk-bet strong'), 'the bet and its price are the biggest things on the card');
  assert.match(css, /\.pk-main \{[^}]*grid-template-columns: minmax\(0, 1fr\) auto;/, 'a long name shrinks its own column, never the price');
  assert.match(css, /\.pk-main\.has-art \{ grid-template-columns: auto minmax\(0, 1fr\) auto; \}/);
  assert.match(css, /\.pk-bet h2 \{[^}]*overflow-wrap: anywhere/);
  assert.match(css, /\.pk-foot \{[^}]*flex-wrap: wrap/);
  for (const rule of ['.pk-foot > a', '.pk-foot .betslip-action', '.pk-more summary']) assert.match(css, new RegExp(`${rule.replace(/[.>]/g, '\\$&')} \\{[^}]*min-height: var\\(--tap\\)`), rule);
});

test('play cards have breathing room between them, the Climb included', () => {
  assert.match(css, /\.pks \{ display: grid; gap: 14px; max-width: 560px; margin-top: 16px; \}/);
  assert.doesNotMatch(css + app, /kt-climb|kt-stub\b|climbBlock/, 'the Climb is one more card on the same list, not a separate stub');
});
