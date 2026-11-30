'use strict';
/* The Games bundle (app-games.js): the slate with the college navigator, the game page with "Why my number differs",
   live scores and the team page, rendered through the real shared interface with fixture data. */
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

test('game trend charts can scroll inside their cards without widening the phone page', () => {
  assert.match(footballSource, /grid two game-trend-grid/);
  assert.match(fs.readFileSync('site/app.css', 'utf8'), /\.game-trend-grid\s*>\s*\.card\s*\{\s*min-width:\s*0;/);
});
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

const SOON = new Date(Date.now() + 36 * 3600000);
const kickoff = (hourET, dayOffset = 0) => { const d = new Date(SOON); d.setUTCDate(d.getUTCDate() + dayOffset); d.setUTCHours(hourET + 4, 0, 0, 0); return d.toISOString(); };
const team = (id, abbr, name, off, def) => ({ id, abbr, name, color: '#123456', score: null, strength: { offense: off, defense: def, teams: 136 } });
const game = (id, home, away, spread, total, margin, ourTotal, extra = {}) => ({
  id, league: 'CFB', state: 'pre', completed: false, kickoff: kickoff(12), home, away,
  market: { spread, total, book: 'DraftKings', displayBook: 'DraftKings', retrievedAt: new Date(Date.now() - 600000).toISOString(), spreadOpen: spread, totalOpen: total },
  v2: { margin, total: ourTotal, home: 30, away: 30 - margin, winProb: 0.6, sparse: false, model: 'v2.0' },
  gap: { model: margin, book: -spread, difference: Math.round((margin + spread) * 10) / 10 },
  tier: Math.abs(spread) <= 7 ? 'competitive' : Math.abs(spread) < 14 ? 'lean' : Math.abs(spread) < 21 ? 'mismatch' : 'blowout',
  window: 'noon', conference: { home: 'SEC', away: 'Sun Belt' }, ranked: { home: null, away: null },
  bettable: 5, bettableParts: { spread: true, total: true, props: 0, official: false, upset: false }, look: 'Even matchup',
  plainGap: 'Even matchup by my numbers (gap 1) and the book is close (3): sides and totals are live here.',
  garbageTime: Math.abs(spread) >= 21, whyDiffer: null, ...extra,
});

const slate = () => {
  const a = game('CFB-1', team('1', 'BAMA', 'Alabama', 2, 5), team('2', 'USA', 'South Alabama', 90, 110), -28, 55.5, 24, 52,
    { window: 'noon', bettable: 3, tier: 'blowout', garbageTime: true, look: 'Props carry garbage-time risk',
      plainGap: 'Alabama is 24 points better by my numbers and the book has Alabama by 28. Starters may sit early.',
      whyDiffer: { stale: false, kind: 'spread', ours: 24, book: 28, gap: -4, text: 'I have 24, the book has 28. Alabama had a 28-point-or-larger result in its last three games.',
        caution: 'Alabama had a 28-point-or-larger result in its last three games.',
        drivers: [{ text: 'Alabama had a 28-point-or-larger result in its last three games.', direction: -1, weight: 1, flag: 'blowout', numbers: [28] },
          { text: "Alabama's offense ranks 2 of 136; South Alabama's defense ranks 110.", direction: 1, weight: 7.2, numbers: [2, 136, 110] }],
        markets: { spread: { ours: 24, book: 28, gap: -4, drivers: [{ text: "Alabama's offense ranks 2 of 136; South Alabama's defense ranks 110.", direction: 1, weight: 7.2, numbers: [2, 136, 110] }, { text: 'Alabama had a 28-point-or-larger result in its last three games.', direction: -1, weight: 1, flag: 'blowout', numbers: [28] }], caution: 'Alabama had a 28-point-or-larger result in its last three games.' }, total: null } },
      value: { spread: { chance: .518, needs: .533, edge: -1.5, line: 28, odds: -114, book: 'DraftKings' } } });
  const b = game('CFB-2', team('3', 'PITT', 'Pitt', 9, 22), team('4', 'GASO', 'Georgia Southern', 60, 70), -4, 53.5, 4.6, 50.5,
    { window: 'afternoon', kickoff: kickoff(15.5), bettable: 8, look: 'Total 53.5 vs my 50.5', conference: { home: 'ACC', away: 'Sun Belt' },
      whyDiffer: { stale: false, kind: 'total', ours: 50.5, book: 53.5, gap: -3, text: 'I have 50.5, the book has 53.5. Pitt\'s defense ranks 22 of 136 in my model.', caution: null,
        drivers: [{ text: "Pitt's defense ranks 22 of 136 in my model.", direction: 1, weight: 3.1, numbers: [22, 136] }, { text: "Pitt's last three games totaled 38, 41, 44.", direction: 1, weight: 2.5, numbers: [38, 41, 44] }],
        markets: { spread: null, total: { ours: 50.5, book: 53.5, gap: -3, caution: null, drivers: [{ text: "Pitt's defense ranks 22 of 136 in my model.", direction: 1, weight: 3.1, numbers: [22, 136] }, { text: "Pitt's last three games totaled 38, 41, 44.", direction: 1, weight: 2.5, numbers: [38, 41, 44] }] } } } });
  const c = game('CFB-3', team('5', 'OSU', 'Ohio State', 1, 2), team('6', 'IOWA', 'Iowa', 40, 12), -10, 44.5, 9, 43,
    { window: 'night', kickoff: kickoff(19.5), bettable: 8, look: 'Dog +10 vs my +9', conference: { home: 'Big Ten', away: 'Big Ten' },
      whyDiffer: { stale: true, text: 'The book line is older than four hours; check a current price.', drivers: [] } });
  const d = game('CFB-4', team('7', 'UK', 'Kentucky', 50, 60), team('8', 'UF', 'Florida', 30, 35), -3, 47.5, 1, 47,
    { window: 'night', kickoff: kickoff(19.5), bettable: 5, look: 'Even matchup', conference: { home: 'SEC', away: 'SEC' } });
  const nfl = { ...game('NFL-1', team('9', 'KC', 'Chiefs', 1, 5), team('10', 'LV', 'Raiders', 30, 28), -9.5, 44.5, 10, 45), league: 'NFL', window: 'afternoon', kickoff: kickoff(16.25, 1), conference: { home: null, away: null }, bettable: 4, tier: 'lean', look: 'Fresh spread and total' };
  for (const g of [a, b, c, d]) g.kickoff = g.kickoff || kickoff(12);
  return [a, b, c, d, nfl];
};

const contextFor = (api, games, overrides = {}) => {
  const base = api.moreContext();
  Object.assign(base.state, { league: 'CFB', games: { sort: 'bettable', all: false, q: '', day: null, status: 'all', upDay: null, nav: { window: 'all', close: false, conf: 'all' } }, watchlist: [], ticket: [] });
  const today = { games, picks: [], freshness: {}, health: [] };
  return api.gamesContext({ get: async path => path === 'app/today.json' ? today : (() => { throw new Error('no ' + path); })(),
    maybe: async () => null, teamDirectory: async () => ({ teams: {}, defense: { season: 2026, rows: {} } }), lineData: async () => ({ lines: [] }),
    withLive: list => ({ games: list, refreshed: null }), liveStamp: () => '', liveFor: () => null, ...overrides });
};

test('Favorite Lines ranks a posted Chef’s Pick and one current priced lean per football game', async () => {
  const { api, factory } = loadBrowserApi();
  const makeGame = id => game(id, team('1', 'HOME', 'Home Team', 2, 3), team('2', 'AWAY', 'Away Team', 4, 5), -6, 50, 9, 56,
    { status: '12:00 PM' });
  const games = ['CFB-60', 'CFB-61', 'CFB-62', 'CFB-63', 'CFB-64'].map(makeGame);
  const observedAt = new Date(Date.now() - 120000).toISOString();
  const quote = (i, title, edge, extra = {}) => ({ gameId: games[i].id, kickoff: games[i].kickoff, market: 'point spread',
    state: 'open', book: 'DraftKings', odds: -110, observedAt, title, grade: { calibrated: true, pricePaired: true, edge, tier: 'lean' }, ...extra });
  const picks = [{ id: 'CFB-chef', gameId: games[3].id, league: 'CFB', kickoff: games[3].kickoff, posted: true,
    status: 'active', lane: 'chef_pick', displayTitle: 'Chef game -3', odds: -102, book: 'FanDuel', quotedAt: observedAt },
  { id: 'CFB-closed', gameId: games[4].id, league: 'CFB', posted: true, status: 'expired', entryNote: 'Off the card.' }];
  const ctx = contextFor(api, games, { etDay: () => C.dayOf(games[0].kickoff), get: async () => ({ games, picks }),
    lineData: async () => ({ lines: [quote(0, 'Smaller lean', 3), quote(1, 'Strongest research', 7), quote(1, 'Second market', 5),
      quote(2, 'Stale quote', 15, { observedAt: new Date(Date.now() - 5 * 3600000).toISOString() }), quote(4, 'Closed reentry', 10)] }) });
  const route = api.model.resolve('#games/favorites?sport=CFB&view=matchups');
  assert.equal(route.tab, 'favorites');
  const html = unesc(await factory(ctx).games(route));
  assert.deepEqual([...html.matchAll(/href="#game\/(CFB-\d+)"/g)].map(match => match[1]).filter((id, i, ids) => ids.indexOf(id) === i),
    ['CFB-63', 'CFB-60', 'CFB-61', 'CFB-62', 'CFB-64'], 'the posted Chef’s Pick first, then every other game by start time');
  assert.match(html, /href="#pick\/CFB-chef"><b>Chef game -3/);
  assert.match(html, /Our posted plays come first, numbered/);
  assert.equal([...html.matchAll(/<span class="slate-rank">(\d*)<\/span>/g)].map(m => m[1]).join(','), '1,,,,', 'only posted plays carry a rank');
  assert.match(html, /<a class="plain-link" href="#game\/CFB-61"><b>Strongest research<\/b><\/a><small class="">Our number’s side · not a pick/);
  assert.match(html, /Previous line closed/);
  assert.match(html, /No fresh line/);
  assert.match(html, /Kook’n total 56\.0/);
  assert.doesNotMatch(html, /Second market|Stale quote|Closed reentry/);
});

test('All model reviews rank qualifying props first and expose exact prices across books', async () => {
  const { api, factory } = loadBrowserApi();
  const matchup = game('CFB-69', team('1', 'HOME', 'Home Team', 2, 3), team('2', 'AWAY', 'Away Team', 4, 5),
    -6, 50, 9, 56);
  const day = C.dayOf(matchup.kickoff);
  const observedAt = new Date(Date.now() - 120000).toISOString();
  const row = { id: 'prop', league: 'CFB', gameId: matchup.id, kickoff: matchup.kickoff, athleteId: '123',
    stat: 'rec', market: 'receptions', direction: 'over', line: 4.5, state: 'open', book: 'DraftKings',
    odds: -110, observedAt, books: [{ book: 'FanDuel', line: 5.5, odds: 120,
      reviewGrade: { calibrated: true, view: 'pass', edge: -2, projection: 6 } }] };
  const ctx = contextFor(api, [matchup], { etDay: () => day, lineData: async () => ({ lines: [
    { ...row, player: 'Comparison player', title: 'Comparison player', grade: { calibrated: true, view: 'pass', edge: 10, projection: 4 } },
    { ...row, player: 'Favorite player', title: 'Favorite player', grade: { calibrated: true, view: 'lean', edge: 5, projection: 6 } },
    { ...row, title: 'Stale player', freshness: 'stale', grade: { calibrated: true, view: 'lean', edge: 25, projection: 8 } },
  ] }) });
  const route = api.model.resolve(`#games/favorites?sport=CFB&date=${day}&view=review`);
  assert.equal(route.review, true);
  const html = unesc(await factory(ctx).games(route));
  assert.ok(html.indexOf('Comparison player') < html.indexOf('Favorite player'), 'start time, then name: a bigger model edge is not a rank');
  assert.match(html, /2 lines reviewed/);
  assert.match(html, /Comparison · not a pick/);
  assert.doesNotMatch(html, /Research favorite|favorites<\/p>/);
  assert.match(html, /FanDuel 5.5 \(\+120\)/);
  assert.doesNotMatch(html, /Stale player/);
  const bookRoute = api.model.resolve(`#games/favorites?sport=CFB&date=${day}&view=review&book=fanduel`);
  const filtered = unesc(await factory(ctx).games(bookRoute));
  assert.match(filtered, /Favorite player over 5.5 receptions/);
  assert.match(filtered, /\+120 · FanDuel/);
  assert.match(filtered, /2 lines reviewed/);
  assert.doesNotMatch(filtered, /-110 · DraftKings|Research favorite/);
});

test('Favorite Lines shows a separate verified prop without replacing the game line', async () => {
  const { api, factory } = loadBrowserApi();
  const matchup = game('CFB-68', team('1', 'HOME', 'Home Team', 2, 3), team('2', 'AWAY', 'Away Team', 4, 5),
    -6, 50, 9, 56, { status: '12:00 PM' });
  const observedAt = new Date(Date.now() - 120000).toISOString();
  const quote = (title, market, edge, extra = {}) => ({ gameId: matchup.id, kickoff: matchup.kickoff, title, market,
    state: 'open', book: 'DraftKings', odds: -110, observedAt,
    grade: { calibrated: true, pricePaired: true, tier: 'lean', edge }, ...extra });
  const ctx = contextFor(api, [matchup], { etDay: () => C.dayOf(matchup.kickoff),
    lineData: async () => ({ lines: [
      quote('Home -6', 'point spread', 2),
      quote('Starting back over 60.5 rushing yards', 'rushing yards', 5,
        { athleteId: '123', grade: { calibrated: true, view: 'lean', edge: 5 } }),
      quote('Held player over 90.5 rushing yards', 'rushing yards', 20,
        { athleteId: '456', roleHold: true, grade: { calibrated: true, view: 'lean', edge: 20 } }),
      quote('Stale player under 22.5 rushing yards', 'rushing yards', 21,
        { athleteId: '789', freshness: 'stale', grade: { calibrated: true, view: 'lean', edge: 21 } }),
      quote('Comparison player over 50.5 rushing yards', 'rushing yards', 22, { athleteId: '890' }),
    ] }) });
  const html = unesc(await factory(ctx).games({ tab: 'favorites', league: 'CFB' }));
  assert.match(html, /Home -6/);
  assert.match(html, /Starting back over 60.5 rushing yards/);
  assert.match(html, /Player prop · our number’s side, not a pick · -110 · DraftKings/);
  assert.doesNotMatch(html, /Held player|Stale player|Comparison player/);
});

test('Favorite Lines uses the priced side in basketball and respects roster holds and historical totals', async () => {
  const { api, factory } = loadBrowserApi();
  const tip = kickoff(12);
  const observedAt = new Date(Date.now() - 120000).toISOString();
  const basketball = (id, extra = {}) => ({ id, kickoff: tip,
    teams: { home: { name: 'Home', shortName: 'Home' }, away: { name: 'Away', shortName: 'Away' } },
    projection: { margin: 1, total: 220 }, rosterContext: { holds: [], reportedAt: observedAt }, ...extra });
  const spread = { book: 'DraftKings', observedAt, homeLine: -5, awayLine: 5, homeOdds: -102, awayOdds: -118 };
  const nba = { games: [basketball('NBA-60', { spreadQuote: spread, status: 'scheduled' }),
    basketball('NBA-61', { spreadQuote: spread, rosterContext: { reportedAt: observedAt, holds: ['Availability pending'] } })] };
  const prop = { athleteId: '123', name: 'Example Player', side: 'over', line: 12.5, statName: 'points',
    over: -115, under: -105, book: 'DraftKings', kickoff: tip, sourceAt: observedAt, availabilityReportedAt: observedAt };
  nba.favoriteProps = { '60': [prop], '61': [{ ...prop, name: 'Held Player' }] };
  const cbb = { games: [basketball('CBB-62', { spreadQuote: spread, firstTotal: { book: 'DraftKings', line: 145 } }),
    basketball('CBB-63', { firstTotal: { book: 'DraftKings', line: 150 } })] };
  const ctx = contextFor(api, [], { etDay: () => C.dayOf(tip), maybe: async path => ({ 'app/nba.json': nba, 'app/cbb.json': cbb }[path] || null) });
  const html = unesc(await factory(ctx).games({ tab: 'favorites', league: 'ALL' }));
  assert.equal((html.match(/<b>Away \+5<\/b>/g) || []).length, 2);
  assert.equal((html.match(/-118 · DraftKings/g) || []).length, 2);
  assert.match(html, /Lineup check pending/);
  assert.match(html, /Example Player over 12.5 points/);
  assert.doesNotMatch(html, /Held Player/);
  assert.match(html, /Our number’s side · not a pick/);
  assert.doesNotMatch(html, /Team-rating lean|Research lean/);
  assert.match(html, /No fresh line/);
  assert.doesNotMatch(html, /Over 145|Over 150|-102 · DraftKings/);
});

test('Favorite Lines opens every sport by default and preserves the selected Eastern date in navigation', async () => {
  const { api, factory } = loadBrowserApi();
  const day = C.dayOf(kickoff(19));
  const tip = `${day}T22:00:00Z`;
  const teams = { home: { name: 'Hurricanes' }, away: { name: 'Rangers' } };
  const hockey = { id: 'NHL-1', league: 'NHL', kickoff: tip, status: 'scheduled', teams };
  const asked = [];
  const ctx = contextFor(api, [], { get: async () => { throw Error('Today temporarily unavailable'); },
    etDay: () => day, liveFor: (sport, date) => { asked.push([sport, date]); return null; },
    maybe: async path => path === 'sports.json' ? { leagues: { NHL: { games: [hockey] }, WNBA: { games: [] } } } : null });
  const views = factory(ctx);
  assert.equal(api.model.resolve('#games/favorites').review, true);
  const html = unesc(await views.games(api.model.resolve('#games/favorites?view=matchups')));
  assert.equal(ctx.state.league, 'ALL');
  assert.match(html, new RegExp(`id="favorite-date" data-favorite-date value="${day}"`));
  assert.deepEqual(asked.map(([sport]) => sport), ['NFL', 'NBA', 'CFB', 'CBB'], 'the four sports with lines and a model');
  assert.ok(asked.every(([, date]) => date === day));
  assert.doesNotMatch(html, /favorite-WNBA|favorite-NHL|Rangers at Hurricanes|No ranked line/, 'scores-only sports are not listed');

  const route = api.model.resolve(`#games/favorites?sport=NHL&date=${day}&view=matchups`);
  assert.equal(route.day, day);
  assert.equal(api.model.resolve('#games/favorites?date=2026-02-31').day, undefined);
  const oldLink = unesc(await views.games(route));
  assert.match(oldLink, new RegExp(`#games/favorites\\?sport=NBA&amp;date=${day}`), 'an old scores-only link opens every sport');
  assert.match(oldLink, /aria-labelledby="favorite-NFL"/);
});

test('Favorite Lines prints each model\'s real record against the closing line, from published counts only', async () => {
  const { api, factory } = loadBrowserApi();
  const tip = kickoff(12), day = C.dayOf(tip), observedAt = new Date(Date.now() - 120000).toISOString();
  const spread = { book: 'DraftKings', observedAt, homeLine: -5, awayLine: 5, homeOdds: -110, awayOdds: -110 };
  const hoops = id => ({ id, kickoff: tip, status: 'scheduled', spreadQuote: spread, projection: { margin: 1, total: 220 },
    teams: { home: { name: 'Home', shortName: 'Home' }, away: { name: 'Away', shortName: 'Away' } }, rosterContext: { holds: [], reportedAt: observedAt } });
  const nba = { games: [hoops('NBA-70')], modelCheck: { basis: 'replayed', seasons: [2025, 2026], side: [1138, 1193], total: [1209, 1220] } };
  const cbb = { games: [hoops('CBB-71')], modelCheck: { basis: 'replayed', seasons: [2025, 2026], side: [4943, 4971], total: [5125, 5203] } };
  const matchup = game('CFB-72', team('1', 'HOME', 'Home Team', 2, 3), team('2', 'AWAY', 'Away Team', 4, 5), -6, 50, 9, 56);
  const today = { games: [{ ...matchup, kickoff: tip }], picks: [], model: { live: [
    { league: 'CFB', model: 'v2.0', season: 2026, summary: { side: [128, 128, 3], ou: [127, 132, 0] } },
    { league: 'CFB', model: 'v2.1', season: 2026, summary: { side: [214, 222, 7], ou: [205, 236, 0] } }] } };
  const ctx = contextFor(api, today.games, { etDay: () => day, get: async () => today,
    maybe: async path => ({ 'app/nba.json': nba, 'app/cbb.json': cbb }[path] || null) });
  const html = unesc(await factory(ctx).games(api.model.resolve('#games/favorites?view=matchups')));
  assert.match(html, /This season, before kickoff, our number \(model v2\.1\) picked the right side of the closing spread 214 of 436 \(49\.1%\) and the total 205 of 441 \(46\.5%\)\. A bet at −110 needs 52\.4%, so these lines are listed by start time, not ranked\./,
    'the current model, this season, pushes excluded');
  assert.match(html, /Replayed over the 2025–26 seasons, our number picked the right side of the closing spread 1,138 of 2,331 \(48\.8%\) and the total 1,209 of 2,429 \(49\.8%\)/);
  assert.match(html, /closing spread 4,943 of 9,914 \(49\.9%\)\. A bet/, 'college hoops shows its side record only');
  const edges = unesc(await factory(ctx).basketballEdges('NBA', {}));
  assert.match(edges, /a bigger gap has not meant a better line\./, 'Edges keeps its gap order and says what the gap has been worth');
});

test('Favorite Lines keeps actual posted prices on earlier dates without recreating old leans', async () => {
  const { api, factory } = loadBrowserApi();
  const day = C.dayOf(new Date(Date.now() - 2 * 86400000).toISOString());
  const tip = `${day}T22:00:00Z`;
  const teams = { home: { shortName: 'Home' }, away: { shortName: 'Away' } };
  const games = ['CBB-70', 'CBB-71'].map(id => ({ id, kickoff: tip, status: 'final', completed: true, teams }));
  const record = { cbbPicks: [{ id: 'CBB-win', gameIds: ['CBB-70'], kickoff: tip, posted: true,
    title: 'Away +5', status: 'settled', result: 'win', odds: -108, book: 'DraftKings' }] };
  const ctx = contextFor(api, [], { maybe: async path => path === 'app/record.json' ? record : null,
    liveFor: (league, date) => league === 'CBB' && date === day ? { at: Date.now(), games } : null });
  const html = unesc(await factory(ctx).games(api.model.resolve(`#games/favorites?sport=CBB&date=${day}&view=matchups`)));
  assert.match(html, /href="#pick\/CBB-win"><b>Away \+5/);
  assert.match(html, /Best Bet · Won/);
  assert.match(html, /-108 · DraftKings/);
  assert.match(html, /Original posted price/);
  assert.match(html, /<small class="">Final<\/small>/);
  assert.doesNotMatch(html, /Research lean|No fresh line/);
});

test('the college slate sorts by bettability, shows tiers and keeps NFL in kickoff order with badges only', async () => {
  const { api, factory } = loadBrowserApi();
  const games = slate();
  const views = factory(contextFor(api, games));
  const html = unesc(await views.games({ tab: 'upcoming' }));
  assert.match(html, /<h1/);
  assert.doesNotMatch(html, /Something did not load|is not defined|far from the book line/);
  const order = [...html.matchAll(/href="#game\/(CFB-\d)"/g)].map(m => m[1]).filter((v, i, arr) => arr.indexOf(v) === i);
  assert.deepEqual(order.slice(0, 4), ['CFB-2', 'CFB-3', 'CFB-4', 'CFB-1'], 'bettable first, ties by kickoff, blowout last');
  assert.match(html, /Blowout · gap 4/, 'the badge number is the model gap (my 24 against the book\'s 28), not the spread');
  assert.match(html, /Competitive · gap 0\.6/);
  assert.match(html, /title="Tier by the book spread \(BAMA -28\): competitive to 7, lean to 14, mismatch to 21, blowout past that\. Gap 4: how far my number sits from that line\."/);
  assert.doesNotMatch(gamesSource, /#E0A23A|amber/i, 'no amber accent on the mismatch tier (palette rule)');
  const researchCss = fs.readFileSync('site/research.css', 'utf8');
  assert.match(researchCss, /\.tier\.mismatch::before \{ background: var\(--dim\); \}/);
  assert.match(footballSource, /\.kt-why, \.section\[id\] \{ scroll-margin-top: 64px; \}/, 'landing on #why clears the sticky header');
  assert.match(researchCss, /\.pc-why a \{[^}]*min-height: var\(--tap\)/, 'Dig deeper is a full-height tap target');
  assert.match(html, /Worth your time/);
  assert.match(html, /Total 53\.5 vs my 50\.5/);
  assert.match(html, /What.s bettable/);
  assert.match(html, /Garbage-time risk/);
  assert.match(html, /Dig deeper ›/);
  assert.match(html, /href="#game\/CFB-2#why"/);
  assert.match(html, /Starters may sit early/);
  assert.match(html, /data-set="gnav:window=noon"/);
  assert.match(html, /data-set="gnav:close=1"/);
  assert.match(html, /data-select="gconf"/);
  assert.match(html, /data-set="gsort:kickoff"/);
  for (const word of ['desk', 'scan', 'automated', 'pipeline', 'calibration', 'model weights']) assert.ok(!new RegExp(`\\b${word}\\b`, 'i').test(html), word);
  const ctx = contextFor(api, games); ctx.state.league = 'NFL'; ctx.state.games.sort = 'bettable';
  const nfl = await factory(ctx).games({ tab: 'upcoming' });
  assert.match(nfl, /Lean · gap 0\.5/);
  const nogapCtx = contextFor(api, [{ ...games[4], gap: null }]); nogapCtx.state.league = 'NFL';
  const nogap = await factory(nogapCtx).games({ tab: 'upcoming' });
  assert.match(nogap, /class="tier lean"[^>]*>Lean<\/span>/, 'without a model gap the badge is the tier word alone');
  assert.doesNotMatch(nfl, /Worth your time/, 'NFL keeps kickoff order and the plain list');
});

test("What's bettable prints a side or total only when its chance clears the price bar, else no lean", async () => {
  const { api, factory } = loadBrowserApi();
  const base = slate()[3];
  const row = async g => { const html = unesc(await factory(contextFor(api, [g])).games({ tab: 'upcoming' })); return html.slice(html.indexOf('pc-bet-h'), html.indexOf('</div>', html.indexOf('pc-bet-h'))); };
  const faint = await row({ ...base, lean: { spread: 0.3, side: 'home', spreadChance: 0.52, total: 2.4, totalChance: 0.53 } });
  assert.match(faint, /<b>Spread<\/b><span class="v">no lean<\/span>/, 'a 0.3-point, 52% difference is not a lean');
  assert.match(faint, /<b>Total<\/b><span class="v">no lean<\/span>/);
  const clear = await row({ ...base, lean: { spread: 3.2, side: 'home', spreadChance: 0.58, total: -4, totalChance: 0.56 } });
  assert.match(clear, /<b>Spread<\/b><span class="v">UK -3<\/span>/);
  assert.match(clear, /<b>Total<\/b><span class="v">Under 47\.5<\/span>/);
  const thin = await row({ ...base, v2: { ...base.v2, sparse: true }, lean: { spread: 3.2, side: 'home', spreadChance: 0.58 } });
  assert.match(thin, /<b>Spread<\/b><span class="v">UK -3<\/span>/, 'a thin team keeps the mild lean, as the card column does');
  const none = await row(base);
  assert.match(none, /<b>Spread<\/b><span class="v">no lean<\/span>/);
});

test('navigator filters combine: window, close games and conference', async () => {
  const { api, factory } = loadBrowserApi();
  const games = slate();
  const ids = html => [...html.matchAll(/class="proj-link" href="#game\/([A-Z]+-\d)"/g)].map(m => m[1]);
  const ctx = contextFor(api, games);
  ctx.state.games.nav = { window: 'night', close: false, conf: 'all' };
  assert.deepEqual(ids(await factory(ctx).games({ tab: 'upcoming' })).sort(), ['CFB-3', 'CFB-4']);
  ctx.state.games.nav = { window: 'night', close: true, conf: 'all' };
  assert.deepEqual(ids(await factory(ctx).games({ tab: 'upcoming' })), ['CFB-4'], 'close games only keeps competitive tiers');
  ctx.state.games.nav = { window: 'all', close: false, conf: 'SEC' };
  assert.deepEqual(ids(await factory(ctx).games({ tab: 'upcoming' })).sort(), ['CFB-1', 'CFB-4']);
  ctx.state.games.nav = { window: 'noon', close: true, conf: 'SEC' };
  const html = await factory(ctx).games({ tab: 'upcoming' });
  assert.deepEqual(ids(html), []);
  assert.match(html, /No game matches these filters/);
});

test('worth-your-time takes the six highest bettable scores, ties broken by kickoff then id', async () => {
  const { api, factory } = loadBrowserApi();
  const games = slate().filter(g => g.league === 'CFB');
  for (let i = 5; i <= 12; i++) games.push(game(`CFB-${i}`, team(`${i}0`, `T${i}`, `Team ${i}`, 20, 20), team(`${i}1`, `U${i}`, `Other ${i}`, 30, 30), -3, 50, 2, 50, { bettable: 6, kickoff: kickoff(i % 2 ? 12 : 15.5), look: 'Even matchup' }));
  const html = await factory(contextFor(api, games)).games({ tab: 'upcoming' });
  const strip = html.slice(html.indexOf('kt-worth-strip'), html.indexOf('</section>', html.indexOf('kt-worth-strip')));
  const picked = [...strip.matchAll(/href="#game\/(CFB-\d+)"/g)].map(m => m[1]);
  assert.equal(picked.length, 6);
  assert.deepEqual(picked.slice(0, 2), ['CFB-2', 'CFB-3'], 'the two 8s first, earlier kickoff first');
  assert.deepEqual(picked.slice(2), ['CFB-11', 'CFB-5', 'CFB-7', 'CFB-9'], 'then the noon 6s by kickoff, then id (string order, deterministic)');
  const again = await factory(contextFor(api, games.slice().reverse())).games({ tab: 'upcoming' });
  assert.deepEqual([...again.slice(again.indexOf('kt-worth-strip')).matchAll(/href="#game\/(CFB-\d+)"/g)].map(m => m[1]).slice(0, 6), picked, 'input order never changes the pick');
  assert.match(strip, /Research lean · not a bet/, 'an unposted model disagreement is labeled as research');
});

test('the game page prints every driver under #why, a note only when a flag fired, and only the staleness line when stale', async () => {
  const { api, factory } = loadBrowserApi();
  const games = slate();
  const detailOf = g => ({ ...g, teams: { home: { injuries: [], form: [] }, away: { injuries: [], form: [] } }, favoriteLines: [], modelReads: [], seasonTrends: [], picks: [], props: { lines: {} } });
  const render = async g => unesc(await factory(contextFor(api, games, { get: async path => path === 'app/today.json' ? { games, picks: [], freshness: {} } : path === `app/games/${g.id}.json` ? detailOf(g) : (() => { throw new Error('no ' + path); })() })).game({ id: g.id }));
  const blowout = await render(games[0]);
  assert.match(blowout, /id="why"/);
  assert.match(blowout, /Why my number differs/);
  assert.match(blowout, /Alabama's offense ranks 2 of 136/);
  assert.match(blowout, /28-point-or-larger/);
  assert.doesNotMatch(blowout, /Numbers used/, 'the sentence carries its numbers; no debug suffix');
  assert.match(blowout, /Blowout · gap 4/);
  assert.match(blowout, /<span class="h">My number<\/span>/);
  assert.match(blowout, /My number vs Vegas/);
  assert.match(blowout, /Kook’n Prediction/);
  assert.match(blowout, /Kook’n line/);
  assert.match(blowout, /Research only · not a pick/);
  assert.match(blowout, /My chance <b>51\.8%<\/b>/);
  assert.match(blowout, /Price needs <b>53\.3%<\/b>/);
  assert.ok(blowout.indexOf('My number vs Vegas') < blowout.indexOf('Why my number differs'), 'the plain comparison comes before the deeper explanation');
  assert.doesNotMatch(blowout, /Our number|our price check|Our side/, 'the game page speaks in one voice');
  assert.match(blowout, /Starters may sit early/);
  assert.match(blowout, /This is my projection against the book's line\. It is research; best bets go through separate price checks\./);
  assert.ok((blowout.match(/kt-why-note/g) || []).length === 1, 'one note because the blowout flag fired');
  assert.doesNotMatch(blowout, /far from the book line|not necessarily a good price/);
  const total = await render(games[1]);
  assert.match(total, /Pitt's last three games totaled 38, 41, 44/);
  assert.doesNotMatch(total, /kt-why-note/, 'no flag, no note');
  const stale = await render(games[2]);
  assert.match(stale, /older than four hours/);
  assert.doesNotMatch(stale, /ranks \d+ of 136 in my model/, 'nothing but the staleness line');
  const even = await render(games[3]);
  assert.doesNotMatch(even, /id="why"/, 'under three points: no section at all');
  for (const html of [blowout, total, stale]) for (const word of ['desk', 'scan', 'automated', 'pipeline', 'calibration']) assert.ok(!new RegExp(`\\b${word}\\b`, 'i').test(html), word);
});

test('contract bonuses show sourced season thresholds as a dated matchup snapshot', async () => {
  const { api, factory } = loadBrowserApi();
  const [id, bonuses] = Object.entries(require('../data/nfl-contract-bonuses.json'))[0];
  const g = { ...slate().at(-1), id, home: team('19', 'NYG', 'Giants', 5, 6),
    away: team('30', 'JAX', 'Jaguars', 2, 3), completed: true, state: 'post' };
  const detail = { ...g, contractBonuses: bonuses, marketPlayers: [] };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [] } : detail });
  const views = factory(ctx);
  const html = await views.game({ id });
  const panel = html.split('id="contract-bonuses"')[1].split('</section>')[0];
  assert.match(panel, /href="#bonuses"/);
  assert.match(panel, /Isaiah Likely[\s\S]+Pregame snapshot · Nov 20[\s\S]+\$750,000/);
  for (const [before, target, needed] of [[55, 60, 5], [575, 650, 75], [7, 8, 1]]) {
    assert.ok(panel.includes(`${before} of ${target} this season · <b>${needed} more needed</b>`));
  }
  assert.equal((panel.match(/\$250,000/g) || []).length, 3);
  assert.ok(panel.includes(bonuses[0].termsSource) && panel.includes(bonuses[0].statsSource));
  delete detail.contractBonuses;
  assert.doesNotMatch(await views.game({ id }), /Contract bonuses/);
});

test('game alternates keep real prices while unusable projections are absent', async () => {
  const { api, factory } = loadBrowserApi();
  const g = slate()[1];
  const detail = { ...g, picks: [], teams: { home: { injuries: [], form: [] }, away: { injuries: [], form: [] } },
    favoriteLines: [], modelReads: [], seasonTrends: [], props: { lines: {} },
    forecast: { players: { home: { players: [{ id: '1', name: 'Real Player', pos: 'WR', recYds: [60, 20, 100],
      underReview: ['recYds'], reviewReasons: { recYds: 'The starting quarterback changed.' } }] }, away: { players: [] } } },
    alternateLines: [{ player: 'Other Player', title: 'Other Player over 39.5 receiving yards', athleteId: '2',
      stat: 'recYds', direction: 'over', projection: 60, line: 39.5, odds: -240, book: 'DraftKings',
      observedAt: new Date().toISOString(), history: { last: { hits: 7, games: 10 } }, reasons: ['A verified workload reason.'] }] };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [] } : detail });
  const html = unesc(await factory(ctx).game({ id: g.id }));
  for (const value of ['Alternate lines vs my numbers', 'Other Player', '-240', 'My average: 60.0', 'Book line: 39.5', '7 of 10', 'A verified workload reason.']) assert.ok(html.includes(value), value);
  assert.doesNotMatch(html, /Real Player|Projection under review|The starting quarterback changed|player projections ·|<h2>Player projections/);
});

