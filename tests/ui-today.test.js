'use strict';
/* Today (owner, Dec 3): the date, what is on the card, the running record of our straights, one paper card per posted play,
   today's games by league, then the last game day's results. today-hero.json paints the same top before today.json lands.
   A play chosen on its reasons never sits beside a projection, a chance or an edge. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const C = require('../site/core.js');
const L = require('../site/live.js');
const P = require('../site/personal.js');
globalThis.KRCore = C;
const { model: M } = require('../site/app.js');
const source = fs.readFileSync('site/app.js', 'utf8');
const moreSource = fs.readFileSync('site/app-more.js', 'utf8');
const css = fs.readFileSync('site/app.css', 'utf8');
const html = fs.readFileSync('site/index.html', 'utf8');

/* Saturday Oct 10, 2026, 10:00 AM Eastern. */
const NOW = Date.parse('2026-10-10T14:00:00Z');
const chance = { chance: 0.56, breakEven: 0.524, edgePoints: 3.6, calibrated: true };
const prop = {
  id: 'NFL-2026-W5-fixture-rec-fd', kind: 'props', league: 'NFL', gameId: 'NFL-1', athleteId: '9', market: 'recYds', position: 'WR',
  displayTitle: 'Fixture Receiver OVER 49.5 receiving yards', line: 49.5, projection: 61.2, direction: 'over', odds: -110, book: 'FanDuel',
  kickoff: '2026-10-10T20:00:00Z', expiresAt: '2026-10-10T19:00:00Z', featured: true, posted: true, status: 'active', cutoffOdds: -124,
  publishedAt: '2026-10-10T13:00:00Z', probabilityAtPublication: chance, modelLean: true, side: 'away',
  ticketWhy: 'I project 7.3 targets, AWY\'s top WR.', ticketBut: 'HOM\'s WR defense points against the over.',
  hitStrip: { v: [78, 94, 67, 26, 21], season: [3, 5], last10: [5, 10] },
};
const total = { ...prop, id: 'CFB-2026-W6-fixture-total-dk', kind: 'gamePicks', league: 'CFB', gameId: 'CFB-2', athleteId: null, position: null,
  market: null, marketType: 'total', displayTitle: 'Fixture State at Example Tech over 51.5', line: 51.5, odds: -105, side: null, hitStrip: null,
  ticketWhy: null, ticketBut: null, book: 'DraftKings', kickoff: '2026-10-10T23:00:00Z', expiresAt: '2026-10-10T22:00:00Z', featured: false, posted: false };
const laterOpen = { ...total, id: 'CFB-2026-W7-later-open-dk', displayTitle: 'Later Open at Somewhere under 44.5', line: 44.5, direction: 'under', cutoffLine: 44.5,
  kickoff: '2026-10-13T00:15:00Z', expiresAt: '2026-10-12T23:00:00Z' };
const laterOff = { ...total, id: 'CFB-2026-W7-later-off-fd', displayTitle: 'Moved Line at Elsewhere under 56.5',
  kickoff: '2026-10-13T00:15:00Z', status: 'expired', entryNote: 'Closed to new entries at 11:45 AM ET: total moved 3 against, from 56.5 to 53.5.' };
const yesterday = { ...total, id: 'NFL-2026-W5-yesterday-dk', displayTitle: 'Graded Yesterday over 40.5', line: 40.5, kickoff: '2026-10-09T23:00:00Z',
  result: 'win', units: 0.95, posted: true, settledAt: '2026-10-10T03:00:00Z', actual: 'Visitors 24, Hosts 21' };
/* Three settled Climb rungs: climb 2, step 3, $94 riding, $42 banked. */
const rung = (id, step, run, result, ladder, kickoff) => ({ id, kind: 'parlays', parlayType: 'ladder', league: 'NFL', legs: ['Leg A over 40.5', 'Leg B over 3.5'],
  displayTitle: `Climb step ${step}`, odds: -150, book: 'FanDuel', kickoff, publishedAt: kickoff, result, status: 'active', ladder: { step, run, ...ladder } });
const rungs = [rung('NFL-ladder-r0', 1, 1, 'loss', { stake: 50 }, '2026-09-20T17:00:00Z'),
  rung('NFL-ladder-r1', 1, 2, 'win', { stake: 50, payout: 94 }, '2026-09-27T17:00:00Z'),
  rung('NFL-ladder-r2', 2, 2, 'win', { stake: 75, payout: 117, banked: 19, bankedAfter: 42, nextStake: 94 }, '2026-10-02T23:00:00Z')];
const GAMES = [{ id: 'NFL-1', league: 'NFL', kickoff: prop.kickoff, state: 'pre', season: 2026,
  away: { id: '1', abbr: 'AWY', name: 'Visitors', color: '#a71930', alt: '#000000' }, home: { id: '2', abbr: 'HOM', name: 'Hosts', color: '#003594', alt: '#ffd100' } },
{ id: 'CFB-2', league: 'CFB', kickoff: total.kickoff, state: 'pre', season: 2026,
  away: { id: '12', abbr: 'ARIZ', name: 'Arizona', color: '#cc0033', alt: '#003366' }, home: { id: '277', abbr: 'WVU', name: 'West Virginia', color: '#eaaa00', alt: '#002855' } }];
const SEASON = { ALL: { wins: 35, losses: 35, pushes: 0, playoffs: false }, NFL: { wins: 25, losses: 25, pushes: 0, playoffs: false }, CFB: { wins: 10, losses: 10, pushes: 0, playoffs: false } };
const LAST = { ALL: { day: '2026-10-09', kickoff: '2026-10-09T23:00:00Z', wins: 1, losses: 0, pushes: 0, units: 0.95,
  straights: { wins: 1, losses: 0, pushes: 0, units: 0.95 } } };
const SINCE = { ALL: { wins: 17, losses: 6, pushes: 0, units: 11.19 } };
const PREP = { CFB: { day: '2026-10-10', rows: [
  { league: 'CFB', gameId: 'CFB-2', kickoff: total.kickoff, athleteId: '77', player: 'Prep Player', team: 'ARIZ', teamColor: '#cc0033', pos: 'WR',
    stat: 'recYds', direction: 'over', line: 54.5, odds: -114, book: 'FanDuel', hits: 6, games: 6, clears: true },
  { league: 'CFB', gameId: 'CFB-2', kickoff: total.kickoff, athleteId: '78', player: 'History Only', team: 'WVU', teamColor: '#002855', pos: 'RB',
    stat: 'rushYds', direction: 'over', line: 60.5, odds: -110, book: 'DraftKings', hits: 5, games: 6, clears: false }] } };
const TODAY = { generatedAt: '2026-10-10T13:50:00Z', games: GAMES, picks: [prop, total, laterOpen, laterOff, yesterday, ...rungs],
  season: SEASON, since: SINCE, lastSlate: LAST, prep: PREP };
const HERO = {
  generatedAt: '2026-10-10T13:50:00Z', day: '2026-10-10', more: 0, season: SEASON, since: SINCE, last: LAST,
  bets: [{ ...prop, teams: { away: GAMES[0].away, home: GAMES[0].home } }, { ...total, teams: { away: GAMES[1].away, home: GAMES[1].home } }],
  climb: { run: 2, step: 3, riding: 94, banked: 42, settled: 3, saved: 42, net: 36, last: { result: 'win', step: 2 } },
};

class FixedDate extends Date {
  constructor(...args) { super(...(args.length ? args : [NOW])); }
  static now() { return NOW; }
}
const element = () => ({ innerHTML: '', options: [], value: '', hidden: false, dataset: {}, classList: { toggle() {}, add() {}, remove() {} },
  querySelector: () => null, querySelectorAll: () => [], setAttribute() {}, focus() {} });
/* The real app.js in a browser-shaped sandbox. Each JSON file can be held back to test the first paint; `stored`
   is the visitor's saved browser state (a saved league filter, for example). */
const loadApp = (hash, held = {}, { hero = HERO, today = TODAY, stored = {}, extra = {} } = {}) => {
  const view = element();
  view.querySelector = s => (s === '.hero-first' && view.innerHTML.includes('hero-first') ? element() : null);
  const files = { 'data/app/today.json': today, 'data/app/today-hero.json': hero, ...extra };
  const sandbox = {
    module: { exports: {} }, exports: {}, KRCore: C, KRLive: L, KRPersonal: P,
    location: { hash, origin: 'http://localhost', pathname: '/' }, history: { state: null, replaceState() {} },
    document: { hidden: true, body: element(), activeElement: null, title: '', querySelector: s => s === '#view' ? view : element(),
      querySelectorAll: () => [], createElement: element, head: { appendChild() {} }, addEventListener() {} },
    localStorage: { getItem: key => (key in stored ? JSON.stringify(stored[key]) : null), setItem: () => {} },
    fetch: async url => {
      if (held[url]) await held[url];
      if (!files[url]) return { ok: false, status: 404, json: async () => ({}) };
      return { ok: true, json: async () => JSON.parse(JSON.stringify(files[url])) };
    },
    scrollTo() {}, console, URL, URLSearchParams, Intl, Date: FixedDate, Math, Map, Set, Promise, JSON,
    AbortController, TextEncoder, TextDecoder, setTimeout, clearTimeout, setInterval, clearInterval,
  };
  sandbox.globalThis = sandbox; sandbox.self = sandbox; sandbox.window = sandbox;
  vm.runInNewContext(moreSource, sandbox, { filename: 'site/app-more.js' });
  vm.runInNewContext(source, sandbox, { filename: 'site/app.js' });
  return { api: sandbox.module.exports, view, sandbox };
};
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setTimeout(r, 0)); };
const wait = ms => new Promise(r => setTimeout(r, ms));
/* The paper cards on Today, and the one that opens a given play. */
const cards = page => page.match(/<article class="pk[\s\S]*?<\/article>/g) || [];
const idOf = card => (card.match(/class="pk-main[^"]*" href="#pick\/([^"]+)"/) || [])[1];
const cardFor = (page, id) => cards(page).find(card => idOf(card) === id) || assert.fail(`no card for ${id}`);
const words = html => html.replace(/<[^>]+>/g, ' ').replace(/&#39;/g, "'");
/* The last game day's results, up to the Discord card. */
const resultsOf = page => { const from = page.indexOf('class="kt-sec kt-left"'), to = page.indexOf('kt-community"');
  assert.ok(from > 0 && to > from, 'the results section'); return page.slice(from, to); };
/* What a card must never carry: our number, a chance, a fair price or an edge. */
const FORMULA = /Kook’n \d|projection|projected|it at<b|Book line|Book says|\bfair\b|\bedge\b|price needs|\d%| pts\b/i;

test('detail navigation updates the sport before drawing the shared navigation', async () => {
  for (const [hash, league, view] of [['#game/NFL-1', 'NFL', 'game'], ['#game/NBA-1', 'NBA', 'game'],
    ['#player/CBB/77', 'CBB', 'player'], ['#team/CFB/58', 'CFB', 'team']]) {
    const app = loadApp(hash);
    app.api.moreContext().state.league = league === 'NFL' ? 'CFB' : 'NFL';
    app.sandbox.document.head.appendChild = link => link.onload();
    const nav = element(), query = app.sandbox.document.querySelector;
    app.sandbox.document.querySelector = selector => selector === '#top-tabs' ? nav : query(selector);
    app.api.views[view] = async () => '<h1>Detail</h1>';
    await app.api.render();
    assert.equal(app.api.moreContext().state.league, league);
    assert.ok(nav.innerHTML.includes(`href="#research/players?sport=${league}"`));
  }
});

test('copied football prop filters survive canonicalization, reload and exact chart handoff', async () => {
  const game = { id: 'CFB-1', day: '2026-10-10', kickoff: '2026-10-10T20:00:00Z',
    away: { id: '1', abbreviation: 'AWY' }, home: { id: '2', abbreviation: 'HOM' } };
  const player = { id: '77', gameId: game.id, side: 'away', name: 'Test Runner', pos: 'RB',
    projection: { rushYds: 55 }, lines: { rushYds: { line: 62.5, direction: 'under', book: 'FanDuel', odds: -115, observedAt: '2026-10-10T13:00:00Z' } },
    rows: Array.from({ length: 8 }, (_, i) => ({ date: `2026-09-${10+i}`, season: 2026, stats: { rushYds: 40+i } })) };
  const extra = { 'data/app/player-charts/CFB.json': { games: [game, { ...game, id: 'CFB-2' }], players: [player, { ...player, id: '88', gameId: 'CFB-2', name: 'Other Runner' }] },
    'data/app/teams/CFB.json': { teams: {} }, ...linesFor([]) };
  const legacy = '#stats?stat=rushYds&sample=last5&date=next&position=RB&q=Test&sport=CFB&game=CFB-1';
  const canonical = M.canonical(M.resolve(legacy));
  assert.match(canonical, /view=matchup/);
  for (const hash of [legacy, canonical]) {
    const app = loadApp(hash, {}, { extra });
    const page = await app.api.views.research(M.resolve(hash));
    assert.match(page, /<h1>Player prop board<\/h1>/);
    assert.match(page, /value="rushYds" selected/);
    assert.match(page, /value="CFB-1" selected/);
    assert.match(page, /data-set="cwin:last5"[^>]*aria-pressed="true"/);
    assert.match(page, /Test Runner/);
    assert.doesNotMatch(page, /Other Runner/);
    assert.match(page, /href="#research\/players\?view=defense&amp;sport=CFB"/);
    assert.match(page, /href="#player\/CFB\/77\?stat=rushYds&amp;line=62.5&amp;direction=under&amp;book=FanDuel&amp;game=CFB-1"/);
    const copied = page.match(/href="([^"]+)" data-copy-link>Copy link/)[1].replaceAll('&amp;', '&');
    const fresh = loadApp(copied, {}, { extra });
    const reopened = await fresh.api.views.research(M.resolve(copied));
    assert.match(reopened, /value="CFB-1" selected/);
    assert.match(reopened, /value="rushYds" selected/);
    assert.match(reopened, /Test Runner/);
    assert.doesNotMatch(reopened, /Other Runner/);
  }
});

test('the Today straight links to its visible matchup case, cited facts and risk', async () => {
  const pick = { ...total, id: 'CBB-sourced-1', league: 'CBB', posted: true, lane: 'best_bet',
    why: 'Extra possessions are the angle.', risk: 'Their guards can keep it close.',
    sourceFacts: [{ url: 'https://example.edu/box-score', fact: 'Twelve offensive boards.' }],
    sources: ['https://example.edu/box-score'] };
  const { api } = loadApp('#today', {}, { today: { ...TODAY, picks: [pick] } });
  const page = await api.views.today({ view: 'today' });
  assert.match(page, /class="pk-main[^"]*" href="#pick\/CBB-sourced-1"/);
  const detail = await api.views.pick({ view: 'pick', id: pick.id });
  assert.match(detail, /<h2[^>]*>Why I played it<\/h2>[\s\S]*Extra possessions are the angle\./);
  assert.match(detail, /What I checked<\/h3>[\s\S]*Twelve offensive boards\. <a href="https:\/\/example\.edu\/box-score"/);
  assert.match(detail, /What could beat it<\/h3><p>Their guards can keep it close\.<\/p>/);
  assert.doesNotMatch(detail, /<details[^>]*>\s*<summary>Why I played it/);
});

test('a moneyline ticket shows the real price without treating win probability as a points projection', async () => {
  const ml={...prop,id:'NFL-ml',kind:'gamePicks',athleteId:null,position:null,market:null,
    marketType:'moneyline',direction:'away',side:'away',line:0,projection:.5,odds:130,
    displayTitle:'Fixture Away MONEYLINE',cutoffOdds:116,cutoffLine:0,cutoffBoundary:-.5,
    selectionPolicy:'2026-10-19-1u-2u',lane:'best_bet',riskUnits:1,hitStrip:null,
    ticketWhy:'The opposing defense has two starters out.',ticketBut:null,
    probabilityAtPublication:{chance:.458,breakEven:.435,edgePoints:2.3,calibrated:true},
    quote:{line:0,odds:130,observedAt:'2026-10-10T13:59:00Z'}};
  const hero={...HERO,bets:[{...ml,teams:{away:GAMES[0].away,home:GAMES[0].home}}]};
  const page=await loadApp('#record',{}, {hero,today:{...TODAY,picks:[ml]}}).api.views.today({view:'today'});
  assert.match(page,/Still good to \+116\./);
  assert.doesNotMatch(page,/Past my \+116/);
  assert.doesNotMatch(page,/Book (?:says|said)<b class="num">0(?:\.0)?<\/b>/);
  assert.doesNotMatch(page,/I (?:have|had) it at<b class="num">0\.5<\/b>/);
});
test('a spread shows the posted handicap on Today and compares the selected team\'s number only on the play page', async () => {
  for (const [league, direction, line, projection, expected] of [
    ['CFB', 'home', -10, 17, -17], ['NFL', 'away', 10, 17, 17],
    ['NBA', 'home', 10, -17, 17], ['NBA', 'away', -10, -17, -17],
    ['CFB', 'home', 10, -3, 3], ['NFL', 'away', 10, 3, 3],
    ['CFB', 'home', -10, 3, -3], ['NBA', 'away', -10, -3, -3],
  ]) {
    const pick = { ...total, id: `spread-${league}-${direction}-${line}-${projection}`, league,
      marketType: 'spread', direction, side: direction, line, projection, odds: -108, riskUnits: 1,
      posted: true, displayTitle: `Fixture ${direction} ${line}`, probabilityAtPublication: {},
      ticketWhy: `Book says ${line}. I say ${projection}.` };
    const original = JSON.stringify(pick);
    const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [pick] }, hero: { ...HERO, bets: [pick] } });
    const card = cardFor(await api.views.today({ view: 'today' }), pick.id);
    assert.ok(card.includes(`<strong class="num">${direction === 'home' ? 'WVU' : 'ARIZ'} ${line > 0 ? '+10' : '−10'}</strong>`), pick.id);
    assert.doesNotMatch(card, FORMULA, pick.id);
    assert.doesNotMatch(words(card), new RegExp(`\\b${Math.abs(projection)}\\b`), 'our number is nowhere on the card');
    const detail = await api.views.pick({ id: pick.id });
    assert.ok(detail.includes(`it at<b class="num">${C.fixed(expected)}</b>`), pick.id);
    assert.ok(detail.includes(`Our model projects ${expected} against the ${line} line.`), pick.id);
    assert.ok(M.howWeGotIt(pick).includes(`Our model projects ${expected} against the ${line} line.`));
    assert.doesNotMatch(detail, /Book says [-\d.]+\. I say/);
    assert.match(detail, /Graded at the posted 1u stake/);
    assert.equal(JSON.stringify(pick), original);
  }
});

