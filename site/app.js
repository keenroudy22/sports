(function (root, factory) {
  const api = factory(root.KRCore, root.KRLive, root.KRPersonal);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else {
    root.Kookn = api;
    if (typeof document !== 'undefined') {
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => api.boot());
      else api.boot();
    }
  }
})(typeof self !== 'undefined' ? self : globalThis, function (C, L, P) {
  'use strict';

  const round1 = x => Math.round(x * 10) / 10;
  const isNum = x => typeof x === 'number' && Number.isFinite(x);
  const researchPrice = row => {
    const g = row.grade || row;
    const needs = isNum(g.needs) ? g.needs : breakEven(row.odds);
    const chance = g.calibrated === false ? null : g.chance;
    if (!isNum(chance) || !isNum(needs)) return 'No price check available';
    const clear = row.clearsPrice === true || (g.calibrated === true && ['lean', 'strong'].includes(g.view || g.tier) && !g.thin && !g.limited && !g.unproven && g.edge > 0);
    return `Kook’n chance ${pctText(chance)}. Break-even win rate ${pctText(needs)}. ${clear ? 'Passes the price check.' : 'Price check did not pass.'}`;
  };
  const priceMatch = (row, lines, now = Date.now()) => (lines || []).find(line => officialKey(line) === officialKey(row) && Number(line.line) === Number(row.line)
    && bookLabel(line.book) === bookLabel(row.book) && Number(line.odds) === Number(row.odds) && line.state === 'open'
    && Date.parse(line.observedAt) <= now && now - Date.parse(line.observedAt) <= 4 * 3600000) || null;
  const averageGap = (projection, values) => {
    if (!isNum(projection) || !values.length || !values.every(isNum)) return '';
    const average = values.reduce((a, b) => a + b, 0) / values.length;
    return average > 0 && Math.abs(projection - average) / average > .3 ? `Our average is ${round1(projection)}; his last ${values.length} games averaged ${round1(average)}. Wide range, low certainty.` : '';
  };
  const goodTo = pick => {
    if (!isNum(pick.cutoffOdds) || !isNum(pick.cutoffLine)) return '';
    const line = (pick.marketType || pick.market) === 'moneyline' ? '' : ` at ${pick.cutoffLine}`;
    return `Still a bet down to ${oddsText(pick.cutoffOdds)}${line}`;
  };
  const heldRow = r => Boolean(r && (r.roleSuspect || r.priceSuspect || r.roleHold));
  const holdOf = rows => {
    const held = (rows || []).filter(heldRow);
    if (!held.length) return null;
    const work = held.find(r => r.roleHold === 'workload' && (r.recentFull || []).length === 3);
    if (work) return { kind: 'workload', recentFull: work.recentFull, volume: work.recentVolume };
    if (held.some(r => r.roleHold === 'qb')) return { kind: 'qb' };
    return { kind: held.some(r => r.roleSuspect || r.roleHold) ? 'role' : 'price' };
  };
  const SAME_VOLUME = { recYds: 'targets', rec: 'targets', rushYds: 'carries', car: 'carries', passYds: 'att', att: 'att', cmp: 'att' };
  const pickHold = (pick, rows) => {
    if (!pick || pick.result) return null;
    /* A hand-picked play never came from the projection, so a projection under review says nothing about it. */
    if (!pick.athleteId || pick.reviewed) return null;
    if (pick.held) return pick.held;
    const key = C ? C.marketKey(pick) : pick.market;
    const hold = holdOf((rows || []).filter(r => r.gameId === pick.gameId && String(r.athleteId) === String(pick.athleteId)
      && ((C ? C.marketKey(r) : r.stat) === key || (SAME_VOLUME[key] && SAME_VOLUME[C ? C.marketKey(r) : r.stat] === SAME_VOLUME[key] && r.roleSuspect))));
    return hold && (pick.delivery?.discordAt || pick.delivery?.xAt) ? { ...hold, afterPosting: true } : hold;
  };
  const VOLUME_WORD = { att: 'pass attempts', targets: 'targets', carries: 'carries' };
  const listWords = xs => xs.length > 1 ? `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}` : String(xs[0] || '');
  const heldWords = hold => !hold ? ''
    : hold.kind === 'workload' && (hold.recentFull || []).length === 3 ? `No usable projection: the workload estimate is far below his last three full games (${listWords(hold.recentFull)} ${VOLUME_WORD[hold.volume] || ''}).`.replace(' )', ')')
      : hold.kind === 'qb' ? "No usable projection: the quarterback role is not established in the model."
        : hold.kind === 'price' ? "That price failed our checks. No current price comparison is shown."
          : "No usable projection: the workload estimate doesn't match his recent full games.";
  const HELD_WORDS = /\bproject|\bchance\b|\bedge\b|\bmodel\b|\bfair\b|\d%|^Role: /i;
  const heldShort = hold => hold.kind === 'price' ? 'Price unavailable.' : 'Projection unavailable.';
  /* Facts only: a play we posted is ours, so nothing here tells a reader to pass on it (owner, Dec 3). */
  const afterPostingWords = hold => hold.kind === 'qb' ? "His team's quarterback picture changed since I posted; no current projection is shown."
    : hold.kind === 'price' ? 'The price has moved since I posted.'
      : 'His workload has changed since I posted.';
  const heldQuote = (pick, rows, now = Date.now()) => {
    const same = [pick.quote, ...(rows || []).filter(r => officialKey(r) === officialKey(pick) && bookLabel(r.book) === bookLabel(pick.book) && r.state === 'open')]
      .filter(r => r && isNum(r.odds) && Date.parse(r.observedAt) <= now && now - Date.parse(r.observedAt) <= 4 * 3600000)
      .sort((a, b) => Date.parse(b.observedAt) - Date.parse(a.observedAt));
    return same[0] || null;
  };
  const latestPickQuote = (pick, rows, now = Date.now()) => {
    if (Date.parse(pick.kickoff) <= now || pick.held) return null;
    const own = pick.quote && isNum(pick.quote.odds) ? [{ ...pick.quote, own: true }] : [];
    const expires = Date.parse(pick.expiresAt);
    const current = [...own, ...(rows || []).filter(r => !heldRow(r) && officialKey(r) === officialKey(pick) && bookLabel(r.book) === bookLabel(pick.book) && r.state === 'open' && isNum(r.odds))]
      .filter(r => {
        const observed = Date.parse(r.observedAt);
        return observed <= now && now - observed <= 4 * 3600000
          && !(Date.parse(r.expiresAt) <= now) && !(expires <= now && observed < expires);
      })
      .sort((a,b) => Date.parse(b.observedAt)-Date.parse(a.observedAt) || Number(b.line===pick.line)-Number(a.line===pick.line))[0];
    if (!current) return null;
    const cents = n => n < 0 ? n + 100 : n - 100;
    const pastPrice = current.line === pick.line && isNum(pick.cutoffOdds) && cents(current.odds) < cents(pick.cutoffOdds);
    const moneyline = pick.marketType === 'moneyline' || pick.market === 'moneyline';
    const pastLine = !moneyline && isNum(pick.cutoffBoundary) && (pick.direction === 'under' ? current.line <= pick.cutoffBoundary : current.line >= pick.cutoffBoundary);
    return { current, pastPrice, pastLine, inside: (moneyline || current.line === pick.line) && isNum(pick.cutoffOdds) && !pastPrice && !pastLine };
  };
  const entryOpen = (mode, latest) => latest
    ? ['open', 'expired'].includes(mode) && latest.inside
    : mode === 'open';
  /* Owner, Dec 11: run 7 is Low & Slow, the Christmas roast; its steps are oven hours. */
  const climbWords = s => Number(s.run) === 7 ? (s.open ? `Low & Slow · hour ${s.open.step || s.step} is in the oven` : `Low & Slow · hour ${s.step} is next`)
    : s.open ? `Step ${s.open.step || s.step} is live`
    : s.last && s.last.result === 'win' ? `Step ${s.last.step || s.step - 1} cashed · Step ${s.step} not posted yet`
      : s.last && s.last.result === 'loss' ? 'New $50 climb · Step 1 not posted yet'
        : s.settled ? `Step ${s.step} not posted yet` : 'The first step waits for two clean games';
  const OFF_RAIL = ['Line moved', 'Pulled', 'Withdrawn'];
  const heroBets = (hero, now = Date.now(), league = 'ALL') => {
    const today = C.dayOf(new Date(now).toISOString());
    const mine = ((hero || {}).bets || []).filter(b => b && b.id && C.dayOf(b.kickoff) >= today && (league === 'ALL' || b.league === league)
      && !OFF_RAIL.includes(C.pickState(b, now).word));
    const todays = mine.filter(b => C.dayOf(b.kickoff) === today);
    return { today: Boolean(todays.length), rows: todays };
  };

  /* ---------- Kitchen Ticket model (OWNER-DECISIONS 2026-10-07 item 22) ---------- */
  /* kit.team_panel (SPEC 5.4), ported exactly: banned gold/orange/brown primaries use the alternate, light ones the
     alternate or charcoal, reds darken x0.78, team greens darken until they can't pass for Kook'n green, and chalk
     text keeps 4.5:1. Returns [top, bottom, glow]. */
  const CHALK = '#F2F7F4', CHARCOAL = '#2A2F33', HOUSE = ['#22222B', '#101018', CHALK];
  const rgbOf = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
  const pyRound = x => { const f = Math.floor(x), d = x - f; return d > .5 ? f + 1 : d < .5 ? f : f % 2 ? f + 1 : f; };
  const shade = (c, f) => '#' + rgbOf(c).map(v => Math.max(0, Math.min(255, pyRound(f <= 1 ? v * f : v + (255 - v) * (f - 1)))).toString(16).padStart(2, '0')).join('').toUpperCase();
  const lum = c => { const [r, g, b] = rgbOf(c).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
  const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
  const hls = c => {
    const [r, g, b] = rgbOf(c).map(v => v / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
    if (!d) return [0, l, 0];
    const h = r === mx ? (mx - b) / d - (mx - g) / d : g === mx ? 2 + (mx - r) / d - (mx - b) / d : 4 + (mx - g) / d - (mx - r) / d;
    return [((h / 6) % 1 + 1) % 1, l, l <= .5 ? d / (mx + mn) : d / (2 - mx - mn)];
  };
  const banned = c => { const [h, l, s] = hls(c); return h >= 8 / 360 && h <= 58 / 360 && s >= .22 && l >= .08 && l <= .9; };
  const hexOf = c => /^#?[0-9a-f]{6}$/i.test(String(c || '').trim()) ? '#' + String(c).trim().replace('#', '').toLowerCase() : null;
  const teamPanel = (primary, alternate) => {
    let color = hexOf(primary) || CHARCOAL;
    const alt = hexOf(alternate);
    if (banned(color)) color = alt && !banned(alt) ? alt : CHARCOAL;
    if (lum(color) > .6) color = alt && lum(alt) < .4 && !banned(alt) ? alt : CHARCOAL;
    if (lum(color) < .012) return ['#1C1F23', '#060708', CHALK];
    const [h, , s] = hls(color);
    let top = (h < 15 / 360 || h > 335 / 360) && s >= .35 && lum(color) > .07 ? shade(color, .78) : color;
    while (contrast(CHALK, top) < 4.5) top = shade(top, .92);
    for (let g = hls(top); g[0] >= 85 / 360 && g[0] <= 175 / 360 && g[2] >= .3 && lum(top) > .06; g = hls(top)) top = shade(top, .9);
    return [top, shade(top, .34), lum(color) < lum('#0E2219') * 1.6 ? CHALK : color];
  };
  /* The split panel's two halves (SPEC 5.3). Two teams of one hue would read as one slab, so then the home team's
     alternate colour, else the away team's, else a darker home shade (each still passes teamPanel's rules). */
  const rgbGap = (a, b) => Math.hypot(...rgbOf(a).map((v, i) => v - rgbOf(b)[i]));
  const splitColours = g => {
    const away = teamPanel(g.away.color, g.away.alt)[0], home = teamPanel(g.home.color, g.home.alt)[0];
    if (rgbGap(away, home) >= 72) return [away, home];
    const homeAlt = hexOf(g.home.alt) ? teamPanel(g.home.alt, g.home.color)[0] : home;
    if (rgbGap(away, homeAlt) >= 72) return [away, homeAlt];
    const awayAlt = hexOf(g.away.alt) ? teamPanel(g.away.alt, g.away.color)[0] : away;
    return rgbGap(awayAlt, home) >= 72 ? [awayAlt, home] : [away, shade(home, .55)];
  };
  /* SPEC 5.1: the stacked unit beside the bet. */
  const STAT_UNITS = { recYds: ['REC', 'YDS'], rushYds: ['RUSH', 'YDS'], passYds: ['PASS', 'YDS'], passTD: ['PASS', 'TDS'], rec: ['RECS'],
    car: ['CARRIES'], cmp: ['COMP'], att: ['PASS', 'ATT'], rushRecYds: ['RUSH+REC', 'YDS'], total: ['TOTAL', 'PTS'] };
  const minus = s => String(s).replace(/(^|[\s(])-(?=\d)/g, '$1−');
  /* What the ticket prints: the player's name and "OVER 49.5" + unit, a total's side, or a spread's team and number. */
  const betParts = (pick, game = null) => {
    const title = String(pick.displayTitle || pick.title || ''), dir = String(pick.direction || '').toLowerCase();
    const line = pick.line != null && isNum(Number(pick.line)) ? Number(pick.line) : null;
    const m = title.match(/^(.*?)\s+(over|under)\s+([\d.]+)/i);
    if (pick.athleteId || pick.kind === 'props' || pick.kind === 'riskyProps') {
      const name = String(pick.player || (m ? m[1] : title.replace(/\s+anytime.*$/i, ''))).trim();
      const side = ['over', 'under'].includes(dir) ? dir : m ? m[2].toLowerCase() : '';
      const n = line != null ? line : m ? Number(m[3]) : null;
      return side && n != null ? { kind: 'prop', name, bet: `${side.toUpperCase()} ${n}`, unit: STAT_UNITS[C ? C.marketKey(pick) : pick.market] || [] }
        : { kind: 'prop', name, bet: /anytime/i.test(title) ? 'ANYTIME TD' : title.slice(name.length).trim().toUpperCase(), unit: [] };
    }
    if (pick.marketType === 'spread' && line != null) {
      const team = game && game[dir] && game[dir].abbr ? game[dir].abbr : title.split(/\s+[+−-]?\d/)[0];
      return { kind: 'spread', name: title.replace(/\s+[+−-]?[\d.]+(\s|$)/, ' ').trim(), bet: minus(`${team} ${line > 0 ? '+' : ''}${line}`), unit: [] };
    }
    if (m || pick.marketType === 'total') {
      const side = ['over', 'under'].includes(dir) ? dir : m ? m[2].toLowerCase() : '';
      return { kind: 'total', name: m ? m[1] : title, bet: `${side.toUpperCase()} ${line != null ? line : m ? m[3] : ''}`.trim(), unit: STAT_UNITS.total };
    }
    return { kind: 'other', name: title, bet: title.toUpperCase(), unit: [] };
  };
  /* Font sizes that fit a 375 px ticket: one-line names to 46 px, else two lines at most 24 px; the bet to 68 px. */
  const nameSize = (name, max = 46) => {
    const one = Math.floor(150 / (Math.max(1, name.toUpperCase().length) * .6));
    /* Two lines plus the chip must clear the matchup row: at most 24 px (a 26-letter double-barrelled name fits). */
    return one >= 34 ? Math.min(max, one) : Math.max(20, Math.min(24, Math.floor(150 / (Math.max(...name.toUpperCase().split(/\s+/).map(w => w.length), 1) * .6))));
  };
  const betSize = (parts, cap = 68) => Math.max(34, Math.min(cap, Math.floor(306 / (parts.bet.length * .41 + Math.max(0, ...parts.unit.map(u => u.length)) * .18))));
  const ET_PARTS = (iso, opts) => new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', ...opts }).format(new Date(iso));
  const etHour = iso => Number(ET_PARTS(iso, { hour: 'numeric', hourCycle: 'h23' })) % 24;
  const weekday = iso => ET_PARTS(iso, { weekday: 'long' });
  const COUNT = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten'];
  /* The chef's line over the rail: "One for tonight.", "Three for today.", or the next game day's count. */
  /* One tonight cutoff for the chef's line, the ticket's kickoff and the Prep List: 5 PM Eastern or later. */
  const TONIGHT = 17;
  const tonight = iso => etHour(iso) >= TONIGHT;
  const ledeTitle = (rows, today) => !rows.length ? 'Nothing on the rail yet.'
    : `${COUNT[rows.length] || rows.length} for ${!today ? weekday(rows[0].kickoff) : rows.every(r => tonight(r.kickoff)) ? 'tonight' : 'today'}.`;
  /* Shrink longer rail headings; CSS also caps their width. */
  const ledeSize = title => title.length <= 16 ? null : Math.max(24, Math.floor(196 / (title.length * 0.4)));
  /* Counts belong to the category recap, not a mixed-ticket date-line record. */
  const dateLine = (nowIso, last) => {
    const lastDay = last && last.day ? `${last.day}T16:00:00Z` : null;
    const gap = lastDay ? (Date.parse(C.dayOf(nowIso) + 'T16:00:00Z') - Date.parse(lastDay)) / 86400000 : 99;
    return `${C.dayLabel(nowIso)}.${gap === 1 ? ` ${weekday(lastDay)} results below.` : ''}`;
  };
  /* Saved ticket results; single-leg margins must agree with the book grade. */
  const resultLine = pick => {
    if (pick.resultDetail) return `${pick.resultDetail}.`;
    if (C.isParlay(pick)) {
      const marks = pick.settlementLegResults;
      return Array.isArray(marks) && marks.length === (pick.legs || []).length && marks.length &&
        marks.every(mark => ['win', 'loss', 'push', 'void'].includes(mark))
        ? `${marks.filter(mark => mark === 'win').length}/${marks.length} legs hit.` : '';
    }
    const a = String(pick.actual || ''), line = Number(pick.line), dir = String(pick.direction || '').toLowerCase();
    const score = a.match(/^(.+?) (\d+), (.+?) (\d+)$/), stat = a.match(/:\s*([\d.]+)\s/);
    const lead = score ? `Final ${score[2]}-${score[4]}` : stat ? `Had ${stat[1]}` : '';
    const value = score ? (pick.athleteId || pick.marketType !== 'total' ? null : Number(score[2]) + Number(score[4])) : stat ? Number(stat[1]) : null;
    if (!lead) return '';
    if (value == null || !isNum(line) || !['over', 'under'].includes(dir) || !['win', 'loss'].includes(pick.result)) return `${lead}.`;
    const cleared = dir === 'over' ? value > line : value < line, by = Math.abs(value - line);
    return cleared === (pick.result === 'win') && by ? `${lead}, ${cleared ? 'cleared' : 'missed'} by ${+by.toFixed(1)}.` : `${lead}.`;
  };

  /* What a price needs to break even (no vig removed: this is the bettor's real bar). */
  const breakEven = odds => {
    const n = Number(odds);
    if (!Number.isFinite(n) || n === 0 || Math.abs(n) < 100) return null;
    return n > 0 ? 100 / (n + 100) : -n / (-n + 100);
  };
  /* The American price that matches a chance exactly: our "fair price". */
  const fairAmerican = chance => {
    if (!isNum(chance) || chance <= 0 || chance >= 1) return null;
    return chance >= 0.5 ? -Math.round(100 * chance / (1 - chance)) : Math.round(100 * (1 - chance) / chance);
  };
  const edgePoints = (chance, needs) => isNum(chance) && isNum(needs) ? round1(100 * (chance - needs)) : null;
  const pctText = x => isNum(x) ? `${Math.round(100 * x)}%` : '–';
  const pctOne = x => isNum(x) ? `${(100 * x).toFixed(1)}%` : '–';
  const oddsText = x => x == null || x === '' || !Number.isFinite(Number(x)) ? '–' : Number(x) > 0 ? `+${Number(x)}` : String(Number(x));
  const upsetChanceLine = w => `Kook’n gives them ${pctText(w.modelChance)} to win. The book implies ${pctText(w.marketChanceNoVig)} after removing its margin. At ${oddsText(w.odds)}, they need to win ${pctOne(breakEven(w.odds))} of the time to break even.`;

  /* Price age in plain words. Fresh ≤ 60 min, aging ≤ 4 h (the site's existing current-quote limit), else stale. */
  const quoteAge = (observedAt, kickoff, now = Date.now(), extra = {}) => {
    const at = Date.parse(observedAt);
    if (kickoff && Date.parse(kickoff) <= now) return { kind: 'started', minutes: null, label: 'Game started · saved pregame price' };
    if (extra.odds == null || extra.state === 'unpriced' || extra.state === 'reference') return { kind: 'unpriced', minutes: null, label: 'No price recorded' };
    if (extra.expiresAt && Date.parse(extra.expiresAt) <= now) return { kind: 'stale', minutes: null, label: 'Old price · check your book' };
    if (!Number.isFinite(at)) return { kind: 'stale', minutes: null, label: 'Price time unknown · check your book' };
    const minutes = Math.max(0, Math.round((now - at) / 60000));
    const ago = minutes < 1 ? 'just now' : minutes < 60 ? `${minutes} min ago` : `${Math.round(minutes / 60)} h ago`;
    if (minutes <= 60) return { kind: 'fresh', minutes, label: `Price checked ${ago}` };
    if (minutes <= 240) return { kind: 'aging', minutes, label: `Price checked ${ago}` };
    return { kind: 'stale', minutes, label: `Old price (${ago}) · check your book` };
  };

  /* Sportsbook names as bettors know them. ESPN BET became theScore Bet on Dec 1, 2025. */
  const BOOKS = { draftkings: 'DraftKings', fanduel: 'FanDuel', betmgm: 'BetMGM', betrivers: 'BetRivers', caesars: 'Caesars',
    fanatics: 'Fanatics', hardrockbet: 'Hard Rock Bet', hardrock: 'Hard Rock Bet', espnbet: 'theScore Bet', thescorebet: 'theScore Bet',
    bet365: 'bet365', ballybet: 'Bally Bet', pinnacle: 'Pinnacle', kalshi: 'Kalshi', prizepicks: 'PrizePicks', underdog: 'Underdog' };
  const bookLabel = name => {
    const raw = String(name || '').trim();
    if (!raw || /unavailable/i.test(raw)) return null;
    return BOOKS[raw.toLowerCase().replace(/[^a-z0-9]/g, '')] || raw;
  };

  /* Provider keys stay stable in the record; every public surface uses the current bettor-facing brand. */
  const postedBook = name => bookLabel(name) || (name ? String(name) : null);

  const STAT_WORD = { recYds: 'receiving yards', rec: 'catches', rushYds: 'rushing yards', car: 'carries', passYds: 'passing yards',
    att: 'pass attempts', cmp: 'completions', passTD: 'passing TDs', anyTD: 'anytime TD', rushTD: 'rushing TDs', recTD: 'receiving TDs' };
  const isParlayLike = row => Boolean(row && ((row.legs || []).length || row.parlayType || row.kind === 'parlays'));
  const isChefPick = pick => Boolean(pick.dailyChefDay || pick.lane === 'chef_pick');
  const funTicketLabel = pick => pick.parlayStyle === 'daily-double' ? 'Daily Double'
    : pick.parlayStyle === 'lotto' || Number(pick.odds) >= 1000 ? 'Lotto Parlay' : 'Fun ticket';
  /* One honest label per market. Game totals are game totals, never "team props". */
  const marketLabel = row => {
    if (!row) return '';
    if (row.parlayType === 'ladder') return row.ladder?.fullRollover ? 'Climb' : '80/20 Climb';
    if (isParlayLike(row)) return funTicketLabel(row);
    const market = String(row.market || row.marketType || '').toLowerCase();
    if (row.athleteId || row.player || STAT_WORD[row.market] || /yards|receptions|carries|attempts|completions|touchdown/.test(market)) {
      const word = STAT_WORD[row.market] || STAT_WORD[row.stat] || market || 'player line';
      return `Player prop · ${word}`;
    }
    if (row.kind === 'props' || row.kind === 'riskyProps') {
      const k = C ? C.marketKey(row) : null;
      return `Player prop · ${STAT_WORD[k] || (/touchdown|\btd\b/i.test(row.title || row.displayTitle || '') ? 'anytime TD' : 'player line')}`;
    }
    if (/team total/.test(market)) return 'Team total';
    if (/total/.test(market) || row.marketType === 'total' || (!row.athleteId && ['over', 'under'].includes(String(row.direction || '').toLowerCase()))) return 'Game total';
    if (/spread/.test(market) || row.marketType === 'spread') return 'Spread';
    if (/moneyline|winner/.test(market) || row.marketType === 'moneyline') return 'Moneyline';
    return 'Game line';
  };
  const niceTitle = text => String(text || '').replace(/\b(OVER|UNDER)\b/g, m => m.toLowerCase())
    .replace(/\bESPN\s*BET\b/gi, 'theScore Bet')
    .replace(/\breceptions\b/gi, 'catches').replace(/\s+/g, ' ').trim();

  /* The "why" and "watch out" lines, from the play's own published words. Counterpoints never become a "why". */
  const sentences = text => String(text || '').split(/(?<=[.!?])\s+(?=[A-Z0-9"“])/).map(s => s.trim()).filter(Boolean);
  const WHY_PREFIX = /^(Role:|Defense:|Checked before publishing:|Weather:|Injury:|Matchup:|Volume:|Usage:)/;
  /* A hit count is history, not a reason: it is shown on its own neutral line, never as support. */
  const HISTORY_SENTENCE = /^(Last \d+ games?:|This season:|Season:)/i;
  const WHY_SKIP = /\braw\b|adjust|needed at|is needed|percentage points|projection is|reads \d|estimate|guarantee|confidence \d|\bedge is\b|units per unit|percentile|^Our (number|projection) is/i;
  /* Never a reason, whatever its prefix: uncalibrated chances and untested numbers. */
  const NEVER_WHY = /\d+(\.\d+)?% likely|tested against a line|uncalibrated|probably lower|true chance is|breaks even at|\b\d+ of (his|her|their|its)?\s*last \d+\b|\bin \d+ of (his|her|their|its) last \d+/i;
  const WATCH_SKIP = /not a guarantee|does not take the field|confidence \d+ of 10|games? this season\.?$|voided|in-game injury|handful of touches|estimated chance/i;
  const whyLines = pick => {
    if (pick?.modelLean && !pick.athleteId) return ((pick.reasoning || {}).context || []).filter(s => !NEVER_WHY.test(s)).slice(0, 2);
    const out = [];
    for (const value of (pick && pick.reasons) || []) {
      if (out.length >= 2) break;
      if (!HISTORY_SENTENCE.test(value) && !NEVER_WHY.test(value) && !WHY_SKIP.test(value)) out.push(String(value).trim());
    }
    if (pick && pick.reason && !/against this side/i.test(pick.reason) && !HISTORY_SENTENCE.test(pick.reason) && !NEVER_WHY.test(pick.reason)) out.push(String(pick.reason).trim());
    for (const s of sentences(pick && pick.why)) {
      if (out.length >= 2) break;
      if (/against this side/i.test(s) || HISTORY_SENTENCE.test(s) || NEVER_WHY.test(s)) continue;
      /* A defense line that the play's own caution says points against this side is not support. */
      if (/^Defense:/.test(s) && /positional allowance points against|defense (points|leans) against/i.test(String(pick.risk || ''))) continue;
      if (WHY_PREFIX.test(s) || !WHY_SKIP.test(s)) out.push(s.replace(/^Prop lean:\s*/i, ''));
    }
    return out.filter(s => (!WHY_SKIP.test(s) || WHY_PREFIX.test(s)) && !NEVER_WHY.test(s)).map(s => s.replace(/^Role: \d+(?:st|nd|rd|th) of [12] .*? by projected (\w+), ([\d.]+) a game\.$/, 'Role: $2 projected $1 a game.')).slice(0, 2);
  };
  const historyLine = pick => sentences(pick && pick.why).find(x => HISTORY_SENTENCE.test(x))
    || (pick && pick.reason && /\b\d+ of (his|her|their|its)?\s*last \d+\b|\bin \d+ of (his|her|their|its) last \d+/i.test(pick.reason) ? String(pick.reason).trim() : null)
    || ((pick && pick.reasoning && pick.reasoning.history) || null);
  const watchLine = pick => {
    const list = [...((pick && pick.cautions) || []), ...sentences(pick && pick.risk), ...((pick && pick.reasoning && pick.reasoning.cautions) || [])];
    const hit = list.find(s => !WATCH_SKIP.test(s) && !/^Our (number|projection) is [\d.]+\.?$/i.test(s));
    return hit ? hit.replace(/^Statistical counterpoint:\s*/i, '') : null;
  };

  /* Spread projections store home margins; display selected-team handicaps. */
  const pickProjection = pick => {
    if (!isNum(pick?.projection) || pick?.marketType === 'moneyline' || pick?.market === 'moneyline') return null;
    if (pick.marketType !== 'spread' && pick.market !== 'spread') return Number(pick.projection);
    const side = String(pick.direction || pick.side || '').toLowerCase();
    return side === 'home' ? -Number(pick.projection) : side === 'away' ? Number(pick.projection) : null;
  };

  /* Show the published comparison without exposing calibration inputs. */
  const howWeGotIt = pick => {
    const pap = (pick && pick.probabilityAtPublication) || {};
    const parts = [];
    const projection = pickProjection(pick);
    if (isNum(projection) && isNum(pick && pick.line)) parts.push(`Our model projects ${round1(projection)} against the ${pick.line} line.`);
    const needs = isNum(pap.breakEven) ? pap.breakEven : breakEven(pick && pick.odds);
    if (isNum(pap.chance) && isNum(needs)) { const e = edgePoints(pap.chance, needs); parts.push(`At ${oddsText(pick.odds)} the price needs ${pctOne(needs)}, so our chance is ${e > 0 ? '+' : ''}${e} points ${e >= 0 ? 'above' : 'below'} that.`); }
    return parts;
  };

  /* A best bet, fun ticket or Climb rung as a view model. */
  const pickVM = (pick, now = Date.now()) => {
    const pap = pick.probabilityAtPublication || {};
    const chance = isNum(pap.chance) ? pap.chance : null;
    const needs = isNum(pap.breakEven) ? pap.breakEven : breakEven(pick.odds);
    const edge = isNum(pap.edgePoints) ? round1(pap.edgePoints) : edgePoints(chance, needs);
    const state = C ? C.pickState(pick, now) : { word: '', tone: '' };
    const kind = pick.parlayType === 'ladder' ? 'climb' : isParlayLike(pick) ? 'fun' : 'best';
    const result = pick.result;
    const moneyline = pick.marketType === 'moneyline' || pick.market === 'moneyline';
    /* What a reader can still do with this play. "Open": the price is live. "Expired": still on the card and graded at
       the posted price, but that price is older than our freshness limit. "Closed": new entries stopped
       (line moved past its limit), pulled or withdrew it, or the game started. Only an open play gets the pitch. */
    const word = state.word;
    const mode = result ? 'settled' : state.tone === 'open' ? 'open' : word === 'Price expired' ? 'expired' : 'closed';
    const standing = mode === 'expired';
    const book = postedBook(pick.book);
    const at = `${oddsText(pick.odds)}${pick.book ? ` (${book})` : ''}`;
    const status = result ? word : mode === 'expired' ? 'Posted price may be gone' : word === 'Line moved' ? 'Off the card' : word === 'Pulled' ? 'Pulled before posting' : word;
    const statusNote = mode === 'expired' ? `Still on the card and graded at ${at}, the price we posted. That price is older than our freshness limit, so check your book before playing it.`
      : word === 'Line moved' ? (/graded/i.test(pick.entryNote || '') ? String(pick.entryNote).replace(/\.\.+/g, '.').trim()
        : `${pick.entryNote ? String(pick.entryNote).trim() + ' ' : 'Off the card. '}It is still graded at ${pick.line != null && !moneyline && !isParlayLike(pick) ? `${pick.line} ` : ''}${at}, the price we posted.`)
        : word === 'Pulled' ? (/graded/i.test(pick.entryNote || '') ? String(pick.entryNote).replace(/\.\.+/g, '.').trim() : `${pick.entryNote ? String(pick.entryNote).replace(/\.\.+/g, '.').trim() : 'Pulled over news before its post went out.'} It still counts and is graded at ${at}.`)
          : word === 'Withdrawn' ? `Withdrawn before kickoff.${pick.entryNote ? ' ' + pick.entryNote : ''}`
            : pick.gameFinal ? `Game final. Prop grade pending at the posted price of ${at}.`
            : word === 'In play' ? (Date.parse(pick.kickoff) < now - 4 * 3600000 ? `Game over or running late · awaiting the result. Graded at ${at}, the price we posted.` : `In play. Graded at ${at}, the price we posted.`) : '';
    /* One line for compact tickets. */
    const graded = `graded at ${pick.line != null && !moneyline && !isParlayLike(pick) && word === 'Line moved' ? `${pick.line} ` : ''}${at}`;
    const awaitingResult = word === 'In play' && Date.parse(pick.kickoff) < now - 4 * 3600000;
    const statusShort = word === 'Final · grade pending' ? word : awaitingResult ? `Awaiting result · ${graded}` : mode === 'expired' ? 'Posted price expired · check your book' : word === 'Line moved' ? `Off the card · ${graded}` : word === 'Pulled' ? `Pulled before posting · ${graded}`
      : word === 'Withdrawn' ? 'Withdrawn before kickoff' : word === 'Posted ticket' ? 'Posted ticket · not settled' : word === 'In play' ? `In play · ${graded}` : '';
    const stub = result === 'win' ? { cls: 'hit', big: '✓', small: 'Hit' }
      : result === 'loss' ? { cls: 'miss', big: '✗', small: 'Miss' }
        : result === 'push' || result === 'void' ? { cls: 'push', big: '–', small: result === 'void' ? 'Void' : 'Push' }
          : kind !== 'best' ? { cls: mode === 'open' ? 'fun' : 'closed', big: oddsText(pick.odds), small: mode === 'open' ? (kind === 'climb' ? 'Climb' : 'Fun') : mode === 'expired' ? 'Old price' : awaitingResult ? 'Awaiting result' : status }
            : mode === 'open' && chance != null ? { cls: 'open', big: pctText(chance), small: 'our chance' }
              : mode === 'open' ? { cls: 'open', big: oddsText(pick.odds), small: 'posted price' }
                : mode === 'expired' && chance != null ? { cls: 'closed', big: pctText(chance), small: 'at posted price' }
                  : mode === 'expired' ? { cls: 'closed', big: oddsText(pick.odds), small: 'posted price' }
                    : { cls: 'closed', big: pick.odds != null ? oddsText(pick.odds) : '•', small: awaitingResult ? 'Awaiting result' : status || 'Closed' };
    return {
      id: pick.id, kind, league: pick.league, title: niceTitle(pick.displayTitle || pick.title), market: marketLabel(pick),
      odds: pick.odds, book: pick.book ? book : null, chance, needs, edge, fair: fairAmerican(chance),
      calibrated: pap.calibrated !== false && chance != null, why: whyLines(pick), watch: watchLine(pick), history: historyLine(pick),
      state, mode, status, statusNote, statusShort, standing, stub, kickoff: pick.kickoff, featured: Boolean(pick.featured), posted: Boolean(pick.posted),
      estimated: Boolean(pick.priceEstimated), assumed: Boolean(pick.priceAssumed), lotto: kind === 'fun' && funTicketLabel(pick) === 'Lotto Parlay',
      legs: (pick.legs || []).map(leg => niceTitle(typeof leg === 'string' ? leg : leg.title || leg.displayTitle || leg.selection || leg.player || '')).filter(Boolean),
      href: pick.community && pick.card ? pick.card : `#pick/${encodeURIComponent(pick.id)}`, result,
    };
  };

  /* Compare prices at the same line. */
  const lineVM = (row, now = Date.now()) => {
    const g = row.grade || {};
    const needs = isNum(g.needs) ? g.needs : breakEven(row.odds);
    const chance = isNum(g.chance) ? g.chance : null;
    const sameLine = (row.books || []).filter(b => Number(b.line) === Number(row.line) && bookLabel(b.displayBook || b.book) && isNum(Number(b.odds)) && !/hard ?rock/i.test(b.book));
    const others = (row.books || []).filter(b => Number(b.line) !== Number(row.line) && bookLabel(b.displayBook || b.book));
    const best = row.bestSameLine || sameLine.slice().sort((a, b) => Number(b.odds) - Number(a.odds))[0];
    const age = quoteAge(row.observedAt, row.kickoff, now, { odds: row.odds, state: row.state, expiresAt: row.expiresAt });
    const displayChance = Object.hasOwn(g, 'chanceDisplay') ? (isNum(g.chanceDisplay) ? g.chanceDisplay : null) : chance;
    return {
      id: row.id, title: niceTitle(row.title), league: row.league, gameId: row.gameId, athleteId: row.athleteId || null,
      player: row.player || null, stat: row.stat || (C ? C.marketKey(row) : null), market: marketLabel(row), direction: row.direction || row.side || null,
      line: row.line, odds: row.odds, book: bookLabel(row.displayBook || row.book), kickoff: row.kickoff, state: row.state,
      bestOdds: best ? Number(best.odds) : null, bestBook: best ? bookLabel(best.displayBook || best.book) : null, booksCount: sameLine.length,
      otherLines: others.map(b => ({ book: bookLabel(b.displayBook || b.book), line: b.line, odds: b.odds })),
      chance: displayChance, needs, edge: isNum(g.edge) ? round1(g.edge) : edgePoints(displayChance, needs), fair: displayChance != null && isNum(g.fairOdds) ? g.fairOdds : fairAmerican(displayChance),
      position: row.position || null, tier: g.view || g.tier || 'none', thin: Boolean(g.thin), limited: Boolean(g.limited), calibrated: g.calibrated === true,
      caution: Boolean(g.performanceCaution), age, projection: g.projection, isProp: Boolean(row.athleteId || row.player),
      key: officialKey(row), opened: isNum(row.opened) ? row.opened : isNum(row.move) && isNum(row.line) ? round1(row.line - row.move) : null, src: row,
    };
  };
  /* Match posted picks by market and side. */
  let gameLookup = null;
  const officialKey = row => {
    let dir = String(row.direction || row.side || '').toLowerCase();
    if (!dir && !row.athleteId && /spread/i.test(String(row.marketType || row.market || '')) && gameLookup) {
      const g = gameLookup(row.gameId), team = String(row.title || '').trim().split(/\s+/)[0];
      if (g && team) dir = team === (g.home || {}).abbr ? 'home' : team === (g.away || {}).abbr ? 'away' : '';
    }
    if (row.athleteId) return ['prop', row.gameId, row.athleteId, C ? C.marketKey(row) : row.market, dir].join('|');
    const m = String(row.marketType || row.market || '').toLowerCase();
    return [/spread/.test(m) ? 'spread' : /total/.test(m) ? 'total' : /money|winner/.test(m) ? 'ml' : m, row.gameId, dir].join('|');
  };
  const onBoard = (vm, now = Date.now()) => vm.state === 'open' && isNum(Number(vm.odds)) && Math.abs(Number(vm.odds)) >= 100 && vm.book && Date.parse(vm.kickoff) > now;
  /* Does a defense rank support or work against the side of a bet? Uses the raw rank (allows more = soft) and
     needs three games, the same rule as the game page. */
  const defenseVerdict = (rawTone, dir, games) => { const d = String(dir || '').toLowerCase(); if (!(games >= 3) || !['over', 'under'].includes(d)) return null;
    if ((d === 'over' && rawTone === 'soft') || (d === 'under' && rawTone === 'tough')) return 'supports';
    return (d === 'over' && rawTone === 'tough') || (d === 'under' && rawTone === 'soft') ? 'opposes' : null; };
  const hasValue = vm => vm.calibrated && ['lean', 'strong'].includes(vm.tier) && !vm.thin && !vm.limited && isNum(vm.edge) && vm.edge > 0;
  /* One row per player, stat and side (or game market and side): keep the strongest edge, count the rest. */
  const collapse = rows => {
    const groups = new Map();
    for (const r of rows) {
      const key = [r.gameId, r.athleteId || r.player || '', r.isProp ? r.stat : r.market, String(r.direction || '').toLowerCase()].join('|');
      const prev = groups.get(key);
      if (!prev) groups.set(key, { ...r, alternates: 0 });
      else {
        const better = (Number(!!r.official) - Number(!!prev.official) || (r.edge ?? -99) - (prev.edge ?? -99)) > 0 ? r : prev;
        groups.set(key, { ...better, alternates: prev.alternates + 1 });
      }
    }
    return [...groups.values()];
  };
  /* Today's short research lists favor props, then sides, then a single total. The full Research board keeps
     every line and its own filters; this changes no posted play or quality gate. */
  const todayMarketRank = row => {
    if (row.isProp || row.athleteId || row.stat) return 0;
    const market = String(row.marketType || row.market || row.src?.marketType || row.src?.market || '').toLowerCase();
    return /total/.test(market) ? 2 : 1;
  };
  const SORTS = {
    edge: (a, b) => (b.edge ?? -99) - (a.edge ?? -99) || Date.parse(a.kickoff) - Date.parse(b.kickoff),
    chance: (a, b) => (b.chance ?? -1) - (a.chance ?? -1) || (b.edge ?? -99) - (a.edge ?? -99),
    kickoff: (a, b) => Date.parse(a.kickoff) - Date.parse(b.kickoff) || String(a.gameId).localeCompare(String(b.gameId)) || (b.edge ?? -99) - (a.edge ?? -99),
  };
  /* Heavy favorites: a "100%" trend at −900 still needs 90% to break even. Shown by default while the rule
     decides (R5); the Trends chip can hide them. */
  const heavyFavorite = odds => { const need = breakEven(odds); return need != null && need > 0.8; };
  const trendText = row => {
    const need = breakEven(row.odds);
    return `${row.hits} of ${row.games}${need != null ? ` · this price needs ${pctText(need)} to win often enough` : ' · no price recorded'}`;
  };
  const opponentTrendText = row => {
    const dvp = row && row.dvp || {}, split = row && row.vsQuality || {}, adj = row && row.opponentAdjustment || {};
    const labels = row && row.league === 'CFB'
      ? [['fbsTopHalf', 'FBS top half'], ['fbsBottomHalf', 'FBS bottom half'], ['fcs', 'FCS (excluded)']]
      : [['top10', 'top 10'], ['middle', 'middle'], ['bottom10', 'bottom 10']];
    const parts = labels.map(([key, label]) => {
      const s = split[key];
      return s && s.games ? `${label}: ${s.hits} of ${s.games}` : null;
    }).filter(Boolean);
    const rank = dvp.rank && dvp.of ? `Tonight's defense is #${dvp.rank} of ${dvp.of} against this position (1 allows the least).` : '';
    const history = parts.length ? `History by opponent quality: ${parts.join(' · ')}.` : '';
    const like = adj.comparable && adj.comparable.games ? `Against defenses like tonight's: ${adj.comparable.hits} of ${adj.comparable.games}.` : '';
    const verdict = adj.against ? 'That streak was padded by FCS or bottom-30 defenses, so it works against this trend tonight.'
      : adj.supports ? 'Games against defenses like this support the trend.' : '';
    const fill = row && row.includesPriorSeason ? ' Includes 2025 games with the same team and current quarterback.' : '';
    return [rank, like, history, verdict].filter(Boolean).join(' ') + fill;
  };

  /* Games: rank by how unusual our gap with the market is (percentile against every stored game), not raw points. */
  const gapScore = game => {
    const gap = (game.marketRead || {}).ourGap || {};
    const values = [gap.margin, gap.total].map(x => x && isNum(x.percentile) ? x.percentile : null).filter(x => x != null);
    if (!values.length || game.fcs || (game.v2 || {}).sparse || !game.market) return -1;
    return Math.max(...values);
  };

  const cumulativeUnits = (picks, unitsFor, includeParlays = false) => {
    const rows = picks.filter(p => (includeParlays || !isParlayLike(p)) && !p.priceAssumed && typeof p.odds === 'number' && ['win', 'loss', 'push'].includes(p.result))
      .map(p => !includeParlays && p.earlyExit && p.result === 'loss' ? { ...p, earlyExit: false, units: -1 * (Number(p.riskUnits) > 0 ? Number(p.riskUnits) : 1) } : p)
      .sort((a, b) => String(a.settledAt || a.kickoff).localeCompare(String(b.settledAt || b.kickoff)));
    let total = 0;
    return rows.map(p => { total += unitsFor(p) || 0; return { id: p.id, at: p.settledAt || p.kickoff, units: Math.round(total * 100) / 100 }; });
  };
  const clvSummary = rows => {
    const measured = (rows || []).filter(r => isNum(r.clv));
    return { measured: measured.length, beat: measured.filter(r => r.clv > 0).length, tied: measured.filter(r => r.clv === 0).length,
      lost: measured.filter(r => r.clv < 0).length, avg: measured.length ? round1(measured.reduce((s, r) => s + r.clv, 0) / measured.length * 10) / 10 : null };
  };

  /* Canonical routes and legacy redirects. */
  const MORE_PAGES = ['start', 'saved', 'arbs', 'lab', 'schedule', 'feedback', 'status', 'glossary'];
  const gameDate = value => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value || '')) return null;
    const day = new Date(`${value}T12:00:00Z`);
    return Number.isFinite(day.getTime()) && day.toISOString().slice(0, 10) === value ? value : null;
  };
  const gamesPath = (tab, league, day, review, book) => {
    const params = new URLSearchParams();
    if (league && league !== 'ALL') params.set('sport', league);
    if (day) params.set('date', day);
    if (tab === 'favorites' && review === false) params.set('view', 'matchups');
    if (review) {
      params.set('view', 'review');
      if (book) params.set('book', book);
    }
    return `#games${tab && tab !== 'upcoming' ? `/${tab}` : ''}${params.size ? `?${params}` : ''}`;
  };
  const favoritePath = (league, day, review, book) => gamesPath('favorites', league, day, review, book);
  const parseHash = hash => {
    const raw = String(hash || '').replace(/^#\/?/, '');
    const cut = raw.indexOf('?');
    const path = cut < 0 ? raw : raw.slice(0, cut), query = cut < 0 ? '' : raw.slice(cut + 1);
    const parts = path.split('/').map(v => { try { return decodeURIComponent(v); } catch (_) { return ''; } });
    return { parts, params: new URLSearchParams(query) };
  };
  const resolve = hash => {
    const { parts, params } = parseHash(hash);
    const [v = '', a = '', b = ''] = parts;
    const rest = parts.slice(1).join('/');
    const q = params.get('q') || '';
    switch (v) {
      case 'games-football': case 'games-college': case 'games-nba': case 'games-cbb': return { view: 'games', tab: 'upcoming', anchor: v };
      case 'cbb-picks': return { view: 'today', anchor: v, league: 'CBB' };
      case 'today-card': case 'today-climb': case 'today-posted-straights': return { view: 'today', anchor: v };
      case '': case 'today': case 'sports': case 'home': case 'overview': case 'digest': return { view: 'today', league: params.get('sport') ? params.get('sport').toUpperCase() : null };
      case 'pick': return rest ? { view: 'pick', id: rest } : { view: 'today' };
      case 'research': {
        const lineParams = ['type', 'sort', 'show', 'q'].some(key => params.has(key));
        const mode = a === '' ? (lineParams ? 'lines' : 'news') : ['lines', 'trends', 'milestones', 'players', 'news', 'prices'].includes(a) ? a : 'lines';
        const ctx = C.researchContext && (mode === 'trends' ? C.researchContext(`#trends?${params}`)
          : mode === 'players' && ['stat', 'sample', 'date', 'position'].some(key => params.has(key)) ? C.researchContext(`#stats?${params}`) : null);
        return { view: 'research', mode, ctx, type: params.get('type') || null, sort: params.get('sort') || null, q, game: params.get('game') || null, sub: params.get('view') || null, rate: params.get('rate') || null, show: params.get('show') || null, pl: (params.get('pl') || '').toUpperCase() || null,
          league: params.get('sport') ? params.get('sport').toUpperCase() : null };
      }
      case 'edges': return { view: 'research', mode: 'lines', type: params.get('type') || 'all', sort: params.get('sort') || 'edge',
        show: params.get('show') || 'value', q, league: params.get('sport') ? params.get('sport').toUpperCase() : 'ALL', edges: true };
      case 'board': return { view: 'research', mode: 'lines', type: a === 'props' ? 'props' : a === 'favorites' ? 'all' : 'games',
        sort: a === 'favorites' || params.get('best') ? 'edge' : (params.get('sort') === 'time' ? 'kickoff' : params.get('sort') === 'confidence' ? 'chance' : null),
        q: q || (params.get('market') && params.get('market') !== 'all' ? params.get('market') : ''), league: params.get('sport') ? params.get('sport').toUpperCase() : null, legacy: true };
      case 'lines': return { view: 'research', mode: 'lines', type: 'all', legacy: true };
      case 'props': return { view: 'research', mode: 'lines', type: 'props', legacy: true };
      case 'trends': return { view: 'research', mode: 'trends', game: rest || null, q, league: params.get('sport') ? params.get('sport').toUpperCase() : null, legacy: true,
        ctx: [...params.keys()].length && C && C.researchContext ? C.researchContext(`#trends?${params}`) : null };
      case 'stats': case 'charts': case 'players': return { view: 'research', mode: 'players', sub: a === 'defense' ? 'defense' : a === 'teams' ? 'teams' : ['search', 'players'].includes(a) || (q && !['stat', 'sample', 'date', 'position'].some(key => params.has(key))) ? 'search' : null, q,
        game: params.get('game') || null, league: params.get('sport') ? params.get('sport').toUpperCase() : null, legacy: true, ctx: [...params.keys()].length && C && C.researchContext ? C.researchContext(`#stats?${params}`) : null };
      case 'defense': return { view: 'research', mode: 'players', sub: 'defense', legacy: true };
      case 'games': {
        const day = ['favorites', 'live'].includes(a) && gameDate(params.get('date'));
        return { view: 'games', tab: ['favorites', 'live', 'final'].includes(a) ? a : 'upcoming',
          league: params.get('sport') ? params.get('sport').toUpperCase() : null, ...(day ? { day } : {}),
          ...(a === 'favorites' ? { review: params.get('view') !== 'matchups', book: params.get('book') } : {}) };
      }
      case 'scores': return { view: 'games', tab: 'live', league: a ? a.toUpperCase() : 'ALL', legacy: true };
      case 'sport': return { view: 'games', tab: 'live', league: (a || 'NBA').toUpperCase(), legacy: true };
      case 'game': return rest ? { view: 'game', id: rest.split('#')[0], anchor: rest.split('#')[1] || null } : { view: 'games', tab: 'upcoming' };
      case 'player': return { view: 'player', league: ['NFL', 'CFB', 'NBA', 'CBB'].includes((a || 'NFL').toUpperCase()) ? (a || 'NFL').toUpperCase() : 'NFL', id: b,
        stat: params.get('stat') || null, season: params.get('season') || null, sample: params.get('sample') || null,
        line: params.get('line') || null, direction: params.get('direction') || null, ...(params.has('book') ? { book: params.get('book') } : {}), ...(params.has('game') ? { game: params.get('game') } : {}) };
      case 'team': return { view: 'team', league: (a || 'NFL').toUpperCase() === 'CFB' ? 'CFB' : 'NFL', id: b };
      case 'record':
        /* The Climb has its own page; trials of out-of-season sports were retired (owner, Nov 30). */
        if (a === 'climb') return { view: 'climb', legacy: true };
        return { view: 'record', tab: ['chef', 'double', 'fun', 'all', 'model'].includes(a) ? a : 'official', anchor: a === 'calendar' ? 'calendar' : null,
          league: params.get('sport') ? params.get('sport').toUpperCase() : null, ...(a === 'trials' ? { legacy: true } : {}) };
      case 'climb': return { view: 'climb' };
      case 'join': return { view: 'join' };
      case 'lab': return { view: 'record', tab: 'official', anchor: null, league: null, legacy: true };
      case 'results': return { view: 'record', tab: 'official', league: params.get('sport') ? params.get('sport').toUpperCase() : null, legacy: true };
      case 'model': return { view: 'record', tab: 'model', legacy: true };
      case 'vegas': return { view: 'vegas', league: a ? a.toUpperCase() : null };
      case 'first-quarter':
      case 'bonuses': return { view: v, stat: a };
      case 'more': case 'tools': case 'responsible': case 'schedule': case 'status': return { view: 'join', legacy: true };
      case 'ticket': case 'parlays': return { view: 'ticket' };
      default: return MORE_PAGES.includes(v) ? { view: v } : { view: 'today' };
    }
  };
  /* Preserve shared controls when redirecting legacy links. */
  const canonical = route => {
    if (!route.legacy) return null;
    if (route.view === 'research') {
      const params = new URLSearchParams();
      if (route.type && route.type !== 'all') params.set('type', route.type);
      if (route.sort) params.set('sort', route.sort);
      if (route.q) params.set('q', route.q);
      if (route.game) params.set('game', route.game);
      if (route.sub) params.set('view', route.sub);
      if (route.league && route.league !== 'ALL') params.set('sport', route.league);
      if (route.mode === 'trends' && route.ctx) {
        for (const [key, field] of Object.entries({period:'trendPeriod', stat:'trendStat', sample:'trendWindow', date:'trendDay', rate:'trendRate', kind:'trendKind'}))
          if (route.ctx[field]) params.set(key, route.ctx[field]);
      }
      if (route.mode === 'players' && route.ctx) {
        for (const [key, field] of Object.entries({stat:'chartStat', sample:'chartWindow', date:'chartDay', position:'chartPos'}))
          if (route.ctx[field]) params.set(key, route.ctx[field]);
        if (!route.sub) params.set('view', 'matchup');
      }
      const tail = params.toString();
      return `#research/${route.mode}${tail ? '?' + tail : ''}`;
    }
    if (route.view === 'games') return `#games/live${route.league && route.league !== 'ALL' ? '?sport=' + route.league : ''}`;
    if (route.view === 'record') return `${route.tab === 'official' ? '#record' : '#record/' + route.tab}${route.league && route.league !== 'ALL' ? '?sport=' + route.league : ''}`;
    if (route.view === 'join') return '#join';
    if (route.view === 'climb') return '#climb';
    return null;
  };
  /* Five destinations (owner, Nov 30): Today, Results, Climb, Players, Join. Games and matchups open from Today. */
  const TAB_OF = { today: 'today', pick: 'today', games: 'games', game: 'games', team: 'games', research: 'players', player: 'players',
    'first-quarter': 'players', record: 'record', vegas: 'record', climb: 'climb', join: 'join', more: 'join', ticket: 'join', bonuses: 'join' };
  MORE_PAGES.forEach(p => { TAB_OF[p] = 'join'; });
  TAB_OF.lab = 'record';

  const PROP_SPORTS = new Set(['NFL', 'CFB', 'NBA', 'CBB']);
  const propSport = league => PROP_SPORTS.has(String(league || '').toUpperCase()) ? String(league).toUpperCase() : 'NFL';
  const propsHref = league => `#research/players?sport=${propSport(league)}`;

  const model = { splitColours, ledeSize, goodTo, latestPickQuote, entryOpen, holdOf, pickHold, heldWords, heldShort, heldQuote, afterPostingWords, priceMatch, averageGap, researchPrice, breakEven, fairAmerican, edgePoints, pctText, pctOne, oddsText, upsetChanceLine, quoteAge, bookLabel, postedBook, marketLabel, niceTitle, sentences,
    whyLines, watchLine, historyLine, pickProjection, howWeGotIt, pickVM, lineVM, officialKey, onBoard, hasValue, defenseVerdict, collapse, SORTS, heavyFavorite, trendText, opponentTrendText, gapScore,
    cumulativeUnits, clvSummary, parseHash, resolve, canonical, TAB_OF, MORE_PAGES, propSport, propsHref, isParlayLike, climbWords, heroBets,
    teamPanel, STAT_UNITS, betParts, nameSize, betSize, ledeTitle, dateLine, resultLine, minus, todayMarketRank };

  if (typeof document === 'undefined') return { model };

  /* =====================================================================
     BROWSER: data, state, views.
     ===================================================================== */

  const { esc, when, whenShort, dayLabel, ago } = C;
  const $ = s => document.querySelector(s);

  const PICKER_LEAGUES = ['ALL', 'NFL', 'CFB', 'NBA', 'CBB'];
  const saved = {
    get(key, fallback) { try { const v = localStorage.getItem('kr:' + key); return v == null ? fallback : JSON.parse(v); } catch (e) { return fallback; } },
    set(key, value) { try { localStorage.setItem('kr:' + key, JSON.stringify(value)); } catch (e) { /* private mode */ } },
  };
  const bs = (v => v && typeof v === 'object' ? v : {})(saved.get('board', {}));
  const state = {
    /* Only a sport with plays is remembered; an old scores-only choice (NHL, MLB…) starts on All sports. */
    league: (l => PICKER_LEAGUES.includes(l) ? l : 'ALL')(P.league(saved.get('league', 'ALL'))),
    board: { type: ['all', 'props', 'games'].includes(bs.type) ? bs.type : 'all', sort: ['edge', 'chance', 'kickoff'].includes(bs.sort) ? bs.sort : 'edge', show: bs.show === 'all' || (bs.show == null && bs.value === false) ? 'all' : 'value', limit: 40 },
    q: '', trends: { period: 'full', rate: '80', window: 'season', kind: 'main', heavy: true, stat: 'all', day: 'all', limit: 40 },
    players: { q: '', pos: 'WR', stat: 'recYds', scope: 'season', order: 'soft', sub: 'matchup', game: 'next', chartStat: 'recYds', chartPos: 'all', chartWindow: 'season', league: 'NFL' },
    games: { sort: 'bettable', all: false, q: '', day: null, status: 'all', upDay: null, nav: { window: 'all', close: false, conf: 'all' } }, player: { key: null, stat: null, season: 'current', window: 'all', line: '', direction: 'over' },
    record: { season: 'current', phase: 'current', q: '', cal: { month: null, league: 'ALL', day: null } },
    watchlist: (Array.isArray(saved.get('watchlist', [])) ? saved.get('watchlist', []) : []).filter(r => r && typeof r.key === 'string' && /^#(player|game)\//.test(r.href)).slice(0, 100),
    ticket: Array.isArray(saved.get('ticket', [])) ? saved.get('ticket', []).filter(r => r && typeof r.id === 'string').slice(0, 20) : [],
    stake: { amount: 1, mode: 'units', unit: 10, ...(saved.get('stake', null) && typeof saved.get('stake', null) === 'object' ? saved.get('stake', {}) : {}) },
    arb: { first: 150, second: -130, bankroll: 100, ...(saved.get('arb', null) && typeof saved.get('arb', null) === 'object' ? saved.get('arb', {}) : {}) },
  };
  const saveBoard = () => { const { limit, ...rest } = state.board; saved.set('board', rest); };
  /* Research controls persist under the old site's kr:research-preferences key, in its shape. */
  (() => {
    if (!C.researchPreferences) return;
    const raw = saved.get('research-preferences', {});
    const pr = C.researchPreferences(raw && typeof raw === 'object' ? raw : {});
    Object.assign(state.trends, { period: pr.trendPeriod || 'full', rate: pr.trendRate, stat: pr.trendStat || 'all', kind: pr.trendKind, window: pr.trendWindow, day: pr.trendDay });
    Object.assign(state.players, { chartStat: pr.chartStat, chartPos: pr.chartPos, chartWindow: pr.chartWindow });
  })();
  const savePrefs = () => {
    const raw = saved.get('research-preferences', {});
    saved.set('research-preferences', { ...(raw && typeof raw === 'object' ? raw : {}), trendPeriod: state.trends.period, trendRate: state.trends.rate, trendStat: state.trends.stat, trendKind: state.trends.kind,
      trendWindow: state.trends.window, trendDay: state.trends.day, chartStat: state.players.chartStat, chartPos: state.players.chartPos, chartWindow: state.players.chartWindow });
  };
  /* Team ids and free-text searches don't carry between sports, so a sport change clears them (as the old site did). */
  const setLeague = value => {
    const next = P.league(String(value || '').toUpperCase());
    if (next === state.league) return;
    state.league = next; if (PICKER_LEAGUES.includes(next)) saved.set('league', next);
    state.q = ''; state.players.q = ''; state.games.q = ''; state.record.q = ''; state.players.game = 'next';
  };
  /* Section-level page counts for the optional feedback note. Names only, never searches or players. */
  const countVisit = view => {
    const raw = saved.get('usage', {});
    const usage = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {};
    usage[view] = Math.min(10000, (Number(usage[view]) || 0) + 1);
    saved.set('usage', usage);
  };

  /* Production reads only the payloads built beside this application. */
  const bases = ['data/'];
  let base = null;
  const fetchJSON = async path => {
    const order = base ? [base, ...bases.filter(b => b !== base)] : bases;
    let error;
    for (const b of order) {
      try {
        const r = await fetch(b + path, { cache: 'no-cache' });
        if (!r.ok) throw new Error(`${path} returned ${r.status}`);
        const json = await r.json();
        base = b; return json;
      } catch (e) { error = e; }
    }
    throw error;
  };
  const cache = new Map();
  const get = path => {
    const hit = cache.get(path);
    if (hit && Date.now() - hit.at < 300000) return hit.promise;
    const promise = fetchJSON(path);
    promise.catch(() => cache.delete(path));
    cache.set(path, { at: Date.now(), promise });
    return promise;
  };
  /* A missing optional file is remembered for five minutes, so it is not re-requested on every render. */
  const missing = new Map();
  const maybe = path => {
    const at = missing.get(path);
    if (at && Date.now() - at < 300000) return Promise.resolve(null);
    return get(path).catch(() => { missing.set(path, Date.now()); return null; });
  };
  /* Every published play. After the planned payload split (C3), today.json keeps open plays plus 72 hours and
     record.json holds the history; until then record.json is absent and today.json has everything. */
  let previousEvery = null;
  const allPicks = async () => {
    const today = await get('app/today.json');
    const record = today.historyFile ? await maybe(`app/${String(today.historyFile).replace(/[^a-z0-9._-]/gi, '')}`) : null;
    if (!record || !Array.isArray(record.picks)) {
      if (!previousEvery) return today.picks || [];
      const byId = new Map(previousEvery.map(p => [p.id, p]));
      (today.picks || []).forEach(p => byId.set(p.id, p));
      return [...byId.values()];
    }
    const byId = new Map([...record.picks, ...(record.cbbPicks || []), ...(record.nbaPicks || []), ...(record.communityPicks || []), ...(record.funPicks || [])].map(p => [p.id, p]));
    (today.picks || []).forEach(p => byId.set(p.id, p));
    previousEvery = [...byId.values()];
    return previousEvery;
  };
  const teamDirectory = async league => {
    const teams = await maybe(`app/teams/${league}.json`);
    if (!teams || teams.defense || !teams.defenseFile) return teams;
    const file = String(teams.defenseFile).replace(/[^a-z0-9/_.-]|\.\./gi, '');
    const payload = await maybe(`app/${file}`);
    return payload && payload.defense ? { ...teams, defense: payload.defense } : teams;
  };

  const inLeague = row => state.league === 'ALL' || row.league === state.league;
  const FOOTBALL = ['NFL', 'CFB'];
  /* The public catalog is a small manifest plus one shard per football league.
     A sport page fetches only its league; cross-sport tools explicitly ask for both. */
  const lineData = async (league = state.league) => {
    const index = await maybe('app/lines.json');
    if (!index) return null;
    if (Array.isArray(index.lines)) return index; // old cached build during a deploy
    const files = index.files && typeof index.files === 'object' ? index.files : {};
    const wanted = FOOTBALL.includes(league) ? [league] : FOOTBALL;
    const shards = await Promise.all(wanted.map(l => files[l] === `lines-${l}.json` ? maybe(`app/${files[l]}`) : Promise.resolve(null)));
    if (shards.some((payload, i) => !payload || payload.league !== wanted[i] || !Array.isArray(payload.lines))) return null;
    return { generatedAt: index.generatedAt, matchups: index.matchups || {}, lines: shards.flatMap(payload => payload.lines) };
  };
  const LEAGUE_NAME = { ALL: 'All sports', NFL: 'NFL', CFB: 'College football', NBA: 'NBA', WNBA: 'WNBA', CBB: 'College hoops', MLB: 'MLB', NHL: 'NHL', EPL: 'Premier League', MLS: 'MLS' };
  const todayISO = () => new Date().toISOString();
  const etDay = (offset = 0) => C.dayOf(new Date(Date.now() + offset * 86400000).toISOString());

  /* ---------- fragments ---------- */
  const ICON = {
    research: '<path d="M4 19V11"/><path d="M10 19V5"/><path d="M16 19v-7"/><path d="M22 19H2"/>',
    games: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M12 5v14M3 12h18"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    check: '<path d="M5 12l5 5 9-10"/>',
  };
  const svg = (name, size = 22) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name]}</svg>`;
  const TABS = [['today', 'Today'], ['games', 'Games'], ['players', 'Players'], ['record', 'Results'], ['climb', 'Climb'], ['join', 'Join']];
  const head = (eyebrow, title, sub = '', back = '') => `${back}<div class="page-head">${eyebrow ? `<p class="eyebrow">${esc(eyebrow)}</p>` : ''}<h1>${esc(title)}</h1>${sub ? `<p class="sub">${sub}</p>` : ''}</div>`;
  const section = (title, body, link = '', note = '') => `<section class="section"><div class="section-head"><h2>${esc(title)}</h2>${link}</div>${note ? `<p class="section-note">${note}</p>` : ''}${body}</section>`;
  const empty = (title, text, icon = 'clock') => `<div class="empty">${svg(icon, 34)}<div><h3>${esc(title)}</h3><p>${text}</p></div></div>`;
  const SEG_LABEL = { type: 'Line type', show: 'Lines shown', gup: 'Day', trendPeriod: 'Period', trendRate: 'Hit rate', trendWindow: 'History window', trendKind: 'Line kind', trendDay: 'Games', cpos: 'Position', cwin: 'History window', plg: 'League', pos: 'Position', dscope: 'Sample', dorder: 'Order',
    gsort: 'Sort games', gnav: 'Slate filter', rcal: 'Calendar', gday: 'Day', gstatus: 'Game status', pstat: 'Stat', pwin: 'Sample', stakeMode: 'Stake in' };
  const seg = (key, options, current) => `<div class="seg" role="group" aria-label="${esc(SEG_LABEL[key] || key)}">${options.map(([value, label]) =>
    `<button type="button" data-set="${esc(key)}:${esc(value)}" aria-pressed="${String(current) === String(value)}">${esc(label)}</button>`).join('')}</div>`;
  /* Secondary filters: open on a desktop, folded on a phone, with the current choices in the summary. */
  const filtersFold = (key, summary, inner) => `<details class="filters" data-box="filters:${key}"${typeof matchMedia === 'function' && matchMedia('(min-width: 760px)').matches ? ' open' : ''}><summary>Filters<span>${esc(summary)}</span></summary><div class="toolbar">${inner}</div></details>`;
  const segLinks = (options, current) => `<nav class="seg" aria-label="Sections">${options.map(([href, label, key]) =>
    `<a href="${esc(href)}" ${key === current ? 'aria-current="page"' : ''}>${esc(label)}</a>`).join('')}</nav>`;
  /* The market spread written for the favorite, like our own number, so both cells name the same team. */
  const favSpread = (home, away, spread) => !isNum(Number(spread)) || spread === null ? '–' : Math.abs(spread) < 0.25 ? 'Pick' : spread < 0 ? `${home} ${spread}` : `${away} -${spread}`;
  const units = u => isNum(u) ? `${u > 0 ? '+' : u < 0 ? '−' : ''}${Math.abs(u).toFixed(2)}u` : '–';
  const wl = s => s ? `${s.wins}–${s.losses}${s.pushes ? `–${s.pushes}` : ''}` : '–';
  const luminance = hex => {
    const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || ''));
    if (!m) return 0;
    const [r, g, b] = [0, 2, 4].map(i => parseInt(m[1].slice(i, i + 2), 16) / 255).map(c => c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  /* Team logos and player photos (owner's call, 2026-10-06): ESPN art as on the old site, with the team-color badge
     underneath as the fallback whenever an image is missing or fails to load. */
  const HEADSHOT = Object.fromEntries([['NFL', 'nfl'], ['CFB', 'college-football'], ['NBA', 'nba'], ['CBB', 'mens-college-basketball']]
    .map(([league, path]) => [league, id => `https://a.espncdn.com/i/headshots/${path}/players/full/${encodeURIComponent(id)}.png`]));
  const logoUrl = (team, league) => {
    const dark = path => `https://a.espncdn.com/i/teamlogos/${path}`;      // ESPN's own versions for a dark page
    if (!team) return null;
    if (/^https:\/\/a\.espncdn\.com\//.test(team.logo || '')) return team.logo.replace('/500/', '/500-dark/');
    if (league === 'NFL' && (team.abbr || team.abbreviation)) return dark(`nfl/500-dark/${encodeURIComponent(String(team.abbr || team.abbreviation).toLowerCase())}.png`);
    if (league === 'CFB' && /^\d+$/.test(String(team.id || ''))) return dark(`ncaa/500-dark/${encodeURIComponent(team.id)}.png`);
    return null;
  };
  const teamMark = (team, size = '', league = null) => {
    if (!team) return '';
    const color = /^#[0-9a-f]{6}$/i.test(team.color || '') ? team.color : '#4A4A58';
    const ink = luminance(color) > 0.179 ? '#0B0B10' : '#FFFFFF';
    const abbr = String(team.abbr || team.abbreviation || team.short || team.name || '?').slice(0, 4);
    const logo = logoUrl(team, league);
    return `<span class="tm ${size}${logo ? ' has-logo' : ''}" style="--tc:${esc(color)};--tt:${ink}" aria-hidden="true">${logo ? `<img src="${esc(logo)}" alt="" loading="lazy">` : ''}<em>${esc(abbr)}</em></span>`;
  };
  const headshot = (league, athleteId, size = '', fallbackTeam = null, label = '') => {
    const src = athleteId && HEADSHOT[league] ? HEADSHOT[league](athleteId) : null;
    const color = fallbackTeam && /^#[0-9a-f]{6}$/i.test(fallbackTeam.color || '') ? fallbackTeam.color : '#1D1D26';
    return `<span class="ava ${size}" style="--tc:${esc(color)}" aria-hidden="true">${src ? `<img src="${esc(src)}" alt="" loading="lazy">` : ''}<em>${esc(label)}</em></span>`;
  };
  /* Who is hurt: the status, the player and the injury, starters first. */
  const injuryList = players => [['Starters', 'starter'], ['Backups', 'depth'], ['Others', 'unknown']].map(([label, role]) => {
    const rows = players.filter(p => (['starter', 'depth'].includes(p.depthRole) ? p.depthRole : 'unknown') === role);
    return rows.length ? `<p class="inj-h">${label}</p>${rows.map(p => `<p class="inj"><span class="badge ${/out|reserve|doubtful/i.test(p.status) ? 'warn' : 'research'}">${esc(p.status)}</span><b>${esc(p.name)}</b> <span class="muted">${esc([p.position, p.injury && String(p.injury).toLowerCase()].filter(Boolean).join(' · '))}</span></p>`).join('')}` : '';
  }).join('');
  /* A pick or line's art: the player's photo on a prop, both teams' logos on a game line. */
  const GAMES = new Map();
  const indexGames = today => { (today && today.games || []).forEach(g => GAMES.set(g.id, g)); gameLookup = id => GAMES.get(id); };
  const artFor = (row, size = '') => {
    const league = row.league || String(row.gameId || '').split('-')[0];
    const initials = String(row.player || '').split(/\s+/).filter(w => /^[A-Z]/.test(w)).slice(0, 2).map(w => w[0]).join('');
    if (row.athleteId && HEADSHOT[league]) return headshot(league, row.athleteId, size, null, row.position || initials);
    const g = GAMES.get(row.gameId || (row.gameIds || [])[0]);
    if (!g) return '';
    return `<span class="ava-pair ${size}">${teamMark(g.away, 'sm', g.league)}${teamMark(g.home, 'sm', g.league)}</span>`;
  };
  const meter = (chance, needs, felt = false) => isNum(chance) && isNum(needs)
    ? `<div class="meter${felt ? ' felt' : ''}" role="img" aria-label="Our chance ${pctText(chance)}. The price needs ${pctText(needs)}."><i style="width:${Math.max(2, Math.min(100, 100 * chance)).toFixed(1)}%"></i><em style="left:calc(${(100 * needs).toFixed(1)}% - 1px)"></em></div>`
    : '';

  /* ☆ Save for lines, players and games, with the same keys and shapes the old site stored. */
  const watchCandidates = new Map();
  const watchButton = (item, cls = 'btn small') => {
    watchCandidates.set(item.key, item);
    const on = state.watchlist.some(r => r.key === item.key);
    return `<button type="button" class="${cls}" data-watch="${esc(item.key)}" aria-pressed="${on}" aria-label="${on ? 'Unsave' : 'Save'} ${esc(item.title)}">${on ? '★ Saved' : '☆ Save'}</button>`;
  };
  const onTicket = id => state.ticket.some(r => r.id === id);
  const ticketButton = (id, title, sideLabel = '') => `<button type="button" class="btn small" data-add-line="${esc(id)}" aria-pressed="${onTicket(id)}" aria-label="${onTicket(id) ? 'Remove from' : 'Add to'} my ticket: ${esc(title || 'line')}">${sideLabel ? esc(sideLabel) + ' · ' : ''}${onTicket(id) ? '✓ On ticket' : '+ Ticket'}</button>`;

  /* ---------- the Kitchen Ticket (design/site, NOTES.md section 4) ---------- */
  const FLAME = '<svg viewBox="0 0 14 18" aria-hidden="true"><path fill="#F5F5F7" d="M7 0C8 4 13 6 13 11.5 13 15.5 10.3 18 7 18 3.7 18 1 15.5 1 12 1 9 3 7.5 4 6c.2 2 1 3 2.2 3.5C6 6 5 3 7 0z"/></svg>';
  const CHEF = '<img class="kt-clip" src="kookn-chef-clip.png" alt="" width="54" height="54">';
  const MARK = { hit: '<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M2 7.5l3.4 3.4L12 3.5" fill="none" stroke="#1A1300" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    miss: '<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M2 2l10 10M12 2L2 12" stroke="#0B0B10" stroke-width="3" stroke-linecap="round"/></svg>',
    hold: '<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M2 7h10" stroke="#0B0B10" stroke-width="3" stroke-linecap="round"/></svg>' };
  const stampFor = result => result === 'win' ? `<span class="kt-stamp hit" aria-hidden="true">${MARK.hit}HIT</span>`
    : result === 'loss' ? `<span class="kt-stamp miss" aria-hidden="true">${MARK.miss}MISS</span>`
      : result ? `<span class="kt-stamp hold" aria-hidden="true">${MARK.hold}${result === 'void' ? 'VOID' : 'PUSH'}</span>` : '';
  const RESULT_WORD = { win: 'Hit', loss: 'Miss', push: 'Push', void: 'Void' };
  const clock = iso => ET_PARTS(iso, { hour: 'numeric', minute: '2-digit' });
  const ticketWhen = iso => {
    if (!iso) return '';
    const days = (Date.parse(C.dayOf(iso) + 'T16:00:00Z') - Date.parse(etDay() + 'T16:00:00Z')) / 86400000;
    return days === 0 ? `${tonight(iso) ? 'Tonight' : 'Today'} ${clock(iso)}` : days > 0 && days < 7 ? `${ET_PARTS(iso, { weekday: 'short' })} ${clock(iso)}` : whenShort(iso);
  };
  /* The kickoff countdown inside the last day (ported from the pre-Kitchen-Ticket ticket). */
  const countdown = iso => { const ms = Date.parse(iso) - Date.now(); if (!(ms > 0) || ms > 864e5) return '';
    const n = Math.ceil(ms / 6e4); return ms < 6e4 ? 'Starts in under a minute' : `Starts in ${n >= 60 ? `${Math.floor(n / 60)}h ` : ''}${n % 60}m`; };
  const CARD_PATH = /^data\/cards\/[\w.-]+\.png$/;
  const logoImg = (team, league) => { const src = logoUrl(team, league); return src ? `<img src="${esc(src)}" alt="" loading="lazy">` : ''; };
  const disc = (team, league) => team ? `<span class="kt-disc">${logoImg(team, league)}</span>` : '';
  const panelVars = ([top, bottom, glow]) => `--team:${top};--team-deep:${bottom};--glow:${glow}`;
  const odd = x => minus(oddsText(x));
  /* The game a play belongs to: today.json's card, else the teams the hero row carries for the first paint. */
  const gameOf = pick => GAMES.get(pick.gameId) || (pick.teams ? { league: pick.league, ...pick.teams } : null);
  const legParts = leg => { const t = niceTitle(typeof leg === 'string' ? leg : leg.title || leg.displayTitle || leg.selection || leg.player || '');
    const m = t.match(/^(.*?)\s+((?:over|under)\s+[\d.]+.*|[\d.]+\+.*|[+−-][\d.]+|anytime touchdown)$/i);
    return m ? [m[1], minus(m[2].replace(/anytime touchdown/i, 'anytime TD')).toUpperCase()] : [t, '']; };
  /* The compact hit strip: five bars on a 34 px plot, values under the bars, the line labelled at the end. */
  const strip = (h, line, dir) => {
    if (!h || !(h.v || []).length || !isNum(Number(line))) return '';
    const max = Math.max(...h.v, Number(line)) || 1, px = v => Math.max(2, 34 * Math.max(0, v) / max);
    const res = v => C.thresholdResult(v, Number(line), dir === 'under' ? 'under' : 'over', false);
    const cap = `${dir === 'under' ? 'Under' : 'Over'} ${line} in ${h.season[0]} of ${h.season[1]} this season`;
    return `<figure class="kt-strip" role="img" aria-label="This season: ${esc(h.v.join(', '))} against the ${esc(line)} line. ${esc(cap)}.">
      <div class="kt-bars" aria-hidden="true">${h.v.map(v => `<div class="col"><div class="bar ${res(v)}" style="height:${px(v).toFixed(1)}px"></div><b class="v ${res(v)}">${esc(v)}</b></div>`).join('')}
      <div class="line" style="bottom:${px(Number(line)).toFixed(1)}px"><span>${esc(line)}</span></div></div>
      <figcaption><b>${esc(cap)}</b>${h.last10 && h.last10[1] >= 6 ? `${esc(h.last10[0])} of his last ${esc(h.last10[1])}` : ''}</figcaption></figure>`;
  };
  const tierOf = (pick, vm) => isChefPick(pick) ? `Chef's Pick · ${C.stakeOf(pick)}u`
    : pick.selectionPolicy === '2026-10-19-1u-2u' && pick.lane === 'best_bet' ? `Best Bet · ${C.stakeOf(pick)}u`
      : vm.featured ? 'Hot Plate (POTD)'
        : vm.kind === 'climb' ? `${(pick.ladder || {}).fullRollover ? 'Climb' : '80/20 Climb'}${(pick.ladder || {}).run ? ` #${pick.ladder.run}` : ''}`
          : vm.kind === 'fun' ? funTicketLabel(pick)
            : { gut_call: 'Full Send', upset: 'Upset pick', safer_combo: 'Safer combo', special: "Chef's Special", nba: 'NBA picks',
              soccer: 'Soccer Trial', cbb: 'College hoops Trial' }[pick.lane] || 'Best bet';
  /* Where a play stands now: a hold, the latest price at the same book, and one plain line about it. */
  const standing = (pick, vm, rows) => {
    const best = vm.kind === 'best', info = pick.ladder || {};
    const hold = best && !pick.result ? pickHold(pick, rows) : null;
    const latest = !pick.result && best && !hold ? latestPickQuote(pick, rows) : null;
    const afterHold = Boolean(hold?.afterPosting), holdPrice = afterHold ? heldQuote(pick, rows) : null;
    const good = isNum(pick.cutoffOdds) ? `Still good to ${odd(pick.cutoffOdds)}.` : '';
    const now = pick.result ? resultLine(pick) : afterHold
      ? `${afterPostingWords(hold)}${holdPrice ? ` Latest ${odd(holdPrice.odds)} at ${clock(holdPrice.observedAt)} at ${vm.book}.` : ''}`
      : hold ? heldShort(hold)
        : vm.kind === 'climb' ? (isNum(Number(info.stake)) && isNum(Number(info.payout)) && info.payout ? `${money(info.stake)} → ${money(info.payout)} if it cashes.` : '')
          : ['open', 'expired'].includes(vm.mode) && latest ? `Now ${isNum(latest.current.line) && pick.marketType !== 'moneyline' && pick.market !== 'moneyline' ? `${latest.current.line} at ` : ''}${odd(latest.current.odds)} at ${clock(latest.current.observedAt)}. ${latest.pastLine ? `Line moved from ${pick.line}; outside my posted range.` : latest.pastPrice ? `Past my ${odd(pick.cutoffOdds)} limit.` : latest.inside ? good : 'Check the current line and price.'}`
            : vm.mode === 'open' ? good : vm.mode === 'expired' ? 'Posted price may be gone. Check your book.' : vm.statusShort || vm.status || '';
    return { hold, afterHold, now, open: !pick.result && !hold && entryOpen(vm.mode, latest) };
  };
  /* The build already chose held-safe words (build_site.held_words); when the hold comes only from the board rows, a saved
     line that quotes a projection, chance or edge is left off, never reworded. A play reviewed by hand shows its own
     reason. */
  const reasonOf = (pick, hold) => {
    const text = pick.ticketWhy || (pick.reviewed ? pick.reason : '') || '';
    return /^Book says .+ I say /i.test(text) || (hold && !hold.afterPosting && HELD_WORDS.test(text)) ? '' : text;
  };
  // The published ticket on its own page and on Join.
  const ticket = (pick, opts = {}) => {
    const vm = pickVM(pick), g = gameOf(pick), parts = betParts(pick, g), league = pick.league || String(pick.gameId || '').split('-')[0];
    const climb = vm.kind === 'climb', fun = vm.kind === 'fun', best = vm.kind === 'best', info = pick.ladder || {}, chip = tierOf(pick, vm);
    const chipHtml = `<p class="kt-chip">${vm.featured ? FLAME : ''}${esc(chip)}</p>`;
    const when = ticketWhen(pick.kickoff), matchup = g && g.away && g.home ? `${g.away.abbr} at ${g.home.abbr}` : '';
    const nameText = climb ? `Step ${info.step || ''}`.trim() : pick.parlayStyle === 'daily-double' ? 'Daily Double' : fun ? `${vm.legs.length} legs` : parts.name;
    const nameTag = opts.onPage ? 'h1' : 'h2', nameIn = opts.onPage || opts.sample ? esc(nameText) : `<a href="${esc(vm.href)}">${esc(nameText)}</a>`;
    const nameHtml = `<${nameTag} class="kt-name" style="--name-size:${nameSize(nameText)}px">${nameIn}</${nameTag}>`;
    const side = g && pick.side && g[pick.side] ? g[pick.side] : null;
    const photo = best && parts.kind === 'prop' && pick.athleteId && HEADSHOT[league] ? HEADSHOT[league](pick.athleteId) : null;
    let panel, style, after = '';
    if (best && parts.kind !== 'prop' && g && g.away && g.home) {
      style = `--team-a:${splitColours(g)[0]};--team-b:${splitColours(g)[1]}`;
      panel = `<div class="kt-panel kt-split">${chipHtml}<p class="kt-when">${esc(when)}</p>
        <span class="kt-half">${disc(g.away, league)}<b>${esc(g.away.name || g.away.abbr)}</b></span><span class="kt-at" aria-hidden="true">AT</span>
        <span class="kt-half">${disc(g.home, league)}<b>${esc(g.home.name || g.home.abbr)}</b></span>${opts.onPage ? `<h1 class="sr">${esc(vm.title)}</h1>` : `<h2 class="sr"><a href="${esc(vm.href)}">${esc(vm.title)}</a></h2>`}</div>`;
    } else {
      style = panelVars(side ? teamPanel(side.color, side.alt) : HOUSE);
      const img = photo ? `<img src="${esc(photo)}" alt="">` : '';
      panel = `<div class="kt-panel">${photo ? `<div class="kt-ph" aria-hidden="true">${img}</div>` : ''}${side ? `<span class="kt-logo" aria-hidden="true">${logoImg(side, league)}</span>` : ''}
        ${chipHtml}${nameHtml}<p class="kt-meta">${g && g.away ? `<span class="kt-discs">${disc(g.away, league)}${disc(g.home, league)}</span>` : ''}<span><b>${esc(matchup || (climb || fun ? vm.book || '' : pick.matchup || ''))}</b>${esc(when)}</span></p></div>`;
      if (photo) after = `<div class="kt-ph kt-photo" aria-hidden="true">${img}</div>`;
    }
    const { hold, afterHold, now, open } = standing(pick, vm, opts.lines || todayExtras?.lines?.lines);
    /* Older plays came from a formula and keep its number beside the book's. A play chosen by hand shows its
       reason instead (owner, Dec 3). */
    const projection = pick.reviewed ? null : pickProjection(pick);
    const number = best && (!hold || afterHold) && isNum(projection) && isNum(pick.line)
      ? `<p class="kt-lead kt-chance"><span>Book ${open ? 'says' : 'said'}<b class="num">${esc(C.fixed(pick.line))}</b></span><i></i><span>I ${open ? 'have' : 'had'} it at<b class="num">${esc(C.fixed(projection))}</b></span></p>` : '';
    const say = (tag, text, cls = '') => text ? `<p class="kt-say${cls}"><span class="kt-tag">${tag}</span><span>${esc(text)}</span></p>` : '';
    const but = hold && !hold.afterPosting && HELD_WORDS.test(pick.ticketBut || '') ? '' : pick.ticketBut || (pick.reviewed ? pick.risk : '');
    const legs = (climb || fun) && vm.legs.length ? `<ul class="kt-legs">${(pick.legs || []).slice(0, 8).map(l => { const [a, b] = legParts(l); return `<li><span>${esc(a)}</span>${b ? `<b>${esc(b)}</b>` : ''}</li>`; }).join('')}</ul>` : '';
    /* The countdown and the posted share card (its path from the build, as before), on one small line. */
    const cd = pick.result ? '' : countdown(pick.kickoff), card = CARD_PATH.test(opts.card || '') ? opts.card : '';
    const extra = cd || card ? `<p class="kt-cd">${esc(cd)}${cd && card ? ' · ' : ''}${card ? `<a href="${esc(card)}" target="_blank" rel="noopener">See the card ↗</a>` : ''}</p>` : '';
    const fit = betSize(parts, opts.compact ? 60 : 68);
    const bet = climb || fun ? legs : `<p class="kt-bet num" style="--bet-size:${fit}px;--bet-size-k:${(fit / 306).toFixed(4)}">${esc(parts.bet)}${parts.unit.length ? `<span class="kt-unit">${parts.unit.map(esc).join('<br>')}</span>` : ''}</p>`;
    const s = opts.season, record = s ? `${s.wins}-${s.losses}${s.pushes ? `-${s.pushes}` : ''}` : '';
    const straightStub = pick.lane === 'gut_call' ? '<p class="kt-season">Full Sends keep their own record</p>'
      : pick.lane === 'upset' ? '<p class="kt-season">Upset picks keep their own record</p>'
      : record ? `<p class="kt-season">Best bets ${s.playoffs ? 'these playoffs' : 'this season'}<b class="num">${esc(record)}</b></p>` : '<p class="kt-season">Best bet</p>';
    const stub = best ? straightStub
      : climb ? `<p class="kt-season">Banked this climb<b class="num">${money(info.banked)}</b></p>` : '<p class="kt-season">Tracked apart from best bets</p>';
    /* ORDER UP needs a live price. */
    const orderUp = best && open ? '<span class="kt-orderup" aria-hidden="true">ORDER UP</span>' : '';
    const label = `${chip}: ${vm.title}, ${oddsText(vm.odds)}${vm.book ? ` at ${vm.book}` : ''}${pick.result ? `. ${RESULT_WORD[pick.result] || ''}` : hold && !afterHold ? '. Unavailable' : ''}`;
    return `<article class="kt-order${opts.compact ? ' compact' : ''}${vm.mode === 'closed' ? ' is-closed' : ''}${hold ? ' is-held' : ''}" style="${style}" aria-label="${esc(label)}">
      <div class="kt-shade"><div class="kt-paper">${panel}${bet}<div class="kt-cut"></div>
        <p class="kt-lead kt-price"><b class="kt-odds num">${esc(odd(vm.odds))}</b><i></i><b class="kt-book">${esc(vm.estimated ? `est. ${vm.book || ''}` : vm.book || '')}</b></p>
        <p class="kt-now">${esc(now)}</p>${number}${best ? say('WHY', reasonOf(pick, hold)) + say('BUT', but, ' kt-but') : ''}
        ${opts.strip && best ? strip(pick.hitStrip || stripOf(pick), pick.line, String(pick.direction || '').toLowerCase()) : ''}
        ${best && opponentTrendText(pick) ? `<p class="kt-note">${esc(opponentTrendText(pick))}</p>` : ''}
        <div class="kt-perf"></div><div class="kt-stubrow"><div class="kt-stubl">${stub}${extra}</div>${orderUp}</div></div></div>
      ${after}${opts.clip ? CHEF : ''}${stampFor(pick.result)}</article>`;
  };
  const rail = (rows, opts = {}) => `<section${opts.id ? ` id="${esc(opts.id)}"` : ''} class="kt-pass${opts.onPage ? ' on-page' : ''}" aria-label="${esc(opts.label || (rows.length > 1 ? 'Best bets on the rail' : 'Best bet'))}"><div class="kt-rail" aria-hidden="true"></div>
    <div class="kt-tickets">${rows.map((p, i) => ticket(p, { ...opts, card: p.card || (opts.cards && opts.cards.get(p.id)), clip: i === 0, strip: i === 0, compact: i > 0 && !C.isLadder(p) })).join('')}</div></section>`;
  /* Five recent games for a basketball play; football rows carry their own (today.json strips). */
  let recentStrips = {}, slipLinks = {}, slipWorse = {};
  const setPlayExtras = today => { recentStrips = today.strips || {}; slipLinks = today.slips || {}; slipWorse = today.slipWorse || {}; };
  const stripOf = pick => recentStrips[pick.id] || null;
  /* The DraftKings link we already post under the play (slip_links.py), until the game starts or the play is closed. A
     FanDuel play's link is the same line at DraftKings, and the button says so. */
  const betAction = (pick, hold, compact) => {
    if (hold) return '';
    const url = slipLinks[pick.id], at = postedBook((pick.betslip || {}).book || pick.book), live = !pick.result && Date.parse(pick.kickoff) > Date.now()
      && !['Line moved', 'Pulled', 'Withdrawn'].includes(C.pickState(pick).word);
    if (live && /^https:\/\/sportsbook\.draftkings\.com\//.test(url || '')) return `<a class="betslip-action compact" href="${esc(url)}" target="_blank" rel="noopener noreferrer"><strong>${at === 'DraftKings' ? 'Open in DraftKings' : 'Same line at DraftKings'}</strong><b aria-hidden="true">↗</b></a>`;
    return P.betslipAction(pick.betslip && at ? { ...pick, betslip: { ...pick.betslip, book: at } } : pick, Date.now(), compact);
  };
  /* The button opens DraftKings even when the book we posted pays more; then it says so (owner, Dec 3). */
  const betNote = (pick, action) => {
    const at = postedBook((pick.betslip || {}).book || pick.book);
    return at && at !== 'DraftKings' && slipWorse[pick.id] === true && /Same line at DraftKings/.test(action) ? `${at} has the better price, ${odd(pick.odds)}.` : '';
  };
  /* Today's card: one design for every posted play (owner, Dec 3). What to bet, the price, why, and what the player has
     done lately. No formula number: those plays are chosen on the reasons shown. */
  const legArt = (leg, league) => {
    const src = leg.athleteId && HEADSHOT[league] ? HEADSHOT[league](leg.athleteId)
      : /^\d+$/.test(String(leg.team || '')) && ['NFL', 'CFB', 'NBA', 'CBB'].includes(league)
        ? `https://a.espncdn.com/i/teamlogos/${league === 'NBA' || league === 'NFL' ? league.toLowerCase() : 'ncaa'}/500/${leg.team}.png` : '';
    return `<span class="pk-leg-art" aria-hidden="true">${src ? `<img src="${esc(src)}" alt="" loading="lazy">` : ''}</span>`;
  };
  /* A ticket can mix NBA and football, so each leg's sport comes from its own game. */
  const legLeague = leg => String(leg?.gameId || '').split('-')[0] || leg?.league || '';
  const ticketSports = pick => { const all = [...new Set((pick.legs || []).map(legLeague).filter(Boolean))]; return all.length > 1 ? all.join(' + ') : ''; };
  const playCard = (pick, opts = {}) => {
    const vm = pickVM(pick), g = gameOf(pick), parts = betParts(pick, g), best = vm.kind === 'best', info = pick.ladder || {};
    const league = pick.league || String(pick.gameId || '').split('-')[0];
    const { hold, now, open } = standing(pick, vm, opts.lines || todayExtras?.lines?.lines);
    const side = g && pick.side && g[pick.side] ? g[pick.side] : null, prop = best && parts.kind === 'prop';
    const photo = prop && pick.athleteId && HEADSHOT[league] ? `<img src="${esc(HEADSHOT[league](pick.athleteId))}" alt="">` : '';
    const art = photo ? `<span class="pk-ph" style="${panelVars(side ? teamPanel(side.color, side.alt) : HOUSE)}" aria-hidden="true">${photo}</span>`
      : best && g && g.away && g.home ? `<span class="pk-teams" aria-hidden="true">${side && parts.kind !== 'total' ? disc(side, league) : disc(g.away, league) + disc(g.home, league)}</span>` : '';
    const unit = prop ? STAT_WORD[C.marketKey(pick)] || LIVE_WORD[pick.market] || '' : parts.kind === 'total' ? 'total points' : '';
    const game = g && g.away && g.home ? `${g.away.name || g.away.abbr} at ${g.home.name || g.home.abbr}` : best ? pick.matchup || '' : ticketSports(pick) || pick.matchup || (pick.community && pick.displayTitle) || '';
    const name = best ? parts.name : vm.kind === 'climb' ? `Step ${info.step || ''}`.trim() : `${vm.legs.length}-leg ticket`;
    const bet = best ? parts.kind === 'other' ? '' : parts.bet : '';
    const why = best && !pick.result ? reasonOf(pick, hold) : '';
    const more = why && pick.reviewed && Array.isArray(pick.case) ? pick.case.slice(0, 4) : [];
    const bars = best && !pick.result && !hold ? strip(pick.hitStrip || stripOf(pick), pick.line, String(pick.direction || '').toLowerCase()) : '';
    const stake = vm.kind === 'climb' ? isNum(info.stake) ? money(info.stake) : '' : isChefPick(pick) || /\du$/.test(tierOf(pick, vm)) ? '' : `${C.stakeOf(pick)}u`;
    const action = betAction(pick, hold, true);
    const live = liveLine(pick), beside = [now, betNote(pick, action)].filter(Boolean).join(' ');
    const label = `${tierOf(pick, vm)}: ${vm.title}, ${oddsText(vm.odds)}${vm.book ? ` at ${vm.book}` : ''}${pick.result ? `. ${RESULT_WORD[pick.result] || ''}` : ''}`;
    return `<article class="pk${isChefPick(pick) ? ' is-chef' : ''}${open ? ' is-open' : ' is-closed'}${pick.result ? ` is-${esc(pick.result)}` : ''}" aria-label="${esc(label)}">
      <p class="pk-top"><b>${esc(tierOf(pick, vm))}</b><span>${esc(ticketWhen(pick.kickoff))}</span></p>
      <a class="pk-main${art ? ' has-art' : ''}" href="${esc(vm.href)}">${art}<div class="pk-bet"><h2>${esc(name)}</h2>${bet ? `<strong class="num">${esc(bet)}${unit ? ` <em>${esc(unit)}</em>` : ''}</strong>` : ''}${game ? `<small>${esc(game)}</small>` : ''}</div>
        <span class="pk-price"><b class="num">${esc(odd(vm.odds))}</b><small>${esc([vm.estimated ? `est. ${vm.book || ''}` : vm.book || '', stake].filter(Boolean).join(' · '))}</small></span></a>
      ${vm.legs.length ? `<ul class="pk-legs">${(pick.legs || []).map(leg => { const [a, b] = legParts(leg); return `<li>${typeof leg === 'string' ? '' : legArt(leg, legLeague(leg) || league)}<span>${esc(a)}</span>${b ? `<b>${esc(b)}</b>` : ''}</li>`; }).join('')}</ul>` : ''}
      ${why || bars || more.length ? `<div class="pk-body">${why ? `<p class="pk-why">${esc(why)}</p>` : ''}${bars}${more.length ? `<details class="pk-more" data-box="why:${esc(pick.id)}"><summary>${more.length} more ${more.length === 1 ? 'reason' : 'reasons'}</summary><ul>${more.map(x => `<li>${esc(x)}</li>`).join('')}</ul></details>` : ''}</div>` : ''}
      ${live || (beside ? `<p class="pk-now">${esc(beside)}</p>` : '')}
      ${pick.result ? '' : `<div class="pk-foot">${action}<a href="${esc(vm.href)}">${vm.href.startsWith('#') ? 'Full breakdown' : 'See the ticket'} <span aria-hidden="true">›</span></a></div>`}${stampFor(pick.result)}</article>`;
  };
  const playCards = (rows, opts = {}) => `<div${opts.id ? ` id="${esc(opts.id)}"` : ''} class="pks">${rows.map(p => playCard(p, opts)).join('')}</div>`;
  const emptyRail = (note, id = '', compact = false) => `<section${id ? ` id="${esc(id)}"` : ''} class="decision-empty${compact ? ' is-compact' : ''}" aria-label="No best bet yet"><div class="decision-empty-head"><span>No official pick</span><h3>Nothing forced.</h3></div><p>${note}</p></section>`;
  /* The 80/20 Climb stub: the chip carries the real stake; done steps get a check, the current one is outlined, the
     $1,000 flag stays visible. Never a guessed return or a promised step count. */
  /* A slip: settled plays on the spike (with an equal-size stamp), open ones in the fold. */
  const slipTitle = (p, g) => { const parts = betParts(p, g);
    if (p.community) return `<span>${esc(p.displayTitle || p.title)}</span>`;
    if (C.isLadder(p) && p.ladder?.step) return `<span>Step ${esc(p.ladder.step)}</span> ${esc(odd(p.odds))}`;
    return isParlayLike(p) ? `<span>${esc(marketLabel(p))}</span> ${esc(odd(p.odds))}` : `<span>${esc(parts.kind === 'spread' ? '' : parts.name)}</span> ${esc(parts.bet)}${parts.kind === 'prop' && parts.unit.length ? ` ${esc(parts.unit.join(' '))}` : ''}`; };
  const withdrawalNotice = p => /withdr(?:ew|awn)|removed.*recommendation/i.test(p.entryNote || '')
    ? 'Recommendation withdrawn before kickoff. Original published result still counts.' : '';
  const slip = (p, opts = {}) => {
    const vm = pickVM(p), g = gameOf(p), kicker = [p.community ? 'Personal fun ticket' : isChefPick(p) ? "Chef's Pick" : vm.featured ? 'Hot Plate (POTD)' : vm.kind === 'fun' ? funTicketLabel(p) : vm.kind === 'climb' ? 'Climb' : 'Best bet', opts.when && ticketWhen(p.kickoff)].filter(Boolean).join(' · ');
    const price = `${odd(p.odds)} ${vm.book || ''}${p.community ? ' · original quote' : ''}`.trim();
    const resultName = p.resultDetail ? `${p.player || niceTitle(p.title || '').split(/\s+(?:OVER|UNDER)\s+/i)[0]} · ` : '';
    const detail = p.result ? `${resultName}${resultLine(p)} ${price}.` : opts.waiting ? `${price}.` : `${price}. ${vm.statusShort || (vm.mode === 'open' && vm.calibrated && vm.chance != null ? `I have it at ${pctOne(vm.chance)}.` : '')}`;
    const personal = p.community ? `<p class="kt-slip-personal">My card · tracked separately from Best Bets${p.result && p.entryNote ? `. ${esc(p.entryNote)}` : ''}</p>` : '';
    const body = `<a class="kt-slip${p.community ? ' is-community' : ''}" href="${esc(vm.href)}" aria-label="${esc(`${p.result ? `${RESULT_WORD[p.result]}: ` : ''}${vm.title}, ${oddsText(p.odds)}${vm.book ? ` at ${vm.book}` : ''}`)}"><p class="kt-slip-k">${esc(kicker)}</p><p class="kt-slip-t">${slipTitle(p, g)}</p><p class="kt-slip-d">${esc(detail.trim())}</p>${personal}${withdrawalNotice(p) ? `<p class="kt-slip-personal">${esc(withdrawalNotice(p))}</p>` : ''}${opts.waiting ? '<span class="kt-waiting">WAITING ON THE FINAL</span>' : ''}</a>`;
    return opts.spike ? `<div class="kt-spiked"><span class="kt-spike" aria-hidden="true"></span>${body}${stampFor(p.result)}</div>` : body;
  };
  /* Live progress on Today's posted NBA props (owner, Nov 30): the player's box score while the game is on, from
     ESPN's free game summary, read at most every three minutes and only while Today is open. Facts only: grading
     still waits for the official final. */
  const LIVE_STAT = { pts: ['points'], reb: ['rebounds'], ast: ['assists'], fg3m: ['threes'], pra: ['points', 'rebounds', 'assists'],
    pa: ['points', 'assists'], pr: ['points', 'rebounds'], ra: ['rebounds', 'assists'] };
  const LIVE_WORD = { pts: 'points', reb: 'rebounds', ast: 'assists', fg3m: 'threes', pra: 'pts + reb + ast', pa: 'pts + ast', pr: 'pts + reb', ra: 'reb + ast' };
  const liveBoxes = new Map();
  const readBox = data => {
    const comp = (((data || {}).header || {}).competitions || [])[0] || {};
    const type = (comp.status || {}).type || {};
    const players = new Map();
    for (const team of ((data || {}).boxscore || {}).players || []) for (const group of team.statistics || []) {
      const keys = group.keys || [];
      for (const row of group.athletes || []) {
        const id = String((row.athlete || {}).id || '');
        if (!id || !Array.isArray(row.stats)) continue;
        const num = key => { const i = keys.indexOf(key); const v = i < 0 ? NaN : Number(String(row.stats[i]).split('-')[0]); return Number.isFinite(v) ? v : null; };
        players.set(id, { points: num('points'), rebounds: num('rebounds'), assists: num('assists'), threes: num('threePointFieldGoalsMade-threePointFieldGoalsAttempted') });
      }
    }
    return { state: type.state || null, detail: type.shortDetail || '', players };
  };
  const liveBoxFetch = id => {
    const prior = liveBoxes.get(id);
    if (prior && (prior.pending || Date.now() - prior.checkedAt < 180000)) return;
    liveBoxes.set(id, { ...(prior || {}), pending: true, checkedAt: Date.now() });
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    const timer = controller ? setTimeout(() => controller.abort(), 6500) : null;
    fetch(`https://site.web.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=${encodeURIComponent(id)}`, { cache: 'no-store', ...(controller ? { signal: controller.signal } : {}) })
      .then(r => r.ok ? r.json() : Promise.reject(Error('unavailable')))
      .then(data => { liveBoxes.set(id, { ...readBox(data), checkedAt: Date.now() }); })
      .catch(() => { liveBoxes.set(id, { ...(prior || {}), checkedAt: Date.now(), failed: true }); })
      .finally(() => {
        if (timer) clearTimeout(timer);
        const entry = liveBoxes.get(id); if (entry) entry.pending = false;
        if (C.parseRoute(location.hash).view === 'today') render(true);
      });
  };
  /* Started, unsettled NBA props on Today name the games whose box scores to read. */
  const queueLiveBoxes = (plays, now = Date.now()) => {
    if (typeof document === 'undefined' || document.hidden) return;
    new Set(plays.filter(p => p.league === 'NBA' && !p.result && LIVE_STAT[p.market] && Date.parse(p.kickoff) <= now
      && now - Date.parse(p.kickoff) < 5 * 3600000).map(p => String(p.gameId || '').replace(/^NBA-/, '')).filter(Boolean)).forEach(liveBoxFetch);
  };
  const liveLine = p => {
    if (p.result || p.league !== 'NBA' || !LIVE_STAT[p.market]) return '';
    const box = liveBoxes.get(String(p.gameId || '').replace(/^NBA-/, ''));
    if (!box || !box.players || !['in', 'post'].includes(box.state)) return '';
    const stats = box.players.get(String(p.athleteId)), parts = LIVE_STAT[p.market].map(key => stats && stats[key]);
    const value = parts.every(isNum) ? parts.reduce((sum, v) => sum + v, 0) : null;
    const when = box.state === 'post' ? 'Final' : `Live · ${box.detail}`;
    const text = value == null ? `${when} · not in the box score yet`
      : `${when} · ${value} ${value === 1 ? LIVE_WORD[p.market].replace(/s$/, '') : LIVE_WORD[p.market]} vs ${p.line}${box.state === 'post' ? ' · grading soon' : ' so far'}`;
    return `<p class="pk-now pk-live" role="status">${esc(text)}</p>`;
  };
  /* Last night in full: every ticket, win or loss, by category, with its result. Climb dollars stay separate. */
  const leftovers = (settled, waiting, last) => {
    if (!settled.length && !waiting.length) return '';
    const day = settled.length ? C.dayOf(settled[0].kickoff) : last?.day;
    const head = day ? `${weekday(`${day}T16:00:00Z`)} results` : 'Waiting on the final.';
    const groups = [
      ['Best Bets', settled.filter(p => !p.community && !C.isParlay(p) && C.isHeadline(p))],
      ['Other straights', settled.filter(p => !p.community && !C.isParlay(p) && !C.isHeadline(p))],
      ['Fun tickets', settled.filter(p => !p.community && C.isParlay(p))],
      ['My Card', settled.filter(p => p.community)],
    ].filter(([, rows]) => rows.length);
    const tiles = groups.map(([label, rows]) => {
      const cashouts = rows.filter(p => p.cashout), graded = rows.filter(p => !p.cashout), s = C.summaryOf(graded);
      const fullyPriced = rows.every(p => !p.priceAssumed && !C.isUnpricedImport(p) && isNum(C.unitsFor(p)));
      const net = fullyPriced ? rows.reduce((sum, p) => sum + C.unitsFor(p), 0) : null;
      return `<p><small>${esc(label)}</small><b class="num">${s.wins}–${s.losses}${s.pushes ? `–${s.pushes}` : ''}</b><span class="${net > 0 ? 'green' : net < 0 ? 'red' : ''}">${net == null ? 'some returns unconfirmed' : esc(units(net))}${cashouts.length ? ` · ${cashouts.length} cashed out` : ''}</span></p>`;
    }).join('');
    const order = { win: 0, push: 1, void: 1, loss: 2 }, rows = groups.flatMap(([, list]) => list.slice().sort((a, b) => order[a.result] - order[b.result]));
    /* A long day folds only wins: a miss is never the part that takes a tap to see. */
    const SHOW = 8, line = p => receipt(p, new Map(), true), extra = rows.length - SHOW;
    const folded = extra > 0 ? rows.filter(p => p.result === 'win').slice(-extra) : [], shown = rows.filter(p => !folded.includes(p));
    return `<section class="kt-sec kt-left" aria-labelledby="left-h"><h2 class="kt-head" id="left-h">${esc(head)}</h2>
      <div class="night">${tiles}</div>
      ${waiting.map(p => slip(p, { spike: true, waiting: true })).join('')}<div class="receipts">${shown.map(line).join('')}</div>
      ${folded.length ? `<details class="plain-fold" data-box="previous-results"><summary>${folded.length} more win${folded.length === 1 ? '' : 's'}</summary><div class="receipts">${folded.map(line).join('')}</div></details>` : ''}
      <a class="kt-quiet" href="#record">The full record ›</a></section>`;
  };
  /* A visible Today section (no fold): a chalk heading, or the tape label that marks research, and an optional kind. */
  const ktSec = (id, title, body, { tape = false, kind = '', link = '' } = {}) => `<section class="kt-sec kt-rest kt-${id}" aria-labelledby="${id}-h"><div class="kt-sec-head"><h2 class="${tape ? 'kt-tape' : 'kt-head'}" id="${id}-h">${esc(title)}</h2>${kind ? `<span class="kt-kind">${esc(kind)}</span>` : ''}</div>${body}${link}</section>`;
  const ktLink = (href, text) => `<a class="kt-more-link" href="${esc(href)}">${esc(text)} ›</a>`;

  /* ---------- live scores (factual refresh only; odds and picks stay on stored snapshots) ---------- */
  const LIVE = { NFL: ['football', 'nfl', ''], CFB: ['football', 'college-football', '&groups=80&limit=1000'], NBA: ['basketball', 'nba', ''],
    WNBA: ['basketball', 'wnba', ''], CBB: ['basketball', 'mens-college-basketball', '&groups=50&limit=1000'], MLB: ['baseball', 'mlb', ''],
    NHL: ['hockey', 'nhl', ''], EPL: ['soccer', 'eng.1', ''], MLS: ['soccer', 'usa.1', ''] };
  let liveTimer = null;
  const liveCache = L.createCache({ fetcher: (...args) => fetch(...args), changed: () => { clearTimeout(liveTimer); liveTimer = setTimeout(() => refreshPage(), 150); } });
  /* ESPN's status, including postponed, cancelled, delayed and suspended (ported from the old liveState). */
  const liveState = raw => {
    const type = ((raw || {}).type || {}), name = String(type.name || '').toUpperCase();
    if (name.includes('POSTPONED')) return ['postponed', false, 'pre'];
    if (name.includes('CANCELED') || name.includes('CANCELLED')) return ['cancelled', false, 'pre'];
    if (name.includes('SUSPENDED')) return ['suspended', false, 'in'];
    if (name.includes('DELAYED')) return ['delayed', false, type.state || 'pre'];
    if (type.completed) return ['final', true, 'post'];
    return [type.state === 'in' ? 'in_progress' : 'scheduled', false, type.state || 'pre'];
  };
  const liveEvent = (event, league) => {
    const comp = (event.competitions || [])[0];
    if (!comp) return null;
    const status = comp.status || event.status || {}, type = status.type || {};
    const [kind, completed, stateName] = liveState(status);
    const teams = {};
    for (const row of comp.competitors || []) {
      if (!['home', 'away'].includes(row.homeAway)) continue;
      const raw = row.score && typeof row.score === 'object' ? (row.score.value ?? row.score.displayValue) : row.score;
      const score = ['scheduled', 'postponed', 'cancelled'].includes(kind) || raw == null || raw === '' ? null : Number(raw);
      teams[row.homeAway] = { id: String((row.team || {}).id || ''), name: (row.team || {}).displayName || '', abbreviation: (row.team || {}).abbreviation || '', color: (row.team || {}).color ? '#' + row.team.color : null, logo: (row.team || {}).logo || '', score: isNum(score) ? score : null };
    }
    if (!teams.home || !teams.away) return null;
    return { id: `${league}-${event.id}`, providerId: String(event.id), league, status: kind, completed, state: stateName,
      statusDetail: type.shortDetail || type.description || '', kickoff: comp.date || event.date, teams, pregameOdds: L.pregameOdds ? L.pregameOdds(comp, kind) : null,
      source: { url: (event.links || []).find(link => /^https:\/\/(www\.)?espn\.com\//.test(link.href || ''))?.href || '' } };
  };
  const liveFor = (league, day) => {
    const cfg = LIVE[league];
    if (!cfg) return null;
    const url = `https://site.web.api.espn.com/apis/site/v2/sports/${cfg[0]}/${cfg[1]}/scoreboard?dates=${day.replaceAll('-', '')}${cfg[2]}`;
    return liveCache.read(`${league}:${day}`, url, e => liveEvent(e, league));
  };

  /* Live football scores merged into our stored games (today, yesterday and anything in progress), like the old site. */
  const withLive = games => {
    const days = [...new Set([etDay(), etDay(-1), ...games.filter(g => g.state === 'in').map(g => C.dayOf(g.kickoff))])].slice(0, 3);
    const leagues = [...new Set(games.filter(g => FOOTBALL.includes(g.league) && (days.includes(C.dayOf(g.kickoff)) || g.state === 'in')).map(g => g.league))];
    const snaps = leagues.flatMap(l => days.map(d => liveFor(l, d))).filter(Boolean);
    const live = new Map(snaps.flatMap(x => x.games || []).map(g => [g.id, g]));
    const ok = snaps.filter(x => x.at);
    const refreshed = { at: ok.length ? Math.min(...ok.map(x => x.at)) : null, failed: snaps.some(x => x.failed), asked: leagues.length > 0 };
    return { refreshed, games: games.map(g0 => {
      /* The stored feed copies ESPN's postponed state as 'post' with 0–0; never read that as a final. */
      const g = !g0.completed && /postpon|cancel/i.test(String(g0.status || '')) ? { ...g0, state: 'pre', statusWord: /cancel/i.test(g0.status) ? 'Cancelled' : 'Postponed', away: { ...g0.away, score: null }, home: { ...g0.home, score: null } } : g0;
      const n = live.get(g.id);
      if (!n) return g;
      /* Postponed or cancelled: say so, keep our projection, never draw a 0–0 final. */
      if (['postponed', 'cancelled'].includes(n.status)) return { ...g, state: 'pre', completed: false, statusWord: n.status === 'postponed' ? 'Postponed' : 'Cancelled', away: { ...g.away, score: null }, home: { ...g.home, score: null } };
      if (!['in_progress', 'final', 'delayed', 'suspended'].includes(n.status)) return g;
      return { ...g, state: n.state, completed: n.completed, status: n.statusDetail || g.status,
        away: { ...g.away, score: n.teams.away.score }, home: { ...g.home, score: n.teams.home.score } };
    }) };
  };
  const liveStamp = snap => {
    if (!snap || (!snap.asked && !snap.at)) return '';
    const f = L.freshness(snap);
    const at = snap.at ? ago(new Date(snap.at).toISOString()) : '';
    return `<p class="small muted live-stamp" role="status"><span class="status-dot${f === 'fresh' ? '' : ' old'}"></span>${f === 'fresh' ? `Scores checked ${esc(at)} · refreshes about every minute`
      : snap.at ? `Score refresh unavailable · last checked ${esc(at)}` : snap.failed ? 'Score feed unavailable · saved scores shown' : 'Checking scores · saved scores shown until connected'}</p>`;
  };

  /* =====================================================================
     VIEWS
     ===================================================================== */

  const VIEWS = {};

  /* ---------- Today: the Kitchen Ticket (OWNER-DECISIONS 2026-10-07 item 22) ---------- */
  const money = n => `$${(Number(n) || 0).toLocaleString('en-US', { maximumFractionDigits: 2 })}`;
  const currentUpset = (g, now) => g.upsetWatch && g.state === 'pre' && !g.completed && Date.parse(g.kickoff) > now
    && now >= Date.parse(g.upsetWatch.observedAt) && now - Date.parse(g.upsetWatch.observedAt) <= 4 * 3600000;
  const upsetRow = (g, rank) => {
    const w = g.upsetWatch;
    return `<div class="card upset"><p><a class="plain-link" href="#game/${esc(g.id)}"><b>${esc(w.team)} · ${esc(oddsText(w.odds))} to win outright</b></a>${rank === 1 ? ' <span class="badge research">Top upset signal</span>' : ''}</p>
      <p class="small" style="margin-top:2px">${esc(upsetChanceLine(w))}</p>
      ${(w.reasons || [])[0] ? `<p class="small" style="margin-top:4px">${esc(w.reasons[0])}</p>` : ''}
      <p class="small muted" style="margin-top:4px">${esc(whenShort(g.kickoff))} · ${esc(bookLabel(w.book) || w.book || '')} · other team ${esc(oddsText(w.opponentOdds))} · price checked ${esc(ago(w.observedAt))}</p>
      <details class="plain-fold upset-why" data-box="upset:${esc(g.id)}"><summary>Why it's flagged</summary>${(w.reasons || []).length > 1 ? `<ul class="fa">${w.reasons.slice(1, 4).map(r => `<li class="for">${esc(r)}</li>`).join('')}</ul>` : ''}
      <p class="small red" style="margin-top:4px">${esc((w.warnings || [w.caution || 'Our winner estimate has not yet proved more accurate than the book.']).join(' · '))}</p></details></div>`;
  };
  /* The free community card (AGENTS: the front-page conversion path): early best bets, Discord-only arb alerts, the public record. */
  const COMMUNITY = `<aside class="kt-sec kt-rest kt-community" aria-label="Join the Kook'n Discord"><p class="kt-kind">Free Kook'n Discord</p><p><b>Best bets land here about 10–15 minutes before X.</b> Every result stays public on this site.</p>
    <p class="kt-cta"><a class="btn primary" href="https://discord.gg/ZnjubjsBPM" target="_blank" rel="noopener">Join the free Discord ↗</a><a href="https://x.com/keenkooks" target="_blank" rel="noopener">or follow @keenkooks on X ↗</a></p></aside>`;
  const DATA_TTL = 300000;
  let todayExtras = null, todayExtrasAt = 0, todayExtrasLoading = false;
  const queueTodayExtras = () => {
    const league = state.league;
    if (todayExtrasLoading || (todayExtras && Date.now() - todayExtrasAt < DATA_TTL && todayExtras.league === league)) return;
    todayExtrasLoading = true;
    Promise.all([maybe('scoreboard.json'), lineData(league), allPicks(), ['ALL', 'NBA'].includes(league) ? maybe('app/nba.json') : null, league === 'CBB' ? maybe('app/cbb.json') : null])
      .then(([board, lines, every, nba, cbb]) => { todayExtras = { board, lines, every, nba, cbb, league }; todayExtrasAt = Date.now(); })
      .catch(() => { todayExtras = {}; todayExtrasAt = Date.now(); })
      .finally(() => {
        todayExtrasLoading = false;
        if (C.parseRoute(location.hash).view === 'today') render(true);
      });
  };
  /* Small first-paint payload. */
  let heroLoaded = null, todayLanded = false;
  const heroFetch = () => {
    const early = window.krHero;
    if (early) { window.krHero = null; cache.set('app/today-hero.json', { at: Date.now(), promise: early }); }
    return maybe('app/today-hero.json').catch(() => null)
      .then(hero => { if (hero && Array.isArray(hero.bets)) heroLoaded = hero; return heroLoaded; });
  };
  const LOADING = '<p class="loading muted" role="status">Loading…</p>';
  /* A painted hero belongs to football Today in the league it was painted for; anything else clears it at once. */
  const dropHero = () => { const view = $('#view'); if (view && view.querySelector('.hero-first')) view.innerHTML = LOADING; };
  /* The first paint and full card share this top. */
  /* The running record of our straights, counted the way the X recap counts them. Tickets keep their own line in Results. */
  const recordStrip = (last, since, season) => {
    const cell = (label, t) => t && t.wins + t.losses + t.pushes ? `<span><small>${esc(label)}</small><b class="num">${esc(wl(t))}</b><i class="${t.units > 0 ? 'green' : t.units < 0 ? 'red' : ''}">${isNum(t.units) ? esc(units(t.units)) : ''}</i></span>` : '';
    const day = last && last.day ? `${last.day}T16:00:00Z` : '', ago = day ? (Date.parse(etDay() + 'T16:00:00Z') - Date.parse(day)) / 86400000 : 0;
    const cells = [cell(ago === 1 ? 'Last night' : C.dayLabel(day).replace(/^\w+, /, ''), last && last.straights), cell('Since Nov 29', since), cell('Season', season)].filter(Boolean);
    return cells.length ? `<a class="rec-strip" href="#record" aria-label="Our straights: see every result">${cells.join('')}</a>` : '';
  };
  /* Today's card, in this order (owner, Nov 30): straights with the Chef's Pick first, the Daily Double, parlays, then
     the Climb. Every play uses the same card and says what it is, so the list needs no headings between them. The first
     paint and the full card share this top. */
  const todayTop = ({ plays = [], tickets = [], done = [], later = [], last, since, season, lines, postedToday = false, empty: none = 'Plays post here as soon as they qualify.' }) => {
    const rank = p => C.isLadder(p) ? 4 : C.isParlay(p) ? p.parlayStyle === 'daily-double' ? 2 : 3 : isChefPick(p) ? 0 : 1;
    const cards = [...plays, ...tickets].map((p, i) => [p, i]).sort(([a, i], [b, j]) => rank(a) - rank(b) || i - j).map(([p]) => p);
    const doubles = tickets.filter(p => p.parlayStyle === 'daily-double').length, parlays = tickets.filter(p => !C.isLadder(p)).length - doubles;
    const some = (n, word) => n ? `${n === 1 ? 'one' : String(COUNT[n] || n).toLowerCase()} ${word}${n === 1 ? '' : 's'}` : '';
    const said = listWords([some(plays.length, 'straight'), doubles ? 'a Daily Double' : '', some(parlays, 'parlay'), tickets.some(C.isLadder) ? 'a Climb step' : ''].filter(Boolean));
    const summary = said ? `${said[0].toUpperCase()}${said.slice(1)}.` : postedToday ? 'Today’s posted plays are below.' : none;
    return `<section class="kt-lede"><p class="date">${esc(C.dayLabel(todayISO()))}</p><h1>Today’s card</h1><p class="today-summary">${esc(summary)}</p>${state.league === 'ALL' ? '' : `<p class="kt-sport-hint">${esc(LEAGUE_NAME[state.league])} only · <a href="#today?sport=ALL">See all sports ›</a></p>`}</section>
      ${recordStrip(last, since, season)}
      ${cards.length ? playCards(cards, { id: 'today-card', lines }) : done.length ? '' : emptyRail(postedToday ? 'No open entry right now. Earlier posted plays and their original prices remain below and in the record.' : 'Today’s games and the latest results are below.', 'today-card', true)}
      ${done.length ? `<section class="kt-sec kt-done" aria-labelledby="done-h"><h2 class="kt-head" id="done-h">Already settled today</h2>${playCards(done, { lines })}</section>` : ''}
      ${later.length ? `<section class="kt-sec kt-rest kt-bets" aria-labelledby="upcoming-bets-h"><h2 class="kt-head" id="upcoming-bets-h">Upcoming best bets</h2>${playCards(later, { lines })}</section>` : ''}`;
  };
  const firstPaint = (hero, now = Date.now()) => {
    const { rows } = heroBets(hero, now, state.league);
    /* Wait for the full game-day feed rather than flash a future ticket or assert an unevaluated empty rail. */
    if (!rows.length && ((hero || {}).bets || []).length) return '';
    const scope = field => (hero[field] || {})[state.league];
    return `<div class="hero-first kt-today" aria-busy="true"><div>${todayTop({ plays: rows, last: scope('last'), since: scope('since'), season: scope('season') })}</div><div><p class="loading muted" role="status">Loading the rest of today…</p></div></div>`;
  };
  /* Painted only while today.json is still on its way, and only if no newer render or route has started. */
  const paintHero = (heroP, todayP) => {
    const token = renderToken;
    let landed = false;
    todayP.then(() => { landed = true; }, () => { landed = true; });
    heroP.then(hero => {
      const view = $('#view');
      if (!hero || landed || token !== renderToken || !view || C.parseRoute(location.hash).view !== 'today') return;
      const html = firstPaint(hero);
      if (html) view.innerHTML = html; else dropHero();
    });
  };
  /* Sports without best bets get their own honest Today: the same chef's line over an empty rail, then that sport's
     trial and scores. Never football substituted. */
  const sportToday = async () => {
    const [lab, trials, more] = await Promise.all([maybe('market-lab.json'), maybe('app/sport-research.json'), ensureMore()]);
    const lg = state.league;
    const card = more.trialCard(lg, lab, trials);
    const scores = await (await ensureGames()).gamesLive({ day: etDay() });
    const hasTrial = ((trials || {}).leagues || {})[lg], hasLab = ((lab || {}).leagues || {})[lg];
    const status = hasTrial ? 'in a paper trial, not official picks' : hasLab ? 'collecting data for a future model, not picks' : 'scores only for now: no picks or research yet';
    return `<section class="kt-lede"><p class="date">${esc(C.dayLabel(todayISO()))}. ${esc(LEAGUE_NAME[lg])}.</p><h1>${esc(LEAGUE_NAME[lg])} today</h1></section>
      ${emptyRail(`No best bets in this sport. ${esc(LEAGUE_NAME[lg])} is ${esc(status)}.`)}
      <div class="kt-page-sec">${card}</div><div class="kt-page-sec">${scores}<p class="small" style="margin-top:12px"><a href="#games/live">All scores →</a></p></div>`;
  };
  /* Today keeps posted plays and the live slate in view. Lower-priority research is grouped so the page remains usable. */
  VIEWS.today = async route => {
    if (route && route.league && location.hash !== appliedHash) { appliedHash = location.hash; setLeague(route.league); }
    if (!['ALL', 'NFL', 'CFB', 'NBA', 'CBB'].includes(state.league)) { dropHero(); return sportToday(); }
    const todayP = get('app/today.json'), heroP = heroFetch();
    /* Until the full card has landed once, each Today render (a league change too) repaints the hero for its league. */
    if (!todayLanded) paintHero(heroP, todayP);
    const [today] = await Promise.all([todayP, heroP]);
    todayLanded = true;
    queueTodayExtras();
    const gamesViews = ensureGames().catch(() => null);
    const { lines = null, every = today.picks || [], nba = null, cbb = null } = todayExtras || {};
    indexGames(today);
    setPlayExtras(today);
    const now = Date.now(), all = every, picks = all.filter(inLeague), sched = C.cardSchedule(picks, now);
    const pulled = p => p.status === 'withdrawn' || /before its post went out|^Pulled before posting:/.test(p.entryNote || '');
    /* Off the card after the line moved. It never hangs on the rail; it stays graded. A play whose
       saved quote only aged out is still on the card and hangs there with "Posted price may be gone". */
    const offCard = p => C.pickState(p, now).word === 'Line moved';
    const order = (a, b) => Number(Boolean(b.featured)) - Number(Boolean(a.featured)) || String(a.kickoff).localeCompare(String(b.kickoff));
    const straight = p => !p.community && !C.isParlay(p) && !pulled(p);
    const todays = sched.today.filter(p => straight(p) && !offCard(p)).sort(order);
    const later = sched.upcoming.filter(p => straight(p) && !offCard(p)).sort(order);
    const allOff = [...sched.today, ...sched.upcoming].filter(p => straight(p) && offCard(p)).sort(order);
    const allGone = [...sched.today, ...sched.upcoming, ...sched.awaiting].filter(p => !C.isLadder(p) && pulled(p) && C.countsPublic(p));
    const awaiting = sched.awaiting.filter(p => !C.isLadder(p) && !pulled(p));
    const allFun = [...sched.today, ...sched.upcoming].filter(p => (p.community || C.isParlay(p)) && !C.isLadder(p) && !pulled(p));
    /* A future bet must not become today's best bet just because today's bar cleared nothing. */
    const rows = todays;
    const ladder = C.theLadder(all);
    const games = (today.games || []).filter(inLeague);
    const hasGamesToday = games.some(g => C.dayOf(g.kickoff) === etDay() || g.state === 'in')
      || (['ALL', 'NBA'].includes(state.league) && ((nba || {}).games || []).some(g => C.dayOf(g.kickoff) === etDay()));
    const rest = hasGamesToday ? [] : later;
    const visibleDay = p => !hasGamesToday || C.dayOf(p.kickoff) === etDay();
    const off = allOff.filter(visibleDay), gone = allGone.filter(visibleDay);
    /* A ticket of ours that went out with its own legs hangs with tonight's other tickets (owner, Dec 3). */
    const onCard = p => p.community ? p.posted === true && (p.legs || []).some(leg => leg && leg.title) : C.countsPublic(p);
    const activeTickets = [...allFun.filter(p => onCard(p) && C.dayOf(p.kickoff) === etDay() && !offCard(p)),
      ...(ladder.open && inLeague(ladder.open) && C.countsPublic(ladder.open) && !pulled(ladder.open) && !offCard(ladder.open) ? [ladder.open] : [])];
    const activeIds = new Set(activeTickets.map(p => p.id));
    const fun = allFun.filter(p => visibleDay(p) && (p.community || C.countsPublic(p)) && !activeIds.has(p.id) && !offCard(p));
    const futureGames = games.filter(g => !g.completed && C.dayOf(g.kickoff) > etDay()).sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff)));
    const futureDays = [...new Set(futureGames.map(g => C.dayOf(g.kickoff)))].sort();
    const firstLaterDay = rest.map(p => C.dayOf(p.kickoff)).filter(Boolean).sort()[0];
    const beforeBet = firstLaterDay ? futureDays.filter(day => day < firstLaterDay) : [];
    const nextDays = (beforeBet.length ? beforeBet : futureDays).slice(0, 2);
    const nextSlate = !hasGamesToday && nextDays.length ? ktSec('next', 'Next football', `<div class="kt-next-days">${nextDays.map(day => {
      const dayGames = futureGames.filter(g => C.dayOf(g.kickoff) === day);
      const counts = [['CFB', 'college'], ['NFL', 'NFL']].map(([lg, label]) => {
        const n = dayGames.filter(g => g.league === lg).length;
        return n ? `${n} ${label} game${n === 1 ? '' : 's'}` : '';
      }).filter(Boolean).join(' · ');
      const sample = dayGames.slice(0, 2).map(g => `${g.away.name} at ${g.home.name}`).join(' · ');
      return `<a class="kt-next-day" href="#games"><b>${esc(C.dayLabel(day + 'T12:00:00Z'))}</b><span>${esc(counts)}</span><small>${esc(sample)}</small></a>`;
    }).join('')}</div>`, { kind: 'Schedules and projections · not picks', link: ktLink('#games', 'See all games') }) : '';
    const graded = picks.filter(p => p.result && !p.historicalImport && !C.isUnpricedImport(p) && !C.isLadder(p) && C.countsPublic(p) && C.dayOf(p.kickoff));
    const yesterday = new Date(Date.parse(etDay() + 'T16:00:00Z') - 86400000).toISOString().slice(0, 10);
    const lastDay = graded.some(p => C.dayOf(p.kickoff) === yesterday) ? yesterday : null;
    const recent = graded.filter(p => C.dayOf(p.kickoff) === lastDay);
    /* Every game on today's slate (owner, Nov 30): football from the stored feed with live scores, the NBA slate,
       and one link to the college hoops board. Live first, then by start time; a big slate shows the first eight. */
    const liveToday = withLive(games.filter(g => C.dayOf(g.kickoff) === etDay() || (!g.completed && (g.state === 'in' || C.dayOf(g.kickoff) === etDay(-1)))));
    const todayGames = liveToday.games.filter(g => C.dayOf(g.kickoff) === etDay() || g.state === 'in');
    const rank = g => g.state === 'in' ? 0 : !g.completed ? 1 : 2;
    const SHOW = 8;
    const leagueBlock = (league, rowsHtml, count, href) => rowsHtml.length ? `<div class="kt-game-league"><p class="kt-game-league-h"><b>${esc(LEAGUE_NAME[league])}</b><span>${count} game${count === 1 ? '' : 's'}</span></p>
      <div class="today-game-list">${rowsHtml.slice(0, SHOW).join('')}</div>${count > SHOW ? `<a class="kt-more-link" href="${esc(href)}">See all ${count} ${esc(LEAGUE_NAME[league])} games ›</a>` : ''}</div>` : '';
    const football = FOOTBALL.map(league => {
      const list = todayGames.filter(g => g.league === league).sort((a, b) => rank(a) - rank(b) || String(a.kickoff).localeCompare(String(b.kickoff)));
      return leagueBlock(league, list.map(todayGameRow), list.length, `#games?sport=${league}`);
    });
    const views = nba || cbb ? await gamesViews : null;
    const nbaRows = views && nba && ['ALL', 'NBA'].includes(state.league) ? views.nbaGameRows(nba) : [], cbbRows = views && cbb && state.league === 'CBB' ? views.cbbGameRows(cbb) : [];
    const gameBlocks = [...football, leagueBlock('NBA', nbaRows, nbaRows.length, '#games?sport=NBA'), leagueBlock('CBB', cbbRows, cbbRows.length, '#games?sport=CBB')].filter(Boolean);
    const hoops = state.league === 'ALL' ? `<a class="kt-more-link" href="#games?sport=CBB">College hoops games and projections ›</a>` : '';
    const gameList = gameBlocks.length ? ktSec('games', 'Today’s games', `${todayGames.some(g => g.state === 'in') ? liveStamp(liveToday.refreshed) : ''}${gameBlocks.join('')}${hoops}`,
      { kind: 'Tap a game for the matchup' }) : nextSlate;
    const slips = list => `<div class="kt-slips">${list.map(p => slip(p, { when: true })).join('')}</div>`;
    /* Every straight posted today in any sport, then the tickets. A started game stays on the card with its live line;
       a graded one moves under it with its result. */
    const posted = picks.filter(p => !p.community && !C.isParlay(p) && C.countsPublic(p) && C.dayOf(p.kickoff) === etDay());
    const mine = [...new Map([...rows, ...posted.filter(p => !p.result && !pulled(p) && !offCard(p))].map(p => [p.id, p])).values()].sort(order);
    const tonightsTickets = picks.filter(p => C.isParlay(p) && !C.isLadder(p) && onCard(p) && !pulled(p) && C.dayOf(p.kickoff) === etDay());
    const started = tonightsTickets.filter(p => !p.result && !activeIds.has(p.id) && Date.parse(p.kickoff) <= now);
    const done = [...posted, ...tonightsTickets].filter(p => p.result).sort(order);
    queueLiveBoxes(posted, now);
    /* Results follow the games: the last game day, anything pulled or off the card (each still counts), other tickets,
       the season line and the free Discord. */
    const results = [
      leftovers(recent, awaiting.filter(p => C.dayOf(p.kickoff) === lastDay), (today.lastSlate || {})[state.league]),
      gone.length ? ktSec('pulled', `Pulled before kickoff · ${gone.length}`, slips(gone), { kind: 'Pulled over news; each still counts' }) : '',
      off.length ? ktSec('off-card', `Off the card · ${off.length}`, slips(off), { kind: 'Closed to new entries; each still counts at its posted price' }) : '',
      fun.length ? ktSec('fun', 'Fun tickets', slips(fun), { kind: 'Smaller stake, apart from best bets' }) : '',
      COMMUNITY,
    ].join('');
    const evaluated = today.generatedAt && C.dayOf(today.generatedAt) === etDay()
      && (etHour(today.generatedAt) > 9 || etHour(today.generatedAt) === 9
          && Number(ET_PARTS(today.generatedAt, { minute: '2-digit' })) >= 30);
    const scope = field => (today[field] || {})[state.league];
    return `<div class="kt-today"><div>${todayTop({ plays: mine, tickets: [...activeTickets, ...started], done, later: rest,
      last: scope('lastSlate'), since: scope('since'), season: scope('season'), lines: lines && lines.lines, postedToday: posted.length + tonightsTickets.length > 0,
      empty: evaluated && todayGames.length ? 'Nothing cleared my bar today.' : undefined })}</div>
      <div>${gameList}${results}</div></div>`;
  };

  /* ---------- a single best bet ---------- */
  VIEWS.pick = async route => {
    const [today, board, catalog] = await Promise.all([get('app/today.json'), maybe('scoreboard.json'), lineData('ALL')]);
    indexGames(today); setPlayExtras(today);
    let pick = (today.picks || []).find(p => p.id === route.id);
    if (!pick) pick = (await allPicks()).find(p => p.id === route.id);
    const back = '<a class="kt-back" href="#today">‹ Today</a>';
    if (!pick) return head('', 'Play not found', 'This play is not in the current window. Every published play stays on the <a href="#record">record</a>.', back);
    const vm = pickVM(pick);
    /* Unavailable (decision 9): no fair price, edge, chance or projection while the play's market is held. The posted
       price, the grading words and the delivery history stay. */
    const hold = vm.kind === 'best' ? pickHold(pick, catalog?.lines) : null;
    /* A play chosen on its own reasons shows those, never the formula's number beside them (owner, Dec 3). */
    const how = hold || pick.reviewed ? [] : howWeGotIt(pick);
    const prose = v => v == null ? '' : typeof v === 'string' ? v : Array.isArray(v) ? v.map(prose).join(' · ') : typeof v === 'object' ? Object.entries(v).map(([k, x]) => `${k}: ${prose(x)}`).join(' · ') : String(v);
    const originalX = pick.delivery?.originalX;
    const clv = (((board || {}).picks || {}).rows || []).find(r => r.id === pick.id);
    const research = C.pickResearchRoute ? C.pickResearchRoute(pick) : null;
    const game = (today.games || []).find(g => g.id === pick.gameId);
    const notices = [
      withdrawalNotice(pick) ? `<b>Recommendation withdrawn.</b> ${esc(pick.entryNote)} Original published result still counts.` : '',
      pick.priceAssumed ? `<b>Price assumed.</b> ${esc(pick.priceNote || 'No price was recorded for this play, so it counts at an assumed −115.')}` : '',
      vm.estimated ? '<b>Estimated price.</b> Combined odds are estimated from the leg prices we saw. Check the real ticket price at your book.' : '',
      clv && clv.clv != null ? `<b>Closing-line value: ${esc(clvWords(clv.clv))}.</b> We posted ${esc(clv.postedLine ?? '–')} at ${esc(oddsText(clv.postedOdds))} and the last number before kickoff was ${esc(clv.closeLine ?? '–')}${clv.closeOdds != null ? ` at ${esc(oddsText(clv.closeOdds))}` : ''}. ${clv.clv > 0 ? 'We got the better number, which is the part we control.' : clv.clv < 0 ? 'The market moved to a better number after we posted.' : ''}` : '',
      pick.earlyExit ? `<b>Early-exit credit.</b> A book promo refunded this loss. The headline record still counts it as −${C.stakeOf(pick)}u; credits are shown separately.` : '',
    ].filter(Boolean);
    const result = pick.result ? `<div class="card"><p><b>${esc(vm.status)}</b>${pick.resultDetail || pick.actual ? ` · ${esc(prose(pick.resultDetail ? `${pick.player || niceTitle(pick.title || '').split(/\s+(?:OVER|UNDER)\s+/i)[0]} · ${pick.resultDetail}` : pick.actual))}` : ''}</p>${pick.settlementReason ? `<p class="small muted" style="margin-top:4px">${esc(prose(pick.settlementReason))}</p>` : ''}${pick.settledAt ? `<p class="small muted" style="margin-top:4px">Settled ${esc(when(pick.settledAt))}</p>` : ''}</div>` : '';
    const chanceTitle = 'Projection at posting';
    const projected = game && !hold && !pick.reviewed && !C.isParlay(pick) && !pick.athleteId
      ? section('The game', projCard(game, { link: true, sideLabel: 'Current lean' })) : '';
    const sameGame = research === `#game/${pick.gameId}`;
    const isSaved = state.watchlist.some(r => r.key === 'pick:' + pick.id);
    const tape = (title, body) => `<section class="kt-page-sec"><h2 class="kt-tape">${esc(title)}</h2>${body}</section>`;
    const why = pick.why || (vm.kind === 'best' ? pick.reason : null);
    const showNotes = !hold || hold.afterPosting;
    const { notes = '', sourceLinks = '' } = why || pick.risk || pick.sources?.length
      ? await ensureMore().then(views => views.pickNotes(pick, showNotes, why, tape, prose))
        .catch(() => ({ notes: showNotes && why ? tape('Why I played it', `<p>${esc(prose(why))}</p>`) : '' }))
      : {};
    const price = vm.kind === 'best' && !hold && !pick.reviewed && vm.fair != null && vm.calibrated && vm.mode !== 'closed'
      ? tape('My price', `<div class="kt-figs"><p><b class="num">${esc(minus(oddsText(vm.fair)))}</b>Price matching our chance</p><p><b class="num">${vm.edge > 0 ? '+' : ''}${esc(vm.edge)} pts</b>Chance vs price's need</p></div>`) : '';
    const started = Date.parse(pick.kickoff) <= Date.now();
    const sentAt = pick.delivery?.xAt || pick.delivery?.discordAt;
    const held = hold?.afterPosting ? tape('Since I posted', `<p class="kt-held-felt">I posted this at ${esc(clock(sentAt))} at ${esc(odd(pick.odds))}${vm.book ? ` at ${esc(vm.book)}` : ''}. ${esc(afterPostingWords(hold))} It still counts at that price.</p>`)
      : hold ? tape('The hold', `<div class="kt-figs"><span class="kt-stamp hold kt-inline" role="img" aria-label="Unavailable">${MARK.hold}UNAVAILABLE</span></div>
      <p class="kt-held-felt">${C.dayOf(pick.kickoff) === etDay() ? 'No grade from me tonight. ' : ''}${esc(heldWords(hold))}</p><p class="small muted" style="margin-top:6px">It stays on the card and is graded at ${esc(odd(pick.odds))}${vm.book ? ` at ${esc(vm.book)}` : ''}, the price we posted.</p>`) : '';
    const saved = [pick.reason, pick.why].find(x => typeof x === 'string' && x.trim());
    const stake = vm.kind !== 'best' && saved ? tape(vm.kind === 'climb' ? 'The stake' : 'The ticket', `<p>${esc(saved.trim())}</p>`) : '';
    const chart = vm.kind === 'best' && pick.athleteId && FOOTBALL.includes(pick.league) && C.marketKey(pick)
      ? tape('Hit history', `<div data-prop-history data-league="${esc(pick.league)}" data-athlete="${esc(pick.athleteId)}" data-stat="${esc(C.marketKey(pick))}" data-line="${esc(pick.line)}" data-dir="${esc(pick.direction || 'over')}" data-game="${esc(pick.gameId || '')}" data-before="${pick.result || started ? esc(C.dayOf(pick.kickoff) || '') : ''}"${hold ? ' data-held="1"' : ''}></div>`)
      : vm.history ? tape('Hit history', `<p class="small">${esc(vm.history)} ${esc((pick.reasoning || {}).historyNote || 'History, not a probability.')}</p>`) : '';
    return `${back}<p class="small muted">${esc(when(vm.kickoff))}${pick.quotedAt && vm.mode === 'open' ? ` · price quoted ${esc(ago(pick.quotedAt))}` : ''}</p>
      ${withdrawalNotice(pick) ? `<div class="card on-felt" style="margin-top:14px"><p><b>Recommendation withdrawn.</b> Original published result still counts.</p></div>` : ''}
      <div class="kt-page"><div style="margin-top:14px">${rail([pick], { onPage: true, lines: catalog?.lines, season: (today.season || {})[state.league] })}</div>
      ${betAction(pick, hold, false)}${(note => note ? `<p class="small muted">${esc(note)}</p>` : '')(betNote(pick, betAction(pick, hold, false)))}
      ${result ? tape('Result', result) : ''}${price}${held}${notes}${stake}
      ${pick.whatChanged ? tape('What changed', `<p>${esc(pick.whatChanged)}</p>`) : ''}
      ${notices.length ? `<div class="card on-felt" style="margin-top:14px;display:grid;gap:8px">${notices.map(n => `<p class="small">${n}</p>`).join('')}</div>` : ''}
      ${how.length ? tape(chanceTitle, `<div class="card"><ol class="steps">${how.map(x => `<li>${esc(x)}</li>`).join('')}</ol>${vm.chance != null ? `<p class="small muted" style="margin-top:6px">At posting: ${pctOne(vm.chance)} estimated chance · ${esc(oddsText(vm.odds))} needed ${pctOne(vm.needs)} to break even.</p>` : ''}</div>`)
        : ''}
      ${chart}${projected}
      ${vm.legs.length ? tape('Legs', `<div class="card"><ul class="fa">${vm.legs.map(l => `<li>${esc(l)}</li>`).join('')}</ul>${pick.correlation ? `<p class="small muted" style="margin-top:8px"><b>How the legs relate:</b> ${esc(prose(pick.correlation))}</p>` : ''}</div>`) : ''}
      ${pick.cutoff ? tape(vm.mode === 'open' && !hold ? 'Good to' : vm.kind === 'best' ? 'Was good to' : 'Entry rule', `<p>${esc(prose(pick.cutoff))}</p>${vm.mode === 'open' && !hold && goodTo(pick) ? `<p class="small muted" style="margin-top:4px">${esc(goodTo(pick))}</p>` : ''}`) : ''}
      ${tape('Where it stands', `${vm.statusNote && !hold ? `<p class="small">${esc(vm.statusNote)}</p>` : ''}<p class="small muted" style="margin-top:4px">${esc(C.deliveryText(pick) || 'No delivery evidence recorded.')}</p>${/^https:\/\/x\.com\/keenkooks\/status\/[0-9]{15,22}$/.test(originalX) ? `<p class="small"><a href="${esc(originalX)}" target="_blank" rel="noopener noreferrer">Original pick on X ↗</a></p>` : ''}`)}
      <div class="btn-row" style="margin-top:18px">${research ? `<a class="btn" href="${esc(research)}">${pick.athleteId ? 'Player page' : 'Matchup research'}</a>` : ''}${pick.gameId && game && !sameGame ? `<a class="btn" href="#game/${esc(pick.gameId)}">Game page</a>` : ''}<a class="btn" href="#record">Every result</a><a class="btn" href="${pick.posted === true && !pick.historicalImport && /^(NFL|CFB|NBA|CBB)-[A-Za-z0-9_-]{1,140}$/.test(pick.id) ? `p/${esc(pick.id)}.html` : esc(vm.href)}" data-copy-link>Share pick</a><button type="button" class="btn" data-watch-pick="${esc(pick.id)}" aria-pressed="${isSaved}" aria-label="${isSaved ? 'Unsave' : 'Save'} ${esc(vm.title)}">${isSaved ? '★ Saved' : '☆ Save'}</button></div>
      ${sourceLinks}
      <p class="kt-social small"><a href="https://discord.gg/ZnjubjsBPM">Discord</a> · <a href="https://x.com/keenkooks">Kook’n on X</a></p>
      <p class="small muted" style="margin-top:10px">${pick.accountingUnknown || (pick.historicalImport && !pick.priceAssumed && !(isNum(pick.riskUnits) && pick.riskUnits > 0)) ? 'The original stake is unknown; historical unit assumptions are labeled separately.' : C.isParlay(pick) ? (C.isLadder(pick) ? 'Climb · tracked in dollars.' : 'Fun ticket · separate record.') : pick.priceAssumed ? 'Graded at one unit at an assumed −115; no price was recorded when it was posted.' : `Graded at the posted ${C.stakeOf(pick)}u stake, at the line and price we posted.`} The posted price is kept for grading even after the line moves.</p></div>`;
  };

  /* ---------- Research (B: one pro board) ---------- */
  const boardRow = (vm, expandable = true) => {
    const price = oddsText(vm.odds);
    const book = vm.book;
    const ageCls = vm.age.kind === 'fresh' ? '' : 'stale';
    const current = ['fresh', 'aging'].includes(vm.age.kind);
    const clears = current && (vm.clears != null ? vm.clears : hasValue(vm));
    const projection = isNum(vm.projection) ? C.fixed(vm.projection) : null;
    const comparable = projection !== null && isNum(vm.line) && (vm.isProp || /total/i.test(vm.market));
    const difference = comparable ? round1(vm.projection - vm.line) : null;
    const verdict = clears ? 'Our chance above the price · research, not a pick' : current && projection !== null ? 'Our number vs the line · research only' : 'No current comparison';
    const badge = vm.official ? `<span class="badge best">Best bet</span>`
      : vm.onCard ? `<span class="badge research" title="Posted ${esc(oddsText(vm.onCard.odds))} at ${esc(bookLabel(vm.onCard.book))}${vm.onCard.line != null ? `, line ${esc(vm.onCard.line)}` : ''} and graded there">On the card${vm.onCard.line != null && Number(vm.onCard.line) !== Number(vm.line) ? ` at ${esc(vm.onCard.line)}` : ''}</span>` : '';
    const summary = `<div class="row-main">
      <div class="row-title with-art">${artFor(vm, 'sm')}<div><b>${esc(vm.title)}${badge}${vm.alternate ? '<span class="badge research">Alternate</span>' : ''}</b><span>${esc(vm.market)}${vm.position ? ` · ${esc(vm.position)}` : ''}${vm.matchup && !vm.isProp ? ` · ${esc(vm.matchup)}` : ''} · ${esc(vm.league === 'CFB' ? 'College' : vm.league)} · ${esc(whenShort(vm.kickoff))}</span>${vm.sub ? `<span>${esc(vm.sub)}</span>` : ''}
        <span>Kook’n projection <b>${esc(projection ?? 'Unavailable')}</b>${difference !== null ? ` · ${difference > 0 ? '+' : ''}${esc(difference)} vs book line ${esc(vm.line)}` : ''}</span>
        <span>${verdict}</span></div></div>
      <div class="row-price"><b class="num">${esc(price)}</b><span class="${ageCls}">${esc(book || '')}${vm.booksCount > 1 ? ` · ${vm.booksCount} books` : ''}${vm.age.kind !== 'fresh' ? ` · ${esc(vm.age.label)}` : ''}${isNum(vm.opened) && vm.opened !== Number(vm.line) ? ` · opened ${esc(vm.opened)}` : ''}</span></div>
      <div class="row-meter on-felt">${meter(vm.chance, vm.needs, true)}<span>${pctText(vm.chance)} our chance · ${pctText(vm.needs)} needed</span></div>
      <div class="row-edge ${clears ? 'clears' : vm.edge > 0 ? 'pos' : 'neg'}">${clears ? '<span aria-hidden="true">✓ </span>' : ''}${vm.edge != null ? `${vm.edge > 0 ? '+' : ''}${vm.edge}` : '–'}<small class="lbl"> pts vs price need</small>${clears ? '<span class="sr"> · passes our price check</span>' : ''}</div>
      <div class="row-fair num"><small class="lbl">our price </small>${esc(oddsText(current && vm.calibrated ? vm.fair : null))}</div></div>`;
    const playerChart = vm.athleteId && C.playerLineHref(vm);
    if (!expandable) return `<a class="${clears ? 'edge-liked' : ''}" href="${playerChart && FOOTBALL.includes(vm.league) ? esc(playerChart) : vm.gameId ? `#game/${encodeURIComponent(vm.gameId)}` : `#edges?q=${encodeURIComponent(vm.player || vm.title)}`}" style="color:inherit;display:block;border-bottom:1px solid var(--line)">${summary}</a>`;
    const fa = [...(vm.extraFa || [])];
    if (vm.chance != null && vm.needs != null) fa.push([vm.chance > vm.needs ? 'for' : 'against', vm.chance > vm.needs ? `Our chance ${pctText(vm.chance)} beats the ${pctText(vm.needs)} this price needs.` : `Our chance ${pctText(vm.chance)} does not clear the ${pctText(vm.needs)} this price needs.`]);
    if (vm.otherLines.length) fa.push(['against', `Books disagree on the number: ${vm.otherLines.slice(0, 3).map(b => `${b.book} ${b.line}`).join(', ')}.`]);
    if (vm.thin) fa.push(['against', 'Few games so far. We trust this read less.']);
    if (vm.limited) fa.push(['against', 'Listed as questionable on the injury report.']);
    if (vm.caution) fa.push(['against', 'Recent results in this market raised the bar we use.']);
    if (vm.age.kind !== 'fresh') fa.push(['against', vm.age.label + '.']);
    return `<details class="${clears ? 'edge-liked' : ''}" data-row="${esc(vm.id)}" data-market="${vm.isProp ? 'prop' : /total/i.test(vm.market) ? 'total' : 'spread'}" data-proj="${esc(vm.projection ?? '')}" data-game="${esc(vm.gameId || '')}" data-athlete="${esc(vm.athleteId || '')}" data-stat="${esc(vm.stat || '')}" data-line="${esc(vm.line)}" data-dir="${esc(vm.direction || '')}">
      <summary>${summary}</summary>
      <div class="row-detail"><div data-chart><p class="small muted">Loading history…</p></div>
        <div><ul class="fa">${fa.map(([c, t]) => `<li class="${c}">${esc(t)}</li>`).join('')}</ul>
          ${vm.src && (vm.src.books || []).filter(b => bookLabel(b.book)).length > 1 ? `<p class="small" style="margin-top:8px"><b>Prices we saw at other books:</b> ${(vm.src.books || []).filter(b => bookLabel(b.book) && isNum(Number(b.odds))).sort((a, b) => Number(b.odds) - Number(a.odds)).map(b => `${esc(bookLabel(b.book))} ${esc(oddsText(b.odds))}${Number(b.line) !== Number(vm.line) ? ` at ${esc(b.line)}` : ''}${/hard ?rock/i.test(b.book) ? ' (comparison only)' : ''}`).join(' · ')}</p>` : ''}
          <p class="small muted" style="margin-top:8px">${esc(vm.age.label)}.${vm.alternates ? ` ${vm.alternates} other line${vm.alternates === 1 ? '' : 's'} for this market hidden.` : ''}</p>
          <div class="btn-row" style="margin-top:10px">${vm.athleteId ? `<a class="btn small" href="${esc(playerChart)}">Player chart</a>` : ''}${vm.gameId ? `<a class="btn small" href="#game/${esc(vm.gameId)}">Game page</a>` : ''}${vm.src ? ticketButton(vm.id, vm.title) : ''}${vm.src ? watchButton(P.snapshot({ ...vm.src, direction: vm.src.direction || vm.src.side || null })) : ''}</div></div></div>
    </details>`;
  };
  /* Share the selected view and filters. */
  const researchShare = (mode, route = {}) => {
    const base = { league: state.league, researchQuery: state.q };
    if (mode === 'trends' && C.researchHash) return C.researchHash(route.game ? `#trends/${encodeURIComponent(route.game)}` : '#trends', { ...base, trendPeriod: state.trends.period, trendStat: state.trends.stat, trendWindow: state.trends.window, trendDay: state.trends.day, trendRate: state.trends.rate, trendKind: state.trends.kind });
    if (mode === 'players' && C.researchHash) {
      const pg = state.players.game || 'next';
      const shared = C.researchHash(state.players.sub === 'defense' ? '#stats/defense' : state.players.sub === 'teams' ? '#stats/teams' : '#stats', { ...base, researchQuery: state.players.q, chartStat: state.players.chartStat, chartPos: state.players.chartPos, chartWindow: state.players.chartWindow,
        chartDay: pg.startsWith('day:') ? pg.slice(4) : pg === 'all' ? 'all' : 'next' });
      return canonical({ ...resolve(shared), sub: state.players.sub, game: /^(NFL|CFB)-[A-Za-z0-9_-]+$/.test(pg) ? pg : null });
    }
    const path = route.edges ? '#edges' : `#research/${mode === 'news' ? 'news' : 'lines'}`;
    return path + lineQuery(state.league);
  };
  const lineQuery = league => {
    const q = new URLSearchParams();
    if (state.board.type !== 'all') q.set('type', state.board.type);
    if (state.board.sort !== 'edge') q.set('sort', state.board.sort);
    if (state.board.show === 'all') q.set('show', 'all');
    if (state.q) q.set('q', state.q);
    if (league !== 'ALL') q.set('sport', league);
    return q.size ? '?' + String(q) : '';
  };
  const shareLink = (mode, route) => `<a class="linkish" href="${esc(researchShare(mode, route))}" data-copy-link>Copy link</a>`;
  const RESEARCH_HEAD = {
    trends: ['Hit-rate trends', 'L5, L10 and season results against a line. History, not a probability.'],
    milestones: ['Popular thresholds', 'Common player milestones grouped by matchup, with exact L5, L10 and season results. History, not a probability.'],
    news: ['Injuries and news', 'ESPN injury list and status changes, newest first.'],
    prices: ['Best price', 'Where DraftKings and FanDuel disagree on the same player line. The same bet at a better number is real value.'] };
  const researchHead = (mode, edges = false) => {
    const playerHeads = { matchup: ['Player prop board', 'The book’s line and fair chance, recent hit rates at that number and the defense, at a glance.'], search: ['Player stats', 'Logs, averages & splits.'], defense: ['Position vs. defense', 'What defenses allow by position and stat.'] };
    const [title, sub] = edges ? ['Kook’n Edges', 'Current book prices alongside Kook’n numbers, with each model’s real record.']
      : mode === 'players' ? (playerHeads[state.players.sub] || playerHeads.matchup) : RESEARCH_HEAD[mode] || ['Kook’n vs. the Book', 'Compare our projection and win chance with the book’s line and price.'];
    const active = edges ? 'edges' : mode === 'players' ? state.players.sub === 'search' ? 'players' : state.players.sub === 'defense' || state.players.sub === 'teams' ? 'defense' : 'props' : mode === 'trends' && state.trends.period === '1Q' ? 'first' : mode;
    const tool = (href, label, key) => `<a href="${href}"${active === key ? ' aria-current="page"' : ''}><b>${label}</b></a>`;
    const researchSport = propSport(state.league);
    const basketball = ['NBA','CBB'].includes(researchSport);
    const edgeTab = (league, label) => `<a href="#edges${esc(lineQuery(league))}"${state.league === league ? ' aria-current="page"' : ''}>${label}</a>`;
    /* Players (owner, Nov 30): one tap between the four sports with player research. */
    const priceSport = ['NFL', 'CFB', 'NBA'].includes(state.league) ? state.league : 'NFL';
    const playerTab = league => `<a href="#research/players?sport=${league}"${researchSport === league ? ' aria-current="page"' : ''} aria-label="${esc(LEAGUE_NAME[league])}">${league}</a>`;
    const sportLanes = edges ? `<nav class="edge-sports" aria-label="Kook’n Edges sports">${edgeTab('ALL', 'All sports')}${['NFL','CFB','NBA','CBB'].map(l => edgeTab(l,l)).join('')}</nav>`
      : mode === 'players' ? `<nav class="edge-sports" aria-label="Player research sports">${['NFL','CFB','NBA','CBB'].map(playerTab).join('')}</nav>`
      : mode === 'prices' ? `<nav class="edge-sports" aria-label="Best price sports">${['NFL','CFB','NBA'].map(league => `<a href="#research/prices?sport=${league}"${priceSport === league ? ' aria-current="page"' : ''} aria-label="${esc(LEAGUE_NAME[league])}">${league}</a>`).join('')}</nav>` : '';
    return `${head(['players', 'prices'].includes(mode) && !edges ? 'Players' : 'Research', title, sub)}${sportLanes}
      ${edges ? '' : `<nav class="research-quick" aria-label="Research tools">${tool(`#research/prices?sport=${['NFL','CFB','NBA'].includes(researchSport) ? researchSport : 'NBA'}`, 'Best price', 'prices')}${tool(`#research/players?sport=${researchSport}`, basketball ? 'Prop research' : 'Props', 'props')}${basketball ? tool(`#research/milestones?sport=${researchSport}`, 'Milestones', 'milestones') : tool('#research/trends?period=1Q&amp;sport=NFL', '1Q', 'first')}${tool(`#research/players?view=search&amp;sport=${researchSport}`, 'Players', 'players')}${basketball ? tool(`#today?sport=${researchSport}`, 'Games', 'defense') : tool(`#research/players?view=defense&amp;sport=${researchSport}`, 'Defenses', 'defense')}</nav>`}
      <details class="plain-fold research-more"><summary>More research</summary><div class="btn-row"><a class="btn small" href="#edges">Kook’n Edges</a><a class="btn small" href="#research/trends?period=full">Full-game hit rates</a><a class="btn small" href="#research/news">Injuries & news</a><a class="btn small" href="#trends?period=full&amp;kind=alternate&amp;sport=ALL">Alternate lines</a></div></details>`;
  };
  let appliedHash = null;
  const NOT_YET = l => !FOOTBALL.includes(l) && l !== 'ALL';
  const notYet = () => empty(`${LEAGUE_NAME[state.league]} research is not available yet`, `Player research covers the NFL, college football, the NBA and college hoops. <a href="#games/live">Live scores</a> cover every sport.`, 'research');
  VIEWS.research = async route => {
    if (location.hash !== appliedHash) {
      appliedHash = location.hash;
      if (route.ctx) applyContext(route);
      if (route.league) setLeague(route.league);
      if (['all', 'props', 'games'].includes(route.type)) state.board.type = route.type;
      if (route.sort && SORTS[route.sort]) state.board.sort = route.sort;
      if (route.edges) state.q = route.q || '';
      if (route.q) { if (route.mode === 'players') { state.players.q = route.q; state.players.sub = 'search'; } else state.q = route.q; }
      if (route.mode === 'players') {
        state.players.sub = ['defense', 'teams', 'search', 'matchup'].includes(route.sub) ? route.sub : route.q && !route.ctx ? 'search' : 'matchup';
        if (/^(NFL|CFB)-[A-Za-z0-9_-]+$/.test(route.game || '')) state.players.game = route.game;
      }
      if (route.pl === 'NFL' || route.pl === 'CFB') state.players.league = route.pl;
      if (route.rate && ['70', '80', '90', '100'].includes(route.rate)) state.trends.rate = route.rate;
      if (route.show === 'all' || route.show === 'value') state.board.show = route.show;
    }
    if (route.mode === 'prices') {
      if (!['NFL', 'CFB', 'NBA'].includes(state.league)) setLeague(state.league === 'CBB' ? 'NBA' : 'NFL');
      return researchHead('prices') + await (await ensurePlayer()).bestPrices(state.league);
    }
    const basketballEdgeView = route.edges && ['ALL','NBA','CBB'].includes(state.league);
    const basketballEdges = async () => {
      if (!basketballEdgeView) return '';
      const leagues = state.league === 'ALL' ? ['NBA','CBB'] : [state.league];
      const views = await ensureGames();
      return (await Promise.all(leagues.map(league => views.basketballEdges(league, {
        type:state.board.type, q:state.q, preview:leagues.length > 1, limit:state.board.limit,
      })))).join('');
    };
    const marketToolbar = `<div class="toolbar">${seg('type', [['all','All'],['props','Props'],['games','Games']], state.board.type)}
      <div class="grow"><label class="sr" for="q">Search</label><input id="q" class="search" type="search" placeholder="Player, team or market" value="${esc(state.q)}" data-input="q" autocomplete="off"></div></div>`;
    if (basketballEdgeView && state.league !== 'ALL') return researchHead(route.mode, true) + marketToolbar + await basketballEdges();
    /* NBA research opens on the player board: book line, fair chance and history. Team scoring stays under trends. */
    if (state.league === 'NBA') return route.mode === 'milestones'
      ? researchHead('milestones') + await (await ensurePlayer()).basketballMilestones({ ...route, league: 'NBA' })
      : route.mode === 'trends' ? researchHead('trends') + await (await ensureGames()).nbaTrends()
        : researchHead('players') + await (await ensurePlayer()).basketballPlayers({ ...route, mode: 'players', league: 'NBA' });
    if (state.league === 'CBB' && route.mode === 'milestones') return researchHead(route.mode, route.edges) + await (await ensurePlayer()).basketballMilestones({ ...route, league: 'CBB' });
    if (state.league === 'CBB' && route.mode === 'players') return researchHead(route.mode, route.edges) + await (await ensurePlayer()).basketballPlayers({ ...route, league: 'CBB' });
    if (state.league === 'CBB' && route.mode === 'lines') return researchHead(route.mode, route.edges) + await (await ensureGames()).cbbToday({ embedded: true });
    const today = await get('app/today.json');
    indexGames(today);
    const top = researchHead(route.mode, route.edges);
    if (NOT_YET(state.league)) return top + notYet();
    const nbaCount = (today.games || []).filter(g => g.league === 'NBA' && C.dayOf(g.kickoff) === etDay()).length;
    const researchStart = !route.edges && state.league === 'ALL' && (!route.mode || route.mode === 'lines') ? `<section class="research-start" aria-labelledby="research-start-h"><h2 id="research-start-h">Start with what you need</h2><div class="research-paths">
      <a href="#research/players?view=search&sport=NFL"><b>Find a player</b><span>Game logs, recent averages and splits.</span></a>
      <a href="#research/lines?type=props&sport=NFL"><b>NFL prop board</b><span>Book line, Kook’n projection, price and edge in one place.</span></a>
      <a href="#research/players?sport=NBA"><b>NBA player lines${nbaCount ? ` · ${nbaCount} games` : ''}</b><span>Tonight’s player lines, fair chances and recent hit rates.</span></a>
    </div></section>` : '';
    const filtering = state.q ? `<p class="small" style="margin:0 0 10px">Filtering for <b>${esc(state.q)}</b> · <button type="button" class="linkish" data-clear-q>Clear</button></p>` : '';
    if (route.mode === 'trends') return top + filtering + await researchTrends(route);
    if (route.mode === 'players') return top + await researchPlayers(route);
    if (route.mode === 'news') return top + await researchNews();
    const lines = await lineData();
    if (!lines) return top + researchStart + (route.edges ? marketToolbar : '') + await basketballEdges() + empty('Football lines did not load', '<button type="button" class="btn small" data-retry>Try again</button>', 'clock');
    const now = Date.now();
    const b = state.board;
    let rows = (lines.lines || []).filter(r => !r.roleSuspect && !r.priceSuspect).map(r => lineVM(r, now)).filter(vm => onBoard(vm, now) && inLeague(vm));
    const gameIndex = new Map((today.games || []).map(g => [g.id, g]));
    C.labelBoardPicks(rows, today.picks || [], now, officialKey, bookLabel);
    rows.forEach(vm => {
      const g = gameIndex.get(vm.gameId);
      vm.matchup = g ? `${g.away.abbr} at ${g.home.abbr}` : null;
      vm.teams = g ? [g.away.name, g.home.name, g.away.abbr, g.home.abbr] : [];
    });
    if (b.type === 'props') rows = rows.filter(vm => vm.isProp);
    if (b.type === 'games') rows = rows.filter(vm => !vm.isProp);
    if (state.q) rows = rows.filter(vm => C.researchMatches(state.q, vm.title, vm.player, vm.market, vm.league, vm.matchup, ...vm.teams));
    /* Current prices only, as on Today; the count says how many older quotes are left out. */
    const current = rows.filter(vm => vm.age.kind === 'fresh' || vm.age.kind === 'aging');
    const older = collapse(rows).length - collapse(current).length;
    const isValue = vm => hasValue(vm) || vm.official;
    const nAll = collapse(current).length, nValue = collapse(current.filter(isValue)).length;
    const spreadRows = collapse(current.filter(vm => !vm.isProp && /spread/i.test(vm.market))).sort(SORTS.edge);
    const spreadPass = spreadRows.filter(hasValue).length;
    const modeledSpreads = spreadRows.filter(vm => isNum(vm.chance) && isNum(vm.edge));
    const spreadResearch = spreadRows.length && b.show === 'value' ? `<details class="more-box"><summary>Spread comparisons · ${spreadRows.length} current · ${spreadPass} pass the price check</summary><p class="small muted">Spreads are evaluated too. This research filter requires at least a 2-percentage-point advantage over what the price needs, after adjustment for past model accuracy. A projected winner is not automatically a good spread bet. These are comparisons, not extra Best Bets.</p>${modeledSpreads.length ? `<div class="board">${modeledSpreads.slice(0,3).map(vm => boardRow(vm)).join('')}</div>` : '<p class="small">No current spread has both a fresh price and a model estimate to compare.</p>'}${modeledSpreads.length < spreadRows.length ? `<p class="small muted">${spreadRows.length-modeledSpreads.length} current spread prices have no model estimate; they remain under Every current line.</p>` : ''}<button type="button" class="linkish" data-set="show:all">See every current line, including spreads →</button></details>` : '';
    rows = collapse(b.show === 'value' ? current.filter(isValue) : current).sort(SORTS[b.sort] || SORTS.edge);
    const shown = rows.slice(0, b.limit);
    /* By kickoff, rows sit under their game. */
    const grouped = b.sort === 'kickoff' ? shown.map((vm, i) => `${i === 0 || shown[i - 1].gameId !== vm.gameId ? `<div class="board-group">${vm.matchup ? `${esc(vm.matchup)} · ` : ''}${esc(whenShort(vm.kickoff))}</div>` : ''}${boardRow(vm)}`).join('') : shown.map(vm => boardRow(vm)).join('');
    /* Player lines the book has posted without a price we captured: research only, listed apart, never ranked. */
    const unpriced = b.show === 'value' || b.type === 'games' ? [] : (lines.lines || []).filter(r => !r.roleSuspect && !r.priceSuspect && r.state === 'unpriced' && (r.athleteId || r.player) && isNum(Number(r.line)) && r.line !== null && Date.parse(r.kickoff) > now && inLeague(r)
      && (!state.q || C.researchMatches(state.q, r.title, r.player, r.market, r.league)));
    const list = shown.length ? `<div class="board"><div class="board-head"><span>Line</span><span>Best price</span><span>Our chance vs needed</span><span>Chance gap</span><span>Our price</span></div>${grouped}</div>
      ${rows.length > shown.length ? `<p style="margin-top:12px"><button type="button" class="btn" data-more-rows>Show ${Math.min(40, rows.length - shown.length)} more</button></p>` : ''}`
      : empty('No lines match', b.show === 'value' ? 'Nothing passes our price check right now. Tap "Every current line" to see every current price.' : 'Try another sport or clear the search.', 'research');
    const footballFilters = `<div class="toolbar">${seg('show', [['value', `Clears our bar · ${nValue}`], ['all', `Every current line · ${nAll}`]], b.show)}
      <label class="sr" for="sort">Sort football lines</label><select id="sort" class="select" data-select="sort"><option value="edge"${b.sort === 'edge' ? ' selected' : ''}>Sort: biggest chance gap</option><option value="chance"${b.sort === 'chance' ? ' selected' : ''}>Sort: most likely</option><option value="kickoff"${b.sort === 'kickoff' ? ' selected' : ''}>Sort: kickoff</option></select></div>`;
    return `${top}${researchStart}${marketToolbar}
      ${await basketballEdges()}
      ${basketballEdgeView ? '<h2>Football</h2>' : ''}${['NFL', 'CFB'].filter(l => state.league === 'ALL' || state.league === l).map(l => modelRecord(l, { today }, { byTime: false })).join('')}${footballFilters}
      <p class="small muted" style="margin-bottom:10px">${shown.length} of ${rows.length} lines${older ? ` · ${older} older prices hidden` : ''} · ${shareLink('lines', route)}</p>
      ${spreadResearch}${list}
      ${b.show === 'value' && rows.length < 5 && nAll > rows.length ? `<p class="small" style="margin-top:10px"><button type="button" class="linkish" data-set="show:all">See all ${nAll} current lines →</button></p>` : ''}
      ${unpriced.length ? `<details class="more-box" data-box="unpriced" style="margin-top:12px"><summary>Player lines with no price yet · ${unpriced.length}</summary><div class="receipts">${unpriced.slice(0, 60).map(r => `<div class="receipt" style="grid-template-columns:minmax(0,1fr) auto"><div><b>${r.athleteId ? `<a class="plain-link" href="#player/${esc(r.league)}/${esc(r.athleteId)}?stat=${esc(C.marketKey(r) || '')}">${esc(niceTitle(r.title))}</a>` : esc(niceTitle(r.title))}</b><span>${esc(marketLabel(r))} · ${esc(whenShort(r.kickoff))}${isNum((r.grade || {}).projection) ? ` · our middle estimate ${esc(C.fixed(r.grade.projection))}` : ''}</span></div><span class="small muted">No price yet</span></div>`).join('')}</div><p class="small muted" style="margin-top:8px">The book lists these lines, but we have not seen a price, so we cannot compare our chance with what the price needs.</p></details>` : ''}
      `;
  };

  /* Bars against the line. Every game in the selection is drawn (the strip scrolls sideways on a phone), negative
     values hang below a zero rule, and "at least" milestones count a tie as a hit, the same way their trend counts. */
  const historyChart = (values, labels, line, direction, opts = {}) => {
    const nums = values.filter(isNum);
    if (!nums.length) return '<p class="small muted">No recorded games yet.</p>';
    const hasLine = isNum(line);
    const geo = C.chartGeometry(values, hasLine ? line : null);
    const atLeast = String(direction || '').toLowerCase() === 'at-least';
    const dir = String(direction || 'over').toLowerCase() === 'under' ? 'under' : 'over';
    const titles = opts.titles || [];
    let hit = 0, miss = 0, tie = 0;
    const cols = values.map((v, i) => {
      const res = hasLine ? C.thresholdResult(v, line, dir, atLeast) : 'unknown';
      if (res === 'hit') hit += 1; else if (res === 'miss') miss += 1; else if (res === 'push') tie += 1;
      const bar = geo.bars[i];
      const title = titles[i] ? ` title="${esc(titles[i])}"` : '';
      if (!bar) return `<div class="col"${title}><div class="bar unknown" style="top:${(geo.zero - 1.5).toFixed(1)}%;height:1.5%"></div></div>`;
      const neg = bar.value < 0;
      return `<div class="col"${title}><div class="bar ${res}${neg ? ' neg' : ''}" style="top:${bar.top.toFixed(1)}%;height:${Math.max(1.5, bar.height).toFixed(1)}%"><span>${esc(opts.format ? opts.format(v) : C.fixed(v, Number.isInteger(v) ? 0 : 1))}</span></div></div>`;
    }).join('');
    const zero = geo.low < 0 ? `<div class="zero" style="top:${geo.zero.toFixed(1)}%"></div>` : '';
    const lineEl = geo.line != null ? `<div class="line" style="top:${geo.line.toFixed(1)}%"><span>${esc(line)}</span></div>` : '';
    const word = atLeast ? `at least ${line}` : `${dir} ${line}`;
    const cap = hasLine ? `${hit} of ${hit + miss + tie} ${word}${tie ? ` · ${tie} tied` : ''}. History, not a probability.` : 'No line recorded, so bars are not colored.';
    return `<div class="chart-wrap${geo.low < 0 ? ' has-neg' : ''}"><div class="chart" role="img" aria-label="${esc(cap)}">${zero}${lineEl}${cols}</div>
      <div class="chart-x">${labels.map(l => `<span>${esc(l)}</span>`).join('')}</div></div><p class="chart-cap">${esc(cap)}${hasLine && opts.legend !== false ? ' Green cleared it, red missed, gray tied or not recorded.' : ''}</p>`;
  };
  /* A defense's rank for this player's position and stat, in words, with a tone word so color is never the only cue. */
  /* A defense that allows more is good news for the player, except for stats that hurt him. */
  const BAD_FOR_PLAYER = new Set(['int', 'sacks', 'fumLost']);
  const toneFor = (rank, of, stat) => { const t = C.rankTone(rank, of); return BAD_FOR_PLAYER.has(stat) ? (t === 'soft' ? 'tough' : t === 'tough' ? 'soft' : t) : t; };
  /* College ranks count FBS defenses only, the same set as the Defenses table. */
  const defenseRows = (teams, league) => { const rows = ((teams || {}).defense || {}).rows || {};
    return league === 'CFB' ? Object.fromEntries(Object.entries(rows).filter(([id]) => (((teams || {}).teams || {})[id] || {}).fbs)) : rows; };
  const defGames = (rows, id, group, stat) => rows[id]?.coverage?.[group]?.[stat] ?? rows[id]?.g ?? 0;
  const defenseWords = (teams, oppId, pos, stat, league = null, dir = null) => {
    const group = C.POS_GROUP[pos], rowsL = teams && teams.defense ? defenseRows(teams, league) : null;
    const r = group && rowsL ? C.rankOf(rowsL, oppId, group, stat) : null;
    if (!r) return null;
    const tone = toneFor(r.rank, r.of, stat), v = defenseVerdict(C.rankTone(r.rank, r.of), dir, defGames(rowsL, oppId, group, stat));
    const name = ((teams.teams || {})[oppId] || {}).abbr || 'Opponent';
    return { tone, cls: v === 'supports' ? 'green' : v === 'opposes' ? 'red' : 'muted', text: `${name} allows ${C.fixed(r.value)} ${(STAT_WORD[stat] || C.LABEL[stat] || stat).toLowerCase()} a game to ${group}s · ${r.rank} of ${r.of}${league === 'CFB' ? ' FBS defenses' : ''} (1 allows the least)${tone === 'soft' ? ' · soft matchup' : tone === 'tough' ? ' · tough matchup' : ''}${v === 'supports' ? ` · supports the ${dir}` : v === 'opposes' ? ` · works against the ${dir}` : ''}` };
  };
  /* The player's own stored games this season against a line, plus the opponent's defense. For a game already
     played, only games before it count, so the picture is what was known at kickoff. */
  const propHistory = async (league, athlete, stat, line, dir, gameId, before = null, projection = null, held = false) => {
    const [index, teams, today] = await Promise.all([get(`app/players/${league}.json`), teamDirectory(league), get('app/today.json')]);
    const shard = await get(`app/players/${league}/${C.shardOf(athlete, index.shards)}.json`);
    const data = (shard.players || {})[athlete];
    const g = (today.games || []).find(x => x.id === gameId);
    if (!data || !stat) return `<p class="small muted">No stored game history for this line yet. <a href="#player/${esc(league)}/${esc(athlete)}">Open the player page</a>.</p>`;
    const read = r => C.observedStat(r, shard.keys, stat);
    const season = (g && g.season) || index.season;
    const rows = C.playerHistory(data.rows, season, 'current', 'all', before);
    if (!rows.length) return `<p class="small muted">No games stored this season${before ? ' before this game' : ''}. <a href="#player/${esc(league)}/${esc(athlete)}">Open the player page</a> for earlier seasons.</p>`;
    const abbr = id => (((teams || {}).teams || {})[id] || {}).abbr || id;
    const last = rows.slice(-10);
    const side = String(dir).toLowerCase() === 'under' ? 'under' : 'over';
    const h10 = C.hits(last.map(read), line), hs = C.hits(rows.map(read), line);
    const teamId = String((index.players || []).find(p => String(p[0]) === String(athlete))?.[3] || '');
    const opp = g ? (String(g.home.id) === teamId ? g.away : g.home) : null;
    /* No hindsight: once the game has kicked off, today's defense table already includes it. */
    const dw = opp && !before && !held && (!g || Date.parse(g.kickoff) > Date.now()) ? defenseWords(teams, opp.id, data.pos, stat, league, side) : null;
    const avg = list => { const v = list.map(read).filter(isNum); return { text: v.length ? C.fixed(v.reduce((a, b) => a + b, 0) / v.length) : '–', n: v.length }; };
    const a10 = avg(last), aS = avg(rows);
    return `<p class="eyebrow" style="margin-bottom:4px">This season vs ${esc(line)}${before ? ' · before this game' : ''}</p>
      ${historyChart(last.map(read), last.map(r => `${String(r[1]).slice(5)}\n${r[7] === 0 ? '@' : ''}${abbr(r[6])}`), line, side, { titles: last.map(r => `${r[1]} ${r[7] === 0 ? 'at' : 'vs'} ${abbr(r[6])}`) })}
      <p class="small" style="margin-top:6px"><b>${h10[side]} of ${h10.n}</b> last ${h10.n} · <b>${hs[side]} of ${hs.n}</b> this season${hs.n < 5 ? ' · small sample' : ''} · average ${esc(a10.text)} last ${a10.n}, ${esc(aS.text)} this season</p>
      ${isNum(projection) ? `<p class="small muted" style="margin-top:2px">Our average for this game: ${esc(C.fixed(projection))}. We shrink it before showing a chance.</p>` : ''}
      ${dw ? `<p class="small ${dw.cls}" style="margin-top:4px">${esc(dw.text)}</p>` : ''}
      <p class="small" style="margin-top:6px"><a href="#player/${esc(league)}/${esc(athlete)}?stat=${esc(stat)}">Full player page →</a></p>`;
  };
  const loadRowDetail = async el => {
    const box = el.querySelector('[data-chart]');
    if (!box || box.dataset.loaded) return;
    box.dataset.loaded = '1';
    const gameId = el.dataset.game, athlete = el.dataset.athlete, stat = el.dataset.stat, line = Number(el.dataset.line), dir = el.dataset.dir;
    const league = String(gameId).split('-')[0];
    try {
      if (athlete && FOOTBALL.includes(league)) { box.innerHTML = await propHistory(league, athlete, stat, line, dir, gameId, null, el.dataset.proj === '' ? null : Number(el.dataset.proj)); return; }
      const today = await get('app/today.json');
      const g = (today.games || []).find(x => x.id === gameId);
      if (!g) { box.innerHTML = '<p class="small muted">No model read stored for this game.</p>'; return; }
      const gap = (g.marketRead || {}).ourGap || {};
      const isTotal = el.dataset.market === 'total';
      const read = isTotal ? gap.total : gap.margin;
      box.innerHTML = `<div class="vs"><span class="h"></span><span class="h">Ours</span><span class="h">Market</span>
        <span class="k">Spread</span><span class="num">${esc(C.modelSpread(g.home.abbr, g.away.abbr, (g.v2 || {}).margin))}</span><span class="num">${esc(favSpread(g.home.abbr, g.away.abbr, (g.market || {}).spread))}</span>
        <span class="k">Total</span><span class="num">${esc(C.fixed((g.v2 || {}).total))}</span><span class="num">${esc(C.fixed((g.market || {}).total))}</span></div>
        ${read && read.gapsThisLargeVsClose ? `<p class="chart-cap">In past-season backtests, gaps at least this large went ${esc(Number(read.gapsThisLargeVsClose[0]).toLocaleString('en-US'))}–${esc(Number(read.gapsThisLargeVsClose[1]).toLocaleString('en-US'))} against the closing line. Not a live record, and a gap is not a bet.</p>` : ''}`;
    } catch (e) { box.innerHTML = '<p class="small muted">History unavailable right now.</p>'; }
  };

  const TREND_STATS = [['all', 'All stats'], ['rec', 'Receptions'], ['recYds', 'Receiving yards'], ['rushYds', 'Rushing yards'], ['passYds', 'Passing yards'], ['car', 'Carries'], ['att', 'Pass attempts'], ['cmp', 'Completions']];
  const loadTrends = async (route, kind, dayFilter, period = 'full') => {
    const index = await get(period === '1Q' ? 'app/trends/quarter-index.json' : 'app/trends/index.json');
    const wanted = (index.files || []).filter(file =>
      (state.league === 'ALL' || file.league === state.league) &&
      (file.period || 'full') === period &&
      (kind === 'milestone' ? file.kind === 'milestone' : file.kind === 'priced') &&
      (route.game || dayFilter !== 'today' || file.date === etDay()));
    const payloads = await Promise.all(wanted.map(file => get(`app/trends/${file.file}`)));
    return payloads.reduce((all, payload) => ({ rows: all.rows.concat((payload.rows || []).map(row => ({
        ...((payload.contexts || {})[row.contextKey] || {}), ...row, historyKey: row.contextKey }))),
      histories: { ...all.histories, ...(payload.histories || {}) }, generatedAt: all.generatedAt }), { rows: [], histories: {}, generatedAt: index.generatedAt });
  };
  const researchTrends = async route => {
    const t = state.trends, quarter = t.period === '1Q', kind = quarter ? 'milestone' : t.kind;
    const hasToday = ((await get(quarter ? 'app/trends/quarter-index.json' : 'app/trends/index.json')).files || []).some(f => (f.period || 'full') === (t.period || 'full') && f.date === etDay() && (state.league === 'ALL' || f.league === state.league));
    const day = route.game || (t.day === 'today' && !hasToday) ? 'all' : t.day || 'all', fellBack = !route.game && t.day === 'today' && day === 'all';
    const data = await loadTrends(route, kind, day, t.period || 'full');
    const catalog = await lineData();
    const gameFilter = C.trendGameFilter(data.rows, route.game);
    const baseRows = C.bestTrendPrices((data.rows || []).map(r => r.team && !r.team.abbr && r.team.abbreviation ? { ...r, team: { ...r.team, abbr: r.team.abbreviation } } : r));
    const windowed = quarter ? baseRows.map(row => {
      const all = data.histories[row.historyKey] || [], size = t.window === 'last5' ? 5 : t.window === 'last10' ? 10 : null;
      const selected = size ? all.slice(-size) : all;
      const history = selected.filter(h => typeof h.value === 'number' && Number.isFinite(h.value));
      return { ...C.trendWindow([{ ...row, history }], 'season')[0], selectedGames: selected.length };
    }) : C.trendWindow(baseRows, t.window, data.histories);
    const pass = list => t.heavy ? list : list.filter(r => !heavyFavorite(r.odds));
    const forRate = rate => C.filterTrends(windowed, { min: 3, rate, league: state.league, stat: t.stat || 'all', kind, day, game: route.game || null, query: state.q });
    const heavyCount = forRate(t.rate).filter(r => heavyFavorite(r.odds)).length;
    const filtered = pass(forRate(t.rate));
    const rows = quarter && C.quarterMatchupOrder ? C.quarterMatchupOrder(filtered) : filtered;
    const limit = t.limit || 40;
    const shown = rows.slice(0, limit);
    const windowLabel = t.window === 'last5' ? 'last 5 this season' : t.window === 'last10' ? 'last 10 this season' : 'this season';
    const list = shown.length ? `<div class="grid two game-trend-grid">${shown.map(r => {
      const hist = r.history || [];
      const atLeast = r.kind === 'milestone' || r.direction === 'at-least';
      const dir = atLeast ? 'at-least' : r.direction === 'under' ? 'under' : 'over';
      const what = atLeast ? `${r.line}+ ${STAT_WORD[r.stat] || r.stat}` : `${r.direction === 'under' ? 'Under' : 'Over'} ${r.line} ${STAT_WORD[r.stat] || r.stat}`;
      const price = r.kind === 'milestone' ? '<span class="badge research">Stat milestone</span> <span class="small muted">No verified price</span>'
        : `<b>${esc(oddsText(r.odds))}</b> ${esc(bookLabel(r.book) || '')} <span class="small muted">· checked ${esc(ago(r.observedAt))}</span>`;
      const playerHref = `#player/${esc(r.league)}/${esc(r.athleteId)}?stat=${esc((quarter ? 'q1_' : '') + r.stat)}`;
      return `<div class="card"><div class="with-art" style="margin-bottom:4px">${headshot(r.league, r.athleteId, 'sm')}<p><a href="${playerHref}"><b>${esc(r.player || '')}</b></a> <span class="muted small">${esc(r.team?.abbr || r.team?.name || '')}</span>${heavyFavorite(r.odds) ? ' <span class="badge warn">Heavy favorite</span>' : ''}</p></div>
        <p style="font-weight:600">${esc((quarter ? '1Q · ' : '') + what)}</p>
        <p class="small" style="margin:2px 0">${price}</p>
        ${r.qbNews ? `<p class=caution>QB news: ${esc(r.qbNews)}</p>` : ''}
        ${r.kind !== 'milestone' ? `<p class="small">${esc(researchPrice(priceMatch(r, catalog?.lines) || {}))}</p>` : ''}
        <p class="small muted">${esc(trendText(r))} · ${esc(windowLabel)}${quarter ? ` · ${r.games} of ${r.selectedGames || r.games} selected games available` : ''}${r.games < 5 ? ' · small sample' : ''}${r.injuryStatus ? ` · Injury report: ${esc(r.injuryStatus)}` : ''}</p>
        ${quarter && r.quarterRoleCaution ? '<p class="small caution">The current workload estimate or quarterback context conflicts with this history; verify the role before building a ticket.</p>' : ''}
        ${quarter && r.quarterDefense ? `<p class="small muted">${!r.quarterRoleCaution && r.games >= 5 && r.quarterDefense.supports ? '<b>Matchup support · </b>' : ''}${esc(r.quarterDefense.opponent)} allows ${esc(r.quarterDefense.average)} 1Q ${esc(STAT_WORD[r.stat] || r.stat)} to ${esc(r.quarterDefense.position)}s per game · ${r.quarterDefense.games} games${r.quarterDefense.rank ? ` · #${r.quarterDefense.rank} of ${r.quarterDefense.of} (1 allows fewest)` : ' · ranking unavailable'}. Unadjusted season history.</p>` : ''}
        ${opponentTrendText(r) ? `<p class="small ${r.opponentAdjustment?.against ? 'red' : 'muted'}">${esc(opponentTrendText(r))}</p>` : ''}
        ${historyChart(hist.map(h => Number(h.value)), hist.map(h => String(h.date || '').slice(5)), r.line, dir, { legend: false, titles: hist.map(h => String(h.date || '')) })}
        <p class="small"><a href="#game/${esc(r.gameId)}">${esc(r.matchup || 'Game')} · ${esc(whenShort(r.kickoff))} →</a></p></div>`;
    }).join('')}</div>${rows.length > shown.length ? `<p style="margin-top:12px"><button type="button" class="btn" data-more-trends>Show ${Math.min(40, rows.length - shown.length)} more</button></p>` : ''}`
      : empty('No trends match', 'Try a lower hit rate, another history window or stat, or clear the search. Old and missing prices stay hidden.', 'research');
    const W = { season: 'Season', last10: 'Last 10', last5: 'Last 5' }, K = { main: 'Main lines', alternate: 'Alternates', milestone: 'Milestones' };
    const method = quarter ? 'Opponent-supported trends first. Defense is season 1Q by position. Player windows do not change it. Missing stats stay out; hit rate alone is not value.' : 'Even a 4-of-4 run at −900 needs to win more than 90% of the time to profit.';
    return `${seg('trendPeriod', [['full', 'Full game'], ['1Q', '1Q']], t.period || 'full')}${quarter ? '<p class="small muted">Historical 1Q milestones · no verified odds or projections.</p>' : ''}<div class="toolbar"><div class="chip-scroll">${seg('trendRate', ['70', '80', '90', '100'].map(r => [r, `${r}${r === '100' ? '%' : '%+'} · ${pass(forRate(r)).length}`]), t.rate)}</div></div>
      ${filtersFold('trends', [quarter ? '1Q' : 'Full game', gameFilter.label, W[t.window], quarter ? 'Milestones' : K[t.kind], (TREND_STATS.find(([k]) => k === (t.stat || 'all')) || [, 'All stats'])[1], day === 'today' ? 'Today' : '', t.heavy ? '' : 'No heavy favorites'].filter(Boolean).join(' · '),
        `${gameFilter.html}${seg('trendWindow', Object.entries(W), t.window)}${quarter ? '' : seg('trendKind', Object.entries(K), t.kind)}<label class="sr" for="tstat">Stat</label><select id="tstat" class="select" data-select="trendStat">${TREND_STATS.map(([k, l]) => `<option value="${k}"${(t.stat || 'all') === k ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select>
        ${route.game || !hasToday ? '' : seg('trendDay', [['all', 'All upcoming'], ['today', 'Today']], day)}
        ${heavyCount || !t.heavy ? `<button type="button" class="chip" data-flag-trend="heavy" aria-pressed="${!t.heavy}">Hide heavy favorites${heavyCount ? ` (${heavyCount})` : ''}</button>` : ''}`)}
      <div class="toolbar"><div class="grow"><label class="sr" for="tq">Search</label><input id="tq" class="search" type="search" placeholder="Player, team or market" value="${esc(state.q)}" data-input="q" autocomplete="off" maxlength="160"></div></div>
      <p class="small muted trend-summary">${shown.length} of ${rows.length} trend${rows.length === 1 ? '' : 's'} · updated ${esc(ago(data.generatedAt))}${quarter ? ' · check your book for available 1Q lines.' : ' · verify prices.'}${fellBack ? ' No games today, so every upcoming game is shown.' : ''}${route.game ? ' <a href="#research/trends">Show all games →</a>' : ''} ${shareLink('trends', route)}</p>
      <details class="plain-fold trend-method"><summary>How this is ranked</summary><p class="small muted">${esc(method)} Green cleared the line, red missed, gray tied or not recorded.</p></details>${list}`;
  };

  /* Player matchup charts, search and defense by position. */
  const CHART_STATS = [['recYds', 'Rec yds'], ['rec', 'Receptions'], ['targets', 'Targets'], ['rushYds', 'Rush yds'], ['car', 'Carries'],
    ['passYds', 'Pass yds'], ['cmp', 'Completions'], ['att', 'Pass att'], ['passTD', 'Pass TD'], ['rushTD', 'Rush TD'], ['recTD', 'Rec TD'], ['recLong', 'Long rec'], ['rushLong', 'Long rush'], ['kPts', 'Kick pts']];
  const chartHas = (pl, key) => Object.prototype.hasOwnProperty.call(pl.projection || {}, key) || Object.prototype.hasOwnProperty.call(pl.lines || {}, key) || (pl.underReview || []).includes(key)
    || (pl.rows || []).some(r => Object.prototype.hasOwnProperty.call(r.stats || {}, key));
  const matchupCharts = async league => {
    const [data, catalog, teams] = await Promise.all([maybe(`app/player-charts/${league}.json`), lineData(league), teamDirectory(league)]);
    if (!data) return empty('Matchup charts unavailable', 'The chart data did not load. Search players or open Defenses instead. <button type="button" class="btn small" data-retry>Try again</button>', 'research');
    const p = state.players;
    const games = (data.games || []).slice().sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff)));
    if (!games.length) return empty('No upcoming games', 'Matchup charts return when the next slate is posted.', 'research');
    const nextDay = games[0].day;
    const days = [...new Set(games.map(g => g.day))];
    /* A chosen game that has started (or a stale saved choice) falls back to the next slate, and says so. */
    let note = '';
    if (!['next', 'all'].includes(p.game) && !p.game.startsWith('day:') && !games.some(g => g.id === p.game)) { p.game = 'next'; note = 'That game has started, so this shows the next slate.'; }
    if (p.game.startsWith('day:') && !days.includes(p.game.slice(4))) { p.game = 'next'; note = 'That date has passed, so this shows the next slate.'; }
    const chosen = p.game === 'next' ? games.filter(g => g.day === nextDay) : p.game === 'all' ? games : p.game.startsWith('day:') ? games.filter(g => g.day === p.game.slice(4)) : games.filter(g => g.id === p.game);
    const pos = p.chartPos;
    const inPos = pl => pos === 'all' || pl.pos === pos || (pos === 'RB' && pl.pos === 'FB');
    const ids = new Set(chosen.map(g => g.id));
    const gameById = new Map(games.map(g => [g.id, g]));
    const query = p.q.trim().toLowerCase();
    const nameMatch = pl => {
      if (!query) return true;
      const game = gameById.get(pl.gameId) || {};
      const team = game[pl.side] || {};
      return [pl.name, pl.pos, team.name, team.abbreviation].some(value => String(value || '').toLowerCase().includes(query));
    };
    const pool = (data.players || []).filter(pl => ids.has(pl.gameId) && inPos(pl) && nameMatch(pl));
    const stats = CHART_STATS.filter(([k]) => pool.some(pl => chartHas(pl, k)));
    const DEF_STAT = { QB: 'passYds', RB: 'rushYds', WR: 'recYds', TE: 'recYds', PK: 'kPts' };
    const natural = pos === 'all' || (C.POSITION_STATS[pos === 'PK' ? 'PK' : pos] || []).includes(p.chartStat);
    const key = natural && stats.some(([k]) => k === p.chartStat) ? p.chartStat : ((stats.find(([k]) => k === DEF_STAT[pos]) || stats[0] || [p.chartStat])[0]);
    const hasLine = pl => isNum(((pl.lines || {})[key] || {}).line), anyLine = pool.some(pl => chartHas(pl, key) && hasLine(pl));
    const avg = values => values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
    const rate = (values, line, dir, size = null) => {
      const sample = (size ? values.slice(-size) : values).filter(isNum);
      if (line == null || !sample.length) return { hits: null, games: sample.length, pct: null, avg: avg(sample) };
      const hits = sample.filter(value => C.thresholdResult(value, line, dir) === 'hit').length;
      return { hits, games: sample.length, pct: Math.round(100 * hits / sample.length), avg: avg(sample) };
    };
    const rateCell = (window, line, label) => {
      if (line == null) return `<span class="prop-rate neutral"><small>${esc(label)} avg</small><b>${window.avg == null ? '–' : esc(C.statValue(window.avg, key))}</b><em>${window.games} game${window.games === 1 ? '' : 's'}</em></span>`;
      const tone = window.pct == null ? 'neutral' : window.pct >= 70 ? 'hot' : window.pct <= 40 ? 'cold' : 'neutral';
      return `<span class="prop-rate ${tone}"><small>${esc(label)}</small><b>${window.pct == null ? '–' : `${window.pct}%`}</b><em>${window.hits == null ? `${window.games} games` : `${window.hits}/${window.games}`}</em>${window.pct == null ? '' : `<i class="prop-rate-bar" style="--rate:${esc(window.pct)}%" aria-hidden="true"></i>`}</span>`;
    };
    /* Players (owner, Nov 30: real, accurate data). The market leads: the book's line with both prices and its fair
       (no-vig) chance, then the player's own record at that number. Rows run by role (this season's average), never
       by our projection's gap: the book's line has been the better forecast. Our number is a reference in the fold. */
    const seasonAvg = pl => avg(C.chartHistory(pl.rows, key, { chartWindow: 'season' }).map(r => r.stats[key]).filter(isNum));
    const boardFor = g => {
      const list = (data.players || []).filter(pl => pl.gameId === g.id && chartHas(pl, key) && inPos(pl) && nameMatch(pl));
      list.sort((a, b) => (seasonAvg(b) ?? -1) - (seasonAvg(a) ?? -1) || String(a.name).localeCompare(String(b.name)));
      const top = anyLine ? list.filter(hasLine) : list, rest = anyLine ? list.filter(pl => !hasLine(pl)) : [];
      const row = pl => {
        const rows = C.chartHistory(pl.rows, key, { chartWindow: p.chartWindow });
        const allValues = C.chartHistory(pl.rows, key, { chartWindow: 'season' }).map(r => r.stats[key]).filter(isNum);
        const values = rows.map(r => r.stats[key]);
        const cur = (pl.lines || {})[key];
        const line = cur && isNum(cur.line) ? cur.line : null;
        const pair = cur && cur.pair && isNum(cur.pair.over) && isNum(cur.pair.under) ? cur.pair : null;
        /* With both prices the board reads the over, whichever side our model liked; one price reads as captured. */
        const dir = pair ? 'over' : cur && cur.direction === 'under' ? 'under' : 'over';
        const fair = pair ? breakEven(pair.over) / (breakEven(pair.over) + breakEven(pair.under)) : null;
        const status = C.quoteStatus(cur, g.kickoff);
        const review = (pl.underReview || []).includes(key), proj = review ? null : (pl.projection || {})[key];
        const matched = priceMatch({ gameId: g.id, athleteId: pl.id, stat: key, direction: dir, line, odds: cur?.odds, book: cur?.book }, catalog?.lines);
        const delta = isNum(proj) && line != null ? proj - line : null;
        const opponent = g[pl.side === 'away' ? 'home' : 'away'];
        const dvp = defenseWords(teams, String(opponent.id), pl.pos, key, league, dir);
        const l5 = rate(allValues, line, dir, 5), l10 = rate(allValues, line, dir, 10), season = rate(allValues, line, dir);
        const lineWords = line == null ? '–' : `${dir === 'under' ? 'U' : 'O'} ${C.statValue(line, key)}`;
        return `<details class="prop-explorer-row" data-box="prop:${esc(g.id)}:${esc(pl.id)}:${esc(key)}"><summary class="prop-explorer-main">
          <span class="prop-player">${headshot(league, pl.id, 'sm', null, pl.pos)}<span><b>${esc(pl.name)}</b><small>${esc((g[pl.side] || {}).abbreviation || '')} · ${esc(pl.pos || '')} · tap for chart</small></span></span>
          <span class="prop-number"><small>Book line</small><b>${esc(lineWords)}</b><em>${pair ? `O ${esc(oddsText(pair.over))} · U ${esc(oddsText(pair.under))} ` : cur && isNum(cur.odds) ? `${esc(oddsText(cur.odds))} ` : ''}${cur?.book ? esc(bookLabel(cur.book) || cur.book) : ''}</em></span>
          <span class="prop-number"><small>Fair chance</small><b>${fair == null ? '–' : esc(pctText(fair))}</b><em>${fair == null ? (line == null ? 'No line' : 'One price only') : 'Over, vig removed'}</em></span>
          ${rateCell(l5, line, 'L5')}${rateCell(l10, line, 'L10')}${rateCell(season, line, 'Season')}
          <span class="prop-matchup ${esc(dvp?.tone || 'neutral')}"><small>Vs defense</small><b>${dvp ? `${esc(opponent.abbreviation)} #${esc(C.rankOf(defenseRows(teams, league), String(opponent.id), C.POS_GROUP[pl.pos], key)?.rank || '–')}` : `${esc(opponent.abbreviation)} –`}</b><em>${dvp ? esc(dvp.tone === 'soft' ? 'Soft matchup' : dvp.tone === 'tough' ? 'Tough matchup' : 'Middle matchup') : 'Not ranked'}</em></span>
        </summary><div class="prop-explorer-detail"><div>${historyChart(values, rows.map(r => String(r.date).slice(5)), line, dir, { legend: false })}</div><div>
          <p><b>${esc(status.label)}</b>${cur && cur.observedAt ? ` · checked ${esc(ago(cur.observedAt))}` : ''}</p>
          ${fair == null ? '' : `<p class="small" style="margin-top:6px">The book’s two prices, with its margin taken out, put the over at ${esc(pctText(fair))} and the under at ${esc(pctText(1 - fair))}.</p>`}
          ${isNum(proj) ? `<p class="small muted" style="margin-top:6px">Our number: ${esc(C.statValue(proj, key))}${delta == null ? '' : ` (${delta > 0 ? '+' : ''}${esc(C.fixed(delta))} vs the line)`}. Reference only, not a pick: in our graded NFL props the book’s line has been closer than our number in every market.</p>` : ''}
          ${dvp ? `<p class="small ${esc(dvp.cls)}" style="margin-top:6px">${esc(dvp.text)}</p>` : ''}
          <p class="small" style="margin-top:6px">${esc(researchPrice(matched || {}))}</p>
          ${matched?.qbNews ? `<p class="caution">QB news: ${esc(matched.qbNews)}</p>` : ''}
          <p style="margin-top:10px"><a class="btn small" href="${esc(C.playerLineHref({ league, athleteId: pl.id, stat: key, line, direction: dir, book: cur?.book, gameId: g.id }))}">Full player chart →</a></p>
        </div></div></details>`;
      };
      if (!list.length) return '';
      const board = `<div class="prop-explorer"><div class="prop-explorer-head"><span>Player</span><span>Book line</span><span>Fair chance</span><span>L5</span><span>L10</span><span>Season</span><span>Vs defense</span></div>${top.map(row).join('')}</div>`;
      return `${board}${rest.length ? `<details class="plain-fold" data-box="nl:${esc(g.id)}:${esc(key)}"><summary>${rest.length} more players without a current line</summary><div class="prop-explorer">${rest.map(row).join('')}</div></details>` : ''}`;
    };
    const blocks = chosen.map(g => [g, boardFor(g)]).filter(([, h]) => h);
    const gameOptions = `<option value="next"${p.game === 'next' ? ' selected' : ''}>Next slate · ${esc(dayLabel(games[0].kickoff))}</option><option value="all"${p.game === 'all' ? ' selected' : ''}>All upcoming · ${games.length} games</option>${days.slice(1).map(d => { const g0 = games.find(g => g.day === d); return `<option value="day:${esc(d)}"${p.game === 'day:' + d ? ' selected' : ''}>${esc(dayLabel(g0.kickoff))}</option>`; }).join('')}${games.map(g => `<option value="${esc(g.id)}"${p.game === g.id ? ' selected' : ''}>${esc(g.away.abbreviation)} at ${esc(g.home.abbreviation)} · ${esc(whenShort(g.kickoff))}</option>`).join('')}`;
    return `<div class="toolbar prop-toolbar"><div class="grow"><label class="sr" for="cq">Find a player</label><input id="cq" class="search" type="search" placeholder="Find a player or team" value="${esc(p.q)}" data-input="pq" autocomplete="off" maxlength="160"></div>
        <label class="sr" for="cstat">Stat</label><select id="cstat" class="select" data-select="chartStat">${(stats.length ? stats : CHART_STATS).map(([k, l]) => `<option value="${k}"${k === key ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select>
        <label class="sr" for="cgame">Games</label><select id="cgame" class="select" data-select="chartGame">${gameOptions}</select>
</div>${filtersFold('players', `${pos === 'all' ? 'All positions' : pos === 'PK' ? 'K' : pos} · chart: ${{ last5: 'Last 5', last10: 'Last 10', season: 'Season' }[p.chartWindow]}`, seg('cpos', [['all', 'All'], ['QB', 'QB'], ['RB', 'RB'], ['WR', 'WR'], ['TE', 'TE'], ['PK', 'K']], pos) + seg('cwin', [['season', 'Season chart'], ['last10', 'Last 10 chart'], ['last5', 'Last 5 chart']], p.chartWindow))}
      ${note ? `<p class="small" style="margin-bottom:6px">${esc(note)}</p>` : ''}<p class="small muted prop-board-note">${anyLine ? 'Rows run by this season’s average. Fair chance is the book’s own price with its margin removed. L5/L10 use recorded games. ' : `No recorded lines for ${esc((CHART_STATS.find(([k]) => k === key) || [, key])[1])}; averages shown. `}Defense rank 1 allows the least. History ≠ probability. ${shareLink('players')}</p>
      ${blocks.length ? blocks.map(([g, h]) => `<section class="section" style="margin:14px 0"><div class="section-head"><h2>${esc(g.away.abbreviation)} at ${esc(g.home.abbreviation)}</h2><a class="more" href="#game/${esc(g.id)}">Game page →</a></div><p class="section-note">${esc(when(g.kickoff))}</p>${h}</section>`).join('') : empty('No players match', 'Try another name, team, stat or position.', 'research')}`;
  };

  const DEFENSE_STATS = { QB: ['passYds', 'passTD', 'att', 'cmp', 'int', 'sacks', 'rushYds'], RB: ['rushYds', 'car', 'rushTD', 'recYds', 'rec', 'targets'],
    WR: ['recYds', 'rec', 'targets', 'recTD'], TE: ['recYds', 'rec', 'targets', 'recTD'] };
  const researchPlayers = async route => {
    const p = state.players, league = state.league === 'ALL' ? p.league : state.league === 'CFB' ? 'CFB' : 'NFL';
    /* Real links, so Back, refresh and sharing work. Teams stays reachable from old links. */
    const intro = state.league === 'ALL' ? `<div class="toolbar">${seg('plg', [['NFL', 'NFL'], ['CFB', 'College']], league)}</div>` : '';
    if (p.sub === 'matchup') return `${intro}${await matchupCharts(league)}`;
    const [index, teams] = await Promise.all([get(`app/players/${league}.json`), teamDirectory(league)]);
    const teamOf = id => ((teams || {}).teams || {})[id] || {};
    if (p.sub === 'teams') {
      const list = Object.entries((teams || {}).teams || {}).filter(([, t]) => league === 'NFL' || t.fbs)
        .sort((a, b) => String(a[1].name || a[1].abbr).localeCompare(String(b[1].name || b[1].abbr)));
      return `${intro}${list.length ? `<div class="list-links cols">${list.map(([id, t]) => `<a href="#team/${league}/${esc(id)}"><span class="with-art">${teamMark({ ...t, id }, 'sm', league)}<b>${esc(t.name || t.abbr)}</b></span><small>${esc(t.abbr || '')} →</small></a>`).join('')}</div>` : empty('Teams unavailable', 'Try again later.', 'research')}`;
    }
    if (p.sub === 'defense') {
      if (!teams || !teams.defense) return empty('Defense table unavailable', 'Try again later.', 'research');
      const stats = DEFENSE_STATS[p.pos] || DEFENSE_STATS.WR;
      const key = stats.includes(p.stat) ? p.stat : stats[0];
      const def = teams.defense;
      const prior = def.prior || {};
      const scope = p.scope === 'prior' && !prior.rows ? 'season' : p.scope;
      let rows = scope === 'last5' ? def.last5 || {} : scope === 'prior' ? prior.rows : def.rows || {};
      if (league === 'CFB') rows = Object.fromEntries(Object.entries(rows).filter(([team]) => teamOf(team).fbs));
      const ranked = C.rankDefenses(rows, p.pos, key, 1);
      const ordered = p.order === 'soft' ? ranked.slice().reverse() : ranked;
      const max = Math.max(1, ...ranked.map(r => r.value));
      const season = scope === 'prior' ? prior.season : def.season;
      return `${intro}
        <div class="toolbar">${seg('pos', [['QB', 'QB'], ['RB', 'RB'], ['WR', 'WR'], ['TE', 'TE']], p.pos)}
          <label class="sr" for="dstat">Stat</label><select id="dstat" class="select" data-select="defStat">${stats.map(k => `<option value="${k}"${k === key ? ' selected' : ''}>${esc(C.LABEL[k] || k)}</option>`).join('')}</select>
          ${seg('dscope', [['season', String(def.season || 'Season')], ['last5', 'Last 5'], ...(prior.rows ? [['prior', String(prior.season)]] : [])], scope)}
          ${seg('dorder', [['soft', 'Most allowed'], ['tough', 'Least allowed']], p.order)}</div>
        ${ranked.length ? `<div class="table-wrap"><table class="t"><caption class="sr">${esc(p.pos)} ${esc(C.LABEL[key] || key)} allowed per game</caption><thead><tr><th>Defense</th><th class="n">Rank</th><th class="n">Games</th><th class="n">Per game</th></tr></thead><tbody>
          ${ordered.map(r => { const t = teamOf(r.team); const tone = toneFor(r.rank, ranked.length, key); return `<tr><td><span class="with-art">${teamMark({ ...t, id: r.team }, 'sm', league)}<a href="#team/${esc(league)}/${esc(r.team)}">${esc(t.short || t.name || t.abbr || r.team)}</a></span></td>
            <td class="n"><span class="rank ${tone}">${esc(r.rank)}/${ranked.length}</span></td><td class="n muted">${esc(r.games ?? '–')}</td><td class="n"><span class="barcell">${esc(C.fixed(r.value))}<i style="width:${Math.round(60 * r.value / max)}px"></i></span></td></tr>`; }).join('')}</tbody></table></div>`
          : empty('No games yet', 'Rankings appear once teams have played.', 'research')}
        <p class="small muted" style="margin-top:8px">${esc(p.pos)} ${esc((C.LABEL[key] || key).toLowerCase())} allowed per game · ${esc(season || '')} regular season${scope === 'last5' ? ", each team's last 5" : ''}. Rank 1 allows the least. Position groups add up every player at the position${league === 'CFB' ? '; FBS teams only, and college targets come from play-by-play' : ''}. Small early-season samples swing hard.</p>`;
    }
    let body;
    if (p.q) {
      const hits = (index.players || []).filter(row => C.researchMatches(p.q, row[1], row[4], row[2], teamOf(row[3]).abbr, teamOf(row[3]).name))
        .sort((a, b) => String(b[5] || '').localeCompare(String(a[5] || '')) || (b[6] || 0) - (a[6] || 0)).slice(0, 30);
      body = hits.length ? `<div class="list-links">${hits.map(row => `<a href="#player/${league}/${esc(row[0])}"><span class="with-art">${headshot(league, row[0], 'sm', teamOf(row[3]))}<span><b>${esc(row[1])}</b> <span class="muted small">${esc(row[2])} · ${esc(row[4] || teamOf(row[3]).abbr || '')}</span></span></span><small>${esc(row[6] || 0)} games · last ${esc(row[5] || '–')} →</small></a>`).join('')}</div>`
        : empty('No players found', 'Check the spelling, try a team, or switch sport at the top.', 'research');
    } else {
      const leaders = index.leaders || {};
      body = `<div class="grid two player-leaders">${[['recYds', 'Receiving yards'], ['rushYds', 'Rushing yards'], ['passYds', 'Passing yards'], ['rec', 'Receptions']].filter(([k]) => leaders[k]).map(([k, label]) =>
        `<div class="card"><p class="eyebrow" style="margin-bottom:6px">Season leaders · ${esc(label)}</p><table class="t"><tbody>${leaders[k].slice(0, 8).map((r, i) => `<tr><td class="n muted" style="width:28px">${i + 1}</td><td><span class="with-art">${headshot(league, r[0], 'sm')}<span><a href="#player/${league}/${esc(r[0])}?stat=${k}">${esc(r[1])}</a> <span class="muted small">${esc(r[2])}</span></span></span></td><td class="n">${esc(C.fixed(r[3], 0))}${r[4] != null ? `<br><span class="tiny muted">${esc(r[4])} g</span>` : ''}</td></tr>`).join('')}</tbody></table></div>`).join('')}</div>`;
    }
    return `<div class="toolbar"><div class="grow"><label class="sr" for="pq">Find a player</label><input id="pq" class="search" type="search" placeholder="Find a ${league === 'CFB' ? 'college' : 'NFL'} player or team" value="${esc(p.q)}" data-input="pq" autocomplete="off" maxlength="160"></div></div>${intro}${body}`;
  };

  const researchNews = async () => {
    const [data, today] = await Promise.all([maybe('app/research.json'), get('app/today.json')]);
    if (!data) return empty('News unavailable', 'The injury feed did not load. <button type="button" class="btn small" data-retry>Try again</button>', 'research');
    const league = state.league === 'CFB' ? 'CFB' : 'NFL';
    const changes = (data.changes || []).filter(c => state.league === 'ALL' || c.league === state.league)
      .slice().sort((a, b) => String(b.observedAt).localeCompare(String(a.observedAt))).slice(0, 30);
    const inj = (data.injuries || {})[league] || {};
    const teams = Object.entries(inj.teams || {}).sort((a, b) => String(a[1].name).localeCompare(String(b[1].name)));
    const notes = (data.notes || []).filter(n => state.league === 'ALL' || n.league === state.league);
    const gameName = id => { const g = (today.games || []).find(x => x.id === id); return g ? `${g.away.abbr} at ${g.home.abbr}` : id; };
    const text = item => typeof item === 'string' ? item : item.text || item.summary || '';
    return `${section('Status changes', changes.length ? `<div class="board">${changes.map(c => `<div class="row-main" style="grid-template-columns:minmax(0,2fr) minmax(0,1fr)"><div class="row-title"><b>${esc(c.name)}</b><span>${esc(c.league)}${(((data.injuries || {})[c.league] || {}).teams || {})[c.teamId] ? ` · ${esc(data.injuries[c.league].teams[c.teamId].name)}` : ''} · ${esc(ago(c.observedAt))}</span></div><div><span class="muted">${esc(c.from)}</span> → <b>${esc(c.to)}</b></div></div>`).join('')}</div>` : '<p class="muted">No recent changes.</p>', '', 'Newest first. Provider-listed injuries only. Not confirmed starters.')}
      ${league === 'CFB' ? section('College injuries', '<p class="muted small">College injury reports are limited in the feed. Verify with team reports before relying on a projection.</p>')
        : section('NFL injury report', teams.length ? `<div class="grid two">${teams.map(([, t]) => `<details class="more-box"><summary>${esc(t.name)} · ${t.players.length} listed</summary><div>${injuryList(t.players)}</div></details>`).join('')}</div>` : empty('Nobody listed', 'No recent injury updates.', 'research'), '', `${inj.checkedAt ? `Updated ${esc(ago(inj.checkedAt))}. ` : ''}Starters are first on ESPN’s depth chart. A missing name is not proof of health.`)}
      ${section('Notes', notes.length ? notes.map(n => `<div class="card" style="margin-bottom:10px"><p class="eyebrow">${esc(LEAGUE_NAME[n.league] || n.league)} · ${esc(when(n.publishedAt))}</p>
          ${(n.takeaways || []).length ? `<ul class="fa" style="margin-top:6px">${n.takeaways.map(t => `<li class="for">${esc(text(t))}</li>`).join('')}</ul>` : ''}
          ${(n.weeklyReview || []).length ? `<p class="eyebrow" style="margin-top:10px">Review</p><ul class="fa">${n.weeklyReview.map(t => `<li>${esc(text(t))}</li>`).join('')}</ul>` : ''}
          ${(n.watch || []).length ? `<p class="eyebrow" style="margin-top:10px">Watching</p><ul class="fa">${n.watch.map(w => `<li><b>${esc(w.title)}</b>${w.gameId ? ` (<a href="#game/${esc(w.gameId)}">${esc(gameName(w.gameId))}</a>)` : ''}: ${esc(w.why || '')}${w.needs ? ` <span class="muted">Needs: ${esc(Array.isArray(w.needs) ? w.needs.join('; ') : w.needs)}</span>` : ''}</li>`).join('')}</ul>` : ''}</div>`).join('')
        : '<p class="muted small">No notes right now.</p>')}`;
  };

  /* ---------- Games ---------- */
  const barColor = t => {
    const c = /^#[0-9a-f]{6}$/i.test((t || {}).color || '') ? t.color : null;
    if (c && luminance(c) < 0.012 && /^#[0-9a-f]{6}$/i.test(t.alt || '') && luminance(t.alt) < 0.8) return t.alt;
    return c;
  };
  /* The matchup card (owner, Dec 3): the score once it starts; before that the book's own board, spread, total and
     winner, for each team. My projected score lives on the game page, folded, because I don't pick plays off it. */
  const winShare = (away, home) => {
    const implied = o => isNum(o) && Math.abs(o) >= 100 ? (o > 0 ? 100 / (o + 100) : -o / (100 - o)) : null;
    const a = implied(away), h = implied(home);
    return a && h ? h / (a + h) : null;
  };
  const lineMove = (g, m) => {
    const by = isNum(m.spread) && isNum(m.spreadOpen) ? m.spread - m.spreadOpen : 0, total = isNum(m.total) && isNum(m.totalOpen) ? m.total - m.totalOpen : 0;
    const points = n => `${C.fixed(Math.abs(n), n % 1 ? 1 : 0)} point${Math.abs(n) === 1 ? '' : 's'}`;
    return [Math.abs(by) >= 1 ? `Opened ${minus(favSpread(g.home.abbr, g.away.abbr, m.spreadOpen))}, so the line has moved ${points(by)} toward ${['NFL', 'NBA'].includes(g.league) ? 'the ' : ''}${by > 0 ? g.away.name || g.away.abbr : g.home.name || g.home.abbr}.` : '',
      Math.abs(total) >= 1.5 ? `The total is ${total > 0 ? 'up' : 'down'} ${points(total)} from ${C.fixed(m.totalOpen, 1)}.` : ''].filter(Boolean).join(' ');
  };
  const matchupScore = (g, projection) => {
    if (!isNum(projection?.away) || !isNum(projection?.home)) return '<p class="small muted">Pregame projected score unavailable.</p>';
    const team = side => {
      const t = g[side];
      return `<div><dt>${teamMark(t, 'sm', g.league)}${esc(t.abbr || t.name)}</dt><dd>${Math.round(projection[side])}</dd></div>`;
    };
    return `<section class="pc-forecast"><h2>Pregame projected score</h2><dl>${team('away')}${team('home')}</dl></section>`;
  };
  const projCard = (g, opts = {}) => {
    const m = g.market || {}, final = Boolean(g.completed), live = !final && g.state === 'in' && !g.statusWord;
    const hasScore = (final || live) && g.away.score != null && g.home.score != null;
    const total = isNum(m.total) ? C.fixed(m.total, 1).replace(/\.0$/, '') : '';
    const lines = !hasScore && (isNum(m.spread) || Boolean(total) || isNum(m.homeML));
    const cell = (line, price) => `<span class="mk-c">${line ? `<b class="num">${esc(minus(line))}</b>${isNum(price) ? `<small class="num">${esc(odd(price))}</small>` : ''}` : isNum(price) ? `<b class="num">${esc(odd(price))}</b>` : '<i>–</i>'}</span>`;
    const spread = n => Math.abs(n) < .25 ? 'PK' : C.signed(n, 1).replace(/\.0$/, '');
    const row = side => {
      const t = g[side], home = side === 'home', other = g[home ? 'away' : 'home'];
      return `<span class="mk-team${final && hasScore && Number(t.score) < Number(other.score) ? ' is-down' : ''}">${teamMark(t, opts.big ? 'md' : 'sm', g.league)}<b class="mk-name">${esc(t.name || t.abbr)}</b><b class="mk-abbr">${esc(t.abbr || t.name)}</b></span>${hasScore ? `<b class="mk-score num">${esc(t.score)}</b>`
        : lines ? cell(isNum(m.spread) ? spread(home ? m.spread : -m.spread) : '', isNum(m.spread) ? (home ? m.spreadOdds : m.awaySpreadOdds) : null) + cell(total ? `${home ? 'U' : 'O'} ${total}` : '', total ? (home ? m.underOdds : m.overOdds) : null) + cell('', home ? m.homeML : m.awayML) : ''}`;
    };
    const share = opts.big && lines ? winShare(m.awayML, m.homeML) : null;
    let bar = '';
    if (share != null) {
      let colors = [barColor(g.away), barColor(g.home)];
      if (colors.some(c => !c) || colors[0] === colors[1]) colors = ['#A8A8B8', '#FFC62F'];
      const ink = c => luminance(c) > 0.179 ? '#0B0B10' : '#FFFFFF', h = Math.round(100 * share);
      bar = `<div class="pc-bar" role="img" aria-label="Win chance from the odds: ${esc(g.away.name)} ${100 - h}%, ${esc(g.home.name)} ${h}%"><span style="width:${100 - h}%;background:${esc(colors[0])};color:${ink(colors[0])}">${100 - h}%</span><span style="width:${h}%;background:${esc(colors[1])};color:${ink(colors[1])}">${h}%</span></div><div class="pc-bar-labels"><span>${esc(g.away.abbr)}</span><span>Win chance from the odds</span><span>${esc(g.home.abbr)}</span></div>`;
    }
    const move = opts.big && lines ? lineMove(g, m) : '', linked = opts.link !== false;
    const when = g.statusWord ? `${g.statusWord} · was ${whenShort(g.kickoff)}` : final ? `${/OT/.test(g.status || '') ? g.status : 'Final'} · ${whenShort(g.kickoff).split(',')[0]}` : live ? (g.status || 'Live') : whenShort(g.kickoff);
    return `<div class="proj${opts.big ? ' big' : ''}${live ? ' live' : ''}">${linked ? `<a class="proj-link" href="#game/${esc(g.id)}">` : '<div class="proj-link">'}
      ${opts.big && 'projection' in opts ? matchupScore(g, opts.projection) : ''}
      <div class="pc-meta"><span>${live ? '<span class="live-dot"></span>' : ''}${esc(when)} · ${esc(FOOTBALL.includes(g.league) || g.league === 'NBA' ? (g.league === 'CFB' ? 'College' : g.league) : 'College')}${g.neutral ? ' · neutral site' : ''}</span></div>
      <div class="mk${lines ? '' : hasScore ? ' has-score' : ' no-lines'}">${lines ? '<span></span><span class="mk-h">Spread</span><span class="mk-h">Total</span><span class="mk-h">Win</span>' : ''}${row('away')}${row('home')}</div>
      ${lines || hasScore ? '' : `<p class="small muted">${esc(opts.noLine || 'No book line yet.')}</p>`}${bar}${move ? `<p class="pc-move">${esc(move)}</p>` : ''}${linked ? '</a>' : '</div>'}${opts.extra || ''}</div>`;
  };

  /* My plays on one game, and any ticket with a leg in it. Football, NBA and college hoops pages share it. */
  const gamePlays = (g, rows) => {
    const ids = p => [...new Set([...(p.gameIds || []), p.gameId, ...(p.legs || []).map(leg => leg && leg.gameId)].filter(Boolean).map(String))];
    const here = rows.filter(p => p && ids(p).includes(String(g.id))), own = here.filter(p => ids(p).length === 1), tickets = here.filter(p => ids(p).length > 1 && !p.result);
    const also = tickets.map(p => { const vm = pickVM(p); return `<li><a href="${esc(vm.href)}">${esc(tierOf(p, vm))} · ${esc(odd(vm.odds))}${vm.book ? ` ${esc(vm.book)}` : ''} <span aria-hidden="true">›</span></a></li>`; }).join('');
    return `${own.length ? section(own.length === 1 ? 'My play in this game' : 'My plays in this game', playCards(own)) : ''}${also ? section(own.length ? 'Also on a ticket' : 'On my tickets', `<ul class="gp-also">${also}</ul>`) : ''}`;
  };
  /* Player props on a game page (owner, Dec 3): the book's number and both prices beside what he has actually done. */
  const propLine = x => {
    const v = (x.values || []).filter(isNum), over = v.filter(n => n > x.line).length;
    const price = [isNum(x.over) ? `O ${odd(x.over)}` : '', isNum(x.under) ? `U ${odd(x.under)}` : ''].filter(Boolean).join(' · ') || 'No price';
    return `<a class="pr-line${x.mine ? ' is-mine' : ''}" href="${esc(x.href)}"><span class="pr-m"><b class="num">${esc(x.line)}</b> ${esc(x.word)}</span><span class="pr-o num">${esc(price)}</span>
      <span class="pr-v" aria-label="Last ${Math.min(5, v.length)} games: ${esc(v.slice(-5).join(', ') || 'none')}">${v.slice(-5).map(n => `<i class="num${n > x.line ? ' hit' : ''}">${esc(n)}</i>`).join('')}</span><span class="pr-h">${v.length ? `Over in ${over} of ${v.length}` : 'No games yet'}</span>${x.mine ? `<span class="pr-mine">My play: ${esc(x.mine)}</span>` : ''}</a>`;
  };
  const propWho = (league, p, tag) => `<${tag}${tag === 'a' ? ` href="#player/${esc(league)}/${esc(p.id)}"` : ''} class="pr-who">${headshot(league, p.id, 'sm')}<span><b>${esc(p.name)}</b><small>${esc([p.pos, p.sub].filter(Boolean).join(' · '))}</small></span></${tag}>${p.status ? `<span class="badge warn">${esc(p.status)}</span>` : ''}`;
  const propBody = p => `${p.ticket ? `<a class="pr-mine" href="${esc(p.ticket.href)}">${esc(p.ticket.text)} ›</a>` : ''}${p.note ? `<p class="pr-note">${esc(p.note)}</p>` : ''}${p.lines.slice(0, 3).map(propLine).join('')}${p.lines.length > 3 ? `<details class="pr-more" data-box="pr:${esc(p.id)}"><summary>${p.lines.length - 3} more line${p.lines.length === 4 ? '' : 's'}</summary>${p.lines.slice(3).map(propLine).join('')}</details>` : ''}${(p.alts || []).length ? `<details class="pr-more" data-box="alt:${esc(p.id)}"><summary>Alternate lines · ${p.alts.length}</summary>${p.alts.map(propLine).join('')}</details>` : ''}`;
  const propPlayer = (league, p) => `<article class="pr"><div class="pr-top">${propWho(league, p, 'a')}</div>${propBody(p)}</article>`;
  /* Every player a book lists is on the page by name (owner, Dec 4): the top few open, the rest one tappable row each. */
  const propRow = (league, p) => `<details class="pr pr-fold" data-box="pr-who:${esc(p.id)}"><summary class="pr-top">${propWho(league, p, 'span')}<span class="pr-peek"><b class="num">${esc(p.lines[0].line)}</b> ${esc(p.lines[0].word)}</span></summary>${propBody(p)}<a class="pr-all" href="#player/${esc(league)}/${esc(p.id)}">All of his games ›</a></details>`;
  const propTeams = (league, teams, first = 4) => `<div class="pr-teams">${teams.filter(t => t.players.length).map(t => {
    const open = Math.max(first, t.players.filter(p => p.ours).length);
    return `<section class="pr-team"><h3>${teamMark(t.team, 'sm', league)} ${esc(t.team.name || t.team.abbr)}</h3>${t.players.map((p, i) => (i < open ? propPlayer : propRow)(league, p)).join('')}</section>`;
  }).join('')}</div>`;
  /* The players on my open tickets in this game, so their names come first and say which ticket they are on. */
  const ticketPlayers = (gameId, picks) => {
    const out = new Map();
    for (const p of picks) if (p && p.posted !== false && p.status !== 'withdrawn' && !p.result) for (const leg of p.legs || []) {
      if (String(leg.gameId) !== String(gameId) || !leg.athleteId || out.has(String(leg.athleteId))) continue;
      const vm = pickVM(p), label = String(leg.title || '').replace(leg.player || '', '').trim();
      out.set(String(leg.athleteId), { href: vm.href, text: `On my ${tierOf(p, vm)}${label ? `: ${label}` : ''}` });
    }
    return out;
  };

  /* One game on Today: the score once it starts; before that the time and the book's line. */
  const gameRow = ({ href, away, home, league, live, score, status, line, total }) => {
    const team = t => `<span class="today-game-team">${teamMark(t, 'sm', league)}<b>${esc(t.name || t.abbr)}</b></span>`;
    return `<a class="today-game-row${live ? ' is-live' : ''}" href="${esc(href)}"><span class="today-game-matchup">${team(away)}${team(home)}</span>
      <span class="today-game-read"><small>${live ? '<span class="live-dot"></span>' : ''}${esc(status)}</small>${score ? `<b class="num">${esc(score)}</b>` : `${line ? `<b class="num">${esc(minus(line))}</b>` : ''}${total ? `<span class="num">O/U ${esc(total)}</span>` : ''}`}</span><span class="today-game-arrow" aria-hidden="true">›</span></a>`;
  };
  const todayGameRow = g => {
    const market = g.market || {}, final = Boolean(g.completed), live = !final && g.state === 'in';
    const hasScore = (final || live) && g.away?.score != null && g.home?.score != null;
    return gameRow({ href: `#game/${g.id}`, away: g.away, home: g.home, league: g.league, live,
      status: final ? 'Final' : live ? (g.status || 'Live') : clock(g.kickoff), score: hasScore ? `${g.away.score}–${g.home.score}` : '',
      line: isNum(market.spread) ? favSpread(g.home.abbr, g.away.abbr, market.spread) : '', total: isNum(market.total) ? C.fixed(market.total, 1) : '' });
  };
  const clvWords = clv => !isNum(clv) ? '' : clv > 0 ? `line moved our way by ${C.fixed(clv, 1)}` : clv < 0 ? `line moved against us by ${C.fixed(Math.abs(clv), 1)}` : 'closed at our number';
  /* The market before tip (build: market_move): the last stored same-book price, with how early it was read. */
  const moveWords = m => {
    if (!m || !['toward', 'against', 'flat'].includes(m.moved) || !isNum(m.minutesBefore)) return '';
    const early = m.minutesBefore < 90 ? `${m.minutesBefore} min` : `${Math.round(m.minutesBefore / 60)} h`;
    return `${m.moved === 'toward' ? 'market moved our way' : m.moved === 'against' ? 'market moved against us' : 'market held'} before tip (${oddsText(m.odds)} at ${m.line}, read ${early} before)`;
  };
  /* `short` is Today's version: what happened, the price and the stake. Results keeps the market detail. */
  const receipt = (p, clvById, short = false) => {
    const vm = pickVM(p);
    const mark = p.cashout ? ['push', '–', 'Cashed out'] : p.result === 'win' ? ['hit', '✓', 'Hit'] : p.result === 'loss' ? ['miss', '✗', 'Miss'] : p.result === 'push' ? ['push', '–', 'Push'] : p.result === 'void' ? ['push', '–', 'Void'] : ['open', '•', 'Pending'];
    const u = C.unitsFor(p);
    const assumed = Boolean(p.priceAssumed || C.isUnpricedImport(p));
    const clv = clvById.get(p.id);
    const price = p.odds == null ? 'no price recorded' : assumed ? `${oddsText(p.odds)} assumed · no price recorded` : `${oddsText(p.odds)} ${bookLabel(p.book) || ''}`;
    const actual = p.resultDetail ? `${p.player || niceTitle(p.title || '').split(/\s+(?:OVER|UNDER)\s+/i)[0]} · ${p.resultDetail}` : p.actual != null ? String(typeof p.actual === 'object' ? Object.entries(p.actual).map(([k, v]) => `${k} ${v}`).join(', ') : p.actual).split(/[.;]\s/)[0] : '';
    const lane = p.community ? 'Personal fun ticket' : p.lane === 'gut_call' ? 'Full Send' : C.isParlay(p) ? funTicketLabel(p) : isChefPick(p) ? "Chef's Pick" : 'Best Bet';
    const hits = C.isParlay(p) && typeof p.actual === 'string' ? (p.actual.match(/\(win\)/g) || []).length : 0, legCount = (p.legs || []).length;
    const happened = p.resultDetail || (C.isParlay(p) ? (legCount ? `${hits || (p.result === 'win' ? legCount : 0)} of ${legCount} legs hit` : '') : actual);
    const meta = short ? [isChefPick(p) ? "Chef's Pick" : p.community ? 'My card' : '', happened, withdrawalNotice(p), p.cashout ? 'Cashed out' : '', price, `${C.stakeOf(p)}u`].filter(Boolean).join(' · ') : [lane, withdrawalNotice(p), p.cashout ? 'Cashed out · not a sportsbook push' : '', price + (p.community ? ' original quote' : ''), `${C.stakeOf(p)}u`, whenShort(p.kickoff || p.publishedAt), p.featured ? 'Pick of the Day' : '', clvWords(clv), moveWords(p.marketMove), actual ? `result ${actual}` : '', p.earlyExit ? `early-exit credit (counts −${C.stakeOf(p)}u in the headline)` : ''].filter(Boolean).join(' · ');
    const right = p.result ? (u == null ? '' : assumed ? `<span class="u muted" title="${esc(p.priceNote || 'No price was recorded, so this counts at an assumed −115.')}">(${esc(units(u))})</span>` : `<span class="u ${u > 0 ? 'green' : u < 0 ? 'red' : 'muted'}">${esc(units(u))}</span>`)
      : `<span class="u muted small">${p.gameFinal ? 'Final · grade pending' : 'Pending'}</span>`;
    return `<div class="receipt"><span class="r-mark ${mark[0]}" aria-hidden="true">${mark[1]}</span><div><b><span class="sr">${esc(mark[2])}: </span><a href="${esc(vm.href)}" class="plain-link">${esc(niceTitle(p.displayTitle || p.title))}</a></b><span>${esc(meta)}</span></div>${right}</div>`;
  };
  /* The Climb in dollars: stake to payout, the bank after a win, and the running total. */
  const climbRow = p => {
    const info = p.ladder || {};
    const mark = p.result === 'win' ? ['hit', '✓', 'Hit'] : p.result === 'loss' ? ['miss', '✗', 'Miss'] : p.result ? ['push', '–', 'Push'] : ['open', '•', 'Open'];
    const net = (p.ladderTotal || {}).net;
    const paid = p.result === 'win' ? money(info.payout) : p.result === 'loss' ? '$0' : money(info.stake);
    const bankWin = p.result === 'win' ? (isNum(Number(info.bankedAfter)) && isNum(Number(info.banked)) && info.bankedAfter != null ? Number(info.bankedAfter) - Number(info.banked) : Number(info.bankThisWin) || C.ladderSplit(info.payout).bank) : null;
    const bank = bankWin != null && !info.fullRollover ? ` · bank +${money(bankWin)}` : '';
    return `<div class="receipt"><span class="r-mark ${mark[0]}" aria-hidden="true">${mark[1]}</span><div><b><span class="sr">${esc(mark[2])}: </span><a class="plain-link" href="#pick/${esc(encodeURIComponent(p.id))}">Step ${esc(info.step || '?')}${info.run ? ` · climb #${esc(info.run)}` : ''}</a></b><span>${esc((p.legs || []).map(l => typeof l === 'string' ? l : l.title).filter(Boolean).map(niceTitle).join(' · ') || niceTitle(p.displayTitle || p.title || ''))}</span><span>${esc(oddsText(p.odds))} ${esc(bookLabel(p.book) || '')} · ${esc(whenShort(p.kickoff || p.publishedAt))}</span></div>
      <span class="u ${p.result === 'win' ? 'green' : p.result === 'loss' ? 'red' : 'muted'}">${esc(money(info.stake))} → ${esc(paid)}<br><span class="tiny muted">${esc(bank.replace(' · ', ''))}${isNum(net) ? `${bank ? ' · ' : ''}running ${net < 0 ? '−' : '+'}${money(Math.abs(net))}` : ''}</span></span></div>`;
  };
  const rate = r => r && r[0] + r[1] ? `${Math.round(100 * r[0] / (r[0] + r[1]))}%` : '–';

  /* My ticket: legs are re-checked against the current board every time, so a gone or moved price is never priced. */
  const ticketCatalog = async () => {
    const [football, nba] = await Promise.all([lineData('ALL'), maybe('app/nba-props.json')]);
    if (!football || (state.ticket.some(r => String(r.id).startsWith('nba-draft:')) && !Array.isArray(nba?.rows))) return null;
    const lines = [...football.lines, ...(C.nbaTicketLines && Array.isArray(nba?.rows) ? C.nbaTicketLines(nba.rows) : [])];
    const matchups = football.matchups || {};
    return { matchups, lines: lines.map(row => ({ ...row, matchup: matchups[row.gameId] || row.matchup })) };
  };
  const ticketRows = async () => {
    const data = await ticketCatalog();
    if (!data) { const rows = state.ticket.map(item => ({ ...item, unchecked: true })); rows.unchecked = true; return rows; }
    const current = new Map(((data.lines) || []).map(l => [l.id, l]));
    const now = Date.now();
    return state.ticket.map(item => {
      const row = current.get(item.id);
      if (!row) return { ...item, matchup: item.matchup || data.matchups?.[item.gameId], state: 'closed', missing: true };
      const changed = Number(row.odds) !== Number(item.odds) || Number(row.line) !== Number(item.line) || bookLabel(row.book) !== bookLabel(item.book);
      const closed = !C.eligible(row, now);
      return { ...row, changed: changed && !closed, closed, started: Date.parse(row.kickoff) <= now, previous: item };
    });
  };
  const ticketSummary = rows => {
    if (rows.unchecked) return `<p class="small muted">Couldn't re-check prices right now, so no total is shown. <button type="button" class="btn small" data-retry>Try again</button></p>`;
    const live = rows.filter(r => !r.changed && !r.missing && !r.closed);
    const nChanged = rows.filter(r => r.changed).length, nGone = rows.filter(r => r.missing || r.closed).length;
    const sum = C.summarizeTicket(live, Number(state.stake.amount) || 0, state.stake.mode, Number(state.stake.unit) || 0);
    const heldText = `${nChanged ? `${nChanged} leg${nChanged === 1 ? ' has' : 's have'} a changed price: accept or remove ${nChanged === 1 ? 'it' : 'them'}. ` : ''}${nGone ? `${nGone} leg${nGone === 1 ? ' is' : 's are'} gone, closed or started: remove ${nGone === 1 ? 'it' : 'them'}. ` : ''}`;
    if (!sum.available) return `<p class="small muted">${esc(heldText + sum.reason)}</p>`;
    const money = n => '$' + Number(n).toFixed(2);
    const u = state.stake.mode === 'units';
    return `<div class="kpis"><div class="kpi"><small>Illustrative price</small><b class="num">${esc(oddsText(sum.odds))}</b><span>${sum.decimal.toFixed(2)} decimal</span></div>
      <div class="kpi"><small>Profit</small><b class="num">${u ? `${sum.profit.toFixed(2)}u` : money(sum.profit)}</b><span>${u && sum.dollars ? money(sum.dollars.profit) : 'on your stake'}</span></div>
      <div class="kpi"><small>Return</small><b class="num">${u ? `${sum.total.toFixed(2)}u` : money(sum.total)}</b><span>${u && sum.dollars ? `${money(sum.dollars.total)} · ` : ''}stake included</span></div></div>
      <p class="small muted" style="margin-top:8px">${esc(heldText + sum.reason)}</p>`;
  };
  const arbFor = a => [a.first, a.second].every(v => Math.abs(Number(v)) >= 100) ? C.arbSplit(a.first, a.second, a.bankroll) : { valid: false, reason: 'Enter American odds like −110 or +150 for both sides.' };
  const arbSummary = r => {
    if (!r.valid) return `<div class="card on-felt" style="margin-top:14px"><p class="eyebrow">Waiting for prices</p><h3 style="margin-top:4px">Enter both sides</h3><p class="small muted" style="margin-top:4px">${esc(r.reason)}</p></div>`;
    const money = n => `${n < 0 ? '−' : ''}$${Math.abs(n).toFixed(2)}`;
    return `<div style="margin-top:14px"><p class="eyebrow ${r.arb ? 'green' : ''}">${r.arb ? 'Positive split' : 'No locked return'}</p><h3 style="margin-top:4px">${r.arb ? 'The math shows an arb' : 'These prices are not an arb'}</h3>
      <div class="kpis" style="margin-top:10px"><div class="kpi"><small>Side A stake</small><b class="num">${money(r.firstStake)}</b></div><div class="kpi"><small>Side B stake</small><b class="num">${money(r.secondStake)}</b></div><div class="kpi"><small>Lowest return</small><b class="num">${money(r.return)}</b></div><div class="kpi"><small>${r.arb ? 'Difference' : 'Shortfall'}</small><b class="num ${r.arb ? 'green' : 'red'}">${money(r.profit)}</b><span>${r.roi > 0 ? '+' : ''}${Number(r.roi).toFixed(2)}%</span></div></div>
      <p class="small" style="margin-top:8px">${r.arb ? `${money(r.profit)} remains if either side wins and both bets are accepted and settled as expected.` : `At these two prices, the required win rates add up to ${Number(r.implied).toFixed(2)}%. They must add up to less than 100% for a locked return.`}</p></div>`;
  };

  /* ---------- Lazy bundles ---------- */
  /* Record, More, player and Games pages are not part of the first paint. Each bundle is one fingerprinted file. */
  const MORE_VIEW_NAMES = ['record', 'climb', 'join', 'vegas', 'more', 'glossary', 'start', 'saved', 'ticket', 'arbs', 'lab',
    'schedule', 'status', 'feedback', 'bonuses', 'first-quarter'];
  const GAMES_VIEW_NAMES = ['games', 'game', 'team'];
  const MORE_ASSET = 'app-more.js?v=sha256-0da04cb9ae34';
  const PLAYER_ASSET = 'app-player.js?v=sha256-2291c750f534';
  const GAMES_ASSET = 'app-games.js?v=sha256-fb25e036e5d2';
  const FOOTBALL_GAME_ASSET = 'app-football-game.js?v=sha256-40b3979fb699';
  const KVB_ASSET = 'app-kvb.js?v=sha256-a4146b61db85';
  const RESEARCH_CSS = 'research.css?v=sha256-82df5fafa3e2';
  let researchCssLoading = null;
  const ensureResearchCss = () => researchCssLoading || (researchCssLoading = new Promise((ok, fail) => {
      const link = document.createElement('link'); link.rel = 'stylesheet'; link.href = RESEARCH_CSS; link.onload = ok;
      link.onerror = () => { researchCssLoading = null; link.remove(); fail(Error('Research styles unavailable')); }; document.head.appendChild(link);
    }));
  const modelRecord = (...args) => C.modelRecord(...args);
  const moreContext = (overrides = {}) => ({ C, P, L, state, esc, head, section, empty, seg, segLinks, FOOTBALL, LEAGUE_NAME,
    teamDirectory, maybe, get, indexGames, withLive, defenseRows, projCard, teamMark, headshot, when, whenShort,
    dayLabel, bookLabel, ago, niceTitle, allPicks, lineData, saved, oddsText, units, wl, rate, receipt, climbRow, cumulativeUnits, clvSummary, ticketRows, ticketSummary, arbFor, arbSummary, officialKey, isNum, inLeague, pickVM, meter,
    GAMES, HEADSHOT, MARK, STAT_UNITS, clock, gameRow, defGames, defenseVerdict, disc, filtersFold, hasValue, lineVM, logoImg, minus, nameSize, odd, onBoard, panelVars, pctOne, teamPanel, ticketWhen, toneFor, watchButton, HOUSE, rail, holdOf, heldWords, slip, etDay, opponentTrendText, modelRecord, ...overrides });
  const gamesContext = (overrides = {}) => moreContext({ setLeague, favoritePath, liveStamp, liveFor, LIVE, gapScore, STAT_WORD, favSpread, marketLabel, quoteAge, round1, fairAmerican,
    boardRow, researchPrice, pctText, currentUpset, upsetRow, heavyFavorite, trendText, opponentTrendText, historyChart, ticket, ticketButton, resultLine, luminance, gamePlays, propTeams, ticketPlayers, LIVE_WORD, setPlayExtras, injuryList, ...overrides });
  const BUNDLES = { more: { asset: MORE_ASSET, global: 'KRMore', context: moreContext, word: 'More pages' },
    player: { asset: PLAYER_ASSET, global: 'KRPlayer', context: moreContext, word: 'Player research' },
    games: { asset: GAMES_ASSET, global: 'KRGames', context: gamesContext, word: 'Games pages' },
    footballGame: { asset: FOOTBALL_GAME_ASSET, global: 'KRFootballGame', context: gamesContext, word: 'Football matchup' },
    kvb: { asset: KVB_ASSET, global: 'KRKvb', context: () => moreContext({ historyChart, pctText }), word: 'Kook vs. Book' } };
  const ensureBundle = key => {
    const b = BUNDLES[key];
    if (b.views) return Promise.resolve(b.views);
    if (b.loading) return b.loading;
    b.loading = new Promise((resolveViews, rejectViews) => {
      let script = null;
      /* A failed tag leaves <head>, so a retry adds one live script, not a second dead one. */
      const fail = error => {
        b.loading = null;
        if (script && script.remove) script.remove();
        rejectViews(error instanceof Error ? error : new Error(error && error.message ? error.message : `${b.word} did not load`));
      };
      const finish = () => {
        try {
          if (typeof window[b.global] !== 'function') throw new Error(`${b.word} did not load`);
          const views = window[b.global](b.context());
          if (!views || typeof views !== 'object') throw new Error(`${b.word} did not load`);
          b.views = views;
          resolveViews(views);
        } catch (error) {
          fail(error);
        }
      };
      if (typeof window[b.global] === 'function') { finish(); return; }
      script = document.createElement('script');
      script.src = b.asset; script.async = true;
      script.onload = finish;
      script.onerror = () => fail(new Error(`${b.word} did not load`));
      document.head.appendChild(script);
    });
    return b.loading;
  };
  const ensureMore = () => ensureBundle('more'), ensureGames = () => ensureBundle('games');
  const ensurePlayer = () => ensureBundle('player');
  MORE_VIEW_NAMES.forEach(name => { VIEWS[name] = async route => (await ensureMore())[name](route); });
  GAMES_VIEW_NAMES.forEach(name => { VIEWS[name] = async route => (await ensureGames())[name](route); });
  /* Games data does not wait for its bundle either. */
  VIEWS.games = async route => { if (route.tab !== 'live') get('app/today.json').catch(() => null); return (await ensureGames()).games(route); };
  const isFootballGame = id => id && !/^(NBA|CBB)-/.test(id);
  VIEWS.game = async route => {
    if (route.id) get(`app/games/${route.id}.json`).catch(() => null);
    if (!isFootballGame(route.id)) return (await ensureGames()).game(route);
    return (await ensureBundle('footballGame')).game(route);
  };
  VIEWS.player = async route => {
    if (route?.id) {
      const league = route.league;
      const context = FOOTBALL.includes(league)
        ? [teamDirectory(league), get('app/today.json'), lineData(league)] : [get(`app/${league.toLowerCase()}.json`)];
      [C.chartPlayer(get, league, route.id), ...context].forEach(request => request.catch(() => null));
    }
    return (await ensurePlayer()).player(route);
  };

  /* =====================================================================
     ROUTER AND EVENTS
     ===================================================================== */

  let lastHash = null;
  const chrome = route => {
    const active = TAB_OF[route.view] || 'today';
    const tabHref = key => key === 'players' ? propsHref(state.league) : `#${key}`;
    /* Text-only tabs (Kitchen Ticket): the same links in the phone tab bar and the desktop header. */
    const links = TABS.map(([key, label]) => `<a href="${tabHref(key)}" ${key === active ? 'aria-current="page"' : ''}>${esc(label)}</a>`).join('');
    $('#tabbar').innerHTML = links;
    $('#top-tabs').innerHTML = links;
    const sel = $('#league');
    const picker = PICKER_LEAGUES.slice();
    if (!picker.includes(state.league) && LEAGUE_NAME[state.league]) picker.push(state.league);
    if (sel.dataset.leagues !== picker.join()) { sel.dataset.leagues = picker.join();
      sel.innerHTML = picker.map(k => `<option value="${k}">${esc(LEAGUE_NAME[k])}</option>`).join(''); }
    sel.value = state.league;
    let bar = $('#ticket-bar');
    if (!bar) { bar = document.createElement('a'); bar.id = 'ticket-bar'; bar.className = 'ticket-bar'; bar.href = '#ticket'; document.body.appendChild(bar); }
    const show = state.ticket.length > 0 && route.view !== 'ticket';
    bar.hidden = !show;
    document.body.classList.toggle('has-ticket-bar', show);
    if (show) bar.innerHTML = `<span>My ticket · ${state.ticket.length} leg${state.ticket.length === 1 ? '' : 's'}</span><span>Open →</span>`;
  };
  /* Controls carried by an old shared link (#stats?stat=…&position=…, #trends?rate=…&kind=…). */
  const applyContext = route => {
    const c = route.ctx;
    if (route.mode === 'players') {
      if (c.chartStat) state.players.chartStat = c.chartStat;
      if (c.chartPos) state.players.chartPos = c.chartPos;
      if (c.chartWindow) state.players.chartWindow = c.chartWindow;
      if (c.chartDay) state.players.game = c.chartDay === 'all' || c.chartDay === 'next' ? c.chartDay : `day:${c.chartDay}`;
      state.players.q = c.researchQuery || '';
    } else if (route.mode === 'trends') {
      if (c.trendPeriod) state.trends.period = c.trendPeriod; if (c.trendStat) state.trends.stat = c.trendStat; if (c.trendWindow) state.trends.window = c.trendWindow;
      if (c.trendRate) state.trends.rate = c.trendRate; if (c.trendKind) state.trends.kind = c.trendKind; if (c.trendDay) state.trends.day = c.trendDay;
      if (c.researchQuery) state.q = c.researchQuery;
    }
  };
  /* A ticket's hit chart, loaded once, when it is first visible. */
  const loadPropBox = box => {
    if (box.dataset.loaded) return;
    box.dataset.loaded = '1';
    const d = box.dataset;
    box.innerHTML = '<p class="small muted">Loading history…</p>';
    propHistory(d.league, d.athlete, d.stat, Number(d.line), d.dir, d.game, d.before || null, null, d.held === '1').then(html => { box.innerHTML = html; }).catch(() => { box.innerHTML = '<p class="small muted">History unavailable right now.</p>'; });
  };
  /* While someone types in a search box, its own node stays on the page and only what is around it changes.
     Swapping the box out mid-word dropped letters and shut the phone keyboard (owner, Dec 4). */
  const swapView = (view, html) => {
    const live = document.activeElement;
    const typing = live && live.dataset && live.dataset.input && live.id && view.contains(live);
    if (!typing) { view.innerHTML = html; return false; }
    const next = document.createElement('div');
    next.innerHTML = html;
    const twin = next.querySelector(`#${CSS.escape(live.id)}`);
    const path = (node, root) => { const out = []; for (let n = node; n && n !== root; n = n.parentNode) out.unshift(n); return out; };
    const kept = twin ? path(live, view) : [], fresh = twin ? path(twin, next) : [];
    if (!kept.length || kept.length !== fresh.length) {
      const typed = live.value, caret = live.selectionStart;
      view.innerHTML = html;
      const box = twin && view.querySelector(`#${CSS.escape(live.id)}`);
      if (box) { box.value = typed; box.focus({ preventScroll: true }); try { box.setSelectionRange(caret, caret); } catch (_) { /* number inputs */ } }
      return true;
    }
    kept.forEach((node, i) => {
      const around = [...node.parentNode.childNodes], nodes = [...fresh[i].parentNode.childNodes], at = nodes.indexOf(fresh[i]);
      around.forEach(n => { if (n !== node) n.remove(); });
      node.before(...nodes.slice(0, at));
      node.after(...nodes.slice(at + 1));
      if (node !== live) node.className = fresh[i].className;
    });
    return true;
  };
  /* A newer render always wins: a slow fetch from an older one never paints over it. */
  let renderToken = 0, rendering = false;
  /* Folds the reader opened or closed this visit. */
  const boxMemory = new Map();
  async function render(soft = false) {
    const token = ++renderToken;
    const savedY = (history.state || {}).scroll;
    rendering = true;
    let route = resolve(location.hash);
    if (['player', 'team'].includes(route.view)) setLeague(route.league);
    if (route.view === 'game' && /^(NFL|CFB|NBA|CBB)-/.test(route.id)) setLeague(route.id.split('-')[0]);
    if (route.legacy && route.league) setLeague(route.league);
    if (route.legacy && route.ctx) applyContext(route);
    const next = canonical(route);
    if (next && next !== location.hash) { try { history.replaceState(null, '', next); } catch (_) { /* rate limited */ } route = resolve(next); }
    if (['today', 'record'].includes(route.view) && location.hash !== appliedHash) { appliedHash = location.hash; setLeague(route.league || 'ALL'); }
    chrome(route);
    const view = $('#view');
    const focusKey = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.input : null;
    const caret = focusKey ? document.activeElement.selectionStart : null;
    /* Keep keyboard focus on the control that was used, and keep open dropdowns open, across a soft re-render. */
    const ae = document.activeElement;
    const focusSel = soft && ae && ae !== document.body && !focusKey ? (ae.id ? `#${CSS.escape(ae.id)}` : ['set', 'flagTrend', 'select', 'watch', 'watchPick', 'addLine', 'accept', 'removeLeg'].map(k => ae.dataset && ae.dataset[k] != null ? `[data-${k.replace(/[A-Z]/g, m => '-' + m.toLowerCase())}="${CSS.escape(ae.dataset[k])}"]` : null).find(Boolean)) : null;
    const openRows = [...document.querySelectorAll('details[open][data-row]')].map(d => d.dataset.row);
    /* A chart inside a closed fold can't have been scrolled, and measuring hundreds of them froze the page for a second. */
    const sideScroll = soft ? [...document.querySelectorAll('#view .chart-wrap, #view .table-wrap, #view .chip-scroll')].map(e => e.closest('details:not([open])') ? 0 : e.scrollLeft) : [];
    const boxes = soft ? new Map([...document.querySelectorAll('details[data-box]')].map(d => [d.dataset.box, d.open])) : new Map();
    const openBoxes = soft ? [...document.querySelectorAll('details[open]:not([data-row]):not([data-box]) > summary')].map(x => x.textContent.trim()) : [];
    /* A painted Today hero stays while Today loads; any other page gets the placeholder, never Today's hero. */
    const slow = soft ? null : setTimeout(() => { if (token === renderToken && !(route.view === 'today' && view.querySelector('.hero-first'))) view.innerHTML = LOADING; }, 150);
    let html;
    try {
      const style = ['research', 'player', 'games', 'game', 'team', 'pick'].includes(route.view) && ensureResearchCss();
      [html] = await Promise.all([(VIEWS[route.view] || VIEWS.today)(route), style]);
    } catch (e) {
      html = empty('Something did not load', `The data for this page is unavailable right now (${esc(e.message || e)}). <button type="button" class="btn small" data-retry>Try again</button>`, 'clock');
    }
    clearTimeout(slow);
    if (token !== renderToken) return;
    rendering = false;
    const navigated = location.hash !== lastHash;
    const typing = swapView(view, html);
    if ($('#league').value !== state.league) $('#league').value = state.league;
    if (navigated) countVisit(route.view);
    for (const id of openRows) { const d = document.querySelector(`details[data-row="${CSS.escape(id)}"]`); if (d) { d.open = true; loadRowDetail(d); } }
    for (const box of document.querySelectorAll('[data-prop-history]')) if (!box.closest('details:not([open])')) loadPropBox(box);
    if (focusKey && !typing) { const el = document.querySelector(`[data-input="${focusKey}"]`); if (el) { el.focus(); try { el.setSelectionRange(caret, caret); } catch (_) { /* number inputs */ } } }
    if (sideScroll.length) [...document.querySelectorAll('#view .chart-wrap, #view .table-wrap, #view .chip-scroll')].forEach((e, i) => { if (sideScroll[i]) e.scrollLeft = sideScroll[i]; });
    if (focusSel) { const el = document.querySelector(focusSel); if (el) { el.focus({ preventScroll: true }); if (el.closest('.chip-scroll')) el.scrollIntoView({ block: 'nearest', inline: 'nearest' }); } }
    for (const d of document.querySelectorAll('details[data-box]')) if (boxes.has(d.dataset.box)) d.open = boxes.get(d.dataset.box); else if (boxMemory.has(d.dataset.box)) d.open = boxMemory.get(d.dataset.box);
    if (openBoxes.length) for (const sum of document.querySelectorAll('details:not([data-row]):not([data-box]) > summary')) { if (openBoxes.includes(sum.textContent.trim())) sum.parentElement.open = true; }
    const h1 = view.querySelector('h1');
    document.title = `${h1 ? h1.textContent : 'Kook\'n'} · Kook'n`;
    if (navigated) { window.scrollTo(0, isNum(savedY) ? savedY : 0); if (h1) { h1.setAttribute('tabindex', '-1'); h1.focus({ preventScroll: true }); } }
    const target = navigated && route.anchor ? document.getElementById(route.anchor) : null;
    for (let fold = target && target.closest('details:not([open])'); fold; fold = target.closest('details:not([open])')) fold.open = true;
    if (target) { target.scrollIntoView({ block: 'start' }); target.setAttribute('tabindex', '-1'); target.focus({ preventScroll: true }); }
    lastHash = location.hash;
  }
  const toast = text => {
    const el = document.createElement('div'); el.className = 'toast'; el.setAttribute('role', 'status'); el.textContent = text;
    document.body.appendChild(el); setTimeout(() => el.remove(), 1800);
  };
  let inputTimer = null;
  const sportDestination = route => {
    if (route.view === 'games') return gamesPath(route.tab, state.league, route.day, route.review, route.book);
    if (route.view === 'game' || route.view === 'team') return '#games';
    if (route.view === 'player') return '#research/players';
    if (route.view === 'today') return state.league === 'ALL' ? '#today' : `#today?sport=${state.league}`;
    if (route.view === 'record') return `${route.tab === 'official' ? '#record' : '#record/' + route.tab}${state.league === 'ALL' ? '' : '?sport=' + state.league}`;
    if (route.view === 'research' && (route.league || route.game)) return `#research/${route.mode}`;
    if (route.view === 'vegas' && route.league) return '#vegas';
    return null;
  };
  /* Recheck quote ages without interrupting input. */
  const LIVE_VIEWS = new Set(['today', 'pick', 'games', 'game', 'team', 'research', 'record', 'climb', 'player', 'saved', 'ticket']);
  const refreshPage = () => {
    if (document.hidden) return;
    const route = resolve(location.hash);
    if (!LIVE_VIEWS.has(route.view) || (route.view === 'research' && !['lines', 'trends'].includes(route.mode))) return;
    const a = document.activeElement;
    if (a && a.matches && a.matches('input, select, textarea')) return;
    render(true);
  };
  const toggleWatch = item => {
    if (!item) return;
    const i = state.watchlist.findIndex(r => r.key === item.key);
    if (i >= 0) state.watchlist.splice(i, 1);
    else if (state.watchlist.length >= 100) { toast('100 saved · remove one first'); return; }
    else state.watchlist.unshift({ ...item, savedAt: new Date().toISOString() });
    saved.set('watchlist', state.watchlist.slice(0, 100));
    render(true);
  };
  const ticketLeg = row => ({ id: row.id, title: row.title, matchup: row.matchup, player: row.player || null, market: row.market || null, direction: row.direction || null, line: row.line,
    odds: row.odds, book: row.book, gameId: row.gameId, kickoff: row.kickoff, state: row.state, expiresAt: row.expiresAt, observedAt: row.observedAt });
  /* ---------- The ticker: today's posted plays, live, with what each still needs (box scores from ESPN). ---------- */
  const tick = { summaries: new Map(), html: '', start: 0, cooked: new Set(), busy: false };
  const tickSummary = async id => {
    const old = tick.summaries.get(id);
    if (old && (old.game?.state === 'post' || Date.now() - old.at < 45000)) return;
    const url = L.summaryUrl(id); if (!url) return;
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 6500);
    try {
      const r = await fetch(url, { cache: 'no-store', signal: ctl.signal });
      if (!r.ok) throw new Error('unavailable');
      const summary = await r.json();
      tick.summaries.set(id, { summary, game: L.gameOf(summary), at: Date.now() });
    } catch (_) { if (old) old.at = Date.now(); } finally { clearTimeout(timer); }
  };
  const tickerPicks = today => {
    const day = etDay(), ladder = C.theLadder(today.picks || []);
    const shown = p => p && p.status !== 'withdrawn' && !/santa/i.test(p.id || '') && !/^Pulled before posting:/.test(p.entryNote || '')
      && (p.community ? p.posted === true && (p.legs || []).some(l => l && l.title) : C.countsPublic(p));
    const rows = (today.picks || []).filter(p => shown(p) && C.dayOf(p.kickoff) === day);
    if (ladder.open && shown(ladder.open) && !rows.includes(ladder.open)) rows.push(ladder.open);
    return rows;
  };
  async function updateTicker() {
    const bar = document.getElementById('ticker');
    if (!bar || tick.busy || document.hidden) return;
    tick.busy = true;
    try {
      const [today, hero] = await Promise.all([get('app/today.json'), maybe('app/today-hero.json')]);
      const now = Date.now(), picks = tickerPicks(today || {});
      const starts = picks.flatMap(p => (p.legs || []).length ? p.legs.filter(l => l && l.gameId).map(l => [l.gameId, l.kickoff || p.kickoff]) : [[p.gameId, p.kickoff]]);
      const ids = new Set(starts.filter(([id, at]) => id && Date.parse(at) <= now + 600000).map(([id]) => String(id)));
      await Promise.all([...ids].map(tickSummary));
      const h = hero || {}, items = L.tickerItems(picks, { climb: h.climb, since: (h.since || {}).ALL, last: (h.last || {}).ALL }, tick.summaries);
      if (!items.length) { bar.hidden = true; return; }
      const fresh = items.filter(i => i.tone === 'win' && i.id && !tick.cooked.has(i.id));
      const first = !tick.html;
      fresh.forEach(i => tick.cooked.add(i.id));
      const part = x => `<span class="tk-part tk-${esc(x.tone)}${x.ahead ? ' tk-ahead' : x.behind ? ' tk-behind' : ''}">${esc(x.text)}</span>`;
      const one = items.map(i => `<a class="tk-item tk-${esc(i.tone)}" href="${i.id ? `#pick/${esc(encodeURIComponent(i.id))}` : '#record'}" tabindex="-1"><b class="tk-tag">${esc(i.tag)}</b>${esc(i.text)}${(i.parts || []).map(part).join('')}</a>`).join('<span class="tk-sep" aria-hidden="true"></span>');
      if (one === tick.html) return;
      tick.html = one;
      const track = bar.querySelector('.tk-track'), list = bar.querySelector('.tk-list');
      list.innerHTML = items.map(i => `<li>${esc([`${i.tag}:`, i.text, ...(i.parts || []).map(x => x.text)].join(' · '))}</li>`).join('');
      track.innerHTML = `<div class="tk-run">${one}<span class="tk-sep" aria-hidden="true"></span></div><div class="tk-run" aria-hidden="true">${one}<span class="tk-sep"></span></div>`;
      bar.hidden = false;
      const width = track.firstElementChild.scrollWidth, secs = Math.max(20, width / 55);
      if (!tick.start) tick.start = now;
      track.style.setProperty('--tk-secs', `${secs}s`);
      track.style.animationDelay = `-${((now - tick.start) / 1000) % secs}s`;
      if (fresh.length && !first) { bar.classList.remove('tk-sizzle'); void bar.offsetWidth; bar.classList.add('tk-sizzle'); }
    } catch (_) { /* the ticker is extra: a failed refresh keeps what is showing */ } finally { tick.busy = false; }
  }
  function mountTicker() {
    const top = document.querySelector('.top');
    if (!top || document.getElementById('ticker')) return;
    const bar = document.createElement('section');
    bar.id = 'ticker'; bar.className = 'ticker'; bar.hidden = true; bar.setAttribute('aria-label', 'Live: our plays right now');
    bar.innerHTML = `<button class="tk-label" type="button" aria-pressed="false" title="Pause or play the ticker"><span class="tk-pulse" aria-hidden="true"></span>On the pass</button><div class="tk-window"><div class="tk-track"></div></div><ul class="sr tk-list"></ul>`;
    bar.querySelector('.tk-label').addEventListener('click', e => { const on = bar.classList.toggle('tk-paused'); e.currentTarget.setAttribute('aria-pressed', String(on)); });
    top.insertAdjacentElement('afterend', bar);
    updateTicker();
    setInterval(updateTicker, 30000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) updateTicker(); });
  }

  function boot() {
    document.addEventListener('error', event => {
      const img = event.target;
      if (img instanceof HTMLImageElement && img.closest('.tm, .ava')) { const box = img.parentElement; img.remove(); box.classList.remove('has-logo'); box.classList.add('no-img'); }
      /* A missing ESPN cutout: the ticket or player hero shows the team's logo disc instead (SPEC 5.3), no breakout. */
      if (img instanceof HTMLImageElement && img.closest('.kt-ph')) { const order = img.closest('.kt-order'); if (order) order.classList.add('no-photo'); }
      if (img instanceof HTMLImageElement && img.closest('.kt-face, .kt-disc, .kt-logo')) img.remove();
    }, true);
    window.addEventListener('hashchange', () => { appliedHash = null; state.player.hash = null; render(); });
    const warm = event => {
      const a = event.target.closest && event.target.closest('a[href^="#game"], a[href^="#team/"]');
      if (!a) return;
      const route = resolve(a.hash);
      (route.view === 'game' && isFootballGame(route.id) ? ensureBundle('footballGame') : ensureGames()).catch(() => {});
    };
    ['pointerover', 'focusin', 'touchstart'].forEach(type => document.addEventListener(type, warm, { passive: true }));
    const skip = document.querySelector('.skip');
    if (skip) skip.addEventListener('click', e => { e.preventDefault(); const v = $('#view'); v.setAttribute('tabindex', '-1'); v.focus(); });
    /* Back and forward return to where you were: the scroll position rides on the history entry. */
    if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
    let scrollFrame = null;
    /* Saved after 200 ms of scroll idle, never while a page is still loading (its height is not final yet). */
    window.addEventListener('scroll', () => { clearTimeout(scrollFrame); scrollFrame = setTimeout(() => { if (rendering) return; try { history.replaceState({ ...(history.state || {}), scroll: window.scrollY }, '', location.href); } catch (_) { /* rate limited */ } }, 200); }, { passive: true });
    document.addEventListener('click', async event => {
      const t = event.target.closest('button, [data-set]');
      if (!t) return;
      const d = t.dataset;
      if (d.set) {
        if (t.tagName === 'A') return;
        const [key, value] = d.set.split(':');
        const SETTERS = {
          type: v => { state.board.type = v; state.board.limit = 40; saveBoard(); }, show: v => { state.board.show = v === 'all' ? 'all' : 'value'; state.board.limit = 40; saveBoard(); }, trendPeriod: v => { state.trends.period = v; }, trendRate: v => { state.trends.rate = v; }, trendWindow: v => { state.trends.window = v; }, trendKind: v => { state.trends.kind = v; }, trendDay: v => { state.trends.day = v; },
          pos: v => { state.players.pos = v; }, plg: v => { state.players.league = v === 'CFB' ? 'CFB' : 'NFL'; state.players.game = 'next'; state.players.q = ''; }, cpos: v => { state.players.chartPos = v; }, cwin: v => { state.players.chartWindow = v; },
          dstat: v => { state.players.stat = v; }, dscope: v => { state.players.scope = v; }, dorder: v => { state.players.order = v; },
          gnav: v => { const [k, x] = v.split('='); state.games.nav[k] = k === 'close' ? !state.games.nav.close : x; state.games.all = false; },
          rcal: v => { const [k, x] = v.split('='); state.record.cal[k] = k === 'day' && state.record.cal.day === x ? null : x; if (k !== 'day') state.record.cal.day = null; },
          gsort: v => { state.games.sort = v; state.games.all = false; }, gday: v => { state.games.day = v; }, gup: v => { state.games.upDay = v; state.games.all = false; }, gstatus: v => { state.games.status = v; },
          pstat: v => { if (state.player.stat !== v) state.player.line = ''; state.player.stat = v; }, pwin: v => { state.player.window = v; }, pseason: v => { state.player.season = v; }, pdir: v => { state.player.direction = v === 'under' ? 'under' : 'over'; }, stakeMode: v => { state.stake.mode = v; saved.set('stake', state.stake); },
        };
        if (SETTERS[key]) SETTERS[key](value);
        if (['trendPeriod', 'trendRate', 'trendWindow', 'trendKind', 'trendDay', 'cpos', 'cwin'].includes(key)) { state.trends.limit = 40; savePrefs(); }
        render(true); return;
      }
      if (d.flagTrend) { state.trends.heavy = !state.trends.heavy; state.trends.limit = 40; render(true); return; }
      if ('moreRows' in d) { state.board.limit += 40; render(true); return; }
      if ('moreTrends' in d) { state.trends.limit = (state.trends.limit || 40) + 40; render(true); return; }
      if ('allGames' in d) { state.games.all = true; render(true); return; }
      if ('clearQ' in d) { state.q = ''; render(true); return; }
      if ('retry' in d) { cache.clear(); missing.clear(); todayExtras = null; todayExtrasAt = 0; if (liveCache.rows) liveCache.rows.clear(); render(); return; }
      if (d.watch) { toggleWatch(watchCandidates.get(d.watch)); return; }
      if (d.watchPick) {
        const pick = (await allPicks()).find(p => p.id === d.watchPick);
        if (!pick) { toast('This play is not available to save'); return; }
        toggleWatch({ ...P.snapshot(pick), type: 'pick', key: 'pick:' + pick.id, pickId: pick.id, okey: officialKey(pick), title: niceTitle(pick.displayTitle || pick.title), href: pick.athleteId ? `#player/${pick.league}/${pick.athleteId}` : `#game/${pick.gameId}` });
        return;
      }
      if (d.unsave) { state.watchlist = state.watchlist.filter(r => r.key !== d.unsave); saved.set('watchlist', state.watchlist); render(true); return; }
      if (d.addLine) {
        const i = state.ticket.findIndex(r => r.id === d.addLine);
        if (i >= 0) { state.ticket.splice(i, 1); saved.set('ticket', state.ticket); toast('Removed from your ticket'); render(true); return; }
        const lines = await ticketCatalog();
        const row = ((lines || {}).lines || []).find(r => r.id === d.addLine);
        if (!row) { toast('This price is no longer on the board'); return; }
        state.ticket.push(ticketLeg(row)); saved.set('ticket', state.ticket); toast('Added to your ticket'); render(true);
        return;
      }
      if (d.accept) {
        const lines = await ticketCatalog();
        const row = ((lines || {}).lines || []).find(r => r.id === d.accept);
        const i = state.ticket.findIndex(r => r.id === d.accept);
        if (row && i >= 0) { state.ticket[i] = ticketLeg(row); saved.set('ticket', state.ticket); }
        render(true); return;
      }
      if (d.removeLeg != null) { state.ticket.splice(Number(d.removeLeg), 1); saved.set('ticket', state.ticket); render(true); return; }
      if ('clearTicket' in d) { state.ticket = []; saved.set('ticket', state.ticket); render(true); return; }
      if (d.copyBet != null || 'copyTicket' in d) {
        const text = d.copyBet ?? C.ticketText((await ticketRows()).map(r => ({ ...r, book: bookLabel(r.book) || r.book, title: `${r.title || r.player || 'Line'}${r.missing ? ' [gone]' : r.started ? ' [started]' : r.closed ? ' [closed]' : r.changed ? ' [price changed]' : r.unchecked ? ' [not re-checked]' : ''}` })));
        try { await navigator.clipboard.writeText(text); toast('Copied'); }
        catch (_) { window.prompt('Copy this selection:', text); }
        return;
      }
      if ('prepareFeedback' in d) {
        const area = ($('#fb-area') || {}).value || '', rating = ($('#fb-rating') || {}).value || '';
        const comment = (($('#fb') || {}).value || '').slice(0, 1200).trim();
        const usage = ($('#fb-usage') || {}).checked ? Object.entries(saved.get('usage', {}) || {}).map(([k, v]) => `${k} ${v}`).join(', ') : '';
        const text = [`Kook'n feedback`, `Area: ${area}`, `Experience: ${rating}`, comment ? `Comment: ${comment}` : '', usage ? `Page visits: ${usage}` : ''].filter(Boolean).join('\n');
        const out = $('#fb-out');
        if (out) out.innerHTML = `<label class="sr" for="fb-text">Your message</label><textarea id="fb-text" class="search" rows="6" readonly>${esc(text)}</textarea><div class="btn-row" style="margin-top:8px"><button type="button" class="btn primary" data-copy-feedback>Copy message</button><a class="btn" href="https://discord.gg/ZnjubjsBPM" target="_blank" rel="noopener">Open Discord ↗</a></div>`;
        return;
      }
      if ('copyFeedback' in d) {
        const text = ($('#fb-text') || {}).value || '';
        try { await navigator.clipboard.writeText(text); toast('Copied. Paste it in Discord.'); } catch (_) { const box = $('#fb-text'); if (box) { box.focus(); box.select(); } toast('Select the text and copy it'); }
      }
    });
    document.addEventListener('click', async event => {
      const link = event.target.closest('[data-copy-link]');
      if (!link) return;
      event.preventDefault();
      const url = new URL(link.getAttribute('href'), location.href).href;
      try { await navigator.clipboard.writeText(url); toast('Link copied'); } catch (_) { window.prompt('Copy this link:', url); }
    });
    document.addEventListener('toggle', event => {
      const el = event.target;
      if (el.matches && el.matches('details[data-box="today-more"]') && !rendering) boxMemory.set('today-more', el.open);
      if (!el.matches || !el.open) return;
      if (el.matches('details[data-row]')) loadRowDetail(el);
    }, true);
    document.addEventListener('input', event => {
      const el = event.target;
      if (el.dataset.input) {
        clearTimeout(inputTimer);
        const SET = { q: v => { state.q = v; state.board.limit = 40; state.trends.limit = 40; }, pq: v => { state.players.q = v; }, gq: v => { state.games.q = v; }, rq: v => { state.record.q = v; }, playerLine: v => { state.player.line = v; } };
        inputTimer = setTimeout(() => { (SET[el.dataset.input] || (() => {}))(el.value); render(true); }, 220);
      }
      /* The calculators update only their result box, so typing is never interrupted. */
      if (el.dataset.arb) {
        state.arb[el.dataset.arb] = el.value; saved.set('arb', state.arb);
        const box = $('#arb-summary'); if (box) box.innerHTML = arbSummary(arbFor(state.arb));
      }
      if (el.dataset.stake) {
        state.stake[el.dataset.stake] = Number(el.value); saved.set('stake', state.stake);
        ticketRows().then(rows => { const box = $('#ticket-summary'); if (box) box.innerHTML = ticketSummary(rows); });
      }
    });
    document.addEventListener('change', event => {
      const el = event.target;
      if (el.hasAttribute('data-favorite-date')) {
        const day = gameDate(el.value);
        const route = resolve(location.hash);
        if (day) location.hash = favoritePath(route.league || 'ALL', day, route.review, route.book);
        return;
      }
      if (el.id === 'league') {
        setLeague(el.value);
        const dest = sportDestination(resolve(location.hash));
        el.blur();
        if (dest && dest !== location.hash) location.hash = dest; else render(true);
        return;
      }
      const SELECTS = { gconf: v => { state.games.nav.conf = v; state.games.all = false; }, sort: v => { state.board.sort = v; state.board.limit = 40; saveBoard(); }, season: v => { state.record.season = v; }, phase: v => { state.record.phase = v; },
        chartStat: v => { state.players.chartStat = v; }, trendStat: v => { state.trends.stat = v; }, trendGame: v => { location.hash = researchShare('trends', v ? { game: v } : {}); }, chartGame: v => { state.players.game = v; }, playerSeason: v => { state.player.season = v; }, defStat: v => { state.players.stat = v; } };
      if (el.dataset.select && SELECTS[el.dataset.select]) { SELECTS[el.dataset.select](el.value); if (['chartStat', 'trendStat'].includes(el.dataset.select)) savePrefs(); render(true); }
    });
    setInterval(refreshPage, 60000);
    mountTicker();
    document.addEventListener('visibilitychange', () => { if (!document.hidden) refreshPage(); });
    render();
  }

  return { model, boot, moreContext, gamesContext, ensureMore, ensureGames, firstPaint, render, swapView, views: VIEWS };
});
