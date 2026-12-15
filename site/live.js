/* Free scoreboard transport. Successful observation time is never advanced by a failed request. */
(function (root) {
  'use strict';
  const dayOf = value => new Intl.DateTimeFormat('en-CA', {timeZone:'America/Indiana/Indianapolis',
    year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(value));
  function createCache({fetcher, now = Date.now, changed = () => {}, ttl = 45000} = {}) {
    const rows = new Map(), pending = new Map();
    return { rows, pending, read(key, url, normalize) {
      const prior = rows.get(key);
      if (pending.has(key) || (prior && now() - prior.checkedAt < ttl)) return prior || null;
      const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 6500);
      const work = (async () => {
        // Register pending before a custom fetcher can throw synchronously.
        await Promise.resolve();
        try {
          const response = await fetcher(url, {cache:'no-store',signal:controller.signal});
          if (!response.ok) throw new Error('unavailable');
          const data = await response.json();
          if (!Array.isArray(data.events)) throw new Error('missing games');
          const games = data.events.map(normalize).filter(Boolean);
          rows.set(key, {games,at:now(),checkedAt:now(),failed:false});
        } catch (_) {
          rows.set(key, {...prior, games:prior?.games || [],at:prior?.at || null,checkedAt:now(),failed:true});
        } finally { clearTimeout(timer); pending.delete(key); changed(); }
      })();
      pending.set(key, work);
      return prior || null;
    }};
  }
  const freshness = (value, now = Date.now()) => !value?.at ? 'unavailable'
    : value.failed || now - value.at > 120000 ? 'stale' : 'fresh';
  function pregameOdds(competition, status) {
    if(status !== 'scheduled') return null;
    const book = (competition.odds || []).find(o => o.provider?.name === 'DraftKings');
    if(!book) return null;
    const price = value => /^[-+]?[1-9]\d+$/.test(String(value)) && Math.abs(Number(value)) >= 100 ? Number(value) : null;
    const line = value => value != null && value !== '' && Number.isFinite(Number(value)) ? Number(value) : null;
    const rows = [];
    for(const side of ['away','home']) {
      const ml = price(book.moneyline?.[side]?.close?.odds);
      const spread = book.pointSpread?.[side]?.close;
      if(ml !== null) rows.push({side,market:'ML',price:ml});
      if(line(spread?.line) !== null && price(spread?.odds) !== null) rows.push({side,market:'Spread',line:line(spread.line),price:price(spread.odds)});
    }
    for(const side of ['over','under']) {
      const total = book.total?.[side]?.close;
      // ESPN prefixes total lines with o/u. The numeric field is parsed only after that exact prefix.
      const value = String(total?.line ?? '').replace(/^[ou]/i,'');
      if(line(value) !== null && price(total?.odds) !== null) rows.push({side,market:'Total',line:line(value),price:price(total.odds)});
    }
    return rows.length ? {book:'DraftKings',rows} : null;
  }
  function mergeGames(stored, snapshot, day) {
    const rows = new Map(stored.filter(g => g.date === day).map(g => [String(g.providerId),g]));
    for (const g of snapshot?.games || []) {
      if(dayOf(g.kickoff) !== day) continue;
      rows.set(g.providerId,{...rows.get(g.providerId),...g,date:day,
        scores:{home:g.teams.home.score,away:g.teams.away.score},updatedAt:new Date(snapshot.at).toISOString()});
    }
    return [...rows.values()].sort((a,b) => a.kickoff.localeCompare(b.kickoff));
  }
  /* ---------- The ticker: our posted plays, live, with what each still needs. Facts only, from the box score. ---------- */
  const SUMMARY = {NFL:'football/nfl',CFB:'football/college-football',NBA:'basketball/nba',CBB:'basketball/mens-college-basketball'};
  const summaryUrl = gameId => {
    const m = /^(NFL|CFB|NBA|CBB)-(\d+)$/.exec(String(gameId || ''));
    return m ? `https://site.web.api.espn.com/apis/site/v2/sports/${SUMMARY[m[1]]}/summary?event=${m[2]}` : '';
  };
  const FOOT = {rec:['receiving','receptions'],recYds:['receiving','receivingYards'],rushYds:['rushing','rushingYards'],
    car:['rushing','rushingAttempts'],passYds:['passing','passingYards'],cmp:['passing','completions/passingAttempts',0],
    att:['passing','completions/passingAttempts',1]};
  const HOOP = {pts:['points'],reb:['rebounds'],ast:['assists'],fg3m:['threePointFieldGoalsMade-threePointFieldGoalsAttempted',0],
    pra:['points','rebounds','assists'],pa:['points','assists'],pr:['points','rebounds'],ra:['rebounds','assists']};
  const WORD = {rec:['catch','catches'],recYds:['yard','yards'],rushYds:['yard','yards'],passYds:['yard','yards'],car:['carry','carries'],
    cmp:['completion','completions'],att:['attempt','attempts'],pts:['point','points'],reb:['rebound','rebounds'],ast:['assist','assists'],
    fg3m:['three','threes'],pra:['PRA','PRA'],pa:['pts + ast','pts + ast'],pr:['pts + reb','pts + reb'],ra:['reb + ast','reb + ast']};
  const cell = (raw, part) => { const n = Number(String(raw ?? '').split(/[-/]/)[part || 0]); return Number.isFinite(n) ? n : null; };
  /* A player's live number. ESPN leaves a football player out of a category until he records one, so a player
     already in the box (or a started game) reads as zero; a basketball player must be listed. */
  function boxStat(summary, league, athleteId, market) {
    const teams = summary?.boxscore?.players || [], id = String(athleteId || '');
    if (!id || !teams.length) return null;
    const groups = teams.flatMap(t => t.statistics || []);
    const row = name => { for (const g of groups) if (!name || g.name === name) { const a = (g.athletes || []).find(x => String(x.athlete?.id) === id); if (a) return {g,a}; } return null; };
    if (['NFL','CFB'].includes(league)) {
      const spec = FOOT[market]; if (!spec) return null;
      const hit = row(spec[0]);
      if (!hit) return 0;
      const at = (hit.g.keys || []).indexOf(spec[1]);
      return at < 0 ? null : cell(hit.a.stats?.[at], spec[2]);
    }
    const spec = HOOP[market], hit = spec && row(null);
    if (!hit || !(hit.a.stats || []).length) return null;
    const keys = hit.g.keys || [], parts = spec.length === 2 && typeof spec[1] === 'number' ? [[spec[0],spec[1]]] : spec.map(k => [k,0]);
    let total = 0;
    for (const [k, part] of parts) { const at = keys.indexOf(k), v = at < 0 ? null : cell(hit.a.stats[at], part); if (v === null) return null; total += v; }
    return total;
  }
  function gameOf(summary) {
    const comp = summary?.header?.competitions?.[0]; if (!comp) return null;
    const type = comp.status?.type || {}, side = {};
    for (const c of comp.competitors || []) side[c.homeAway] = {score: c.score === '' || c.score == null ? null : Number(c.score), id: String(c.team?.id || c.id || ''), abbr: c.team?.abbreviation || ''};
    return {state: type.completed ? 'post' : type.state || 'pre', detail: type.shortDetail || '', home: side.home || {}, away: side.away || {}};
  }
  const NOT_IN = {in:'in', post:'post'};
  const plural = (n, market) => `${n} ${(WORD[market] || ['',''])[n === 1 ? 0 : 1]}`.trim();
  const clockOf = g => g && g.state === 'in' ? ` · ${String(g.detail).replace(' - ', ' ')}` : '';
  const whenOf = kickoff => { const t = Date.parse(kickoff || ''); return Number.isFinite(t) ? new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',hour:'numeric',minute:'2-digit'}).format(new Date(t)) + ' ET' : ''; };
  const titleOf = p => String(p.displayTitle || p.title || '').replace(/\b(OVER|UNDER)\b/g, w => w.toLowerCase());
  const RESULT = {win:'win',loss:'loss',push:'push',void:'push'};
  /* One prop: graded result first, then the live box score, then the start time. Tags carry the state, never emoji. */
  const TAG = {win:'Cooked', loss:'Burnt', push:'Push', live:'Live', pre:'Up next'};
  const item = (tone, text, tag = TAG[tone]) => ({tone, tag, text});
  function propLine(p, game, value) {
    const title = titleOf(p), done = RESULT[p.result];
    if (done) return item(done, title);
    if (!game || !NOT_IN[game.state]) return item('pre', `${title} · ${whenOf(p.kickoff)}`);
    if (value === null || value === undefined) return item('live', `${title}${clockOf(game)}`);
    const over = p.direction === 'over', line = Number(p.line), fin = game.state === 'post';
    if (over && value > line) return item('win', `${title} · ${plural(value, p.market)}${fin ? ' final' : ''}`);
    if (!over && value > line) return item('loss', `${title} · ${plural(value, p.market)}`);
    if (fin) return item(over ? 'loss' : 'win', `${title} · ${plural(value, p.market)} final`);
    const need = Math.floor(line - value) + 1, room = Math.ceil(line - value) - 1;
    return item('live', over ? `${title} · ${value} of ${value + need}, ${need} to go${clockOf(game)}`
      : `${title} · ${value} so far, ${room > 0 ? `${room} to spare` : 'none to spare'}${clockOf(game)}`);
  }
  /* One team leg (moneyline, spread or total) from the live score. */
  function legLine(leg, game) {
    const title = String(leg.title || '');
    if (!game || !NOT_IN[game.state] || game.home.score === null || game.away.score === null) return item('pre', `${title} ${whenOf(leg.kickoff)}`.trim());
    const fin = game.state === 'post', line = Number(leg.line) || 0;
    let margin, words;
    if (leg.market === 'total') {
      const sum = game.home.score + game.away.score; margin = leg.direction === 'under' ? line - sum : sum - line; words = `${sum} total`;
    } else {
      const us = game[leg.direction] || {}, them = game[leg.direction === 'home' ? 'away' : 'home'] || {}, diff = us.score - them.score;
      margin = leg.market === 'spread' ? diff + line : diff;
      words = diff === 0 ? 'tied' : `${diff > 0 ? 'up' : 'down'} ${Math.abs(diff)}`;
      if (leg.market === 'spread' && !fin) words += margin > 0 ? `, covering by ${margin}` : margin < 0 ? `, ${-margin} short` : ', right on the number';
    }
    const tone = fin ? (margin > 0 ? 'win' : margin === 0 ? 'push' : 'loss') : 'live';
    return {...item(tone, `${title} · ${words}${fin ? ' final' : clockOf(game)}`), ahead: !fin && margin > 0, behind: !fin && margin < 0};
  }
  /* Build every ticker item. picks: today's posted plays; games: Map gameId -> {game, summary}. */
  function tickerItems(picks, extra = {}, games = new Map()) {
    const items = [], at = id => games.get(String(id)) || {};
    for (const p of picks) {
      if ((p.legs || []).length) {
        const legs = p.legs.filter(l => l && l.title);
        const lines = legs.map(l => RESULT[l.result] ? item(RESULT[l.result], l.title) : legLine(l, at(l.gameId).game));
        const name = p.parlayType === 'ladder' ? `Low & Slow${extra.climb && extra.climb.step ? ` cook ${extra.climb.step}` : ''}` : p.parlayStyle === 'daily-double' ? 'Daily Double' : p.community ? String(p.title || p.displayTitle || 'Ticket').split(' · ')[0] : `${legs.length}-leg parlay`;
        const price = Number(p.odds), odds = Number.isFinite(price) ? ` ${price > 0 ? '+' : ''}${price}` : '';
        const done = RESULT[p.result], hit = lines.filter(x => x.tone === 'win').length;
        const tone = done || (lines.some(x => x.tone === 'loss') ? 'loss' : lines.some(x => x.tone === 'live') ? 'live' : hit === lines.length && hit ? 'win' : 'pre');
        const text = done || lines.length === 1 ? `${name}${odds}` : `${name}${odds} · ${hit} of ${lines.length} in`;
        items.push({id:p.id, tone, tag: done === 'win' ? 'Cashed' : TAG[tone], text, parts: done ? [] : lines});
      } else if (p.athleteId) {
        const g = at(p.gameId);
        items.push({id:p.id, ...propLine(p, g.game, g.summary ? boxStat(g.summary, p.league, p.athleteId, p.market) : null)});
      }
    }
    const rank = {live:0, win:1, pre:2, push:3, loss:4};
    items.sort((a, b) => rank[a.tone] - rank[b.tone]);
    if (extra.climb && extra.climb.riding > 0 && !picks.some(p => p.parlayType === 'ladder' && !p.result)) items.push(item('note', `$${Number(extra.climb.riding).toFixed(2)} on the smoker, cook ${extra.climb.step} · $50 to $1,000 by Christmas`, 'Low & Slow'));
    const s = extra.since;
    if (s && (s.wins || s.losses)) items.push(item('note', `${s.wins}-${s.losses}${s.pushes ? `-${s.pushes}` : ''}${Number.isFinite(s.units) ? `, ${s.units >= 0 ? '+' : ''}${s.units.toFixed(1)}u` : ''} since Nov 29 · every play graded in public`, 'Record'));
    const last = extra.last && extra.last.straights;
    if (!picks.length && last && (last.wins || last.losses)) items.unshift(item('note', `${last.wins}-${last.losses} on straight plays`, 'Last card'));
    return items;
  }
  const api = {dayOf,createCache,freshness,mergeGames,pregameOdds,summaryUrl,boxStat,gameOf,propLine,legLine,tickerItems};
  if(typeof module !== 'undefined') module.exports=api; else root.KRLive=api;
})(typeof window !== 'undefined' ? window : globalThis);