test('all games show only usable projection rows and columns, including zero estimates', async () => {
  const { api, factory } = loadBrowserApi();
  for (const league of ['NFL', 'CFB']) {
    const g = { ...slate()[1], league };
    const players = [
      { id: '1', name: 'Held Only', recYds: [999, 900, 1000], underReview: ['recYds'] },
      { id: '2', name: 'Partial Player', targets: [0, 0, 0], recYds: [999, 900, 1000], underReview: ['recYds'] },
      { id: '3', name: 'Usable Runner', carries: [15, 10, 20], rushYds: [68, 20, 117] },
      { id: '4', name: 'Malformed', receptions: [5, null, 7] },
    ];
    const detail = { ...g, picks: [], teams: {}, props: { lines: { '2': { recYds: [99.5] } } },
      forecast: { players: { home: { players }, away: { players: [players[0]] } } } };
    const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [] } : detail });
    const html = unesc(await factory(ctx).game({ id: g.id }));
    assert.match(html, /PITT player props/);
    assert.match(html, /Partial Player/);
    assert.match(html, /Usable Runner/);
    assert.match(html, /prop-vs-label">Book<\/span><b>—<\/b>[\s\S]*prop-vs-label">Kook’n<\/span><b>0\.0/);
    assert.match(html, /prop-vs-label">Kook’n<\/span><b>68\.0/);
    assert.doesNotMatch(html, /Held Only|Malformed|999|99\.5|under review|>Rec yds<|>Rec<|not enough recent games/i);
  }
});