test('unidentified spread sides have no comparison; older totals and props keep theirs on the play page, never on Today', async () => {
  for (const pick of [
    { ...total, marketType: 'spread', direction: null, side: null, projection: 17, line: -10 },
    { ...total, marketType: 'spread', direction: 'over', side: null, projection: 17, line: -10 },
  ]) {
    const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [pick] }, hero: { ...HERO, bets: [pick] } });
    assert.doesNotMatch(cardFor(await api.views.today({ view: 'today' }), pick.id), FORMULA);
    assert.doesNotMatch(await api.views.pick({ id: pick.id }), /I (?:have|had) it at|projects 17 against/);
    assert.equal(M.pickProjection(pick), null);
  }
  for (const pick of [{ ...total, projection: 60, line: 51.5 }, { ...prop, projection: 40, direction: 'under' }, prop]) {
    const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [pick] }, hero: { ...HERO, bets: [pick] } });
    const card = cardFor(await api.views.today({ view: 'today' }), pick.id);
    assert.doesNotMatch(card, FORMULA);
    assert.doesNotMatch(words(card), new RegExp(`\\b${pick.projection}\\b`));
    const detail = await api.views.pick({ id: pick.id });
    assert.ok(detail.includes(`Book says<b class="num">${C.fixed(pick.line)}</b>`));
    assert.ok(detail.includes(`I have it at<b class="num">${C.fixed(pick.projection)}</b>`));
  }
});

/* The card column (date, count, record, every card): identical on the first paint and the full card. */
const top = page => {
  const start = page.indexOf('<section class="kt-lede');
  const ends = ['<p class="loading', '<section class="kt-sec'].map(marker => page.indexOf(marker, start)).filter(i => i > start);
  return page.slice(start, Math.min(...ends)).replace(/<\/div>\s*<div>\s*$/, '').trim();
};
const mondayNfl = { ...prop, id: 'NFL-2026-W6-monday-total-dk', kind: 'gamePicks', athleteId: null, market: null, marketType: 'total',
  displayTitle: 'Monday Visitors at Hosts under 54.5', featured: false, kickoff: '2026-10-13T00:15:00Z', expiresAt: '2026-10-12T23:00:00Z' };
const cfbOnly = { ...HERO, bets: [HERO.bets[1]] };

test('the Climb status words still come from one function', () => {
  assert.equal(M.climbWords({ open: { step: 3 }, step: 3, settled: 2 }), 'Step 3 is live');
  assert.equal(M.climbWords({ step: 3, settled: 2, last: { result: 'win', step: 2 } }), 'Step 2 cashed · Step 3 not posted yet');
  assert.equal(M.climbWords({ step: 1, settled: 0 }), 'The first step waits for two clean games');
  assert.equal(M.climbWords({ run: 7, step: 2, settled: 7, open: { step: 2 } }), 'Low & Slow · hour 2 is in the oven');
  assert.equal(M.climbWords({ run: 8, step: 1, settled: 12, last: { result: 'loss', step: 5 } }), 'Low & Slow is over');   // one shot: no new $50 climb
  assert.equal(M.climbWords({ run: 7, step: 1, settled: 6, last: { result: 'loss', step: 1 } }), 'Low & Slow · hour 1 is next');
});

test('the first paint hangs only game-day bets on the rail, never future, moved or pulled plays', () => {
  const today = M.heroBets(HERO, NOW);
  assert.equal(today.today, true);
  assert.deepEqual(today.rows.map(r => r.id), [prop.id, total.id]);
  assert.deepEqual(M.heroBets(HERO, NOW, 'CFB').rows.map(r => r.id), [total.id]);
  const moved = { ...prop, id: 'moved-today', entryNote: 'Closed to new entries at 11:45 AM ET: moved.' };
  const pulled = { ...prop, id: 'pulled-today', entryNote: 'Pulled over news before its post went out.' };
  assert.deepEqual(M.heroBets({ bets: [moved, pulled, total] }, NOW).rows.map(r => r.id), [total.id], 'off the card and pulled stay off the rail');
  const next = M.heroBets({ bets: [laterOff, laterOpen, { ...laterOpen, id: 'later-day', kickoff: '2026-10-14T00:15:00Z' }] }, NOW);
  assert.equal(next.today, false);
  assert.deepEqual(next.rows.map(r => r.id), [], 'a later best bet is not recast as a bet for today');
  assert.deepEqual(M.heroBets({ bets: [yesterday] }, NOW).rows, []);
  assert.deepEqual(M.heroBets(null, NOW).rows, []);
  const nfl = M.heroBets({ bets: [...cfbOnly.bets, mondayNfl] }, NOW, 'NFL');
  assert.deepEqual([nfl.today, nfl.rows.map(r => r.id)], [false, []], 'a league filter does not make Monday a Saturday bet');
});

test('the first paint and the full card draw the same top, so nothing moves when today.json lands', async () => {
  let release;
  const gate = new Promise(r => { release = r; });
  const { api, view } = loadApp('#today', { 'data/app/today.json': gate });
  const pending = api.views.today({ view: 'today' });
  await settle();
  const first = view.innerHTML;
  assert.match(first, /class="hero-first kt-today"/);
  assert.match(first, /<p class="date">Saturday, Oct 10<\/p><h1>Today’s card<\/h1><p class="today-summary">Two straights\.<\/p>/);
  assert.match(first, /class="rec-strip"[\s\S]*Last night[\s\S]*Since Nov 29[\s\S]*Season/, 'the record is on the first paint');
  assert.deepEqual(cards(first).map(idOf), [prop.id, total.id]);
  const card = cardFor(first, prop.id);
  assert.match(card, /Hot Plate \(POTD\)/);
  assert.match(card, /<b class="num">−110<\/b><small>FanDuel · 1u<\/small>/, 'price, book and stake are on the first paint');
  assert.match(card, /Today 4:00 PM/, 'kickoff is on the first paint');
  assert.match(card, /class="pk-why">[\s\S]*class="kt-strip"/, 'the reason and the recent games are on the first paint');
  assert.doesNotMatch(first, /Climb|not posted yet/, 'with no open step, the first paint says nothing about the Climb');
  release();
  const full = await pending;
  assert.doesNotMatch(full, /hero-first/);
  assert.equal(top(full), top(first), 'the date, the record and every card are identical on both paints');
  await settle();
});

test('Today keeps the card, every game, then results in order, with no research sections (owner, Nov 30 and Dec 3)', async () => {
  const todayOff = { ...total, id: 'CFB-today-off-fd', displayTitle: 'Moved Line Today under 56.5', status: 'expired',
    entryNote: 'Closed to new entries at 11:45 AM ET: total moved 3 against, from 56.5 to 53.5.' };
  const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [...TODAY.picks, todayOff] } });
  const page = await api.views.today({ view: 'today' });
  assert.match(page, /<h1>Today’s card<\/h1><p class="today-summary">Two straights\.<\/p>/);
  assert.deepEqual(cards(page).map(idOf), [prop.id, total.id], 'one card per open play; future, moved and settled plays have none');
  for (const card of cards(page)) {
    assert.ok(card.includes(`<a href="#pick/${idOf(card)}">Full breakdown`), 'each card opens the complete preserved play');
    assert.match(card, /<p class="pk-now">Still good to −124\.<\/p>/, 'each card names its price limit in the same words');
    assert.doesNotMatch(card, FORMULA);
  }
  assert.match(cardFor(page, total.id), /<h2>Fixture State at Example Tech<\/h2><strong class="num">OVER 51\.5 <em>total points<\/em><\/strong>/);
  assert.match(cardFor(page, total.id), /<b class="num">−105<\/b><small>DraftKings · 1u<\/small>/);
  const at = text => { const i = page.indexOf(text); assert.ok(i >= 0, `missing ${text}`); return i; };
  const order = ['class="kt-lede', 'class="rec-strip"', 'id="today-card"', 'kt-games"', 'class="kt-sec kt-left"', 'kt-off-card"', 'kt-community"'].map(at);
  assert.deepEqual(order, order.slice().sort((a, b) => a - b), 'the record, the card, every game, then results and Discord');
  for (const gone of ['today-tools', 'kt-fold', 'class="onboard"', 'today-status', 'today-more', 'kt-prep', 'kt-upsets', 'kt-sports', 'id="today-kvb"', 'Prep List', 'Underdog watch',
    'kt-order', 'kt-paper', 'kt-clip', 'decision-card', 'kt-proof'])
    assert.ok(!page.includes(gone), gone);
  assert.deepEqual([...page.matchAll(/<details[^>]*data-box="([^"]+)"/g)].map(m => m[1]), [], 'a short day needs no folds');
  assert.match(page.slice(at('kt-games"')), /<b>NFL<\/b><span>1 game<\/span>[\s\S]*href="#game\/NFL-1"[\s\S]*<b>College football<\/b><span>1 game<\/span>[\s\S]*href="#game\/CFB-2"/, 'every game on the slate, by league');
  assert.doesNotMatch(page, /Moved Line at Elsewhere|Later Open/, 'another day\'s plays stay off an active game day');
  assert.match(page.slice(at('kt-off-card"')), /Off the card · 1<\/h2>[\s\S]*each still counts at its posted price[\s\S]*Moved Line Today/);
  assert.doesNotMatch(page, /80\/20 Climb|not posted yet|being checked/, 'no Climb status sits among today\'s plays without an open step');
  const results = resultsOf(page);
  assert.match(results, /Friday results<\/h2>\s*<div class="night"><p><small>Best Bets<\/small><b class="num">1–0<\/b><span class="green">\+0\.95u<\/span><\/p><\/div>/, 'each category carries its own units');
  assert.match(results, /r-mark hit[\s\S]*<span class="sr">Hit: <\/span>[\s\S]*Visitors 24, Hosts 21 · -105 DraftKings · 1u/, 'the mark has a word, and the final, price and stake follow it');
  const discord = page.slice(at('kt-community"'));
  assert.match(discord, /Best bets land here about 10–15 minutes before X\.[\s\S]*discord\.gg\/ZnjubjsBPM[\s\S]*x\.com\/keenkooks/);
});

test('a saved reason that only repeats the book\'s number and ours is never shown as a reason', async () => {
  const repeated = { ...prop, ticketWhy: 'Book says 49.5. I say 61.2.' };
  const page = await loadApp('#record', {}, { today: { ...TODAY, picks: [repeated, ...rungs] } }).api.views.today({ view: 'today' });
  const card = cardFor(page, prop.id);
  assert.doesNotMatch(card, /pk-why|Book says|61\.2/);
  assert.match(card, /class="kt-strip"/, 'what he has actually done stays');
});

test('official plays expose only a verified exact sportsbook link and no Gambly fallback', async () => {
  const ready = { ...prop, betslip: {
    status: 'ready', provider: 'The Odds API', book: 'FanDuel', legsRequested: 1, legsMatched: 1,
    url: 'https://sportsbook.fanduel.com/navigation/fixture', generatedAt: '2026-10-10T13:58:00Z' } };
  const direct = await loadApp('#record', {}, { today: { ...TODAY, picks: [ready, ...rungs] } }).api.views.today({ view: 'today' });
  assert.match(direct, /class="betslip-action compact" href="https:\/\/sportsbook\.fanduel\.com\/navigation\/fixture"/);
  assert.match(direct, /Open exact line in FanDuel/);
  assert.doesNotMatch(direct, /data-gambly-prompt|Build in Gambly|KOOK’N BETSLIP/);

  const parlay = { ...rung('parlay', 1, 3, null, { stake: 50, payout: 250 }, prop.kickoff),
    betslipPrompt: 'Build this exact FanDuel parlay.\n1. Leg A\n2. Leg B' };
  const fallback = await loadApp('#pick/parlay', {}, { today: { ...TODAY, picks: [parlay] } }).api.views.pick({ id: 'parlay' });
  assert.doesNotMatch(fallback, /betslip-action|data-gambly-prompt|Build in Gambly/, 'unsupported parlays do not get a misleading handoff');
  assert.doesNotMatch(await loadApp('#record', {}, { today: { ...TODAY, picks: [{ ...ready, result: 'win' }] } }).api.views.today({ view: 'today' }), /betslip-action|Build in Gambly|Open exact line in/,
    'settled plays never offer a live slip');
});

