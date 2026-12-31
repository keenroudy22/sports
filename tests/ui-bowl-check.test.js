'use strict';
/* Bowl lineup check (owner, Dec 18): the board had FAU beating UConn 33-30 and UConn led 28-0 at half. A college
   postseason game shows no projected score, winner, chance or lean until a person has cleared both rosters. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const C = require('../site/core.js');
const L = require('../site/live.js');
const P = require('../site/personal.js');
const source = fs.readFileSync('site/app.js', 'utf8');
const gamesSource = fs.readFileSync('site/app-games.js', 'utf8');
const footballSource = fs.readFileSync('site/app-football-game.js', 'utf8');
const unesc = html => String(html).replace(/&#39;/g, "'");

const loadBrowserApi = () => {
  const sandbox = {
    module: { exports: {} }, exports: {}, KRCore: C, KRLive: L, KRPersonal: P,
    document: { querySelector: () => null },
    localStorage: { getItem: () => null, setItem: () => {} },
    console, URL, URLSearchParams, Intl, Date, Math, Map, Set, Promise,
    AbortController, TextEncoder, TextDecoder, setTimeout, clearTimeout, setInterval, clearInterval,
  };
  sandbox.globalThis = sandbox; sandbox.self = sandbox; sandbox.window = sandbox;
  vm.runInNewContext(source, sandbox, { filename: 'site/app.js' });
  vm.runInNewContext(gamesSource, sandbox, { filename: 'site/app-games.js' });
  vm.runInNewContext(footballSource, sandbox, { filename: 'site/app-football-game.js' });
  return { api: sandbox.module.exports, factory: ctx => ({ ...sandbox.KRGames(ctx), ...sandbox.KRFootballGame(ctx) }) };
};

const SOURCE = 'https://example.com/bowl-opt-outs';
const NOTE = 'FAU starting QB and two DL opted out';
const bowl = (check, extra = {}) => ({
  id: 'CFB-900', league: 'CFB', seasonType: 3, state: 'pre', completed: false,
  kickoff: new Date(Date.now() + 5 * 3600000).toISOString(),
  home: { id: '2226', abbr: 'FAU', name: 'Florida Atlantic', color: '#003366', score: null },
  away: { id: '41', abbr: 'CONN', name: 'UConn', color: '#0c2340', score: null },
  market: { spread: 2.5, total: 68.5, homeML: 110, awayML: -130, book: 'DraftKings', displayBook: 'DraftKings',
    retrievedAt: new Date(Date.now() - 600000).toISOString() },
  /* What a build before this change would have shipped; a held check must hide it even if it is present. */
  v2: { home: 33.1, away: 30.2, margin: 2.9, total: 63.3, winProb: 0.578, sparse: false, model: 'elo-total-v1' },
  ...(check === undefined ? {} : { bowlCheck: check }), ...extra,
});
const checks = {
  pending: { status: 'pending', held: true, note: 'server wording', sources: [], checkedAt: null },
  changed: { status: 'changed', held: true, note: NOTE, sources: [SOURCE], checkedAt: '2026-12-18T12:00:00Z' },
  adjusted: { status: 'changed', held: false, adjusted: true, adjustment: { homePoints: -7, totalPoints: -3 },
    note: 'FAU: QB opted out, two DL in the portal', sources: [SOURCE], checkedAt: '2026-12-18T12:00:00Z' },
  clear: { status: 'clear', held: false, note: 'No starters out for either team', sources: [SOURCE], checkedAt: '2026-12-18T12:00:00Z' },
};