test('listed unavailable skill players stay visible while their projections are held', async () => {
  const { api, factory } = loadBrowserApi();
  const g = { ...slate()[1], league: 'NFL', home: { ...slate()[1].home, abbr: 'NYG' } };
  const detail = { ...g, picks: [], props: { capturedAt: new Date().toISOString(), lines: { '4696981': { car: [15.5], rushYds: [55.5] } } },
    teams: { away: { injuries: [] }, home: { injuries: [{
      id: '4696981', name: 'Cam Skattebo', position: 'RB', depthRole: 'starter', status: 'Out'
    }] } },
    forecast: { players: { away: { players: [] }, home: { players: [{
      id: '4040761', name: 'Devin Singletary', pos: 'RB', carries: [14.2, 6.6, 21.8], rushYds: [52, 11.8, 92.2]
    }] } } } };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [] } : detail });
  const html = unesc(await factory(ctx).game({ id: g.id }));
  assert.match(html, /NYG player props · 2/);
  assert.match(html, /Cam Skattebo/);
  assert.match(html, /<span class="badge warn">Out<\/span>/);
  assert.match(html, /prop-vs-label">Kook’n<\/span><b>Held/);
  assert.match(html, /Out · no edge/);
  assert.match(html, /#player\/NFL\/4696981/);
  assert.match(html, /prop-vs-label">Book<\/span><b>15\.5/);
  assert.match(html, /prop-vs-label">Book<\/span><b>55\.5/);
  assert.match(html, /#player\/NFL\/4696981\?stat=rushYds&amp;line=55\.5&amp;direction=over/);
  assert.match(html, /Devin Singletary[\s\S]*prop-vs-label">Kook’n<\/span><b>52\.0[\s\S]*prop-vs-label">Kook’n<\/span><b>14\.2/);
  const featuredRb = (html.split('RB · featured')[1] || '').split('</table>')[0];
  assert.match(featuredRb, /Devin Singletary/);
  assert.match(featuredRb, /Cam Skattebo/);
  const camRow = (html.split('Cam Skattebo')[1] || '').split('</tr>')[0];
  assert.doesNotMatch(camRow, /prop-vs-label">Kook’n<\/span><b>\d/);
});

test('a priced roster player stays visible when the injury feed drops him from the matchup', async () => {
  const { api, factory } = loadBrowserApi();
  const g = { ...slate()[1], league: 'NFL', home: { ...slate()[1].home, id: '19', abbr: 'NYG' } };
  const detail = { ...g, picks: [], props: { capturedAt: new Date().toISOString(), lines: {
      '4696981': { car: [16.5], rushYds: [63.5] }
    } }, teams: { away: { injuries: [] }, home: { injuries: [] } },
    forecast: { players: { away: { players: [] }, home: { players: [{
      id: '4040761', name: 'Devin Singletary', pos: 'RB', carries: [14.2, 6.6, 21.8], rushYds: [52, 11.8, 92.2]
    }] } } } };
  const ctx = contextFor(api, [g], { get: async path => {
    if (path === 'app/today.json') return { games: [g], picks: [] };
    if (path === 'app/players/NFL.json') return { players: [['4696981','Cam Skattebo','RB','19','NYG','2026-10-25',14]] };
    return detail;
  } });
  const html = unesc(await factory(ctx).game({ id: g.id }));
  assert.match(html, /NYG player props · 2/);
  const featuredRb = (html.split('RB · featured')[1] || '').split('</table>')[0];
  assert.match(featuredRb, /Cam Skattebo/);
  assert.match(featuredRb, /Projection held/);
  assert.match(featuredRb, /Book<\/span><b>63\.5[\s\S]*Kook’n<\/span><b>Held/);
  assert.match(html, /#player\/NFL\/4696981\?stat=rushYds&amp;line=63\.5&amp;direction=over/);
});

test('a comparison line never replaces the visible projection uncertainty range', async () => {
  const { api, factory } = loadBrowserApi();
  const g = slate()[1];
  const detail = { ...g, picks: [], teams: { home: { injuries: [], form: [] }, away: { injuries: [], form: [] } },
    v2: { ...g.v2, range: { margin: [-3, 13], total: [41, 63] } },
    favoriteLines: [], modelReads: [], seasonTrends: [], props: { lines: { '1': { rushYds: [44.5] } } },
    forecast: { players: { home: { players: [{ id: '1', name: 'White fixture', pos: 'RB', rushYds: [32.9, 2.9, 62.9] }] }, away: { players: [] } } } };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [], freshness: {} } : detail });
  const html = unesc(await factory(ctx).game({ id: g.id }));
  assert.match(html, /Research only/);
  assert.match(html, /prop-vs-label">Book<\/span><b>44\.5[\s\S]*prop-vs-label">Kook’n<\/span><b>32\.9[\s\S]*Projection gap[\s\S]*-11\.6[\s\S]*Kook’n range 3–63/);
  assert.match(html, /#player\/CFB\/1\?stat=rushYds&amp;line=44\.5&amp;direction=over/);
  assert.match(html, /Range means model uncertainty/);
  assert.match(html, /80% range:[^<]+total 41 to 63 points/);
});

test('football stat cells keep the displayed threshold, odds and chart side together', async () => {
  const { api, factory } = loadBrowserApi();
  const g = { ...slate()[1], kickoff: new Date(Date.now() + 3600000).toISOString() };
  const observedAt = new Date().toISOString();
  const different = { athleteId: '1', stat: 'rushYds', line: 41.5, direction: 'under', odds: -118, book: 'FanDuel', observedAt };
  const matching = { ...different, line: 44.5, direction: 'over', odds: -109, book: 'DraftKings', state: 'open' };
  const detail = { ...g, teams: {}, modelReads: [different], lines: [],
    props: { capturedAt: observedAt, provider: 'DraftKings', lines: { '1': { rushYds: [44.5] } } },
    forecast: { players: { home: { players: [{ id: '1', name: 'Test Runner', pos: 'RB', rushYds: [48, 30, 70] }] } } } };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [] } : detail });
  const cell = async () => (await factory(ctx).game({ id: g.id })).match(/<a class="prop-cell[^>]*href="[^"]*stat=rushYds[^>]*>[\s\S]*?<\/a>/)?.[0] || '';
  assert.match(await cell(), /line=41\.5&amp;direction=under&amp;book=FanDuel[\s\S]*U -118 · FanDuel/);
  assert.doesNotMatch(await cell(), /44\.5|Odds unavailable/);
  different.priceSuspect = true;
  assert.match(await cell(), /line=44\.5&amp;direction=over&amp;book=DraftKings[\s\S]*Odds unavailable/);
  delete different.priceSuspect;
  detail.lines = [matching];
  assert.match(await cell(), /line=44\.5&amp;direction=over&amp;book=DraftKings[\s\S]*O -109 · DraftKings/);
  matching.observedAt = new Date(Date.now() - 5 * 3600000).toISOString();
  assert.match(await cell(), /line=41\.5/);
  detail.modelReads = [];
  assert.match(await cell(), /Earlier quote · checked/);
});

test('a current RB receptions lean is highlighted in the featured player table', async () => {
  const { api, factory } = loadBrowserApi();
  const g = { ...slate()[1], league: 'NFL', kickoff: new Date(Date.now() + 3600000).toISOString() };
  const quote = { athleteId: '4241416', player: 'Chuba Hubbard', kind: 'player', stat: 'rec',
    title: 'Chuba Hubbard over 3.5 receptions', line: 3.5, direction: 'over', odds: 113,
    book: 'DraftKings', observedAt: new Date().toISOString(), chance: .50, needs: .47, belowBar: true };
  const detail = { ...g, teams: {}, picks: [], lines: [{ ...quote, book: 'FanDuel', odds: -105 }],
    favoriteLines: [quote], forecast: { players: { home: { players: [{ id: '4241416', name: 'Chuba Hubbard',
      pos: 'RB', rushYds: [68.8, 20, 118], carries: [16.5, 8, 25], receptions: [3.6, .8, 6.3] }] } } } };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [] } : detail });
  const featured = async () => (await factory(ctx).game({ id: g.id })).split('RB · featured')[1].split('</table>')[0];
  const current = await featured();
  assert.match(current, /Chuba Hubbard[\s\S]*data-stat="Rec"><a class="prop-cell liked"[^>]*stat=rec&amp;line=3\.5&amp;direction=over&amp;book=DraftKings[\s\S]*O \+113 · DraftKings/);
  assert.doesNotMatch(current, /Research lean|lean-tag/, 'a model lean is never labeled as one (owner, Nov 30)');
  quote.observedAt = new Date(Date.now() - 5 * 3600000).toISOString();
  assert.doesNotMatch(await featured(), /data-stat="Rec"|Research lean/);
});