test('today\'s games list every matchup by league once, and a later best bet stays off Today', async () => {
  const future = [laterOpen, { ...laterOpen, id: 'later-more', kickoff: '2026-10-14T00:15:00Z' }];
  const nightGame = { ...GAMES[0], kickoff: '2026-10-11T00:15:00Z', v2: { away: 23.2, home: 26.9, total: 50.1, margin: 3.7, winProb: 0.61 }, market: { spread: -8.5, total: 48.5 } };
  const games = [nightGame, GAMES[1]];
  const page = await loadApp('#record', {}, { today: { ...TODAY, picks: future, games } }).api.views.today({ view: 'today' });
  const list = page.slice(page.indexOf('kt-games"'));
  assert.match(list, /<h2 class="kt-head" id="games-h">Today’s games<\/h2><span class="kt-kind">Tap a game for the matchup<\/span>/);
  assert.match(list, /<b>NFL<\/b>[\s\S]*href="#game\/NFL-1"[\s\S]*Visitors[\s\S]*Hosts/);
  assert.match(list, /<small>8:15 PM<\/small><b class="num">HOM −8\.5<\/b><span class="num">O\/U 48\.5<\/span>/, 'each row shows the time and the book\'s own spread and total');
  assert.doesNotMatch(list, /50\.1|Kook’n total|26\.9/, 'our projection never sits beside the book line');
  assert.match(list, /<b>College football<\/b>[\s\S]*href="#game\/CFB-2"/);
  assert.equal((page.match(/class="today-game-row[^"]*" href="#game\/NFL-1"/g) || []).length, 1, 'each game appears only once on Today');
  assert.doesNotMatch(page, /Upcoming best bets|Later Open/, 'future tickets are not mixed into an active game day');
  const cfb = await loadApp('#today?sport=CFB', {}, { today: { ...TODAY, picks: future, games } }).api.views.today({ view: 'today', league: 'CFB' });
  assert.doesNotMatch(cfb, /href="#game\/NFL-1"/, 'a saved college-only view does not leak the NFL game');
  assert.match(cfb, /href="#game\/CFB-2"/);
});

test('a posted NBA prop shows its live box score on Today, then the final while grading waits', async () => {
  const live = { id: 'nba-live', league: 'NBA', kickoff: '2026-10-10T13:30:00Z', displayTitle: 'Live Guard under 2.5 rebounds', odds: -150, book: 'DraftKings',
    riskUnits: 1, posted: true, market: 'reb', direction: 'under', line: 2.5, athleteId: '77', gameId: 'NBA-555', delivery: { discordAt: '2026-10-10T12:00:00Z' } };
  const box = (state, detail, reb) => ({ header: { competitions: [{ status: { type: { state, shortDetail: detail } } }] },
    boxscore: { players: [{ statistics: [{ keys: ['minutes', 'points', 'rebounds', 'assists'], athletes: [{ athlete: { id: '77' }, stats: ['20', '9', String(reb), '2'] }] }] }] } });
  const render = async summary => {
    const app = loadApp('#record', {}, { today: { ...TODAY, historyFile: 'record.json', picks: [prop] },
      extra: { 'data/app/record.json': { picks: [prop], nbaPicks: [live], cbbPicks: [] } } });
    const asked = [], fetch = app.sandbox.fetch;
    app.sandbox.fetch = async url => /espn\.com.*\/summary\?/.test(url) ? (asked.push(url), { ok: true, json: async () => summary }) : fetch(url);
    app.sandbox.document.hidden = false;
    await app.api.views.today({ view: 'today' }); await settle();
    await app.api.views.today({ view: 'today' }); await settle();
    const page = await app.api.views.today({ view: 'today' });
    return { page, asked };
  };
  const during = await render(box('in', 'Q3 5:32', 1));
  assert.match(during.asked[0] || '', /basketball\/nba\/summary\?event=555$/);
  assert.equal(during.asked.length, 1, 'one read per game, at most every three minutes');
  assert.match(during.page, /<p class="pk-now pk-live" role="status">Live · Q3 5:32 · 1 rebound vs 2\.5 so far<\/p>/);
  const after = await render(box('post', 'Final', 3));
  const card = cardFor(after.page, 'nba-live');
  assert.match(card, /Final · 3 rebounds vs 2\.5 · grading soon/);
  assert.doesNotMatch(card, /kt-stamp|is-win|is-loss|Hit|Miss/, 'the box score never grades the play');
  assert.doesNotMatch(after.page, /id="done-h"/, 'and it is not settled until the official grade');
});

test('Best price lists player lines where DraftKings and FanDuel disagree, with the better book for each side', async () => {
  const row = (player, pairs, extra = {}) => ({ id: player, league: 'NFL', gameId: 'NFL-1', kickoff: prop.kickoff, state: 'open', freshness: 'fresh',
    athleteId: player.length, player, stat: 'recYds', line: pairs[0].line, observedAt: '2026-10-10T13:40:00Z', bookPairs: pairs, ...extra });
  const rows = [
    row('Same Price', [{ book: 'DraftKings', line: 40.5, over: -110, under: -110 }, { book: 'FanDuel', line: 40.5, over: -112, under: -108 }]),
    row('Line Gap', [{ book: 'DraftKings', line: 204.5, over: -112, under: -112 }, { book: 'FanDuel', line: 203.5, over: -113, under: -113 }]),
    row('Price Gap', [{ book: 'DraftKings', line: 2.5, over: -132, under: 104 }, { book: 'FanDuel', line: 2.5, over: -122, under: -108 }]),
    row('Stale Gap', [{ book: 'DraftKings', line: 10.5, over: -110, under: -110 }, { book: 'FanDuel', line: 12.5, over: -110, under: -110 }], { freshness: 'stale' }),
  ];
  const { api, sandbox } = loadApp('#research/prices?sport=NFL', {}, { extra: linesFor(rows) });
  vm.runInNewContext(fs.readFileSync('site/app-player.js', 'utf8'), sandbox, { filename: 'site/app-player.js' });
  sandbox.document.head.appendChild = link => link.onload && link.onload();
  const page = await api.views.research(M.resolve('#research/prices?sport=NFL'));
  assert.match(page, /<h1>Best price<\/h1>/);
  assert.ok(page.indexOf('Line Gap') < page.indexOf('Price Gap'), 'a full line apart comes first');
  assert.match(page, /Line Gap · receiving yards[\s\S]*Easier over: FanDuel 203\.5 \(-113\) · Easier under: DraftKings 204\.5 \(-112\)/, 'a different line is easier, not simply better');
  assert.match(page, /Price Gap · receiving yards[\s\S]*Better over: FanDuel -122 · Better under: DraftKings \+104/);
  assert.doesNotMatch(page, /Same Price|Stale Gap/, 'a sliver of price and an old quote are left out');
  assert.match(page, /3 player lines priced at both books right now; 2 differ/);
  assert.equal(M.resolve('#research/prices?sport=NBA').mode, 'prices');
});

test('the retired Prep List never returns to Today', async () => {
  const { api } = loadApp('#record');
  const page = await api.views.today({ view: 'today' });
  assert.doesNotMatch(page, /kt-prep|Prep List|Prep Player/, 'stale research rows stay off Today');
});

test('the first card carries no projection, chance, fair price or edge, and every number on it is the pick\'s own', async () => {
  const { api } = loadApp('#record');
  const first = cards(await api.views.today({ view: 'today' }))[0];
  assert.equal(idOf(first), prop.id);
  assert.match(first, /<p class="pk-top"><b>Hot Plate \(POTD\)<\/b><span>Today 4:00 PM<\/span><\/p>/);
  assert.match(first, /<h2>Fixture Receiver<\/h2><strong class="num">OVER 49\.5 <em>receiving yards<\/em><\/strong><small>Visitors at Hosts<\/small>/);
  assert.match(first, /<p class="pk-why">I project 7\.3 targets, AWY&#39;s top WR\.<\/p>/, 'the saved reason is printed as it was written');
  assert.doesNotMatch(first, /HOM&#39;s WR defense/, 'the countercase stays in the full breakdown');
  assert.match(first, /Still good to −124\./);
  assert.match(first, /Over 49\.5 in 3 of 5 this season/);
  assert.doesNotMatch(first, FORMULA);
  const allowed = new Set(['4', '00', '49.5', '110', '1', '7.3', '78', '94', '67', '26', '21', '3', '5', '10', '124']);
  for (const n of words(first).match(/\d+(?:\.\d+)?/g) || []) assert.ok(allowed.has(n), `unexpected number ${n} on the card`);
});

test('an uncalibrated chance, an expired quote and a moved line never read as an open, good play', async () => {
  const page = async pick => (await loadApp('#record', {}, { today: { ...TODAY, picks: [pick] } }).api.views.today({ view: 'today' }));
  const raw = cardFor(await page({ ...prop, probabilityAtPublication: { chance: 0.6, breakEven: 0.524, calibrated: false } }), prop.id);
  assert.doesNotMatch(raw, FORMULA);
  const aged = cardFor(await page({ ...prop, expiresAt: '2026-10-10T12:00:00Z' }), prop.id);
  assert.match(aged, /Posted price may be gone\. Check your book\./);
  assert.match(aged, /^<article class="pk is-closed"/);
  assert.match(aged, /<b class="num">−110<\/b><small>FanDuel · 1u<\/small>/, 'the posted price stays as posted');
  assert.doesNotMatch(aged, /Still good to|is-open/);
  const moved = await page({ ...prop, entryNote: 'Closed to new entries: line moved from 49.5 to 55.5.' });
  assert.deepEqual(cards(moved), [], 'a moved line hangs no card');
  assert.match(moved, /Off the card · 1<\/h2>[\s\S]*Off the card · graded at 49\.5 -110 \(FanDuel\)/);
  assert.doesNotMatch(moved, /Still good to/);
});

test('with no open step Today says nothing about the Climb; its page carries the status', async () => {
  const page = await loadApp('#record', {}, { today: { ...TODAY, picks: [prop, rungs[2]] } }).api.views.today({ view: 'today' });
  assert.doesNotMatch(page, /Climb|not posted yet/);
});

test('a hero that lands after today.json never paints over the full card', async () => {
  let release;
  const gate = new Promise(r => { release = r; });
  const { api, view } = loadApp('#today', { 'data/app/today-hero.json': gate });
  const pending = api.views.today({ view: 'today' });
  await settle();
  assert.doesNotMatch(view.innerHTML, /hero-first/);
  release();
  await pending;
  await settle();
  assert.doesNotMatch(view.innerHTML, /hero-first/);
});

test("index.html's early hero request is reused, not repeated, by later Today renders", async () => {
  const { api, sandbox } = loadApp('#record');
  const asked = [];
  const fetchFile = sandbox.fetch;
  sandbox.fetch = (url, options) => { asked.push(url); return fetchFile(url, options); };
  sandbox.krHero = Promise.resolve(JSON.parse(JSON.stringify(HERO)));
  await api.views.today({ view: 'today' });
  await api.views.today({ view: 'today' });
  assert.equal(asked.filter(url => url.includes('today-hero')).length, 0);
  assert.equal(sandbox.krHero, null);
  await settle();
});

test('the shell requests the hero before render-blocking CSS and keeps the footer from jumping', () => {
  const early = html.indexOf("fetch('data/app/today-hero.json'");
  assert.ok(early > 0 && early < html.indexOf('rel="stylesheet"'));
  assert.match(source, /const early = window\.krHero;/);
  assert.match(source, /maybe\('app\/today-hero\.json'\)/);
  assert.match(css, /#view \{ min-height: 100vh; \}/);
  assert.match(source, /token === renderToken && !\(route\.view === 'today' && view\.querySelector\('\.hero-first'\)\)/);
  assert.doesNotMatch(html, /fast-hero/, 'the dead single-pick hint is gone; app.js paints the ticket silhouette');
});

test('tapping another tab before today.json lands replaces the hero with the loading line', async () => {
  let release;
  const gate = new Promise(r => { release = r; });
  const { api, view, sandbox } = loadApp('#today', { 'data/app/today.json': gate, 'data/app/record.json': gate });
  api.render();
  await settle();
  assert.match(view.innerHTML, /hero-first/);
  await wait(200);
  assert.match(view.innerHTML, /hero-first/, 'on Today the 150 ms placeholder leaves the painted hero alone');
  sandbox.location.hash = '#record';
  api.render();
  await wait(200);
  assert.doesNotMatch(view.innerHTML, /hero-first|Fixture Receiver/);
  assert.match(view.innerHTML, /Loading…/);
  release();
  await settle();
});

test('a league change repaints the hero for that league, and other sports clear it and never show football', async () => {
  let release;
  const gate = new Promise(r => { release = r; });
  const { api, view, sandbox } = loadApp('#today', { 'data/app/today.json': gate });
  api.render();
  await settle();
  assert.match(view.innerHTML, /Fixture Receiver/);
  sandbox.location.hash = '#today?sport=CFB';
  api.render();
  await settle();
  assert.match(view.innerHTML, /hero-first/);
  assert.match(view.innerHTML, /Fixture State at Example Tech|ARIZ at WVU/);
  assert.doesNotMatch(view.innerHTML, /Fixture Receiver/);
  sandbox.location.hash = '#today?sport=NBA';
  api.render();
  await settle();
  assert.doesNotMatch(view.innerHTML, /hero-first|Fixture/);
  release();
  await settle();
});

test('a saved league filter does not flash a future bet as today while the game-day feed loads', async () => {
  const { api: empty } = loadApp('#today', {}, { hero: cfbOnly, stored: { 'kr:league': 'NFL' } });
  assert.equal(empty.firstPaint(cfbOnly), '');
  const withNfl = { ...cfbOnly, bets: [...cfbOnly.bets, mondayNfl] };
  let release;
  const gate = new Promise(r => { release = r; });
  const next = loadApp('#today', { 'data/app/today.json': gate }, { hero: withNfl, today: { ...TODAY, picks: [mondayNfl], games: GAMES }, stored: { 'kr:league': 'NFL' } });
  const pending = next.api.views.today({ view: 'today' });
  await settle();
  assert.doesNotMatch(next.view.innerHTML, /One for Monday|Monday Visitors at Hosts/);
  assert.doesNotMatch(next.view.innerHTML, /Fixture State/);
  release();
  await pending;
  await settle();
  assert.match(next.view.innerHTML, /<h1>Today’s card<\/h1><p class="today-summary">Nothing cleared my bar today\.<\/p>/);
  assert.doesNotMatch(next.view.innerHTML, /Upcoming best bets|Monday Visitors at Hosts under 54\.5/);
  assert.doesNotMatch(next.view.innerHTML, /NFL only/, 'bare Today resets a stale saved NFL-only filter');
  assert.doesNotMatch(next.view.innerHTML, /Fixture State/);
});

test('bare Today starts with all football; a sport URL stays an explicit choice', async () => {
  const all = loadApp('#today', {}, { stored: { 'kr:league': 'NFL' } });
  all.api.render();
  await settle();
  assert.match(all.view.innerHTML, /Two straights\./, 'college is not hidden by yesterday’s NFL filter');
  assert.doesNotMatch(all.view.innerHTML, /NFL only/);
  const nfl = loadApp('#today?sport=NFL', {}, { stored: { 'kr:league': 'CFB' } });
  nfl.api.render();
  await settle();
  assert.match(nfl.view.innerHTML, /NFL only · <a href="#today\?sport=ALL">See all sports ›<\/a>/);
  assert.doesNotMatch(nfl.view.innerHTML, /Fixture State at Example Tech/);
});

test('an active game day never mixes in a later ticket or future-slate card', async () => {
  const sunday = { ...GAMES[0], id: 'NFL-SATURDAY', kickoff: '2026-10-10T17:00:00Z' };
  const monday = { ...GAMES[0], id: 'NFL-MONDAY', kickoff: '2026-10-13T00:15:00Z' };
  const bills = { ...laterOpen, league: 'NFL', gameId: 'NFL-MONDAY', kickoff: monday.kickoff, displayTitle: 'Bills at Rams under 54.5' };
  const page = await loadApp('#today?sport=NFL', {}, { today: { ...TODAY, picks: [bills], games: [sunday, monday] } }).api.views.today({ view: 'today', league: 'NFL' });
  assert.doesNotMatch(page, /Next football|Upcoming best bets|Bills at Rams under 54\.5|Monday, Oct 12/);
  assert.match(page, /Today’s games[\s\S]*href="#game\/NFL-SATURDAY"/);
});

test('an off-day may show clearly labeled future prep', async () => {
  const sunday = { ...GAMES[0], id: 'NFL-SUNDAY', kickoff: '2026-10-11T17:00:00Z' };
  const bills = { ...laterOpen, league: 'NFL', gameId: 'NFL-SUNDAY', kickoff: sunday.kickoff, displayTitle: 'Bills at Rams under 54.5' };
  const page = await loadApp('#today?sport=NFL', {}, { today: { ...TODAY, picks: [bills], games: [sunday] } }).api.views.today({ view: 'today', league: 'NFL' });
  assert.match(page, /Next football[\s\S]*Sunday, Oct 11/);
  assert.match(page, /Upcoming best bets[\s\S]*Bills at Rams under 54\.5/);
});

test('with nothing on the card Today says so without revealing private timing', async () => {
  const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [yesterday, ...rungs] } });
  const page = await api.views.today({ view: 'today' });
  assert.match(page, /<h1>Today’s card<\/h1><p class="today-summary">Nothing cleared my bar today\.<\/p>/);
  assert.match(page, /id="today-card" class="decision-empty is-compact"[\s\S]*No official pick[\s\S]*Nothing forced\.[\s\S]*Today’s games and the latest results are below\./);
  assert.doesNotMatch(page, /I look again|desk run|11:45 AM|next (?:run|check)/i);
  assert.deepEqual(cards(page), [], 'no blank card and no forced pick');
  const early = await loadApp('#record', {}, { today: { ...TODAY, generatedAt: '2026-10-10T11:00:00Z', picks: [yesterday, ...rungs] } }).api.views.today({ view: 'today' });
  assert.match(early, /<p class="today-summary">Plays post here as soon as they qualify\.<\/p>/, 'before the morning review nobody has passed on anything');
  assert.doesNotMatch(early, /Nothing cleared my bar/);
});

test('the prior-day recap lists every win and loss without truncation', async () => {
  const day = (i, result) => ({ ...yesterday, id: `NFL-2026-W5-day-${i}`, result, kickoff: `2026-10-09T${10 + i}:00:00Z` });
  const settled = [day(1, 'loss'), day(2, 'win'), day(3, 'win'), day(4, 'win'), day(5, 'win'), day(6, 'win'), day(7, 'loss')];
  const render = async rows => resultsOf(await loadApp('#record', {}, { today: { ...TODAY, picks: [prop, ...rows, ...rungs],
    lastSlate: { ALL: { day: '2026-10-09', wins: 5, losses: 2, pushes: 0 } } } }).api.views.today({ view: 'today' }));
  const left = await render(settled);
  assert.equal((left.match(/r-mark miss/g) || []).length, 2, 'both misses stay');
  assert.equal((left.match(/class="receipt"/g) || []).length, 7, 'all seven posted plays are on the page');
  assert.doesNotMatch(left, /<details/, 'and none of them is behind a fold');
  assert.match(left, /<small>Best Bets<\/small><b class="num">5–2<\/b>/);
  const big = await render([...settled, day(8, 'loss'), day(9, 'loss'), day(10, 'win')]);
  assert.equal((big.match(/class="receipt"/g) || []).length, 10, 'a bigger day keeps every play');
  assert.equal((big.match(/r-mark miss/g) || []).length, 4, 'and every miss');
  assert.match(big, /<details class="plain-fold" data-box="previous-results"><summary>2 more wins<\/summary>/);
  assert.doesNotMatch(big.slice(big.indexOf('<details')), /r-mark miss/, 'a long day folds only wins, never a miss');
  assert.match(big, /<small>Best Bets<\/small><b class="num">6–4<\/b>/, 'the count above the fold already includes the folded wins');
});

test('Today reconciles its last-slate headline and slips to released plays only', async () => {
  const released = { ...yesterday, id: 'CFB-2026-W6-nevada-utep-over-49-5-dk',
    displayTitle: 'Nevada/UTEP over 49.5', kickoff: '2026-10-09T23:25:00Z', result: 'loss',
    units: -1, posted: true, actual: 'Nevada 30, UTEP 13' };
  const hidden = name => ({ ...released, id: `hidden-${name}`, displayTitle: name,
    posted: false, delivery: null });
  const gut = { ...released, id: 'released-gut', displayTitle: 'Released Gut call hit',
    lane: 'gut_call', result: 'win', units: 0.5 };
  const page = await loadApp('#record', {}, { today: { ...TODAY,
    picks: [prop, released, gut, hidden('Arizona at West Virginia'), hidden('SDSU at Oregon State'), ...rungs],
    lastSlate: { ALL: { day: '2026-10-10', wins: 0, losses: 1, pushes: 0, units: -1 } } } }).api.views.today({ view: 'today' });
  const left = resultsOf(page);
  assert.match(left, /<small>Best Bets<\/small><b class="num">0–1<\/b><span class="red">−1\.00u<\/span>/);
  assert.match(left, /<small>Other straights<\/small><b class="num">1–0<\/b><span class="green">\+0\.50u<\/span>/);
  assert.match(left, /Nevada\/UTEP over 49\.5/);
  assert.match(left, /Released Gut call hit/);
  assert.doesNotMatch(left, /Arizona at West Virginia|SDSU at Oregon State/);
});

test('the browser shell requests the core build that exports the shared headline counter', () => {
  const index = fs.readFileSync('site/index.html', 'utf8');
  const hash = require('node:crypto').createHash('sha256').update(fs.readFileSync('site/core.js')).digest('hex').slice(0,12);
  assert.ok(index.includes(`core.js?v=sha256-${hash}`));
  assert.equal(typeof C.chefRecord, 'function');
  assert.equal(typeof C.isHeadline, 'function');
});

test('new tiers show1u and2u consistently while legacy Full Sends retain their stake', async () => {
  for (const [lane, riskUnits, label] of [['best_bet',1,'Best Bet · 1u'],['chef_pick',2,"Chef&#39;s Pick · 2u"],['best_bet',.5,'Best Bet · 0.5u'],['chef_pick',1,"Chef&#39;s Pick · 1u"],['gut_call',.5,'Full Send']]) {
    const pick={...prop,lane,riskUnits,featured:true,
      ...(lane==='gut_call'?{}:{selectionPolicy:'2026-10-19-1u-2u'})};
    if(lane==='gut_call') pick.featured=false;
    const {api}=loadApp('#record',{}, {today:{...TODAY,picks:[pick]}});
    const page=await api.views.pick({id:pick.id});
    assert.ok(page.includes(label),label);
    assert.ok(page.includes(`Graded at the posted ${riskUnits}u stake`));
  }
});

test('a future Chef loss refunded by a book still explains the actual two-unit headline stake', async () => {
  const pick={...prop,lane:'chef_pick',riskUnits:2,result:'loss',earlyExit:true,units:0,
    selectionPolicy:'2026-10-19-1u-2u'};
  const {api}=loadApp('#record',{}, {today:{...TODAY,picks:[pick]}});
  const page=await api.views.pick({id:pick.id});
  assert.match(page,/headline record still counts it as −2u/);
  assert.doesNotMatch(page,/counts it as −1u/);
});

test('Today prints a settled player name and full stat line, never the stored athlete id', async () => {
  const king = { ...yesterday, id: 'CFB-2026-W6-king-over-49-5-recyds-dk', league: 'CFB',
    title: 'TK King OVER 49.5 receiving yards', displayTitle: 'TK King OVER 49.5 receiving yards',
    player: 'TK King', athleteId: '4869443', marketType: 'prop', market: 'recYds',
    result: 'loss', actual: '4869443: 0 receiving yards',
    resultDetail: '0 catches on 6 targets, 0 yards · missed by 49.5' };
  const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [prop, king, ...rungs],
    lastSlate: { ALL: { day: '2026-10-09', wins: 0, losses: 1, pushes: 0 } } } });
  const page = await api.views.today({ view: 'today' });
  assert.match(resultsOf(page), /<span class="sr">Miss: <\/span><a[^>]*>TK King over 49\.5 receiving yards<\/a><\/b><span>0 catches on 6 targets, 0 yards · missed by 49\.5 · /);
  assert.doesNotMatch(page, /4869443: 0 receiving yards|>[^<]*4869443/, 'the id is never printed as text');
});

