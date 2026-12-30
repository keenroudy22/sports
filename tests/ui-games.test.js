'use strict';
/* The Games bundle (app-games.js): the game board, the game page with "Why my number differs",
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

test('prop rows and the odds board fit a phone instead of widening the page', () => {
  const css = fs.readFileSync('site/app.css', 'utf8');
  assert.match(css, /\.pr-teams \{[^}]*repeat\(auto-fit, minmax\(min\(100%, 340px\), 1fr\)\)/, 'one column of players on a phone');
  assert.match(css, /\.pr \{[^}]*min-width: 0;/);
  assert.match(css, /\.pr-line \{[^}]*grid-template-columns: minmax\(0, 1fr\) auto;/, 'the prop words wrap before the prices move');
  assert.match(css, /\.mk \{[^}]*grid-template-columns: minmax\(0, 1fr\) repeat\(3, minmax\(58px, auto\)\)/);
  assert.match(css, /@media \(max-width: 420px\) \{ \.mk:not\(\.has-score, \.no-lines\) \.mk-name \{ display: none; \} \.mk:not\(\.has-score, \.no-lines\) \.mk-abbr \{ display: block; \}/,
    'long team names become abbreviations beside three columns of odds');
  assert.match(css, /\.table-wrap \{[^}]*overflow-x: auto/, 'stat tables scroll inside their own box');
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

/* One football game page from a detail file. `extra` changes the game; `files` adds other stored files. */
const footballPage = async (detail, extra = {}, files = {}) => {
  const { api, factory } = loadBrowserApi();
  const base = slate()[1];
  const g = { ...base, kickoff: new Date(Date.now() + 2 * 3600000).toISOString(), ...extra, home: { ...base.home, ...extra.home }, away: { ...base.away, ...extra.away } };
  const ctx = contextFor(api, [g], { get: async path => path === 'app/today.json' ? { games: [g], picks: [], freshness: {} }
    : path === `app/games/${g.id}.json` ? { ...g, picks: [], teams: {}, ...detail } : path in files ? files[path] : (() => { throw new Error('no ' + path); })() });
  return { html: unesc(await factory(ctx).game({ id: g.id })), game: g };
};
const quote = (athleteId, stat, line, extra = {}) => ({ athleteId, stat, line, direction: 'over', odds: -110, book: 'DraftKings',
  state: 'open', observedAt: new Date(Date.now() - 120000).toISOString(), ...extra });
const play = (extra = {}) => ({ id: 'mine', gameId: 'CFB-2', gameIds: ['CFB-2'], league: 'CFB', lane: 'best_bet', kind: 'player', riskUnits: 1, odds: -110, book: 'DraftKings',
  kickoff: new Date(Date.now() + 2 * 3600000).toISOString(), status: 'active', posted: true, publishedAt: new Date(Date.now() - 3600000).toISOString(), ...extra });