test('a football pricing-only player stays visible and opens the captured market', async () => {
  const { api, factory } = loadBrowserApi();
  const g = { ...slate()[1], kickoff: new Date(Date.now() + 3600000).toISOString() };
  const quote = { athleteId:'42', stat:'rushYds', line:27.5, direction:'under', odds:-112, book:'FanDuel',
    observedAt:new Date().toISOString(), state:'open' };
  const detail = { ...g, teams:{}, picks:[], lines:[quote] };
  const ctx = contextFor(api, [g], { get:async path => {
    if (path === 'app/today.json') return {games:[g],picks:[]};
    if (path === 'app/players/CFB.json') return {players:[['42','Catalog Runner','RB',g.home.id,g.home.abbr]]};
    return detail;
  } });
  const html = await factory(ctx).game({id:g.id});
  assert.match(html, /Catalog Runner[\s\S]*line=27\.5&amp;direction=under&amp;book=FanDuel[\s\S]*Kook’n<\/span><b>Held[\s\S]*U -112 · FanDuel/);
  quote.state='closed';
  assert.doesNotMatch(await factory(ctx).game({id:g.id}), /Catalog Runner/);
});

test('a game opens with its posted bet and honest book/model lines, even when Today has dropped that bet', async () => {
  const { api, factory } = loadBrowserApi();
  const g = slate()[1];
  const pick = { id: 'posted-iowa-style', gameId: g.id, league: 'CFB', kind: 'gamePicks', marketType: 'total',
    title: 'Pitt at Georgia Southern under 53.5', displayTitle: 'Pitt at Georgia Southern under 53.5',
    direction: 'under', line: 53.5, odds: -110, book: 'DraftKings', kickoff: g.kickoff,
    status: 'active', posted: true, publishedAt: new Date(Date.now() - 3600000).toISOString() };
  const detail = { ...g, picks: [pick], teams: { home: { injuries: [], form: [] }, away: { injuries: [], form: [] } },
    favoriteLines: [], modelReads: [], seasonTrends: [], props: { lines: {} } };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [], freshness: {} }
    : path === `app/games/${g.id}.json` ? detail : (() => { throw new Error('no ' + path); })() });
  const html = unesc(await factory(ctx).game({ id: g.id }));
  assert.match(html, /Official picks in this game/);
  assert.match(html, /Pitt at Georgia Southern under 53\.5/);
  assert.ok(html.indexOf('class="proj big"') < html.indexOf('Official picks in this game'), 'the compact matchup card leads the official pick rows');
  assert.match(html, /<span class="h">Kook’n<\/span><span class="h">Book[\s\S]*PITT -4\.6[\s\S]*PITT -4/);
  assert.match(html, /50\.5[\s\S]*53\.5/);
  assert.match(html, /View original ticket/);
  assert.doesNotMatch(html, /No official bet in this game/);
  assert.match(html, /No additional current research line clears my price check\. The posted ticket above stays on the record/);
});