test('HIT, MISS and push stamps share one size; results never rely on colour alone', () => {
  const rule = name => (css.match(new RegExp(`\\.kt-stamp\\.${name} \\{([^}]*)\\}`)) || [])[1] || '';
  for (const name of ['hit', 'miss', 'hold']) assert.doesNotMatch(rule(name), /font|padding|width|height/, name);
  assert.match(source, /HIT<\/span>/);
  assert.match(source, /MISS<\/span>/);
  assert.match(source, /'VOID' : 'PUSH'/);
});

/* TK King, Oct 7: the Hot Plate's market was on a QB-change hold with a failed price check, while a fresh same-book
   row said −104. Nothing may call that play still good, give its chance, or show its fair price and edge. */
const KING_HOLD = { kind: 'qb' };
const heldProp = { ...prop, expiresAt: '2026-10-09T21:30:00Z', held: KING_HOLD };
const kingRow = { id: 'prop-NFL-1-9-recYds', gameId: 'NFL-1', athleteId: '9', stat: 'recYds', market: 'receiving yards', direction: 'over', line: 49.5,
  odds: -104, book: 'FanDuel', state: 'open', observedAt: '2026-10-10T13:37:35Z', kickoff: prop.kickoff, roleSuspect: true, priceSuspect: true, roleHold: 'qb', grade: null };
const linesFor = rows => ({ 'data/app/lines.json': { files: { NFL: 'lines-NFL.json', CFB: 'lines-CFB.json' } },
  'data/app/lines-NFL.json': { league: 'NFL', lines: rows }, 'data/app/lines-CFB.json': { league: 'CFB', lines: [] } });
const firstCard = page => cards(page)[0] || assert.fail('no card on Today');

test('a held market never yields a quote, and its hold comes from the build or from any of its rows', () => {
  assert.equal(M.latestPickQuote({ ...prop, held: KING_HOLD }, [{ ...kingRow, roleSuspect: false, priceSuspect: false, roleHold: null }], NOW), null);
  assert.equal(M.latestPickQuote(prop, [kingRow], NOW), null, 'a held same-book row is never a live quote');
  assert.deepEqual(M.pickHold(prop, [kingRow]), { kind: 'qb' }, 'no build field: the board rows hold it');
  assert.deepEqual(M.pickHold(prop, [{ ...kingRow, book: 'DraftKings', direction: 'under' }]), { kind: 'qb' }, 'any book, either side');
  assert.equal(M.pickHold({ ...prop, reviewed: true }, [kingRow]), null, 'a hand-picked play never came from the projection');
  assert.equal(M.pickHold({ ...prop, result: 'win' }, [kingRow]), null, 'a settled play is graded, not held');
});

test('the held Hot Plate says its number is unavailable on the first paint and the full card, with no reason built on it', async () => {
  let release;
  const gate = new Promise(r => { release = r; });
  const hero = { ...HERO, bets: [{ ...heldProp, teams: HERO.bets[0].teams }, HERO.bets[1]] };
  const today = { ...TODAY, picks: [heldProp, total, laterOpen, laterOff, yesterday, ...rungs], slips: { [heldProp.id]: 'https://sportsbook.draftkings.com/event/1?outcomes=0OV1' } };
  const { api, view } = loadApp('#today', { 'data/app/today.json': gate }, { hero, today, extra: linesFor([{ ...kingRow, roleSuspect: false, priceSuspect: false, roleHold: null }]) });
  const pending = api.views.today({ view: 'today' });
  await settle();
  const first = firstCard(view.innerHTML);
  release();
  const full = await pending;
  await settle();
  const again = firstCard(await api.views.today({ view: 'today' }));     // after the board rows land
  for (const t of [first, firstCard(full), again]) {
    assert.equal(idOf(t), heldProp.id);
    assert.match(t, /<p class="pk-now">Projection unavailable\.<\/p>/);
    assert.doesNotMatch(t, /under review|checking.*role/i);
    assert.match(t, /^<article class="pk is-closed"/);
    for (const banned of ['Still good', 'Now −', '56.0%', 'I project', '7.3 targets', '61.2']) assert.ok(!t.includes(banned), banned);
    assert.ok(!t.includes('pk-why'), 'the projection WHY is left off, never swapped for a later saved line');
    assert.doesNotMatch(t, /sportsbook\.draftkings|data-copy-bet/, 'a held play offers no way to bet it');
    assert.match(t, /<b class="num">−110<\/b><small>FanDuel · 1u<\/small>/, 'the posted price and book stay');
  }
  assert.equal(first, firstCard(full), 'both paints say the same thing');
});

test('a play held only by its board rows drops a projection WHY on Today and the play page (the game page draws the same card)', async () => {
  const today = { ...TODAY, picks: [prop, total, ...rungs] };
  const { api } = loadApp('#record', {}, { today, extra: linesFor([kingRow]) });
  await api.views.today({ view: 'today' });
  await settle();
  const pages = [firstCard(await api.views.today({ view: 'today' })), await api.views.pick({ id: prop.id })];
  for (const page of pages) {
    assert.match(page, /Projection unavailable\./);
    assert.ok(!page.includes('I project'), 'no held projection in WHY');
    assert.ok(!page.includes('7.3 targets'));
  }
  const clean = await loadApp('#record', {}, { today }).api.views.pick({ id: prop.id });
  assert.match(clean, /<span class="kt-tag">WHY<\/span><span>I project 7\.3 targets/, 'an unheld play keeps its saved WHY');
});

test('a play held after Discord delivery keeps its posted Hot Plate, its WHY and its posted number', async () => {
  const delivered = { ...prop, held: { kind: 'qb', afterPosting: true },
    delivery: { discordAt: '2026-10-10T16:00:00Z' },
    quote: { odds: -104, line: 49.5, observedAt: '2026-10-10T13:37:35Z' } };
  const today = { ...TODAY, picks: [delivered, total, ...rungs] };
  const { api } = loadApp('#today', {}, { today, hero: { ...HERO, bets: [delivered] }, extra: linesFor([kingRow]) });
  const card = firstCard(await api.views.today({ view: 'today' }));
  assert.match(card, /Hot Plate \(POTD\)/);
  assert.match(card, /quarterback picture changed since I posted/);
  assert.match(card, /Latest −104/);
  assert.match(card, /<p class="pk-why">I project 7\.3 targets/);
  assert.doesNotMatch(card, /Under review|Projection unavailable|61\.2|56\.0%|is-open/);
  const page = await api.views.pick({ id: delivered.id });
  assert.match(page, /Book said<b class="num">49\.5<\/b>[\s\S]*I had it at<b class="num">61\.2<\/b>/, 'the number it was posted with stays on its own page');
  assert.match(page, /I posted this at 12:00 PM at −110 at FanDuel/);
  assert.match(page, /It still counts at that price/);
  assert.doesNotMatch(page, /<h2 class="kt-tape">My price<\/h2>/);
});