const contextFor = (api, games, detail = {}) => {
  const ctx = api.moreContext();
  Object.assign(ctx.state, { league: 'CFB', games: { sort: 'bettable', all: false, q: '', day: null, status: 'all', upDay: 'all', nav: { window: 'all', close: false, conf: 'all' } }, watchlist: [], ticket: [] });
  const today = { games, picks: [], freshness: {}, health: [] };
  return api.gamesContext({
    get: async path => path === 'app/today.json' ? today
      : path === `app/games/${games[0].id}.json` ? { ...games[0], picks: [], teams: { home: { injuries: [], form: [] }, away: { injuries: [], form: [] } }, favoriteLines: [], modelReads: [], seasonTrends: [], props: { lines: {} }, ...detail }
      : (() => { throw new Error('no ' + path); })(),
    maybe: async () => null, teamDirectory: async () => ({ teams: {}, defense: { season: 2026, rows: {} } }), lineData: async () => ({ lines: [] }),
    withLive: list => ({ games: list, refreshed: null }), liveStamp: () => '', liveFor: () => null, allPicks: async () => [] });
};
const board = async g => { const { api, factory } = loadBrowserApi(); return unesc(await factory(contextFor(api, [g])).games({ tab: 'upcoming' })); };
const page = async g => { const { api, factory } = loadBrowserApi(); return unesc(await factory(contextFor(api, [g])).game({ id: g.id })); };
const card = html => (html.match(/<article class="gb-card[\s\S]*?<\/article>/) || [''])[0];

test('the check reads as three states; a postseason game with no check field counts as pending', () => {
  assert.equal(C.bowlCheckView({ league: 'CFB', seasonType: 2 }), null, 'regular season is untouched');
  assert.equal(C.bowlCheckView({ league: 'NFL', seasonType: 3 }), null, 'NFL is untouched');
  const legacy = C.bowlCheckView({ league: 'CFB', seasonType: 3 });
  assert.deepEqual([legacy.status, legacy.held, legacy.title], ['pending', true, 'Bowl lineup check pending']);
  const changed = C.bowlCheckView(bowl(checks.changed));
  assert.deepEqual([changed.status, changed.held, changed.title, changed.note, changed.source],
    ['changed', true, 'Lineup changed: projection on hold', NOTE, SOURCE]);
  const clear = C.bowlCheckView(bowl(checks.clear));
  assert.deepEqual([clear.held, clear.title], [false, 'Lineup checked']);
  assert.match(C.bowlCheckHtml(bowl(checks.pending)), /<b>Bowl lineup check pending<\/b> · No projected winner until both rosters are checked/);
  assert.doesNotMatch(C.bowlCheckHtml(bowl({ ...checks.changed, sources: ['javascript:alert(1)'] })), /href/, 'only https sources link');
});

test('board: pending shows no score, winner, win chance or lean', async () => {
  for (const check of [checks.pending, undefined]) {
    const html = card(await board(bowl(check)));
    assert.ok(html, 'the game keeps its card');
    assert.match(html, /Bowl lineup check pending/);
    assert.doesNotMatch(html, /PICK|Kook'n: |gb-meter|Kook'n \d|Kook'n FAU|Kook'n CONN|gb-lean|Upset alert|>33<|>30<|58%/);
    assert.match(html, /FAU \+2\.5|CONN -2\.5/, 'the book line still shows');
  }
});

test('board: changed shows the hold and its note; clear shows the projection with its note', async () => {
  const changed = card(await board(bowl(checks.changed)));
  assert.match(changed, /Lineup changed: projection on hold<\/b> · FAU starting QB and two DL opted out/);
  assert.match(changed, new RegExp(`href="${SOURCE}"`));
  assert.doesNotMatch(changed, /PICK|Kook'n: |gb-meter|gb-lean|Upset alert/);
  const clear = card(await board(bowl(checks.clear)));
  assert.match(clear, /Lineup checked<\/b> · No starters out for either team/);
  assert.match(clear, /class="gb-team pick"/, 'the projected winner shows once cleared');
  assert.match(clear, /Kook'n: <b>FAU 58%<\/b>/);
  const regular = card(await board(bowl(undefined, { seasonType: 2 })));
  assert.doesNotMatch(regular, /bowl-check/, 'regular season cards are unchanged');
  assert.match(regular, /Kook'n: <b>FAU 58%<\/b>/);
});

test('board and game page: a changed check with an adjustment shows the adjusted projection, labeled', async () => {
  /* The build sends the adjusted numbers in v2 (stored 33.1-30.2 moved FAU -7 on the margin, -3 on the total). */
  const g = bowl(checks.adjusted, { v2: { home: 28.6, away: 31.7, margin: -4.1, total: 60.3, winProb: 0.389, sparse: false, adjusted: true } });
  const view = C.bowlCheckView(g);
  assert.deepEqual([view.held, view.adjusted, view.title], [false, true, 'Adjusted for bowl absences']);
  const html = card(await board(g));
  assert.match(html, /Adjusted for bowl absences<\/b> · FAU: QB opted out, two DL in the portal · Model moved FAU −7\.0 on the margin, total −3\.0/);
  assert.match(html, /Kook'n: <b>CONN 61%<\/b>/, 'the win chance is the adjusted one');
  assert.match(html, /class="gb-pts">29<|class="gb-pts">32</);
  assert.doesNotMatch(html, /FAU 58%|on hold/);
  const pageHtml = await page(g);
  assert.match(pageHtml, /Pregame projected score/);
  assert.match(pageHtml, /Adjusted for bowl absences/);
  const lined = card(await board({ ...g, bowlCheck: { ...checks.adjusted, adjustment: { homePoints: -7, totalPoints: -3, homeLine: 2.5 } } }));
  assert.match(lined, /then halfway to the book’s FAU \+2\.5/);
  assert.doesNotMatch(lined, /Lean (FAU|CONN|Over|Under)/, 'no lean against a line it already uses');
  assert.match(lined, /gb-lean none">No lean</, 'a gap that wide is not close to Vegas');
  const noAdjustment = C.bowlCheckView(bowl({ ...checks.adjusted, adjustment: null }));
  assert.equal(noAdjustment.held, true, 'changed without an adjustment stays on hold');
});

test('game page: the header and the projection fold follow the check', async () => {
  const pending = await page(bowl(checks.pending));
  assert.match(pending, /Bowl lineup check pending/);
  assert.doesNotMatch(pending, /Pregame projected score|FAU 58|Kook’n line/);
  const changed = await page(bowl(checks.changed));
  assert.match(changed, /Lineup changed: projection on hold<\/b> · FAU starting QB and two DL opted out/);
  assert.doesNotMatch(changed, /Pregame projected score|Kook’n line/);
  const clear = await page(bowl(checks.clear));
  assert.match(clear, /Pregame projected score/);
  assert.match(clear, /Lineup checked<\/b> · No starters out for either team/);
  assert.match(clear, /Kook’n line/);
});

test('the bowl note uses existing neutral and caution styles, no emoji', () => {
  for (const status of ['pending', 'changed', 'clear']) {
    const html = C.bowlCheckHtml(bowl(checks[status]));
    assert.doesNotMatch(html, /[\u{1F300}-\u{1FAFF}\u{2600}-\u{26FF}]/u);
    assert.doesNotMatch(html, /style=|yellow|gold/i);
  }
});