test('a game page excludes a fun ticket that contains games from the rest of the slate', async () => {
  const { api, factory } = loadBrowserApi();
  const g = slate()[1];
  const other = slate()[0];
  const fun = { id: 'fun-multi', gameIds: [g.id, other.id], league: 'CFB', kind: 'parlay', parlayType: 'lotto',
    title: '5-leg fun ticket', odds: 2500, book: 'FanDuel', kickoff: g.kickoff, status: 'active', posted: true,
    legs: [{ gameId: g.id, title: 'Pitt under 53.5' }, { gameId: other.id, title: 'Other game over 44.5' }] };
  const detail = { ...g, picks: [fun], teams: { home: { injuries: [], form: [] }, away: { injuries: [], form: [] } },
    favoriteLines: [], modelReads: [], seasonTrends: [], props: { lines: {} } };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [fun], freshness: {} }
    : path === `app/games/${g.id}.json` ? detail : (() => { throw new Error('no ' + path); })() });
  const html = unesc(await factory(ctx).game({ id: g.id }));
  assert.doesNotMatch(html, /Official picks in this game|5-leg fun ticket|Other game over 44\.5/);
  assert.match(html, /No official bet in this game/);
});

test('injuries group listed starters, depth and unknown roles without guessing from status', async () => {
  const { api, factory } = loadBrowserApi();
  const g = {...slate()[4], league:'NFL'};
  const list = [{name:'Starting Guard',position:'G',status:'Out',depthRole:'starter'},
    {name:'Rotation Guard',position:'G',status:'Out',depthRole:'depth'},
    {name:'Unknown Guard',position:'G',status:'Out'}];
  const detail = {...g,picks:[],favoriteLines:[],modelReads:[],seasonTrends:[],props:{lines:{}},
    teams:{home:{injuries:list,form:[]},away:{injuries:[],form:[]}}};
  const ctx = contextFor(api,[g],{get:async path => path === 'app/today.json' ? {games:[g],picks:[],freshness:{}} : detail});
  const html = unesc(await factory(ctx).game({id:g.id}));
  assert.match(html,/Listed starters · 1<\/h3>[\s\S]*Starting Guard/);
  assert.match(html,/Depth \/ rotation · 1<\/h3>[\s\S]*Rotation Guard/);
  assert.match(html,/Role unconfirmed · 1<\/h3>[\s\S]*Unknown Guard/);
  assert.match(html,/not confirmed tonight/);
});