test('an expired saved quote with a fresh same-book price reads the same on both paints', async () => {
  const aged = { ...prop, expiresAt: '2026-10-10T12:00:00Z', quote: { odds: -115, line: 49.5, observedAt: '2026-10-10T13:20:00Z' } };
  let release;
  const gate = new Promise(r => { release = r; });
  const hero = { ...HERO, bets: [{ ...aged, teams: HERO.bets[0].teams }, HERO.bets[1]] };
  const { api, view } = loadApp('#today', { 'data/app/today.json': gate }, { hero, today: { ...TODAY, picks: [aged, total, ...rungs] } });
  const pending = api.views.today({ view: 'today' });
  await settle();
  const first = firstCard(view.innerHTML);
  release();
  const full = firstCard(await pending);
  await settle();
  assert.match(first, /<p class="pk-now">Now 49\.5 at −115 at 9:20 AM\. Still good to −124\.<\/p>/);
  assert.match(first, /^<article class="pk is-open"/);
  assert.equal(first, full);
  const stale = { ...aged, quote: { ...aged.quote, observedAt: '2026-10-10T09:00:00Z' } };
  const { api: a2 } = loadApp('#record', {}, { today: { ...TODAY, picks: [stale, ...rungs] } });
  const t = firstCard(await a2.views.today({ view: 'today' }));
  assert.match(t, /Posted price may be gone\. Check your book\./, 'older than four hours at view time: the browser drops it');
  assert.doesNotMatch(t, /−115|is-open/);
});

test('an expired quote never looks open unless a fresh same-book price is still inside the limit', async () => {
  const cardOf = async pick => cardFor(await loadApp('#record', {}, { today: { ...TODAY, picks: [pick, ...rungs] } }).api.views.today({ view: 'today' }), pick.id);
  const aged = await cardOf({ ...prop, expiresAt: '2026-10-10T12:00:00Z' });
  assert.match(aged, /Posted price may be gone/);
  assert.match(aged, /^<article class="pk is-closed"/, 'an expired quote never reads as open');
  const preExpiryQuote = await cardOf({ ...prop, expiresAt: '2026-10-10T12:00:00Z',
    quote: { odds: -115, line: 49.5, observedAt: '2026-10-10T11:45:00Z' } });
  assert.match(preExpiryQuote, /Posted price may be gone/);
  assert.doesNotMatch(preExpiryQuote, /Still good to/);
  const moved = await cardOf({ ...prop, expiresAt: '2026-10-10T12:00:00Z', quote: { odds: -130, line: 49.5, observedAt: '2026-10-10T13:20:00Z' } });
  assert.match(moved, /Past my −124 limit\./);
  const changedLine = await cardOf({ ...prop, expiresAt: '2026-10-10T12:00:00Z', cutoffBoundary: 51.5, quote: { odds: -108, line: 53.5, observedAt: '2026-10-10T13:20:00Z' } });
  assert.match(changedLine, /Now 53.5 at −108/);
  assert.match(changedLine, /Line moved from 49.5; outside my posted range/);
  assert.doesNotMatch(changedLine, /Past my/);
  assert.match(changedLine, /^<article class="pk is-closed"/);
  assert.match(moved, /^<article class="pk is-closed"/, 'a fresh price past the limit is not open either');
  const inside = await cardOf({ ...prop, expiresAt: '2026-10-10T12:00:00Z', quote: { odds: -115, line: 49.5, observedAt: '2026-10-10T13:20:00Z' } });
  assert.match(inside, /Still good to −124\./);
  assert.match(inside, /^<article class="pk is-open"/, 'a fresh same-book price inside the limit is still live');
  assert.match(await cardOf(prop), /^<article class="pk is-open"/, 'an open quote does');
});

test('a settled ticket never wears ORDER UP', async () => {
  const { api } = loadApp('#record', {}, { today: TODAY, extra: {} });
  const page = await api.views.pick({ id: yesterday.id });
  assert.match(page, /kt-stamp hit/);
  assert.doesNotMatch(page, /kt-orderup|ORDER UP/);
  const open = await loadApp('#record').api.views.pick({ id: prop.id });
  assert.match(open, /ORDER UP/, 'an open best bet does');
});

test('a day with posted plays never claims nothing was posted, even once they are all closed, pulled or settled', async () => {
  const closed = { ...prop, entryNote: 'Closed to new entries at 9:00 AM ET: line moved.' };
  const pulled = { ...prop, entryNote: 'Pulled over news before its post went out.' };
  const page = async pick => loadApp('#record', {}, { today: { ...TODAY, generatedAt: '2026-10-10T14:00:00Z', picks: [pick, ...rungs] } }).api.views.today({ view: 'today' });
  for (const [pick, section] of [[closed, 'Off the card · 1'], [pulled, 'Pulled before kickoff · 1']]) {
    const html = await page(pick);
    assert.match(html, /<p class="today-summary">Today’s posted plays are below\.<\/p>/);
    assert.match(html, /Earlier posted plays and their original prices remain below and in the record\./);
    assert.ok(html.includes(section), section);
    assert.doesNotMatch(html, /No official best bet yet|No best bet today|Nothing cleared my bar today/);
  }
  const settled = await page({ ...prop, kickoff: '2026-10-10T12:00:00Z', result: 'loss', units: -1, actual: 'Fixture Receiver: 12 receiving yards' });
  assert.match(settled, /<p class="today-summary">Today’s posted plays are below\.<\/p>/);
  assert.doesNotMatch(settled, /Nothing cleared my bar today|No official pick|Nothing forced/);
  assert.match(settled, /id="done-h">Already settled today<\/h2>[\s\S]*class="pk is-closed is-loss" aria-label="[^"]*\. Miss"[\s\S]*MISS<\/span>/, 'the loss stays on the card, in words');
});

test('the play page under review shows no fair price, edge, chance or projection, and keeps the posted price', async () => {
  const king = { ...prop, held: KING_HOLD, projection: 68.2, cutoff: 'Good to −124 at 49.5.', why: 'Our model projects 68.2.',
    probabilityAtPublication: { chance: 0.537, rawChance: 0.659, calibration: 0.23, calibrationN: 398, breakEven: 0.505, edgePoints: 3.2, calibrated: true } };
  const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [king, ...rungs] }, extra: linesFor([kingRow]) });
  const page = await api.views.pick({ id: king.id });
  assert.match(page, /<h2 class="kt-tape">The hold<\/h2>/);
  assert.match(page, /UNAVAILABLE/);
  assert.match(page, /No usable projection: the quarterback role is not established in the model\./);
  assert.match(page, /graded at −110 at FanDuel, the price we posted/);
  for (const banned of ['My price', 'How we got', 'projects', 'I project', '7.3 targets', '68.2', '53.7%', '65.9%', '+3.2', '−116', 'Still good', 'Still a bet down to', 'I have it', 'Price we would still play', 'Our notes when we posted'])
    assert.ok(!page.includes(banned), banned);
  assert.match(page, /data-held="1"/, 'the history box drops its defense verdict too');
  const clean = await loadApp('#record', {}, { today: { ...TODAY, picks: [{ ...king, held: undefined }, ...rungs] } }).api.views.pick({ id: king.id });
  assert.match(clean, /Projection at posting[\s\S]*53\.7%/, 'the published chance stays visible');
  assert.doesNotMatch(clean, /65\.9%|398 graded lines/);
  assert.match(clean, /My price/);
});

test('a Climb step page keeps its saved stake and return, and every play page links the Discord and X', async () => {
  const step = { ...rungs[1], reason: 'Ladder step 1 of the climb. $50 rides with $0 banked. A win returns $94: bank $19 and ride $75 on the next step.' };
  const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [prop, step, rungs[0], rungs[2]] } });
  const page = await api.views.pick({ id: step.id });
  assert.match(page, /<h2 class="kt-tape">The stake<\/h2><p>Ladder step 1 of the climb\. \$50 rides with \$0 banked\. A win returns \$94/);
  assert.match(page, /discord\.gg\/ZnjubjsBPM/);
  assert.match(page, /x\.com\/keenkooks/);
  assert.match(page, /<section class="kt-pass on-page" aria-label="Best bet">/, 'a play page for another day is not labelled today\'s');
  const settled = { ...rungs[2], why: 'Ladder step 2: two easier player lines. $75 rides with $19 banked. A win returns $117.' };
  const page2 = await loadApp('#record', {}, { today: { ...TODAY, picks: [prop, rungs[0], rungs[1], settled] } }).api.views.pick({ id: settled.id });
  assert.match(page2, /<h2 class="kt-tape">The stake<\/h2><p>Ladder step 2: two easier player lines\. \$75 rides with \$19 banked\. A win returns \$117\./,
    'a settled rung whose words were saved as why keeps them too');
});

test('Today headings run h1, then h2 for each ticket and section', async () => {
  const { api } = loadApp('#record');
  const page = await api.views.today({ view: 'today' });
  const levels = [...page.matchAll(/<h([1-6])[ >]/g)].map(m => Number(m[1]));
  assert.equal(levels[0], 1);
  for (let i = 1; i < levels.length; i++) assert.ok(levels[i] <= levels[i - 1] + 1, `h${levels[i - 1]} then h${levels[i]}`);
  assert.equal((page.match(/<h1[ >]/g) || []).length, 1);
  assert.match(cardFor(page, prop.id), /<h2>Fixture Receiver<\/h2>/, 'each play is its own h2 under Today’s card');
  assert.match(page, /<h2 class="kt-head" id="games-h">[\s\S]*<h2 class="kt-head" id="left-h">/);
});

test('Today prints the whole saved reason, never cut to a line or two', async () => {
  const long = 'Bowling Green cornerback JoJo Johnson, who had 13 pass breakups last season, missed the Iowa State game due to injury.';
  const pick = { ...prop, ticketWhy: long };
  const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [pick, ...rungs] } });
  assert.ok(cardFor(await api.views.today({ view: 'today' }), pick.id).includes(`<p class="pk-why">${long}</p>`));
  const rule = (css.match(/\.pk-why \{([^}]*)\}/) || [])[1] || assert.fail('the reason has a style');
  assert.doesNotMatch(rule, /line-clamp|max-height|overflow|ellipsis|nowrap/);
  const page = await api.views.pick({ id: pick.id });
  assert.match(page, /<section class="kt-pass on-page"/);
  assert.ok(page.includes(long));
});

/* ---------- the 2026-10-07 restore: what the old Today showed, back on the page without a tap ---------- */
test('Today keeps countdowns and social-card links out of the browsing summary', async () => {
  const card = 'data/cards/NFL-2026-W5-fixture-rec-fd-potd.png';
  const withCard = path => ({ ...HERO, bets: [{ ...HERO.bets[0], card: path }, HERO.bets[1]] });
  for (const path of [card, null, 'data/cards/../secret.png', 'https://example.com/x.png', 'data/cards/x.jpg']) {
    const app = loadApp('#record', {}, { hero: withCard(path), today: { ...TODAY, picks: [{ ...prop, card: path }, total, ...rungs] } });
    for (const page of [app.api.firstPaint(withCard(path)), await app.api.views.today({ view: 'today' })]) {
      const shown = cardFor(page, prop.id);
      assert.match(shown, /Today 4:00 PM/);
      assert.doesNotMatch(shown, /Starts in|See the card|data\/cards|example\.com/, 'the fast view shows the scheduled time without social-art controls');
    }
  }
  const started = { ...prop, kickoff: '2026-10-10T13:30:00Z', expiresAt: '2026-10-10T13:00:00Z' };
  const after = cardFor(await loadApp('#record', {}, { today: { ...TODAY, picks: [started, total, ...rungs] } }).api.views.today({ view: 'today' }), started.id);
  assert.match(after, /<p class="pk-now">In play · graded at -110 \(FanDuel\)<\/p>/, 'a started play stays on the card and says so');
  assert.match(after, /^<article class="pk is-closed"/);
  assert.doesNotMatch(after, /kt-cd|Starts in|Still good to|data-copy-bet/);
});

test('the season tile on Today is the Results page\'s straights, from the same plays', async () => {
  const played = [yesterday, { ...yesterday, id: 'y2', result: 'loss', units: -1 }, { ...yesterday, id: 'y3', result: 'loss', units: -1 }];
  const rec = C.recordBreakdown(C.recordArchive(played).rows.filter(p => !C.isParlay(p)));
  const season = { ALL: { wins: rec.all.wins, losses: rec.all.losses, pushes: rec.all.pushes, units: rec.captured.units, playoffs: false } };
  const page = await loadApp('#record', {}, { today: { ...TODAY, picks: played, season } }).api.views.today({ view: 'today' });
  assert.match(page, /<span><small>Season<\/small><b class="num">1–2<\/b><i class="red">−1\.05u<\/i><\/span><\/a>/);
});

test('Today merges settled personal tickets once and reconciles all five prior-day plays to the calendar', async () => {
  const base = {...yesterday, kickoff:'2026-10-09T23:00:00Z',posted:true,season:2026};
  const official=[{...base,id:'best',lane:'best_bet',result:'loss',units:-1},
    {...base,id:'full',lane:'gut_call',result:'loss',units:-.5}];
  const personal=(id,result,units,kind='parlays')=>({...base,id,displayTitle:id,community:true,lane:'personal',
    kind,legs:kind==='parlays'?[{},{}]:[],parlayType:kind==='parlays'?'community':null,result,units,
    riskUnits:.2,card:`img/tickets/${id}.png`});
  const community=[personal('Q1 receiving parlay','win',2.986),personal('Eight-leg parlay','win',1.373),
    personal('Juszczyk first TD','loss',-.1,'props')];
  const today={...TODAY,picks:official,historyFile:'record.json'};
  const {api}=loadApp('#record',{}, {today,extra:{'data/app/record.json':{picks:official,communityPicks:community}}});
  await api.views.today({view:'today'});await settle();
  const page=await api.views.today({view:'today'});
  const left=resultsOf(page);
  assert.match(left,/<small>Best Bets<\/small><b class="num">0–1<\/b><span class="red">−1\.00u<\/span>/);
  assert.match(left,/<small>Other straights<\/small><b class="num">0–1<\/b><span class="red">−0\.50u<\/span>/);
  assert.match(left,/<small>My Card<\/small><b class="num">2–1<\/b><span class="green">\+4\.26u<\/span>/);
  assert.equal((left.match(/<span>My card · /g)||[]).length,3,'each personal ticket says whose it is');
  assert.equal((left.match(/class="receipt"/g)||[]).length,5);
  for(const p of community)assert.ok(left.includes(p.displayTitle));
  assert.match(left,/\+2\.99u/);assert.match(left,/\+1\.37u/);assert.match(left,/−0\.10u/);
  assert.ok(left.includes('img/tickets/Eight-leg parlay.png'));
});

const UPSET = { team: 'Arizona', opponent: 'West Virginia', odds: 150, opponentOdds: -180, modelChance: 0.53, marketChanceNoVig: 0.38, book: 'draftkings',
  observedAt: '2026-10-10T13:30:00Z', reasons: ['Our score has Arizona 27.1, West Virginia 24.0 — Arizona by 3.1', 'Arizona rates better on defense'],
  warnings: ['Raw model estimate, not a calibrated value bet'] };