/* Each prop row as a reader sees it, "62.5 rushing yards O −110 · U −112", with its chart link. */
const lineRows = html => [...html.matchAll(/<a class="pr-line[^"]*" href="([^"]*)"><span class="pr-m">([\s\S]*?)<\/span><span class="pr-o num">([^<]*)<\/span>/g)]
  .map(([, href, what, price]) => ({ href: href.replace(/&amp;/g, '&'), text: `${what.replace(/<[^>]+>/g, '')} ${price}` }));
/* The matchup card's odds in reading order: away spread, total, win, then home. */
const oddsCells = html => [...html.matchAll(/<span class="mk-c">([\s\S]*?)<\/span>/g)].map(m => m[1].replace(/<\/b><small/g, '</b> <small').replace(/<[^>]+>/g, ''));
const playerCard = (html, id) => (html.match(/<article class="pr">[\s\S]*?<\/article>/g) || []).find(card => card.includes(`/${id}"`)) || '';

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

test('Favorite Lines never shows the model side against a game line we posted', async () => {
  /* Owner, Dec 5: the lotto had Miami's moneyline while the review list showed Wake Forest's. */
  const { api, factory } = loadBrowserApi();
  const matchup = game('CFB-70', team('1', 'MIA', 'Miami', 2, 3), team('2', 'WAKE', 'Wake Forest', 4, 5), -3, 58.5, -2.5, 53.5);
  const other = game('CFB-71', team('3', 'TOL', 'Toledo', 2, 3), team('4', 'BUFF', 'Buffalo', 4, 5), -7, 50, 9, 56);
  const day = C.dayOf(matchup.kickoff);
  const observedAt = new Date(Date.now() - 120000).toISOString();
  const line = (g, side, market, title, extra = {}) => ({ id: title, league: 'CFB', gameId: g.id, kickoff: g.kickoff, side, market,
    title, state: 'open', book: 'DraftKings', odds: 130, observedAt, grade: { calibrated: true, tier: 'lean', edge: 4, projection: 0.6 }, ...extra });
  const lotto = { id: 'lotto', posted: true, status: 'active', league: 'CFB', gameId: other.id, odds: 3580, book: 'DraftKings',
    legs: [{ gameId: matchup.id, marketType: 'moneyline', market: 'moneyline', direction: 'home', team: '1', title: 'Miami moneyline' }] };
  const lines = [line(matchup, 'away', 'moneyline', 'WAKE moneyline'), line(matchup, 'away', 'point spread', 'WAKE +3'),
    line(matchup, 'home', 'moneyline', 'MIA moneyline', { odds: -155 }), line(matchup, null, 'total points', 'Under 58.5'),
    line(other, 'away', 'point spread', 'BUFF +7')];
  const ctx = contextFor(api, [matchup, other], { etDay: () => day, get: async () => ({ games: [matchup, other], picks: [lotto] }),
    lineData: async () => ({ lines }) });
  const review = unesc(await factory(ctx).games(api.model.resolve(`#games/favorites?sport=CFB&date=${day}&view=review`)));
  assert.doesNotMatch(review, /WAKE moneyline|WAKE \+3/);
  assert.match(review, /MIA moneyline/);
  assert.match(review, /Under 58\.5/);
  assert.match(review, /BUFF \+7/, 'another game keeps both sides');
  const matchups = unesc(await factory(ctx).games(api.model.resolve(`#games/favorites?sport=CFB&date=${day}&view=matchups`)));
  assert.doesNotMatch(matchups, /WAKE/);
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
  const html = unesc(await factory(ctx).games({ tab: 'favorites', review: false, league: 'CFB' }));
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
  const html = unesc(await factory(ctx).games({ tab: 'favorites', review: false, league: 'ALL' }));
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
  assert.equal(api.model.resolve('#games/favorites').review, undefined, 'the short list opens first');
  assert.equal(api.model.resolve('#games/favorites?view=review').review, true);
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

test('the short Favorite lines list leads with our plays, then only lines with a reason, a price and his last games', async () => {
  const { api, factory } = loadBrowserApi();
  const tip = kickoff(3), checkedAt = new Date(Date.now() - 600000).toISOString();
  const line = { league: 'NBA', gameId: 'NBA-5', kickoff: tip, athleteId: '10', name: 'Role Man', matchup: 'Away at Home', stat: 'pts', statName: 'points',
    direction: 'over', line: 15.5, odds: -110, book: 'DraftKings', checkedAt, kind: 'gap', reason: 'DraftKings has 15.5 and FanDuel has 17.5.',
    other: { book: 'FanDuel', line: 17.5, odds: -105 }, last10: [20, 10, 20, 20, 20, 20, 20, 20, 20, 20], move: [['2026-12-30T01:00:00Z', 14.5], ['2026-12-30T12:00:00Z', 15.5]] };
  const play = { id: 'NBA-play', gameId: 'NBA-6', league: 'NBA', kickoff: tip, posted: true, status: 'active', lane: 'best_bet', kind: 'props', athleteId: '9', player: 'Our Guy',
    displayTitle: 'Our Guy OVER 5.5 assists', market: 'ast', marketType: 'prop', direction: 'over', line: 5.5, odds: -115, book: 'FanDuel', quotedAt: checkedAt };
  const page = async (lines, picks, route = { tab: 'favorites' }) => unesc(await factory(contextFor(api, [], { etDay: () => C.dayOf(tip), get: async () => ({ games: [], picks }),
    maybe: async path => path === 'app/best-lines.json' ? { lines } : null })).games(route));
  const html = await page([line, { ...line, athleteId: '11', name: 'Old Price', checkedAt: new Date(Date.now() - 5 * 3600000).toISOString() }], [play]);
  assert.ok(html.indexOf('Our plays today') > -1 && html.indexOf('Our Guy') < html.indexOf('Role Man'), 'ours first');
  assert.match(html, /Role Man over 15\.5<\/b><small>points · Away at Home/);
  assert.match(html, /DraftKings has 15\.5 and FanDuel has 17\.5\./);
  assert.match(html, /Over 15\.5 in 9 of his last 10/);
  assert.match(html, /Line moved from 14\.5 to 15\.5/);
  assert.match(html, /FanDuel: 17\.5 at/);
  assert.doesNotMatch(html, /Old Price|Kook’n [\d.]+|model/, 'nothing stale and no projection');
  assert.match(await page([], []), /Nothing on the list right now/);
  assert.doesNotMatch(await page([line], [], { tab: 'favorites', league: 'NFL' }), /Role Man/);
});

test('a toss-up wears no PICK badge, and small-school college games fold up under the big ones', async () => {
  const { api, factory } = loadBrowserApi();
  const tip = kickoff(3);
  const cbb = { games: Array.from({ length: 7 }, (_, i) => ({ id: `CBB-${i}`, kickoff: tip, big: i === 6 ? 2.5 : 0,
    teams: { home: { id: `${i}1`, name: `Home${i}`, shortName: `Home${i}`, abbreviation: `H${i}` }, away: { id: `${i}2`, name: `Away${i}`, shortName: `Away${i}`, abbreviation: `A${i}` } },
    projection: { home: 70.4, away: 70, margin: .4, total: 140.4, winProb: .51 } })) };
  const ctx = contextFor(api, [], { allPicks: async () => [], get: async () => ({ games: [], picks: [] }), maybe: async path => path === 'app/cbb.json' ? cbb : null });
  ctx.state.league = 'ALL';
  const html = unesc(await factory(ctx).games({ tab: 'upcoming' }));
  assert.doesNotMatch(html, /gb-badge|class="gb-team pick"/);
  assert.equal((html.match(/<article class="gb-card/g) || []).length, 4);
  assert.ok(html.indexOf('Home6') < html.indexOf('Home0'), 'the big game leads');
  assert.equal((html.match(/class="today-game-row/g) || []).length, 3);
});

test('the game board highlights the winner pick, upset alerts, leans with daylight, posted plays and the real records', async () => {
  const { api, factory } = loadBrowserApi();
  const games = slate();
  games[1] = { ...games[1], market: { ...games[1].market, homeML: -180, awayML: 155 } };
  games[3] = { ...games[3], v2: { ...games[3].v2, margin: -2, total: 47, winProb: 0.45 } };   // UF by 2 while the book has UK -3
  const model = { live: [{ league: 'CFB', model: 'v2.1', season: 2026, summary: { winner: [301, 142, 0], upset: [40, 51, 0], side: [214, 222, 7], ou: [205, 236, 0] } }] };
  const picks = [{ id: 'CFB-posted', gameIds: ['CFB-2'], title: 'PITT -4', league: 'CFB', kickoff: games[1].kickoff },
    { id: 'NBA-ticket', title: 'Daily Double at DraftKings', legs: [{ gameId: 'CFB-3', title: 'Ohio State moneyline' }] },
    { id: 'community', community: true, gameIds: ['CFB-1'], title: 'Friend slip' }];
  const ctx = contextFor(api, games, { get: async path => path === 'app/today.json' ? { games, picks: [], model } : null, allPicks: async () => picks });
  ctx.state.games.upDay = 'all';
  const html = unesc(await factory(ctx).games({ tab: 'upcoming' }));
  assert.match(html, /<h1>Game board<\/h1>/);
  assert.match(html, /aria-current="page">Board</);
  const card = id => { const at = html.indexOf(`class="gb-top" href="#game/${id}"`); return html.slice(html.lastIndexOf('<article', at), html.indexOf('</article>', at)); };
  const bama = card('CFB-1');
  assert.match(bama, /class="gb-team pick"[^]*Alabama<span class="gb-badge">PICK<\/span>/, 'the projected winner is the highlighted pick');
  assert.match(bama, /<b>BAMA -28<\/b><span>Kook'n BAMA -24\.0<\/span><em class="gb-lean">Lean USA \+28<\/em>/, 'four points of daylight leans to the dog');
  assert.match(bama, /<b>55\.5<\/b><span>Kook'n 52\.0<\/span><em class="gb-lean">Lean Under<\/em>/);
  assert.doesNotMatch(bama, /Upset alert|On the card/, 'a friend slip is not our play');
  assert.match(card('CFB-2'), /PITT -4<\/b><span>Kook'n PITT -4\.6<\/span><em class="gb-lean none">Close to Vegas<\/em>/, 'six tenths of a point is no lean');
  assert.match(card('CFB-2'), /gb-flag on">On the card[^]*<b>On the card<\/b> · PITT -4/);
  assert.match(card('CFB-2'), /<small>To win<\/small><b>PITT -180<\/b><span>[A-Z]+ \+155<\/span><em class="gb-lean">Pick PITT<\/em>/, 'the third box says which team we pick and its price (owner, Dec 4: "what is this box for?")');
  assert.match(card('CFB-3'), /Ohio State moneyline \(Daily Double\)/);
  assert.match(gamesSource, /\.gb-top::after \{ content:""; position:absolute; inset:0; z-index:1;/, 'the whole card opens the game page (owner, Dec 4)');
  const upset = card('CFB-4');
  assert.match(upset, /class="gb-card is-up"[^]*Upset alert/, 'our winner is the book underdog');
  assert.match(upset, /Florida<span class="gb-badge">PICK/);
  assert.match(upset, /Vegas favorite: <b>UK<\/b>/);
  assert.match(html, /class="gb-spot"[^]*UF at UK<\/b><span>Upset alert: UF/);
  assert.match(html, /<small>Winner picks<\/small><b>68%<\/b><i>301–142<\/i>/);
  assert.match(html, /<small>Upset alerts<\/small><b>44%<\/b><i>40–51<\/i>/);
  assert.match(html, /<small>Spread leans<\/small><b>49%<\/b>/);
  assert.match(html, /this season, posted before kickoff\. Winner picks only has to name the team that won, and the Vegas favorite won 70% of the same games\./);
  assert.match(html, /Our bets are on <a href="#record">Results ›<\/a>/);
  assert.doesNotMatch(html, /gb-stat good/, 'picking winners is not an edge, so it is not green (owner, Dec 4)');
  assert.match(html, /<h2>College football · 4<\/h2>/);
  for (const word of ['desk', 'scan', 'automated', 'pipeline', 'calibration', 'model weights']) assert.ok(!new RegExp(`\\b${word}\\b`, 'i').test(html), word);
});

test('board leans and upset alerts need a line checked within four hours; an older line shows its age instead', async () => {
  const { api, factory } = loadBrowserApi();
  const old = new Date(Date.now() - 5 * 3600000).toISOString();
  const games = slate().map(g => ({ ...g, market: { ...g.market, retrievedAt: old, homeML: -400, awayML: 300, spreadOpen: g.market.spread + 1 } }));
  games[3] = { ...games[3], v2: { ...games[3].v2, margin: -2 } };
  const ctx = contextFor(api, games, { allPicks: async () => [] });
  ctx.state.games.upDay = 'all';
  const html = unesc(await factory(ctx).games({ tab: 'upcoming' }));
  assert.match(html, /Old line · no lean/);
  assert.doesNotMatch(html, /gb-lean">Lean|Upset alert|Vegas: /, 'no lean, upset call or fair chance from a five-hour-old line');
  assert.match(html, /class="gb-team pick"/, 'the projected winner still shows');
  assert.match(html, /DraftKings · 5 hours ago/);
  assert.match(html, /Opened: spread BAMA -27 → BAMA -28/, 'the move from the opening line is plain history');
  ctx.state.league = 'NFL';
  const nfl = unesc(await factory(ctx).games({ tab: 'upcoming' }));
  assert.match(nfl, /<h2>NFL · 1<\/h2>/);
  const blowout = { ...games[0], market: { book: 'DraftKings' }, v2: { ...games[0].v2, margin: 40, winProb: 0.9996 } };
  const sure = contextFor(api, [blowout, games[1]], { allPicks: async () => [] });
  sure.state.games.upDay = 'all';
  const sureHtml = unesc(await factory(sure).games({ tab: 'upcoming' }));
  assert.match(sureHtml, /Kook'n: <b>BAMA 99%<\/b>/, 'never shown as a sure thing');
  assert.ok(sureHtml.indexOf('href="#game/CFB-2"') < sureHtml.indexOf('class="gb-top" href="#game/CFB-1"'), 'a game with no line goes to the bottom');
  assert.doesNotMatch(nfl, /Alabama/);
});

test('my projected score stays in one closed fold, with every driver, a note only when a flag fired, and only the staleness line when stale', async () => {
  const { api, factory } = loadBrowserApi();
  const games = slate();
  const detailOf = g => ({ ...g, teams: { home: { injuries: [], form: [] }, away: { injuries: [], form: [] } }, favoriteLines: [], modelReads: [], seasonTrends: [], picks: [], props: { lines: {} } });
  const render = async g => unesc(await factory(contextFor(api, games, { get: async path => path === 'app/today.json' ? { games, picks: [], freshness: {} } : path === `app/games/${g.id}.json` ? detailOf(g) : (() => { throw new Error('no ' + path); })() })).game({ id: g.id }));
  const blowout = await render(games[0]);
  const fold = blowout.indexOf('<details class="more-box kt-numbers"');
  assert.ok(fold > -1);
  assert.match(blowout.slice(fold, fold + 160), /^<details class="more-box kt-numbers" data-box="numbers:CFB-1" id="model-vs"><summary>My projected score/, 'closed until the reader opens it');
  assert.match(blowout, /I don’t pick plays off it\. The book’s closing line has been as good or better\./);
  for (const ours of ['Kook’n line', 'Why my number differs', 'My number', 'BAMA -24.0']) {
    assert.ok(blowout.includes(ours), ours);
    assert.ok(blowout.indexOf(ours) > fold, `${ours} is only inside the fold`);
  }
  assert.match(blowout, /id="why"/);
  assert.match(blowout, /Alabama's offense ranks 2 of 136/);
  assert.match(blowout, /28-point-or-larger/);
  assert.doesNotMatch(blowout, /Numbers used/, 'the sentence carries its numbers; no debug suffix');
  assert.match(blowout, /<span class="h">My number<\/span>/);
  assert.ok(blowout.indexOf('Kook’n line') < blowout.indexOf('Why my number differs'), 'the plain comparison comes before the deeper explanation');
  assert.doesNotMatch(blowout, /My chance|Price needs|Research only · not a pick|Our number|our price check|Our side/, 'no chance or lean is sold from my own formula');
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

test('alternate lines keep their own side, number and price, and an old one is dropped', async () => {
  const observedAt = new Date().toISOString();
  const alternate = { player: 'Other Player', athleteId: '2', stat: 'recYds', direction: 'over', projection: 60, line: 39.5,
    odds: -240, book: 'DraftKings', alternate: true, observedAt };
  const detail = { lines: [quote('2', 'recYds', 49.5, { direction: 'under', odds: -115, pair: { over: -105, under: -115 } })],
    alternateLines: [alternate, { ...alternate, line: 29.5, direction: 'under', odds: 310 },
      { ...alternate, line: 19.5, observedAt: new Date(Date.now() - 5 * 3600000).toISOString() },
      { ...alternate, line: 9.5, odds: -2000 }],
    marketPlayers: [['2', 'Other Player', 'WR', '3', 'PITT']],
    picks: [play({ athleteId: '2', stat: 'recYds', direction: 'under', line: 49.5, odds: -112 })] };
  const { html, game: g } = await footballPage(detail);
  const alts = html.split('<summary>Alternate lines · 2</summary>')[1].split('</details>')[0];
  const rows = lineRows(alts);
  assert.deepEqual(rows.map(row => row.text), ['29.5 receiving yards U +310', '39.5 receiving yards O −240'], 'the over price never lands on the under we posted');
  assert.equal(rows[1].href, C.playerLineHref({ league: g.league, athleteId: '2', stat: 'recYds', line: 39.5, direction: 'over', book: 'DraftKings', gameId: g.id }));
  assert.doesNotMatch(alts, /My play|60(?:\.0)?|19\.5|-2000|−2000/);
});

test('a game page shows the lines a book has posted, with my number only beside a posted line', async () => {
  for (const league of ['NFL', 'CFB']) {
    const players = [
      { id: '1', name: 'Projected Only', pos: 'WR', recYds: [999, 900, 1000] },
      { id: '2', name: 'Quiet Receiver', pos: 'WR', recYds: [888, 800, 900], receptions: [7.7, 5, 9] },
      { id: '3', name: 'Priced Runner', pos: 'RB', carries: [15, 10, 20], rushYds: [777, 700, 800] },
    ];
    const { html, game: g } = await footballPage({ props: { lines: { '1': { recYds: [99.5] } } },
      forecast: { players: { home: { players }, away: { players: [] } } },
      recentValues: { '2': { recYds: [0, 41, 0, 12, 0, 22] }, '3': { rushYds: [-3, 80] } },
      lines: [quote('2', 'recYds', 11.5), quote('3', 'rushYds', 62.5), quote('3', 'recTds', .5), { ...quote('3', 'car', 14.5), line: null }] }, { league });
    assert.match(html, /<h2[^>]*>Player props<\/h2>/);
    assert.deepEqual(lineRows(html).map(row => row.text), ['62.5 rushing yards O −110', '11.5 receiving yards O −110'], `${g.league}: one row for each posted line`);
    assert.doesNotMatch(html, /Projected Only|99\.5|999|7\.7|15\.0|Kook’n range|Projection gap/, 'a number from my formula is never a line of its own');
    /* Owner, Dec 18: my number and its why sit under the book's line, in plain words. */
    assert.match(html, /<p class="pr-note"><b>My number: [\d.]+ receiving yards<\/b><br>Mine alone is 888, then halfway to the book’s [\d.]+\.<\/p>/, 'no targets stored, so no why is made up');
    assert.match(html, /<p class="pr-note"><b>My number: [\d.]+ rushing yards<\/b><br>Why: 15 carries, at 51\.8 yards a carry\. That makes 777, then halfway to the book’s [\d.]+\.<\/p>/);
    assert.match(html, /My number is the model’s estimate, not a play\. The book’s line has been closer more often\./);
    assert.match(html, /Last games, oldest first: 0, 41, 0, 12, 0, 22 against the 11\.5 line\. Over 11\.5 in 3 of his last 6\./, 'zeros count and the newest game is on the right');
    assert.match(html, /aria-label="Last 2 games: -3, 80"><i class="num">-3<\/i>/, 'a negative game stays negative');
  }
});

test('a player listed out stays on the page with his status, and no line is made up for him', async () => {
  const runners = [{ id: '4040761', name: 'Devin Singletary', pos: 'RB', rushYds: [52, 11.8, 92.2] }, { id: '4696981', name: 'Cam Skattebo', pos: 'RB' }];
  const out = { id: '4696981', name: 'Cam Skattebo', position: 'RB', depthRole: 'starter', status: 'Out', injury: 'Ankle' };
  const detail = { props: { lines: { '4696981': { car: [15.5], rushYds: [55.5] } } }, teams: { home: { injuries: [out] }, away: { injuries: [] } },
    forecast: { players: { away: { players: [] }, home: { players: runners } } }, lines: [quote('4040761', 'rushYds', 49.5), quote('4696981', 'rushYds', 55.5)] };
  const { html } = await footballPage(detail, { league: 'NFL' });
  const cam = playerCard(html, '4696981');
  assert.match(cam, /Cam Skattebo[\s\S]*<span class="badge warn">Out<\/span>/, 'his status sits beside his line');
  assert.deepEqual(lineRows(cam).map(row => row.text), ['55.5 rushing yards O −110']);
  assert.doesNotMatch(playerCard(html, '4040761'), /badge warn/);
  detail.lines.pop();
  const unpriced = (await footballPage(detail, { league: 'NFL' })).html;
  assert.equal(playerCard(unpriced, '4696981'), '', 'a leftover reference number is not shown as a line');
  assert.doesNotMatch(unpriced, /55\.5|15\.5/);
  assert.match(unpriced, /Injury report[\s\S]*<span class="badge warn">Out<\/span><b>Cam Skattebo<\/b> <span class="muted">RB · ankle<\/span>/, 'he is still listed');
});

test('a priced roster player stays on his own team when the injury feed and my forecast both miss him', async () => {
  const { html, game: g } = await footballPage({ lines: [quote('4696981', 'rushYds', 63.5), quote('999', 'rushYds', 70.5)],
    forecast: { players: { away: { players: [] }, home: { players: [{ id: '4040761', name: 'Devin Singletary', pos: 'RB', rushYds: [52, 11.8, 92.2] }] } } } },
  { league: 'NFL', home: { id: '19', abbr: 'NYG', name: 'Giants' } }, { 'app/players/NFL.json': { players: [
    ['4696981', 'Cam Skattebo', 'RB', '19', 'NYG', '2026-10-25', 14], ['999', 'Traded Runner', 'RB', '2', 'BUF', '2026-10-25', 14]] } });
  const giants = html.split('<section class="pr-team">').slice(1).find(part => part.includes('Giants'));
  assert.match(giants, /Cam Skattebo/);
  assert.equal(lineRows(giants)[0].href, C.playerLineHref({ league: 'NFL', athleteId: '4696981', stat: 'rushYds', line: 63.5, direction: 'over', book: 'DraftKings', gameId: g.id }));
  assert.doesNotMatch(html, /Traded Runner|70\.5/, 'a player on neither team does not get a row here');
});

test('the score projection keeps its uncertainty range and the page prints none for a player', async () => {
  const { html } = await footballPage({ v2: { margin: 4.6, total: 50.5, home: 30, away: 25.4, winProb: .6, range: { margin: [-3, 13], total: [41, 63] } },
    lines: [quote('1', 'rushYds', 44.5)], forecast: { players: { home: { players: [{ id: '1', name: 'White fixture', pos: 'RB', rushYds: [32.9, 2.9, 62.9] }] }, away: { players: [] } } } });
  assert.match(html, /80% range: GASO by 3\.0 to PITT by 13\.0; total 41 to 63 points\./);
  assert.ok(html.indexOf('80% range') > html.indexOf('<summary>My projected score'), 'only inside the closed fold');
  assert.match(html, /44\.5<\/b> rushing yards/);
  assert.match(html, /(?:makes|alone is) 32\.9,/, 'the mean only, beside the line');
  assert.doesNotMatch(html, /3–63|62\.9/, 'no player range is printed');
});

test('a football projection with thin history or a lower-division team says so beside it, and nowhere else', async () => {
  const v2 = { margin: 4.6, total: 50.5, home: 30, away: 25.4, winProb: .6, sparse: true };
  const [card, fold] = (await footballPage({ v2 }, { v2 })).html.split('<summary>My projected score');
  assert.match(fold, /class="caution"[^>]*>Thin history: one of these teams has fewer than three games this season/);
  assert.doesNotMatch(card, /Thin history/);
  assert.match((await footballPage({ v2 }, { v2, fcs: true })).html, /FBS vs FCS: my number is not reliable here\./);
  assert.doesNotMatch((await footballPage({})).html, /Thin history|FBS vs FCS/);
});

test('a football prop keeps its number, side, price and book together, in the row and in its chart link', async () => {
  const row = quote('1', 'rushYds', 41.5, { direction: 'under', odds: -118, book: 'FanDuel' });
  const detail = { props: { lines: { '1': { rushYds: [44.5] } } }, lines: [row], marketPlayers: [['1', 'Test Runner', 'RB', '3', 'PITT']] };
  const first = async () => { const { html, game: g } = await footballPage(detail); return { ...lineRows(html)[0], g, html }; };
  const href = (g, line, direction, book) => C.playerLineHref({ league: g.league, athleteId: '1', stat: 'rushYds', line, direction, book, gameId: g.id });
  let shown = await first();
  assert.equal(shown.text, '41.5 rushing yards U −118', 'the under price is never printed as the over');
  assert.equal(shown.href, href(shown.g, 41.5, 'under', 'FanDuel'));
  row.pair = { over: -102, under: -118 };
  assert.equal((await first()).text, '41.5 rushing yards O −102 · U −118', 'both prices when the book posted both');
  detail.lines.push(quote('1', 'rushYds', 44.5, { odds: -109, observedAt: new Date(Date.now() - 60000).toISOString() }));
  shown = await first();
  assert.equal(shown.text, '44.5 rushing yards O −109', 'the newest line wins whole, not a mix of two books');
  assert.equal(shown.href, href(shown.g, 44.5, 'over', 'DraftKings'));
});

test('an old, closed, failed or past-kickoff football price reads No price and never looks current', async () => {
  const row = quote('1', 'rushYds', 41.5, { pair: { over: -110, under: -112 } });
  const detail = { lines: [row], marketPlayers: [['1', 'Test Runner', 'RB', '3', 'PITT']] };
  const read = async (change, extra) => { const { html } = await footballPage({ ...detail, lines: [{ ...row, ...change }] }, extra); return { text: lineRows(html)[0].text, html }; };
  const current = await read({});
  assert.equal(current.text, '41.5 rushing yards O −110 · U −112');
  assert.match(current.html, /Prices checked/);
  for (const [why, change] of [['older than four hours', { observedAt: new Date(Date.now() - 4 * 3600000 - 60000).toISOString() }],
    ['closed', { state: 'closed' }], ['failed the price check', { priceSuspect: true }], ['no capture time', { observedAt: null }]]) {
    const held = await read(change);
    assert.equal(held.text, '41.5 rushing yards No price', why);
    assert.doesNotMatch(held.html.split('id="props"')[1].split('</section>')[0], /[−-]11[02]/, why);
    if (!change.priceSuspect) assert.doesNotMatch(held.html, /Prices checked/, why);
  }
  const started = await read({}, { state: 'in', status: 'Q1 3:20', kickoff: new Date(Date.now() - 1800000).toISOString(), home: { score: 0 }, away: { score: 3 } });
  assert.equal(started.text, '41.5 rushing yards No price', 'a pregame price is not a live price');
  assert.match(started.html, /The lines from before kickoff, against his last five games\. These are not live prices\./);
});

test('a game page marks the prop I posted as My play and shows both prices beside it', async () => {
  const newer = quote('4241416', 'rec', 3.5, { book: 'FanDuel', odds: -105, pair: { over: -105, under: -125 }, observedAt: new Date(Date.now() - 60000).toISOString() });
  const mine = quote('4241416', 'rec', 3.5, { book: 'DraftKings', direction: 'under', odds: -143, pair: { over: 113, under: -143 }, observedAt: new Date(Date.now() - 600000).toISOString() });
  const detail = { marketPlayers: [['4241416', 'Chuba Hubbard', 'RB', '9', 'KC'], ['7', 'Lead Back', 'RB', '9', 'KC']],
    lines: [newer, mine, quote('4241416', 'rushYds', 48.5), quote('7', 'rushYds', 92.5)],
    favoriteLines: [{ ...mine, athleteId: '7', stat: 'rec', chance: .9, needs: .47 }],
    forecast: { players: { home: { players: [{ id: '4241416', name: 'Chuba Hubbard', pos: 'RB', receptions: [3.1, .8, 6.3] }] } } },
    picks: [play({ athleteId: '4241416', stat: 'rec', market: 'receptions', direction: 'over', line: 3.5, odds: 115, player: 'Chuba Hubbard', title: 'Chuba Hubbard over 3.5 receptions' })] };
  const { html, game: g } = await footballPage(detail, { league: 'NFL', home: { id: '9', abbr: 'KC', name: 'Chiefs' } });
  assert.match(html, /<h2[^>]*>My play in this game<\/h2>[\s\S]*class="pk/);
  const chuba = playerCard(html, '4241416'), posted = chuba.match(/<a class="pr-line is-mine"[\s\S]*?<\/a>/)[0];
  assert.match(posted, /<b class="num">3\.5<\/b> catches<\/span><span class="pr-o num">O \+113 · U −143<\/span>/, 'the two prices at the book I posted, not the newest book');
  assert.match(posted, /<span class="pr-mine">My play: over 3\.5 at \+115<\/span>/, 'the posted price stays the posted price');
  assert.equal(lineRows(posted)[0].href, C.playerLineHref({ league: 'NFL', athleteId: '4241416', stat: 'rec', line: 3.5, direction: 'over', book: 'DraftKings', gameId: g.id }), 'the chart opens on the side I posted');
  assert.equal((html.match(/pr-mine/g) || []).length, 1, 'a lean from my formula is never marked as a play');
  assert.ok(html.indexOf('Chuba Hubbard</b>') < html.indexOf('Lead Back</b>'), 'the player I posted is first on his team');
  assert.doesNotMatch(html, /Research lean|lean-tag|prop-cell|3\.1/);
});

test('every player a book lists is on the page by name, and the ones on my tickets come first', async () => {
  const names = ['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot'], ids = names.map((_, i) => String(i + 1));
  const listed = (id, stat, line, extra = {}) => quote(id, stat, line, { listedOnly: true, ...extra });
  const detail = { marketPlayers: [...names.map((name, i) => [ids[i], `${name} Catcher`, 'WR', '3', 'PITT']), ['9', 'Ticket Tight', 'TE', '3', 'PITT']],
    lines: [...ids.map((id, i) => quote(id, 'recYds', 70.5 - 10 * i)), quote('9', 'rec', 1.5, { priceSuspect: true })],
    bookLines: [listed('9', 'rec', 1.5, { book: 'FanDuel', odds: -205, pair: { over: -205, under: 152 } }), listed('6', 'rushYds', 4.5), listed('1', 'recYds', 99.5)] };
  const ticket = play({ id: 'CFB-T', gameIds: ['CFB-2', 'CFB-3'], title: 'Two legs', parlayStyle: 'daily-double', athleteId: null });
  ticket.legs = [{ athleteId: '9', player: 'Ticket Tight', title: 'Ticket Tight 2+ receptions', gameId: 'CFB-2' }, { athleteId: '88', gameId: 'CFB-3', title: 'Other' }];
  const { html } = await footballPage({ ...detail, picks: [ticket] });
  const part = html.split('<section class="pr-team">')[1].split('</section>')[0];
  for (const name of names) assert.match(part, new RegExp(`${name} Catcher`));
  assert.ok(part.indexOf('Ticket Tight') < part.indexOf('Alpha Catcher'), 'the player on my ticket is first on his team');
  assert.match(part, /class="pr-mine" href="#pick\/CFB-T">On my Daily Double: 2\+ receptions ›/);
  assert.match(part, /O −205 · U \+152/, 'the real price shows where my own check had held it back');
  assert.equal((part.match(/<article class="pr">/g) || []).length, 4);
  assert.equal((part.match(/<details class="pr pr-fold"/g) || []).length, 3, 'the rest are one row each, not a hidden group');
  assert.match(part, /Foxtrot Catcher[\s\S]*4\.5<\/b> rushing yards/, 'a receiver keeps a rushing line a book lists');
  assert.doesNotMatch(part, /99\.5|\d more (?:Pitt|PITT)/, 'a line already on the page is not doubled');
});

test('a withdrawn, never-posted or other-game play is not marked My play', async () => {
  const lines = [quote('1', 'rushYds', 41.5)], marketPlayers = [['1', 'Test Runner', 'RB', '3', 'PITT']];
  const base = { athleteId: '1', stat: 'rushYds', direction: 'over', line: 41.5, odds: -110, title: 'Test Runner over 41.5 rushing yards' };
  for (const change of [{ posted: false, status: 'withdrawn' }, { posted: false }, { gameId: 'CFB-999', gameIds: ['CFB-999'] }, { athleteId: '2' }, { stat: 'rec', market: 'receptions' }]) {
    const { html } = await footballPage({ lines, marketPlayers, picks: [play({ ...base, ...change })] });
    assert.doesNotMatch(html, /pr-mine|is-mine/, JSON.stringify(change));
  }
  assert.match((await footballPage({ lines, marketPlayers, picks: [play(base)] })).html, /My play: over 41\.5 at -110/);
  const pulled = (await footballPage({ lines, marketPlayers, picks: [play({ ...base, posted: false })] })).html;
  assert.match(pulled, /No play from me in this game yet\./);
  assert.doesNotMatch(pulled, /My play in this game/);
});

test('a football player with only a price stays visible and opens that exact line', async () => {
  const row = quote('42', 'rushYds', 27.5, { direction: 'under', odds: -112, book: 'FanDuel' });
  const { html, game: g } = await footballPage({ lines: [row] }, {}, { 'app/players/CFB.json': { players: [['42', 'Catalog Runner', 'RB', '3', 'PITT']] } });
  const card = playerCard(html, '42'), [shown] = lineRows(card);
  assert.match(card, /Catalog Runner/);
  assert.equal(shown.text, '27.5 rushing yards U −112');
  assert.equal(shown.href, C.playerLineHref({ league: 'CFB', athleteId: '42', stat: 'rushYds', line: 27.5, direction: 'under', book: 'FanDuel', gameId: g.id }));
  assert.match(card, /<span class="pr-h">No games yet<\/span>/, 'no history is said, not guessed');
});

test('a game page leads with the play I posted there, even after Today has dropped it', async () => {
  const pick = play({ id: 'posted-iowa-style', kind: 'gamePicks', marketType: 'total', title: 'Pitt at Georgia Southern under 53.5',
    displayTitle: 'Pitt at Georgia Southern under 53.5', direction: 'under', line: 53.5, odds: -110 });
  const { html } = await footballPage({ picks: [pick] });
  const at = html.indexOf('My play in this game');
  assert.ok(at > -1);
  assert.ok(html.indexOf('class="proj big"') < at, 'the matchup card first, then my play');
  assert.ok(at < html.indexOf('My projected score'));
  const card = html.slice(at, html.indexOf('</article>', at));
  assert.match(card, /href="#pick\/posted-iowa-style"/);
  assert.match(card, /[Uu]nder 53\.5/);
  assert.match(card, /−110<\/b><small>DraftKings/);
  assert.doesNotMatch(html, /No play from me in this game yet/);
  assert.match(html, /<span class="h">Kook’n line<\/span><span class="h">Book line[\s\S]*PITT -4\.6[\s\S]*PITT -4[\s\S]*50\.5[\s\S]*53\.5/);
});

test('a ticket with legs in other games is one link here, never this game\'s play', async () => {
  const other = slate()[0];
  const fun = { id: 'fun-multi', gameIds: ['CFB-2', other.id], league: 'CFB', kind: 'parlay', parlayType: 'lotto',
    title: '5-leg fun ticket', odds: 2500, book: 'FanDuel', kickoff: slate()[1].kickoff, status: 'active', posted: true,
    legs: [{ gameId: 'CFB-2', title: 'Pitt under 53.5' }, { gameId: other.id, title: 'Other game over 44.5' }] };
  const { html } = await footballPage({ picks: [fun] });
  assert.match(html, /<h2[^>]*>On my tickets<\/h2>[\s\S]*<ul class="gp-also"><li><a href="#pick\/fun-multi">[^<]*\+2500 FanDuel/);
  assert.doesNotMatch(html, /My play in this game|class="pk|Other game over 44\.5/, 'the rest of the slate stays on the ticket\'s own page');
  const elsewhere = { ...fun, gameIds: [other.id], legs: [fun.legs[1]] };
  const clean = (await footballPage({ picks: [elsewhere] })).html;
  assert.doesNotMatch(clean, /On my tickets|fun-multi/);
  assert.match(clean, /No play from me in this game yet/);
});

test('injuries group starters, backups and unknown roles without guessing from status', async () => {
  const list = [{ name: 'Unknown Guard', position: 'G', status: 'Out' }, { name: 'Rotation <Guard>', position: 'G', status: 'Questionable', injury: 'Knee', depthRole: 'depth' },
    { name: 'Starting Guard', position: 'G', status: 'Out', injury: 'Ankle', depthRole: 'starter' }];
  const { html } = await footballPage({ teams: { home: { injuries: list, form: [] }, away: { injuries: [], form: [] } } }, { league: 'NFL' });
  const block = html.split('Injury report')[1].split('</section>')[0];
  assert.match(block, /<p class="inj-h">Starters<\/p><p class="inj"><span class="badge warn">Out<\/span><b>Starting Guard<\/b> <span class="muted">G · ankle<\/span><\/p><p class="inj-h">Backups<\/p><p class="inj"><span class="badge research">Questionable<\/span><b>Rotation &lt;Guard&gt;<\/b> <span class="muted">G · knee<\/span><\/p><p class="inj-h">Others<\/p><p class="inj"><span class="badge warn">Out<\/span><b>Unknown Guard<\/b> <span class="muted">G<\/span><\/p>/);
  assert.equal((block.match(/class="inj"/g) || []).length, 3, 'each player is listed once');
  assert.match(block, /GASO: nobody listed\./);
  const starters = await footballPage({ teams: { home: { injuries: [list[2]] }, away: { injuries: [] } } }, { league: 'NFL' });
  assert.doesNotMatch(starters.html, /inj-h">(?:Backups|Others)/, 'an empty group has no heading');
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

test('the football matchup card shows the book\'s spread, total and win price for each team, and a score only once there is one', async () => {
  const market = { ...slate()[1].market, spread: -4, spreadOdds: -108, awaySpreadOdds: -112, total: 53.5, overOdds: -105, underOdds: -115, homeML: -180, awayML: 150, spreadOpen: -2.5, totalOpen: 53 };
  const read = async (extra = {}) => { const { html } = await footballPage({}, { market, ...extra }); return html.split('class="proj big')[1].split('My projected score')[0]; };
  const pre = await read();
  assert.deepEqual(oddsCells(pre), ['+4 −112', 'O 53.5 −105', '+150', '−4 −108', 'U 53.5 −115', '−180'], 'each price stays with its own side');
  assert.match(pre, /aria-label="Win chance from the odds: Georgia Southern 38%, Pitt 62%"/, 'the odds\' own chance with the book\'s cut taken out');
  assert.match(pre, /Opened PITT −2\.5, so the line has moved 1\.5 points toward Pitt\./);
  assert.match(await read({ league: 'NFL', home: { name: 'Chiefs' } }), /toward the Chiefs\./);
  assert.doesNotMatch(pre, /mk-score/);
  const half = await read({ market: { ...market, spreadOdds: null, overOdds: undefined, homeML: null } });
  assert.deepEqual(oddsCells(half), ['+4 −112', 'O 53.5', '+150', '−4', 'U 53.5 −115', '–'], 'a missing price is a dash or left off, never worked out from the other side');
  assert.doesNotMatch(half, /Win chance from the odds/);
  assert.match(await read({ market: {} }), /No book line yet\./);
  const live = await read({ state: 'in', status: 'Q3 8:12', home: { score: 0 }, away: { score: 10 } });
  assert.match(live, /Q3 8:12[\s\S]*<b class="mk-score num">10<\/b>[\s\S]*<b class="mk-score num">0<\/b>/);
  assert.deepEqual(oddsCells(live), [], 'pregame odds leave the card at kickoff');
});

test('a game without a play says so, and neither a model gap nor an old price is sold as one', async () => {
  const lean = { id: 'f1', sourceId: 'f1', kind: 'game', title: 'Pitt at Georgia Southern under 53.5', odds: -110, book: 'DraftKings', line: 53.5,
    market: 'total points', direction: 'under', chance: .55, needs: .524, edge: 2.6, observedAt: new Date(Date.now() - 600000).toISOString() };
  const { html } = await footballPage({ favoriteLines: [lean], modelReads: [lean] });
  assert.match(html, /No play from me in this game yet\. If I find one, it shows up here and in Discord\./);
  assert.ok(html.indexOf('class="proj big"') < html.indexOf('No play from me'), 'the book\'s odds come first');
  assert.doesNotMatch(html, /Pitt at Georgia Southern under 53\.5|55%|worth a look|Strongest current lean|What I like most/, 'my formula\'s side is not offered as a bet');
  /* Owner, Dec 18: the model's lean in plain words, inside the closed fold, never styled or sold as a play. */
  const [front, fold] = html.split('<summary>My projected score');
  assert.doesNotMatch(front, /model leans/);
  assert.match(fold, /<p class="small muted model-lean">Spread: model leans [^<]*Total: model leans under 53\.5 \(3 points below\)\. Not a play\.<\/p>/);
  const board = html.split('class="proj big"')[1].split('My projected score')[0];
  assert.match(board, /<b class="num">\+4<\/b>[\s\S]*O 53\.5[\s\S]*<b class="num">−4<\/b>[\s\S]*U 53\.5/);
  assert.match(board, /DraftKings · checked 10 min ago/);
  const old = (await footballPage({}, { market: { ...slate()[1].market, retrievedAt: new Date(Date.now() - 6 * 3600000).toISOString() } })).html;
  assert.match(old, /DraftKings · checked 6 hours ago/, 'an old line shows its age');
  const done = (await footballPage({}, { completed: true, state: 'post', home: { score: 31 }, away: { score: 24 } })).html;
  assert.doesNotMatch(done, /No play from me in this game yet|checked 10 min ago/);
  assert.match(done, /<b class="mk-score num">24<\/b>[\s\S]*<b class="mk-score num">31<\/b>/);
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
  const cells = oddsCells(teamPage);
  assert.deepEqual(cells, ['+28', 'O 55.5', '–', '−28', 'U 55.5', '–'], 'the team page card shows the book\'s odds, with a dash for a missing price');
  assert.doesNotMatch(teamPage, /24\.0|Kook’n/, 'and no projected score');
});

test('matchup first-quarter stats rank players, count verified zeroes and never borrow a full game', async () => {
  const log = (date, recYds, full = {}) => ({ date, opp: '19', stats: recYds == null ? {} : { recYds }, ...full });
  const { html } = await footballPage({ firstQuarterPlayers: [
    { name: 'Lower Player', team: 'NYG', logs: [log('2026-11-01', 0), log('2026-10-25', 10), log('2026-10-18', null, { recYds: 88, full: { recYds: 88 } })] },
    { name: 'Higher Player', team: 'JAX', logs: [log('2026-11-01', 30)] },
  ] }, { league: 'NFL' });
  const panel = html.split('id="first-quarter"')[1].split('</section>')[0];
  assert.match(panel, /Receiving yards · 2 players[\s\S]+Higher Player[\s\S]+Lower Player/);
  assert.match(panel, /Season avg <b>5\.0<\/b> · Last 2 avg <b>5\.0<\/b> · 2 games/, 'a game with no first-quarter number is left out, not counted as zero');
  assert.match(panel, /2026-11-01[^<]*<b>0<\/b>/);
  assert.doesNotMatch(panel, /88/);
  assert.equal(require('../site/app.js').model.resolve('#game/NFL-1#first-quarter').anchor, 'first-quarter', 'a saved link still lands on it');
});

test('the in-game football projection is visible above player props and identifies the pregame market', async () => {
  const {html} = await footballPage({}, {kickoff: new Date(Date.now() - 3600000).toISOString(), state: 'in',
    status: 'Q2', home: {score: 7}, away: {score: 3},
    market: {...slate()[1].market, retrievedAt: new Date(Date.now() - 7200000).toISOString()}});
  assert.match(html, /Pregame projection[\s\S]*PITT 30[\s\S]*Pregame book line|Pregame projection[\s\S]*Pregame book line[\s\S]*PITT 30/);
  assert.ok(html.indexOf('Pregame projection') < html.indexOf('Recent form'));
});

test('started games remain clickable on the board and the basketball scoreboard', async () => {
  const {api, factory} = loadBrowserApi();
  const tip = new Date(Date.now() - 3600000).toISOString();
  const day = L.dayOf(tip);
  for (const league of ['NBA', 'CBB']) {
    const g = {id: league + '-51', providerId: '51', kickoff: tip, status: 'in_progress',
      teams: {away: {id: '4', name: 'Away'}, home: {id: '8', name: 'Home'}},
      projection: {home: 101, away: 95}, projectedAt: new Date(Date.now() - 7200000).toISOString()};
    const data = league === 'CBB' ? {games: [], startedGames: [g]} : {games: [g]};
    const ctx = contextFor(api, [], {get: async () => data, etDay: () => day, allPicks: async () => [],
      maybe: async path => path === 'sports.json' ? {leagues: {[league]: {games: [g]}}} : null});
    ctx.state.league = league;
    const views = factory(ctx);
    const board = await views.games({tab: 'upcoming'});
    assert.ok(board.includes('href="#game/' + g.id + '"') && board.includes('Our pregame projection'));
    assert.ok((await views.games({tab: 'live'})).includes('href="#game/' + g.id + '"'));
    g.status = 'final';
    assert.ok(!(await views.games({tab: 'upcoming'})).includes('href="#game/' + g.id + '"'));
  }
});

test('football matchup header shows the board’s rounded team scores before kickoff, live and final', async () => {
  for (const league of ['NFL', 'CFB']) {
    for (const state of ['pre', 'in', 'post']) {
      const {html} = await footballPage({}, {league, state, completed: state === 'post',
        v2: {away: 20.2, home: 20.8}, away: {abbr: 'MIN', score: 3}, home: {abbr: 'NE', score: 7}});
      const header = html.split('class="proj big')[1].split('class="pc-meta"')[0];
      assert.match(header, /Pregame projected score[\s\S]*MIN[\s\S]*>20<[\s\S]*NE[\s\S]*>21</);
      assert.doesNotMatch(header, /<details/);
    }
  }
});

test('my number for a football line comes with the model\'s own inputs, and stays off a posted play and an unchecked bowl', async () => {
  const players = [{ id: '2', name: 'Slot Receiver', pos: 'WR', targets: [6.2, 3, 9], receptions: [4.5, 2, 7], recYds: [52.7, 20, 90] },
    { id: '3', name: 'Lead Back', pos: 'RB', carries: [15.6, 10, 20], rushYds: [70.2, 40, 100], limited: true }];
  const volume = { plays: 64.2, passRate: .52, targets: 31, carries: 30.8, att: 33.4 };
  const detail = { forecast: { players: { home: { players, volume }, away: { players: [] } } },
    lines: [quote('2', 'rec', 4.5), quote('2', 'recYds', 48.5), quote('3', 'rushYds', 62.5), quote('3', 'car', 14.5)] };
  const { html } = await footballPage(detail, { league: 'NFL' });
  assert.match(html, /<p class="pr-note"><b>My number: 50\.6 receiving yards<\/b><br>Why: 6\.2 targets, 20% of the team’s projected 31, at 8\.5 yards a target \(64 team plays, 52% passes\)\. That makes 52\.7, then halfway to the book’s 48\.5\.<\/p>/);
  assert.match(html, /catches<\/b><br>Why: 6\.2 targets, 20% of the team’s projected 31, at a 73% catch rate/);
  assert.match(html, /My number: 66\.3 rushing yards<\/b><br>Why: 15\.6 carries, 51% of the team’s projected 30\.8, at 4\.5 yards a carry \(64 team plays, 52% passes\)\. Listed limited, so his share is cut by a quarter\. That makes 70\.2, then halfway to the book’s 62\.5\.<\/p>/);
  for (const note of html.match(/<p class="pr-note"><b>My number[\s\S]*?<\/p>/g)) assert.doesNotMatch(note.slice(20), /class=|style=|\b(green|red)\b|edge|↑|↓/, 'plain words, no styling');
  /* A posted play keeps its own card: no number on that line, the player's other lines keep theirs. */
  const posted = (await footballPage({ ...detail, picks: [play({ league: 'NFL', athleteId: '3', stat: 'rushYds', market: 'rushing yards', direction: 'over', line: 62.5 })] }, { league: 'NFL' })).html;
  assert.match(posted, /My play: over 62\.5/);
  assert.doesNotMatch(posted, /(?:makes|alone is) 70\.2,/);
  assert.match(posted, /(?:makes|alone is) 15\.6,/);
  /* An Out player shows no number. */
  const out = (await footballPage({ ...detail, teams: { home: { injuries: [{ id: '2', name: 'Slot Receiver', position: 'WR', status: 'Out' }] }, away: { injuries: [] } } }, { league: 'NFL' })).html;
  assert.doesNotMatch(out, /(?:makes|alone is) 52\.7,|(?:makes|alone is) 4\.5,/);
  assert.match(out, /(?:makes|alone is) 70\.2,/);
  /* A college bowl: player numbers wait for a clear lineup check; an adjusted score never adjusts the players. */
  const bowl = status => ({ league: 'CFB', seasonType: 3, ...(status ? { bowlCheck: { status, note: 'Checked both rosters.', sources: ['https://example.com/x'], checkedAt: new Date().toISOString(),
    ...(status === 'adjusted' ? { status: 'changed', adjusted: true, adjustment: { homePoints: -3, totalPoints: -2 } } : {}) } } : {}) });
  for (const status of [null, 'pending', 'changed', 'adjusted']) {
    const page = (await footballPage(detail, bowl(status))).html;
    assert.doesNotMatch(page, /My number:|model’s estimate/, `${status || 'no check'}: no player number`);
    assert.match(page, /52\.7|48\.5/, `${status || 'no check'}: the book's lines still show`);
  }
  assert.match((await footballPage(detail, bowl('clear'))).html, /(?:makes|alone is) 52\.7,/, 'a clear check shows them');
});

test('player numbers carry no lean, and team leans use the spread in the book\'s own terms', () => {
  assert.equal(C.playerLean, undefined, 'no over or under on a player number (owner, Dec 30)');
  assert.equal(C.propModelHtml(1.2, 1.5, '<b>', '<i>'), '<p class="pr-note"><b>My number: 1.4 &lt;b&gt;<\/b><br>Why: &lt;i&gt; That makes 1.2, then halfway to the book’s 1.5.</p>');
  assert.equal(C.footballModelWhy({ att: [33, 20, 45], passYds: [240, 150, 330] }, null, 'passYds'), '33 pass attempts at 7.3 yards an attempt.');
  assert.equal(C.footballModelWhy({ att: [33, 20, 45] }, null, 'passYds'), '', 'no yards stored, no reason');
  assert.equal(C.nbaModelWhy({ value: 9.8 }, 'points'), '', 'no minutes stored, no reason');
  assert.deepEqual(C.teamLeans('PITT', 'GASO', 4.6, -4, 50.5, 53.5), ['Spread: model leans PITT -4 (0.6 points past the line)', 'Total: model leans under 53.5 (3 points below)']);
  assert.deepEqual(C.teamLeans('PITT', 'GASO', 1, -4, 53.7, 53.5), ['Spread: model leans GASO +4 (3 points past the line)', 'Total: no lean (within half a point)']);
  assert.equal(C.playerNumbersOk({ league: 'NFL', seasonType: 3 }), true);
  assert.equal(C.playerNumbersOk({ league: 'CFB', seasonType: 3 }), false);
  assert.equal(C.playerNumbersOk({ league: 'CFB', seasonType: 3, bowlCheck: { status: 'clear' } }), true);
});

test('C.statKey reads every way a stored play or leg names its stat, and admits when it cannot', () => {
  const cases = [[{ stat: 'rebounds' }, 'reb'], [{ market: 'player_points_rebounds_assists' }, 'pra'], [{ market: 'Points + Rebounds + Assists' }, 'pra'],
    [{ market: 'player_threes' }, 'fg3m'], [{ market: '3-pointers made' }, 'fg3m'], [{ stat: 'recYds', market: 'player' }, 'recYds'], [{ stat: 'catches' }, 'rec'],
    [{ market: 'rushing yards' }, 'rushYds'], [{ stat: 'receiving yards' }, 'recYds'], [{ stat: 'passing yards' }, 'passYds'], [{ market: 'receptions' }, 'rec'],
    [{ title: 'Ticket Forward over 7.5 rebounds' }, 'reb'], [{ title: 'Star over 30.5 points + rebounds + assists' }, 'pra'], [{ market: 'player' }, null], [{}, null], [null, null]];
  for (const [row, key] of cases) assert.equal(C.statKey(row), key, JSON.stringify(row));
});

test('a football play or ticket leg with descriptive words keeps my number off its line, and an unknown one off the player', async () => {
  const players = [{ id: '2', name: 'Slot Receiver', pos: 'WR', targets: [6.2, 3, 9], receptions: [4.5, 2, 7], recYds: [52.7, 20, 90] },
    { id: '3', name: 'Lead Back', pos: 'RB', carries: [15.6, 10, 20], rushYds: [70.2, 40, 100] }];
  const detail = { forecast: { players: { home: { players, volume: { targets: 31, carries: 30.8 } }, away: { players: [] } } },
    lines: [quote('2', 'rec', 4.5), quote('2', 'recYds', 48.5), quote('3', 'rushYds', 62.5), quote('3', 'car', 14.5)] };
  const page = async picks => (await footballPage({ ...detail, picks }, { league: 'NFL' })).html;
  const words = await page([play({ league: 'NFL', athleteId: '3', stat: 'rushing yards', direction: 'over', line: 62.5 })]);
  assert.doesNotMatch(words, /(?:makes|alone is) 70\.2,/);
  assert.match(words, /(?:makes|alone is) 15\.6,/);
  const unknown = await page([play({ league: 'NFL', athleteId: '3', stat: 'player', market: 'player', direction: 'over', line: 62.5 })]);
  assert.doesNotMatch(unknown, /(?:makes|alone is) 70\.2,|(?:makes|alone is) 15\.6,/, 'a play whose stat cannot be told keeps every number of his off');
  assert.match(unknown, /(?:makes|alone is) 52\.7,/);
  const ticket = { id: 't1', posted: true, status: 'active', league: 'NFL', lane: 'fun', kickoff: new Date(Date.now() + 2 * 3600000).toISOString(),
    legs: [{ gameId: 'CFB-2', athleteId: '2', market: 'catches' }, { gameId: 'CFB-2', athleteId: '3', market: 'player' }, { gameId: 'OTHER', athleteId: '9', stat: 'recYds' }] };
  const legs = await page([ticket]);
  assert.doesNotMatch(legs, /(?:makes|alone is) 4\.5,|(?:makes|alone is) 70\.2,|(?:makes|alone is) 15\.6,/);
  assert.match(legs, /(?:makes|alone is) 52\.7,/, 'his other line keeps its number');
});