test('an injured-reserve player left on a depth chart is never promoted as next up', async () => {
  const { api, factory } = loadBrowserApi();
  const g = { ...slate()[4], home: team('26', 'SEA', 'Seattle Seahawks', 10, 10), away: team('7', 'DEN', 'Denver Broncos', 10, 10) };
  const rb = id => ({ id, name: id === 'charb' ? 'Zach Charbonnet' : id === 'price' ? 'Jadarian Price' : 'Robert Henry Jr.', pos: 'RB', carries: [5, 2, 9] });
  const detail = { ...g, picks: [], favoriteLines: [], modelReads: [], seasonTrends: [], props: { lines: {} },
    forecast: { players: { away: { players: [] }, home: { players: [rb('henry')] } } },
    teams: { away: { injuries: [], form: [] }, home: {
      injuries: [{ id: 'charb', name: 'Zach Charbonnet', position: 'RB', status: 'Out', injury: 'Knee' }], form: [], depthUsage: {},
      depthChart: { checkedAt: new Date().toISOString(), positions: [{ key: 'rb', label: 'RB', group: 'RB', players: [
        { id: 'charb', name: 'Zach Charbonnet' },
        { id: 'price', name: 'Jadarian Price', availability: { status: 'Injured Reserve', unavailable: true } },
        { id: 'henry', name: 'Robert Henry Jr.', availability: { status: 'Active', unavailable: false } },
      ] }] },
    } } };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [], freshness: {} }
    : path === `app/games/${g.id}.json` ? detail : (() => { throw new Error('no ' + path); })() });
  const html = unesc(await factory(ctx).game({ id: g.id }));
  assert.match(html, /Jadarian Price · INJURED RESERVE/);
  assert.match(html, /Robert Henry Jr\. · NEXT UP/);
  assert.doesNotMatch(html, /Jadarian Price · NEXT UP/);
});