test('the retired Underdog watch never returns to Today, even with a fresh upset candidate', async () => {
  const games = [GAMES[0], { ...GAMES[1], upsetWatch: UPSET }];
  const page = await loadApp('#record', {}, { today: { ...TODAY, games } }).api.views.today({ view: 'today' });
  assert.doesNotMatch(page, /kt-upsets|Underdog watch|to win outright/, 'upset research is not on the daily card');
  assert.match(page, /href="#game\/CFB-2"/, 'the game itself stays in today\'s list');
});

/* A current modeled line used by the strongest-look tests below. */
const OBS = '2026-10-10T13:40:00Z';
const lineRow = (id, extra = {}, grade = {}) => ({ id, league: 'NFL', gameId: 'NFL-1', kickoff: prop.kickoff, state: 'open', odds: -110, book: 'draftkings',
  observedAt: OBS, title: `${id} over 44.5`, marketType: 'total', direction: 'over', line: 44.5,
  grade: { calibrated: true, view: 'lean', chance: 0.58, needs: 0.524, edge: 5, ...grade }, ...extra });
test('the research board badges the exact delivered quote and links its exact chart', async () => {
  const row = lineRow('market', { athleteId: prop.athleteId, player: 'Fixture Receiver', stat: 'recYds',
    marketType: null, line: prop.line, book: 'fanduel' }, { view: 'pass' });
  const renderBoard = (quotes, picks) => {
    const { api } = loadApp('#edges?sport=NFL&show=all', {}, { today: { ...TODAY, picks }, extra: linesFor(quotes) });
    return api.views.research({ view: 'research', mode: 'lines', edges: true, league: 'NFL', show: 'all' });
  };
  const betterResearch = { ...row, id: 'other-price', odds: -105, grade: { ...row.grade, edge: 99 } };
  const exact = await renderBoard([row, betterResearch], [prop, { ...prop, odds: -118 }]);
  assert.match(exact, /data-row="market"[\s\S]*class="badge best">Best bet/);
  assert.match(exact, /stat=recYds&amp;line=49.5&amp;direction=over&amp;book=FanDuel/);
  for (const other of [{ line: 51.5 }, { book: 'draftkings' }, { odds: -105 }]) {
    const page = await renderBoard([{ ...row, ...other }], [prop]);
    assert.match(page, /class="badge research"[^>]*>On the card/);
    assert.doesNotMatch(page, /class="badge best">Best bet/);
  }
  const unpublished = await renderBoard([row], [{ ...prop, posted: false }]);
  assert.doesNotMatch(unpublished, /class="badge best">Best bet|class="badge research"[^>]*>On the card/);
});

test('Today no longer loads or shows the Kook vs. Book research panel', async () => {
  const requested = [];
  const { api, sandbox } = loadApp('#today', {}, { extra: { 'data/app/kvb-NFL.json': { players: [] }, 'data/app/kvb-CFB.json': { players: [] } } });
  const fetch = sandbox.fetch;
  sandbox.fetch = async url => { requested.push(url); return fetch(url); };
  await api.views.today({ view: 'today' });
  await settle();
  const page = await api.views.today({ view: 'today' });
  assert.doesNotMatch(page, /kt-kvb|Kook vs\. Book/);
  assert.ok(!requested.some(url => /kvb-|app-kvb|sports\.json/.test(url)), requested.join(' '));
});


test('Edges applies market and search to all sports and scopes football-only filters', async () => {
  const app = loadApp('#edges?type=games&show=all&q=Home+Club', {}, { extra: linesFor([]) });
  const rendered = [];
  app.sandbox.KRGames = () => ({ basketballEdges: async (league, options) => {
    rendered.push([league, options.type, options.q]);
    return `<h2>${league} comparisons</h2>`;
  } });
  const page = await app.api.views.research(M.resolve(app.sandbox.location.hash));
  assert.deepEqual(rendered, [['NBA', 'games', 'Home Club'], ['CBB', 'games', 'Home Club']]);
  assert.match(page, /data-set="type:games"[\s\S]*value="Home Club"[\s\S]*<h2>NBA comparisons<\/h2>[\s\S]*<h2>CBB comparisons<\/h2>[\s\S]*<h2>Football<\/h2>[\s\S]*Every current line · 0/);
  assert.match(page, /href="#edges\?type=games&amp;show=all&amp;q=Home\+Club&amp;sport=CBB">CBB/);
  app.sandbox.location.hash = '#edges?type=games&show=all&q=Home+Club&sport=CBB';
  const cbb = await app.api.views.research(M.resolve(app.sandbox.location.hash));
  assert.match(cbb, /value="Home Club"[\s\S]*<h2>CBB comparisons<\/h2>/);
  assert.doesNotMatch(cbb, /NBA comparisons|Every current line|Sort football lines/);
});

test('Edges keeps basketball search and markets available when football files fail', async () => {
  const app = loadApp('#edges?type=props&q=Guard');
  app.sandbox.KRGames = () => ({ basketballEdges: async league => `<h2>${league} comparisons</h2>` });
  const page = await app.api.views.research(M.resolve(app.sandbox.location.hash));
  assert.match(page, /data-set="type:props"[\s\S]*value="Guard"[\s\S]*<h2>NBA comparisons<\/h2>[\s\S]*Football lines did not load/);
  assert.doesNotMatch(page, /Every current line/);
});

test('first-quarter trends can filter one matchup from the upcoming slate', async () => {
  const context = (key, gameId, matchup, kickoff, player) => ({
    [key]: { league: 'NFL', season: 2026, period: '1Q', athleteId: key, player,
      team: { abbr: matchup.split(' at ')[0] }, gameId, kickoff, matchup, stat: 'att' },
  });
  const soon = days => new Date(Date.now() + days * 86400000).toISOString();     // always upcoming; a fixed date would expire
  const history = [6, 8, 7, 9, 5].map((value, i) => ({ date: `2026-09-${String(i + 1).padStart(2, '0')}`, value }));
  const file = 'NFL-2026-10-10-1Q-milestones.json';
  const extra = {
    'data/app/trends/quarter-index.json': { generatedAt: '2026-10-10T13:50:00Z', files: [
      { league: 'NFL', date: '2026-10-10', kind: 'milestone', period: '1Q', file },
    ] },
    [`data/app/trends/${file}`]: { generatedAt: '2026-10-10T13:50:00Z',
      contexts: { ...context('9', 'NFL-1', 'AWY at HOM', soon(2), 'Fixture Quarterback'),
        ...context('10', 'NFL-3', 'NE at DET', soon(1), 'New England Quarterback') },
      histories: { 9: history, 10: history }, rows: [
        { contextKey: '9', kind: 'milestone', direction: 'at-least', line: 5 },
        { contextKey: '10', kind: 'milestone', direction: 'at-least', line: 5 },
      ] },
  };
  const app = loadApp('#research/trends?period=1Q&sport=NFL&game=NFL-3', {}, { extra });
  const page = await app.api.views.research(M.resolve(app.sandbox.location.hash));
  assert.match(page, /id="tgame" class="select trend-game-select"[^>]*data-select="trendGame"/);
  assert.match(page, /<option value="">All upcoming · 2 games<\/option>/);
  assert.match(page, /<option value="NFL-3" selected>NE at DET ·/);
  assert.match(page, /Filters<span>1Q · NE at DET · Season · Milestones · All stats/);
  assert.match(page, /New England Quarterback/);
  assert.doesNotMatch(page, /Fixture Quarterback/);
  assert.match(page, /1 of 1 trend/);
});

test('an empty official rail stays honest and never promotes a research lean onto the card', async () => {
  const closest = lineRow('Closest Look', { athleteId: '88', player: 'Closest Look', stat: 'recYds', marketType: null,
    title: 'Closest Look over 42.5 receiving yards', line: 42.5 }, { view: 'lean', tier: 'lean', chance: 0.56, needs: 0.524, edge: 3.6 });
  const files = linesFor([closest]);
  const emptyToday = { ...TODAY, picks: [yesterday, ...rungs] };
  const { api } = loadApp('#today', {}, { today: emptyToday, hero: { ...HERO, bets: [] }, extra: files });
  await api.views.today({ view: 'today' });
  await settle();
  const page = await api.views.today({ view: 'today' });
  assert.match(page, /<h1>Today’s card<\/h1><p class="today-summary">Nothing cleared my bar today\.<\/p>/);
  assert.match(page, /No official pick[\s\S]*Nothing forced\./);
  assert.doesNotMatch(page, /What I like most|Strongest current lean|Closest Look over 42\.5/, 'research leans stay on the Players pages');
});

test('pass-tier adjusted value never becomes What I like most', async () => {
  const crossed = lineRow('Crossed Alternate', { athleteId: '90', player: 'Crossed Alternate', stat: 'rec', marketType: null,
    title: 'Crossed Alternate over 4.5 receptions', direction: 'over', line: 4.5 },
    { view: 'pass', tier: 'pass', chance: 0.49, chanceDisplay: null, raw: 0.392, projection: 3.9, needs: 0.408, edge: 8.2 });
  const files = linesFor([crossed]);
  const emptyToday = { ...TODAY, picks: [yesterday, ...rungs] };
  const { api } = loadApp('#today', {}, { today: emptyToday, hero: { ...HERO, bets: [] }, extra: files });
  await api.views.today({ view: 'today' });
  await settle();
  const page = await api.views.today({ view: 'today' });
  assert.doesNotMatch(page, /What I like most|Crossed Alternate over 4\.5 receptions|positive value by 8\.2/);
  assert.match(page, /Nothing cleared my bar today\./);
});


test('Today\'s games show live scores, then finals, with the free scoreboard refresh stamp and no projected score', async () => {
  const page = await loadApp('#record').api.views.today({ view: 'today' });
  const sec = page.slice(page.indexOf('kt-games"'), page.indexOf('class="kt-sec kt-left"'));
  assert.match(sec, /<h2 class="kt-head" id="games-h">Today’s games<\/h2>/);
  assert.match(sec, /class="today-game-row[^"]*" href="#game\/CFB-2"/, 'every covered game is visible');
  assert.match(sec, /class="today-game-row[^"]*" href="#game\/NFL-1"/);
  assert.doesNotMatch(sec, /live-stamp/, 'nothing is live yet, so there is no score to date');
  const live = { ...GAMES[0], state: 'in', status: '2nd 4:12', v2: { away: 23.1, home: 20.4, total: 43.5 }, away: { ...GAMES[0].away, score: 7 }, home: { ...GAMES[0].home, score: 3 } };
  const over = { ...live, id: 'NFL-3', state: 'post', completed: true, status: 'Final' };
  const page2 = await loadApp('#record', {}, { today: { ...TODAY, games: [over, GAMES[1], live] } }).api.views.today({ view: 'today' });
  const list = page2.slice(page2.indexOf('kt-games"'));
  assert.match(list, /class="small muted live-stamp" role="status"/);
  assert.match(list, /class="today-game-row is-live" href="#game\/NFL-1"[\s\S]*?2nd 4:12<\/small><b class="num">7–3<\/b>/, 'a live game keeps its clock and score');
  assert.match(list, /<small>Final<\/small><b class="num">7–3<\/b>/);
  assert.ok(list.indexOf('#game/NFL-1') < list.indexOf('#game/NFL-3'), 'live first, finals last');
  assert.doesNotMatch(list, /23–20|23\.1|43\.5|Kook’n had/, 'the score is the score');
  const nflOnly = await loadApp('#record', {}, { today: { ...TODAY, games: [live] } }).api.views.today({ view: 'today' });
  assert.equal((nflOnly.match(/kt-games"/g) || []).length, 1, 'one games section');
  assert.doesNotMatch(nflOnly, /kt-nfl-now/, 'no separate spotlight repeats a game');
});

test('a ticket that mixes NBA and football names both sports and gives each leg its own team art', async () => {
  const mixed = { ...total, id: 'NBA-2026-mixed', league: 'NBA', gameId: undefined, teams: undefined, matchup: '', posted: true, kind: 'parlays', parlayType: 'longshot', parlayStyle: 'stored-fun', odds: 304, riskUnits: 0.25, displayTitle: 'Parlay',
    legs: [{ gameId: 'NBA-1', athleteId: '5142718', team: '27', title: 'AJ Dybantsa over 14.5 points' }, { gameId: 'NFL-2', team: '14', title: 'LAR +5.5' }] };
  const ticket = cardFor(await loadApp('#record', {}, { today: { ...TODAY, picks: [...TODAY.picks, mixed] } }).api.views.today({ view: 'today' }), mixed.id);
  assert.match(ticket, /<h2>2-leg ticket<\/h2><small>NBA \+ NFL<\/small>/);
  assert.match(ticket, /headshots\/nba\/players\/full\/5142718\.png[\s\S]*teamlogos\/nfl\/500\/14\.png/, 'the Rams keep the NFL logo on an NBA ticket');
  assert.doesNotMatch(ticket, /teamlogos\/nba\/500\/14/);
});

test('posted fun parlays lead with the active card and withdrawals stay in their own section', async () => {
  const fun = { ...total, id: 'CFB-2026-W6-fun-longshot', posted: true, kind: 'parlays', parlayType: 'longshot', legs: ['Leg A over 40.5', 'Leg B over 3.5'], odds: 450, riskUnits: 0.25, displayTitle: 'Longshot' };
  const gone = { ...total, id: 'CFB-2026-W6-pulled', posted: true, displayTitle: 'Pulled Team at Other under 50.5', status: 'withdrawn', entryNote: 'Pulled over news before its post went out.' };
  const todayOff = { ...total, id: 'CFB-today-off-fd', displayTitle: 'Moved Line Today under 56.5', status: 'expired',
    entryNote: 'Closed to new entries at 11:45 AM ET: total moved 3 against, from 56.5 to 53.5.' };
  const page = await loadApp('#record', {}, { today: { ...TODAY, picks: [...TODAY.picks, fun, gone, todayOff] } }).api.views.today({ view: 'today' });
  const ticket = cardFor(page, fun.id);
  assert.match(ticket, /<b>Fun ticket<\/b>[\s\S]*<h2>2-leg ticket<\/h2>[\s\S]*<b class="num">\+450<\/b><small>DraftKings · 0\.25u<\/small>/, 'a fun ticket says what it is and keeps its own stake');
  assert.match(ticket, /<ul class="pk-legs"><li><span>Leg A<\/span><b>OVER 40\.5<\/b><\/li><li><span>Leg B<\/span><b>OVER 3\.5<\/b><\/li><\/ul>/);
  assert.deepEqual(cards(page).map(idOf), [prop.id, total.id, fun.id], 'straights first, then the parlay; nothing pulled or moved');
  assert.match(page, /<p class="today-summary">Two straights and one parlay\.<\/p>/);
  assert.match(page, /<h2 class="kt-head" id="pulled-h">Pulled before kickoff · 1<\/h2>[\s\S]*Pulled Team at Other/);
  const at = s => page.indexOf(s);
  assert.ok(at(`#pick/${fun.id}`) < at('kt-games"') && at('kt-games"') < at('kt-pulled"') && at('kt-pulled"') < at('kt-off-card"'));
  const plain = await loadApp('#record').api.views.today({ view: 'today' });
  assert.ok(!plain.includes('pk-legs') && !plain.includes('kt-pulled"'));
});

test('an owner community ticket is unmistakably personal and separate from best bets', async () => {
  const personal = { ...total, id: 'community:personal-ticket:sea-den', community: true, personalTicket: true,
    kind: 'parlays', parlayType: 'community', riskUnits: 0.25, odds: 9023, book: 'FanDuel',
    displayTitle: '7-leg boosted Fun Lotto', legs: ['Seattle -2.5', 'AJ Barner anytime touchdown'] };
  const page = await loadApp('#record', {}, { today: { ...TODAY, picks: [...TODAY.picks, personal] } }).api.views.today({ view: 'today' });
  assert.match(page, /Personal fun ticket/);
  assert.doesNotMatch(page, /Personal Fun Lotto · 0\.25u/);
  assert.match(page, /My card · tracked separately from Best Bets/);
  assert.doesNotMatch(page.slice(page.indexOf('Personal fun ticket')), /Hot Plate \(POTD\)/);
});

test('a posted same-game ticket hangs with the night\'s other tickets, with its legs and its DraftKings button', async () => {
  const leg = (player, athleteId, title) => ({ gameId: 'NFL-1', player, athleteId, title, line: 49.5, direction: 'over' });
  const six = { ...total, id: 'community:personal-ticket:tnf', league: 'NFL', gameId: null, community: true, posted: true, personalTicket: true, lane: 'personal',
    kind: 'parlays', parlayType: 'community', riskUnits: 0.25, odds: 321, book: 'DraftKings', card: 'img/tickets/tnf.png', displayTitle: 'Chiefs at Rams · six alts',
    legs: [leg('Blake Corum', '4429096', 'Blake Corum 50+ rushing yards'), leg('Rashee Rice', '4428331', 'Rashee Rice 3+ receptions')] };
  const url = 'https://sportsbook.draftkings.com/?outcomes=0QA1%23A_13L1Q11Q20+0QA2%23B_13L1Q12Q20';
  const page = await loadApp('#record', {}, { today: { ...TODAY, picks: [...TODAY.picks, six], slips: { [six.id]: url } } }).api.views.today({ view: 'today' });
  const card = page.slice(page.indexOf('<h2>2-leg ticket</h2><small>Chiefs at Rams · six alts</small>'));
  assert.ok(card.length < page.length, 'it is a full card, not a line at the bottom');
  assert.match(card, /<b class="num">\+321<\/b><small>DraftKings · 0\.25u<\/small>[\s\S]*Blake Corum[\s\S]*Rashee Rice[\s\S]*Open in DraftKings[\s\S]*See the ticket/);
  assert.doesNotMatch(page, /Personal fun ticket/, 'and it is not listed a second time');
  assert.match(page, /one parlay/i);
});


test('Today results keep personal losses and cash-outs separate from Best Bet units', async () => {
  const official = {...yesterday, result:'loss', units:-1};
  const personal = {...yesterday, id:'personal-loss', community:true, lane:'personal', result:'loss', units:null, accountingUnknown:true};
  const cashout = {...personal, id:'personal-cashout', result:'push', cashout:true, units:0, accountingUnknown:false};
  const page = await loadApp('#record', {}, {today:{...TODAY,picks:[official,personal,cashout]}}).api.views.today({view:'today'});
  assert.match(page, /Friday results/);
  const left = resultsOf(page);
  assert.match(left, /<small>Best Bets<\/small><b class="num">0–1<\/b><span class="red">−1\.00u<\/span>/);
  assert.match(left, /<small>My Card<\/small><b class="num">0–1<\/b><span class="">some returns unconfirmed · 1 cashed out<\/span>/, 'an unknown return is never counted as a number');
  assert.match(left, /<span class="sr">Cashed out: <\/span>[\s\S]*My card[^<]* · Cashed out · /, 'a cash-out is called a cash-out, never a push');
  assert.doesNotMatch(left, /<span class="sr">Push/);
  assert.doesNotMatch(page, /Friday went 0-2-1|All posted plays · Best Bets/);
});

test('Today pulled strip shares public delivery eligibility with Record', async () => {
  const withdrawn = { ...total, id: 'CFB-2026-W6-never-posted', status: 'withdrawn',
    displayTitle: 'Never Released under 50.5', entryNote: 'Pulled before posting: hard news.' };
  assert.equal(C.countsPublic(withdrawn), false);
  const hidden = await loadApp('#record', {}, { today: { ...TODAY, picks: [withdrawn] } }).api.views.today({ view: 'today' });
  assert.doesNotMatch(hidden, /kt-pulled"|Never Released|each still counts/);
  for (const delivery of [{ posted: true }, { delivery: { discordAt: '2026-10-10T13:00:00Z' } },
    { delivery: { xAt: '2026-10-10T13:15:00Z' } }]) {
    const released = { ...withdrawn, ...delivery, displayTitle: 'Released then pulled under 50.5' };
    assert.equal(C.countsPublic(released), true);
    const shown = await loadApp('#record', {}, { today: { ...TODAY, picks: [released] } }).api.views.today({ view: 'today' });
    assert.match(shown, /Pulled before kickoff · 1/);
    assert.match(shown, /Released then pulled/);
    assert.match(shown, /each still counts/);
  }
});


test('withdrawn settled play shows its withdrawal on receipt, slip and detail without erasing loss', async () => {
  const pick={...prop,id:'removed',result:'loss',units:-0.5,riskUnits:0.5,
    delivery:{discordAt:'2026-10-10T13:00:00Z',xAt:'2026-10-10T13:15:00Z'},
    entryNote:'Off the card: we withdrew this recommendation after review. Our model favors Missouri State.'};
  const before=structuredClone(pick);
  const {api}=loadApp('#record',{}, {today:{...TODAY,picks:[pick]}});
  const ctx=api.moreContext();
  assert.match(ctx.receipt(pick,new Map()),/Recommendation withdrawn before kickoff/);
  assert.match(ctx.slip(pick),/Recommendation withdrawn before kickoff/);
  assert.match(ctx.receipt(pick,new Map()),/Miss/);
  const page=await api.views.pick({id:pick.id});
  assert.match(page,/Recommendation withdrawn/);
  assert.match(page,/Our model favors Missouri State/);
  assert.ok(page.indexOf('Recommendation withdrawn.')<page.indexOf('class="kt-page"'));
  assert.match(page,/Discord sent.*X sent/);
  assert.doesNotMatch(page,/No delivery evidence recorded/);
  assert.equal(C.unitsFor(pick),-0.5);
  assert.deepEqual(pick,before);
  assert.doesNotMatch(ctx.receipt({...pick,entryNote:'Off the card: price moved.'},new Map()),/Recommendation withdrawn/);
});

 test('Today leaves older Sam Houston results on Record instead of recycling them', async () => {
  const old = { ...yesterday, id: 'old-shsu', displayTitle: 'Sam Houston moneyline', kickoff: '2026-10-07T23:00:00Z', result: 'loss', posted: true };
  const page = await loadApp('#record', {}, { today: { ...TODAY, picks: [prop, old], lastSlate: { ALL: { day: '2026-10-07' } } } }).api.views.today({ view: 'today' });
  assert.doesNotMatch(page, /Sam Houston|Wednesday results|results below|id="left-h"/);
 });

test('the card runs Chef\'s Pick, straights, Daily Double, parlays, then the Climb, each posted play once (owner, Nov 30)', async () => {
  const chef = { ...prop, dailyChefDay: '2026-10-10', riskUnits: 2, featured: false, kickoff: '2026-10-10T23:30:00Z' };
  const openClimb = { ...rung('open-climb', 3, 2, null, { stake: 94, payout: 157 }, prop.kickoff), posted: true };
  const double = { id: 'live-double', title: 'Daily Double', league: 'NBA', kind: 'parlays', parlayType: 'longshot',
    parlayStyle: 'daily-double', kickoff: prop.kickoff, book: 'DraftKings', odds: 106, riskUnits: 0.25,
    legs: ['Player A over 9.5 points', 'Player B over 11.5 points'], posted: true };
  const lotto = { ...double, id: 'live-lotto', parlayStyle: 'lotto', odds: 1140, title: 'Tonight’s lotto' };
  const unposted = { ...lotto, id: 'unposted-lotto', posted: false };
  const { api } = loadApp('#today', {}, { today: { ...TODAY, picks: [openClimb, lotto, double, { ...total, posted: true }, chef, ...rungs, unposted] } });
  const page = await api.views.today({ view: 'today' });
  assert.deepEqual(cards(page).map(card => [idOf(card), card.match(/<p class="pk-top"><b>([^<]+)/)[1]]), [[chef.id, 'Chef&#39;s Pick · 2u'], [total.id, 'Best bet'],
    [double.id, 'Daily Double'], [lotto.id, 'Lotto Parlay'], [openClimb.id, '80/20 Climb #2']], 'each card says what it is; the chef\'s leads whatever its start time');
  assert.match(page, /<p class="today-summary">Two straights, a Daily Double, one parlay and a Climb step\.<\/p>/);
  assert.match(cardFor(page, chef.id), /^<article class="pk is-chef is-open"/);
  assert.match(cardFor(page, double.id), /<h2>2-leg ticket<\/h2>[\s\S]*<b class="num">\+106<\/b><small>DraftKings · 0\.25u<\/small>[\s\S]*<span>Player A<\/span><b>OVER 9\.5 POINTS<\/b>/);
  assert.match(cardFor(page, openClimb.id), /<h2>Step 3<\/h2>[\s\S]*<b class="num">−150<\/b><small>FanDuel · \$94<\/small>[\s\S]*\$94 → \$157 if it cashes\./, 'the Climb shows its real dollars, never units');
  assert.ok(page.indexOf(`#pick/${openClimb.id}`) < page.indexOf('kt-games"'));
  assert.doesNotMatch(page, /unposted-lotto/);
});

test('All-sports Today puts every published straight on the same card, and keeps a settled one with its result', async () => {
 const college={id:'cbb-today',league:'CBB',posted:true,displayTitle:'QUC +8.5',kickoff:prop.kickoff,marketType:'spread',direction:'away',line:8.5,odds:-112,book:'DraftKings',riskUnits:1};
 const nba={id:'nba-today',league:'NBA',kickoff:'2026-10-10T13:00:00Z',displayTitle:'Example Guard over 5.5 assists',player:'Example Guard',athleteId:'77',market:'ast',marketType:'prop',direction:'over',line:5.5,
  odds:-120,book:'FanDuel',riskUnits:1,posted:true,result:'win',units:0.83,resultDetail:'8 assists · cleared by 2.5'};
 const withLink={...prop,betslip:{status:'ready',book:'FanDuel',legsMatched:1,legsRequested:1,url:'https://sportsbook.fanduel.com/navigation/fixture'}};
 const app=loadApp('#record',{}, {today:{...TODAY,historyFile:'record.json',picks:[withLink]},extra:{
  'data/app/nba.json':{games:[],trial:{plays:[nba]}},
  'data/app/record.json':{picks:[withLink],nbaPicks:[nba],cbbPicks:[college,{...college,id:'cbb-tomorrow',kickoff:laterOpen.kickoff}]}}});
 app.sandbox.KRGames=()=>({nbaGameRows:()=>[]});
 await app.api.views.today({view:'today'});await settle();
 const page=await app.api.views.today({view:'today'});
 assert.deepEqual(cards(page).map(idOf),[withLink.id,college.id,nba.id],'football, college hoops and the NBA, each once');
 assert.match(page,/<p class="today-summary">Two straights\.<\/p>/,'the count is what can still be played');
 assert.match(cardFor(page,withLink.id),/href="https:\/\/sportsbook\.fanduel\.com\/navigation\/fixture"[^>]*><strong>Open exact line in FanDuel/);
 assert.match(cardFor(page,college.id),/<strong class="num">QUC \+8\.5<\/strong>[\s\S]*<b class="num">−112<\/b><small>DraftKings · 1u<\/small>/);
 const settled=page.slice(page.indexOf('id="done-h"'),page.indexOf('kt-games"'));
 assert.match(settled,/Already settled today<\/h2>[\s\S]*<h2>Example Guard<\/h2><strong class="num">OVER 5\.5 <em>assists<\/em><\/strong>[\s\S]*<b class="num">−120<\/b>[\s\S]*8 assists · cleared by 2\.5\.[\s\S]*HIT<\/span>/);
 assert.ok(page.indexOf('id="today-card"')<page.indexOf('id="done-h"'));
 assert.doesNotMatch(page,/cbb-tomorrow|Later Open/);
});

test('a morning research hold stays off Today; only posted plays reach the card', async () => {
  const morningBrief = {
    day: '2026-10-10', league: 'NFL', title: 'Fixture Receiver over 49.5 receiving yards',
    odds: -110, book: 'FanDuel', observedAt: '2026-10-10T13:50:00Z', capturedAt: '2026-10-10T13:55:00Z',
    kickoff: '2026-10-10T20:00:00Z', missing: 'Player availability still needs verification.',
    text: 'Morning lean · not a Best Bet\nFixture Receiver over 49.5 receiving yards (-110, FanDuel)'
  };
  const page = await loadApp('#today', {}, { today: { ...TODAY, picks: [], morningBrief } }).api.views.today({ view: 'today' });
  assert.doesNotMatch(page, /What I’m Watching|Research watch|Fixture Receiver over 49\.5|Morning lean/);
  assert.match(page, /No official pick/);
});


test('play details expose the verified original X post and a shareable play link', async () => {
  for (const originalX of ['https://x.com/keenkooks/status/2121249607384736117', 'https://example.com/status/2121249607384736117', undefined]) {
    const pick = {...prop, delivery: {originalX}};
    const {api} = loadApp('#record', {}, {today: {...TODAY, picks: [pick]}});
    const page = await api.views.pick({id: pick.id});
    assert.match(page, /href="p\/NFL-2026-W5-fixture-rec-fd\.html" data-copy-link>Share pick/);
    assert.equal(page.includes('Original pick on X'), Boolean(originalX?.startsWith('https://x.com/')));
  }
  const pick = {...prop, id:'NFL-share-example', posted:false};
  const {api} = loadApp('#record', {}, {today:{...TODAY,picks:[pick]}});
  assert.match(await api.views.pick({id:pick.id}), /href="#pick\/NFL-share-example" data-copy-link>Share pick/);
});

test('play footer retains unknown historical stakes without changing accounting', async () => {
  for (const extra of [{accountingUnknown:true}, {historicalImport:true},
    {historicalImport:true,riskUnits:null}, {historicalImport:true,riskUnits:0}]) {
    const pick={...prop,...extra};
    delete pick.riskUnits;
    if ('riskUnits' in extra) pick.riskUnits=extra.riskUnits;
    const before=JSON.stringify(pick);
    const {api}=loadApp('#record',{}, {today:{...TODAY,picks:[pick]}});
    const page=await api.views.pick({id:pick.id});
    assert.match(page,/original stake is unknown; historical unit assumptions are labeled separately/);
    assert.doesNotMatch(page,/Graded at the posted 1u stake/);
    assert.equal(JSON.stringify(pick),before);
  }
  const assumed={...prop,historicalImport:true,priceAssumed:true};
  const prior=loadApp('#record',{}, {today:{...TODAY,picks:[assumed]}});
  assert.match(await prior.api.views.pick({id:assumed.id}),/Graded at one unit at an assumed/);
  const pick={...prop,historicalImport:true,riskUnits:.5};
  const {api}=loadApp('#record',{}, {today:{...TODAY,picks:[pick]}});
  assert.match(await api.views.pick({id:pick.id}),/Graded at the posted 0.5u stake/);
});

/* ---------- Dec 3: the card shows the bet, the price, the reason and what he has done; never our formula ---------- */
const reviewed = { ...prop, id: 'NFL-2026-W5-reviewed-rec-dk', reviewed: true, projection: 36.4, book: 'DraftKings', odds: 129, riskUnits: 1, cutoffOdds: 110,
  lane: 'best_bet', selectionPolicy: '2026-10-19-1u-2u', featured: false, modelLean: false,
  probabilityAtPublication: { chance: 0.489, breakEven: 0.437, edgePoints: 5.2, calibrated: true },
  ticketWhy: 'The Hosts <keep> losing tight ends: 5 of the last 6 caught at least 5 on them.', ticketBut: 'HOM plays slow & long.',
  why: 'He has 7 targets in each of his last 2.', risk: 'A blowout ends his night early.',
  case: ['Lead tight ends caught 7, 6 and 5 in their last 3 games.', 'He caught 5 or more in 3 of the 5 games with 7 targets.'] };
const reviewedHero = { ...HERO, bets: [{ ...reviewed, teams: HERO.bets[0].teams }] };

test('a play chosen on its reasons never sits beside our projection, chance or edge: Today, the first paint and its own page', async () => {
  const { api } = loadApp('#record', {}, { hero: reviewedHero, today: { ...TODAY, picks: [reviewed, ...rungs] } });
  const today = cardFor(await api.views.today({ view: 'today' }), reviewed.id), first = cardFor(api.firstPaint(reviewedHero), reviewed.id);
  const page = await api.views.pick({ id: reviewed.id });
  for (const [where, html] of [['Today', today], ['first paint', first], ['play page', page]]) {
    assert.doesNotMatch(html, /36\.4|13\.1|48\.9%|43\.7%|5\.2 pts|\+5\.2|\+104/, `${where}: no number of ours`);
    assert.doesNotMatch(html, /it at<b|Our model|My price|Projection at posting|Price matching our chance|estimated chance|to break even/, `${where}: none of its labels`);
    assert.match(html, /The Hosts &lt;keep&gt; losing tight ends: 5 of the last 6 caught at least 5 on them\./, `${where}: the written reason, escaped`);
    assert.match(html, /\+129/, `${where}: the posted price`);
    assert.match(html, /Over 49\.5 in 3 of 5 this season/, `${where}: what he has done`);
  }
  assert.match(today, /<b>Best Bet · 1u<\/b>/);
  assert.match(today, /<summary>2 more reasons<\/summary><ul><li>Lead tight ends caught 7, 6 and 5 in their last 3 games\.<\/li><li>He caught 5 or more/);
  assert.match(page, /<span class="kt-tag">BUT<\/span><span>HOM plays slow &amp; long\.<\/span>/, 'the play page keeps the case against');
  assert.match(page, /What could beat it<\/h3><p>A blowout ends his night early\.<\/p>/);
  assert.match(page, /Graded at the posted 1u stake/);
  const formula = await loadApp('#record', {}, { today: { ...TODAY, picks: [{ ...reviewed, reviewed: undefined }, ...rungs] } }).api.views.pick({ id: reviewed.id });
  assert.match(formula, /I have it at<b class="num">36\.4<\/b>/, 'an older formula play keeps the number it was posted with');
});

test('a reviewed side or total shows its reason and none of our numbers; the game card on a play page is the book\'s line only', async () => {
  const pick = { ...total, id: 'CFB-reviewed-total', reviewed: true, projection: 61.2, posted: true, reason: 'Both defenses lost their top corner.' };
  const games = [GAMES[0], { ...GAMES[1], v2: { away: 33.7, home: 27.5, total: 61.2, margin: -6.2, winProb: 0.31 }, market: { spread: -3.5, total: 51.5, overOdds: -105, underOdds: -115 } }];
  const { api } = loadApp('#record', {}, { today: { ...TODAY, games, picks: [pick] } });
  const page = await api.views.pick({ id: pick.id });
  assert.match(page, /Both defenses lost their top corner\./);
  assert.doesNotMatch(page, /61\.2|33\.7|27\.5|it at<b|Our model/);
  const older = await loadApp('#record', {}, { today: { ...TODAY, games, picks: [{ ...pick, reviewed: undefined }] } }).api.views.pick({ id: pick.id });
  const game = older.slice(older.indexOf('<h2>The game</h2>'), older.indexOf('Where it stands'));
  assert.match(game, /<h2>The game<\/h2>[\s\S]*>\+3\.5<[\s\S]*>O 51\.5<[\s\S]*>−3\.5<[\s\S]*>U 51\.5</);
  assert.doesNotMatch(game, /33\.7|27\.5|61\.2|31%|69%/, 'our score and chance left the game card');
});

test('the DraftKings button needs our own https DraftKings link; every other play offers Copy posted bet', async () => {
  const url = 'https://sportsbook.draftkings.com/event/34118094?outcomes=0QA1%231_13L8&x=1';
  const fanduel = { ...prop, id: 'NFL-fd-play', book: 'FanDuel' };
  const render = async (pick, slips, slipWorse) => { const { api } = loadApp('#record', {}, { today: { ...TODAY, picks: [pick, ...rungs], ...(slips ? { slips } : {}), slipWorse } });
    const today = await api.views.today({ view: 'today' }); return { card: cards(today)[0] || '', today, page: await api.views.pick({ id: pick.id }) }; };
  const linked = await render(reviewed, { [reviewed.id]: url });
  for (const html of [linked.card, linked.page]) {
    assert.ok(html.includes(`<a class="betslip-action compact" href="${url.replace('&', '&amp;')}" target="_blank" rel="noopener noreferrer"><strong>Open in DraftKings</strong>`));
    assert.doesNotMatch(html, /data-copy-bet/, 'one action, not two');
  }
  const same = await render(fanduel, { [fanduel.id]: url });
  assert.match(same.card, /<strong>Same line at DraftKings<\/strong>/, 'a FanDuel play never pretends its price is DraftKings\'s');
  assert.match(same.card, /<b class="num">−110<\/b><small>FanDuel · 1u<\/small>/);
  assert.doesNotMatch(same.card + same.page, /better price/);
  const better = await render(fanduel, { [fanduel.id]: url }, { [fanduel.id]: true, [reviewed.id]: true });
  for (const html of [better.card, better.page]) assert.match(html, /FanDuel has the better price, −110\./);
  assert.doesNotMatch((await render(reviewed, { [reviewed.id]: url }, { [reviewed.id]: true })).card, /better price/, 'a DraftKings play opens at its own book');
  for (const slips of [undefined, {}, { 'another-play': url }, { [reviewed.id]: url.replace('https', 'http') }, { [reviewed.id]: 'https://sportsbook.draftkings.com.example.com/event/1' },
    { [reviewed.id]: 'javascript:alert(1)' }, { [reviewed.id]: null }]) {
    const { card, page } = await render(reviewed, slips);
    for (const html of [card, page]) {
      assert.doesNotMatch(html, /betslip-action|sportsbook\.draftkings|javascript:/, JSON.stringify(slips));
      assert.match(html, /<button type="button" class="btn small" data-copy-bet="Fixture Receiver OVER 49\.5 receiving yards · \+129 at DraftKings"[^>]*>Copy posted bet<\/button>/);
    }
  }
  for (const [word, extra] of [['started', { kickoff: '2026-10-10T13:30:00Z' }], ['settled', { result: 'win', units: 1.29 }], ['line moved', { entryNote: 'Off the card: line moved.' }],
    ['pulled', { entryNote: 'Pulled over news before its post went out.' }], ['withdrawn', { status: 'withdrawn' }], ['removed', { entryNote: 'Off the card: we withdrew this recommendation after review.' }]]) {
    const { today, page } = await render({ ...reviewed, ...extra }, { [reviewed.id]: url });
    assert.doesNotMatch(today + page, /sportsbook\.draftkings/, `${word}: no link to a bet nobody should place`);
  }
});

test('the recent-games strip prints each stored value, the line and the count in words, never colour alone', async () => {
  const under = { ...prop, id: 'NBA-giddey', league: 'NBA', gameId: 'NBA-9', market: 'pts', marketType: 'prop', direction: 'under', line: 13.5, odds: -112, reviewed: true, hitStrip: undefined,
    displayTitle: 'Example Guard UNDER 13.5 points', player: 'Example Guard', matchup: 'Cavaliers at Bulls' };
  const render = async (pick, strips) => cardFor(await loadApp('#record', {}, { today: { ...TODAY, picks: [pick], strips } }).api.views.today({ view: 'today' }), pick.id);
  const card = await render(under, { [under.id]: { v: [2, 23, 4, 12, 6], season: [15, 19] } });
  assert.deepEqual([...card.matchAll(/<b class="v (\w+)">([^<]+)<\/b>/g)].map(m => [m[2], m[1]]), [['2', 'hit'], ['23', 'miss'], ['4', 'hit'], ['12', 'hit'], ['6', 'hit']], 'oldest first; an under hits below the line');
  assert.match(card, /<figure class="kt-strip" role="img" aria-label="This season: 2, 23, 4, 12, 6 against the 13\.5 line\. Under 13\.5 in 15 of 19 this season\.">/);
  assert.match(card, /<div class="line"[^>]*><span>13\.5<\/span><\/div>/, 'the line is labelled');
  assert.match(card, /<figcaption><b>Under 13\.5 in 15 of 19 this season<\/b><\/figcaption>/, 'the misses stay in the count');
  assert.match(css, /\.kt-bars \.bar\.miss[^{]*\{ background: repeating-linear-gradient/, 'a miss is hatched as well as red');
  assert.doesNotMatch(await render(under, {}), /kt-strip/, 'no stored games, no strip');
  assert.doesNotMatch(await render(under, { [under.id]: { v: [], season: [0, 0] } }), /kt-strip/);
  const football = await render(prop, { [prop.id]: { v: [1], season: [0, 1] } });
  assert.match(football, /78[\s\S]*94[\s\S]*Over 49\.5 in 3 of 5 this season<\/b>5 of his last 10<\/figcaption>/, 'football keeps the strip saved with the play');
});

test('the record strip counts straights only and reads last night, since Nov 29 and the season from the data', async () => {
  const last = { ALL: { day: '2026-10-09', kickoff: '2026-10-09T23:00:00Z', wins: 4, losses: 3, pushes: 0, units: 0.86, straights: { wins: 2, losses: 3, pushes: 0, units: -0.17 } } };
  const strip = page => (page.match(/<a class="rec-strip"[\s\S]*?<\/a>/) || [''])[0];
  const render = async over => strip(await loadApp('#record', {}, { today: { ...TODAY, ...over } }).api.views.today({ view: 'today' }));
  const season = { ALL: { wins: 109, losses: 113, pushes: 1, units: -6.13 } };
  const shown = await render({ lastSlate: last, season });
  assert.match(shown, /^<a class="rec-strip" href="#record" aria-label="Our straights: see every result">/);
  assert.deepEqual([...shown.matchAll(/<span><small>([^<]+)<\/small><b class="num">([^<]+)<\/b><i class="(\w*)">([^<]*)<\/i><\/span>/g)].map(m => m.slice(1)),
    [['Last night', '2–3', 'red', '−0.17u'], ['Since Nov 29', '17–6', 'green', '+11.19u'], ['Season', '109–113–1', 'red', '−6.13u']], 'the 4–3 with tickets in it is not our straight record');
  assert.match(await render({ lastSlate: { ALL: { ...last.ALL, day: '2026-10-07' } }, season }), /<small>Oct 7<\/small><b class="num">2–3/, 'an older day is named, not called last night');
  const early = await render({ since: { ALL: { wins: 0, losses: 0, pushes: 0, units: null } }, lastSlate: { ALL: { ...last.ALL, straights: undefined } }, season });
  assert.doesNotMatch(early, /Last night|Since Nov 29|4–3/, 'nothing graded, no tile; never the mixed count');
  assert.match(early, /Season/);
  assert.equal(await render({ since: {}, lastSlate: {}, season: {} }), '');
});

test('NBA and college hoops Today use the same cards and games list as football', async () => {
  const games = fs.readFileSync('site/app-games.js', 'utf8'), at = '2026-10-10T13:40:00Z';
  for (const league of ['NBA', 'CBB']) {
    const team = (id, abbreviation, shortName) => ({ id, abbreviation, shortName });
    const game = { id: `${league}-9`, providerId: '9', kickoff: '2026-10-10T23:00:00Z', status: 'scheduled', teams: { away: team('1', 'AAA', 'Aces'), home: team('2', 'BBB', 'Bears') },
      projection: { away: 71.3, home: 88.8, total: 160.1 }, spreadQuote: { book: 'DraftKings', homeLine: -4.5, home: -110, away: -110, retrievedAt: at },
      totalQuote: { book: 'DraftKings', line: 151.5, over: -110, under: -110, retrievedAt: at } };
    const other = { ...game, id: `${league}-10`, kickoff: '2026-10-11T23:00:00Z', teams: { away: team('3', 'CCC', 'Comets'), home: team('4', 'DDD', 'Ducks') } };
    const pick = { ...reviewed, id: `${league}-play`, league, gameId: game.id, market: 'pts', marketType: 'prop', direction: 'under', line: 13.5, odds: -112, kickoff: game.kickoff, expiresAt: null,
      cutoffOdds: null, player: 'Example Guard', displayTitle: 'Example Guard UNDER 13.5 points', matchup: 'Aces at Bears', hitStrip: undefined, projection: 18.4 };
    const { api, view, sandbox } = loadApp(`#today?sport=${league}`, {}, { today: { ...TODAY, picks: [prop, total, pick, ...rungs], strips: { [pick.id]: { v: [2, 23, 4], season: [2, 3] } } },
      extra: { [`data/app/${league.toLowerCase()}.json`]: { games: [other, game] } } });
    vm.runInNewContext(games, sandbox, { filename: 'site/app-games.js' });
    api.render();
    await settle();
    const page = view.innerHTML;
    assert.match(page, /<h1>Today’s card<\/h1><p class="today-summary">One straight\.<\/p>/, league);
    assert.ok(page.includes(`only · <a href="#today?sport=ALL">See all sports ›</a>`), league);
    assert.deepEqual(cards(page).map(idOf), [pick.id], 'football plays stay on their own page');
    assert.match(cards(page)[0], /<b>Best Bet · 1u<\/b>[\s\S]*<h2>Example Guard<\/h2><strong class="num">UNDER 13\.5 <em>points<\/em><\/strong><small>Aces at Bears<\/small>[\s\S]*class="pk-why"[\s\S]*Under 13\.5 in 2 of 3 this season[\s\S]*Full breakdown/);
    const list = page.slice(page.indexOf('kt-games"'));
    assert.match(list, /id="games-h">Today’s games<\/h2>[\s\S]*<span>1 game<\/span>/);
    assert.match(list, new RegExp(`class="today-game-row" href="#game/${league}-9"[\\s\\S]*Aces[\\s\\S]*Bears[\\s\\S]*<b class="num">BBB −4\\.5</b><span class="num">O/U 151\\.5</span>`));
    assert.doesNotMatch(page, /Comets|href="#game\/(?:NFL|CFB)-/, 'only this sport, only today');
    assert.doesNotMatch(page, /71\.3|88\.8|160\.1|18\.4|paper trial|not official picks/, 'no projection and no old trial page');
    assert.doesNotMatch(page, /35–35/, 'the all-sports record is not passed off as this sport\'s');
  }
});