test('a game without a bet shows the current lines without presenting a model gap as a pick', async () => {
  const { api, factory } = loadBrowserApi();
  const g = slate()[1];
  const detail = { ...g, picks: [], teams: { home: { injuries: [], form: [] }, away: { injuries: [], form: [] } },
    favoriteLines: [], modelReads: [], seasonTrends: [], props: { lines: {} } };
  const render = async row => unesc(await factory(contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [], freshness: {} }
    : path === `app/games/${g.id}.json` ? row : (() => { throw new Error('no ' + path); })() })).game({ id: g.id }));
  const empty = await render(detail);
  assert.match(empty, /No official bet in this game/);
  assert.match(empty, /No captured main-line price and supported probability/);
  assert.match(empty, /<span class="h">Kook’n<\/span><span class="h">Book[\s\S]*50\.5[\s\S]*53\.5/);
  assert.ok(empty.indexOf('class="proj big"') < empty.indexOf('No official bet in this game'));
  const watched = await render({ ...detail, favoriteLines: [{ id: 'f1', sourceId: 'f1', kind: 'game',
    title: 'Pitt at Georgia Southern under 53.5', odds: -110, book: 'DraftKings', line: 53.5,
    market: 'total points', direction: 'under', chance: 0.55, needs: 0.524, edge: 2.6,
    observedAt: new Date(Date.now() - 600000).toISOString() }] });
  assert.match(watched, /Price-checked lines worth a look/);
  assert.match(watched, /under 53\.5 · -110 DraftKings/);
  assert.match(watched, /See the research/);
  const belowBar = await render({ ...detail, favoriteLines: [{ id: 'f2', sourceId: 'f2', kind: 'game', belowBar: true,
    holdReason: 'Positive value, but below the official-play bar.', title: 'Pitt +3.5', odds: -110,
    book: 'DraftKings', line: 3.5, market: 'point spread', direction: 'home', chance: 0.54,
    needs: 0.524, edge: 1.6, observedAt: new Date(Date.now() - 600000).toISOString() }] });
  assert.match(belowBar, /What I like most here \(research only\)/);
  assert.match(belowBar, /Strongest current lean · not a best bet/);
  assert.match(belowBar, /Positive value, but below the official-play bar/);
  const refused = await render({ ...detail, favoriteLines: [{ title: 'Pitt over 53.5', odds: -110,
    book: 'DraftKings', chance: 0.51, needs: 0.524, edge: -1.4,
    observedAt: new Date(Date.now() - 600000).toISOString() }] });
  assert.match(refused, /our chance is 51%; this price needs 52%/);
  assert.doesNotMatch(refused, /Price-checked lines worth a look|Current prices where my estimated chance is above/);
  const expired = await render({ ...detail, favoriteLines: [{ title: 'Pitt over 53.5', odds: -110,
    book: 'DraftKings', chance: 0.55, needs: 0.524,
    observedAt: new Date(Date.now() - 5 * 3600000).toISOString() }] });
  assert.match(expired, /Pitt over 53.5 · -110 DraftKings: the quote captured/);
  assert.match(expired, /outside the current-price window/);
  assert.doesNotMatch(expired, /Price-checked lines worth a look|Strongest current lean/);
  const held = await render({ ...detail, modelReads: [{ title: 'Pitt over 53.5', odds: -110,
    book: 'DraftKings', chance: null, warnings: ['Current player availability is unverified.'],
    observedAt: new Date(Date.now() - 600000).toISOString() }] });
  assert.match(held, /Current player availability is unverified/);

  const stale = await render({ ...detail, market: { ...detail.market, retrievedAt: new Date(Date.now() - 6 * 3600000).toISOString() } });
  assert.match(stale, /Reference lines · check a current price/);
  assert.doesNotMatch(stale, /checked \d+ min ago/);
});

test('a game link may carry a #why anchor and the record a calendar address', () => {
  const { model: M } = require('../site/app.js');
  assert.deepEqual(M.resolve('#game/CFB-2#why'), { view: 'game', id: 'CFB-2', anchor: 'why' });
  assert.deepEqual(M.resolve('#game/CFB-2'), { view: 'game', id: 'CFB-2', anchor: null });
  assert.equal(M.resolve('#record/calendar').anchor, 'calendar');
  assert.equal(M.resolve('#record/calendar').tab, 'official');
  assert.equal(M.canonical(M.resolve('#record/calendar')), null);
});

test('live scores and the team page render from the Games bundle', async () => {
  const { api, factory } = loadBrowserApi();
  const games = slate();
  const views = factory(contextFor(api, games, { maybe: async path => path === 'app/teams/CFB/1.json' ? { id: '1', name: 'Alabama', abbr: 'BAMA', games: [], defense: [] } : path === 'app/players/CFB.json' ? { season: 2026, players: [] } : null }));
  const live = await views.games({ tab: 'live' });
  assert.match(live, /<h1/);
  assert.doesNotMatch(live, /is not defined/);
  const teamPage = await views.team({ league: 'CFB', id: '1' });
  assert.match(teamPage, /<h1>Alabama<\/h1>/);
  assert.match(teamPage, /Blowout · gap 4/, 'the team page cards carry the same badge');
});

test('matchup first-quarter stats rank players and count verified zeroes', async () => {
  const { api, factory } = loadBrowserApi();
  const g = { ...slate().at(-1), id: 'NFL-1', league: 'NFL' };
  const log = (date, recYds) => ({ date, opp: '19', stats: { recYds } });
  const detail = { ...g, marketPlayers: [], firstQuarterPlayers: [
    { name: 'Lower Player', team: 'NYG', logs: [log('2026-11-01', 0), log('2026-10-25', 10)] },
    { name: 'Higher Player', team: 'JAX', logs: [log('2026-11-01', 30)] },
  ] };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [] } : detail });
  const html = await factory(ctx).game({ id: g.id });
  assert.match(html, /href="#game\/NFL-1#first-quarter"/);
  const panel = html.split('id="first-quarter"')[1].split('</section>')[0];
  assert.match(panel, /Receiving yards · 2 players[\s\S]+Higher Player[\s\S]+Lower Player/);
  assert.match(panel, /Season avg <b>5<\/b> · Last 2 avg <b>5<\/b> · 2 games/);
  assert.match(panel, /2026-11-01[^<]*<b>0<\/b>/);
});
