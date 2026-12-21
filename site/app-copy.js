(function () {
  'use strict';

  const STYLE = `<style>
    .pk-copy { flex: 1 1 130px; min-height: var(--tap); padding: 6px 14px; border: 2px solid var(--ticket-ink); border-radius: 10px; background: none; color: var(--ticket-ink); font: 700 15px/1.2 var(--font-body); cursor: pointer; }
    .pk-foot:has(.pk-copy) { gap: 8px 14px; padding: 10px 14px 12px; }
    .kt-lede > .btn { margin-top: 12px; }
    .pk-copy:hover { background: rgba(0, 0, 0, .06); }
  </style>`;

  window.KRCopy = function (ctx) {
    const { C, esc, odd, pickVM, betParts, gameOf, STAT_WORD, LIVE_WORD, niceTitle, isChefPick, etDay, pickHold, playCards, get, indexGames, setPlayExtras, lineData, allPicks } = ctx;
    /* One play as plain words, to paste in a group chat or look up at another book. */
    const playWords = pick => {
      const vm = pickVM(pick), price = `${odd(pick.odds)}${vm.book ? ` ${vm.book}` : ''}`;
      if (vm.kind === 'best') {
        const parts = betParts(pick, gameOf(pick)), prop = parts.kind === 'prop';
        const unit = prop ? STAT_WORD[C.marketKey(pick)] || LIVE_WORD[pick.market] || '' : '';
        return prop ? `${parts.name} ${parts.bet.toLowerCase().replace('anytime td', 'anytime TD')}${unit ? ` ${unit}` : ''} (${price})` : `${niceTitle(pick.displayTitle || pick.title || '')} (${price})`;
      }
      return [`${niceTitle(pick.displayTitle || pick.title || '').replace(/ · [+−-]\d+$/, '')} (${price})`,
        ...(pick.legs || []).map(leg => `• ${niceTitle(typeof leg === 'string' ? leg : leg.title || leg.displayTitle || leg.selection || '')}`)].join('\n');
    };
    /* Copy the card (owner, Dec 21: "a link so people could just copy them"). Only plays that can still be bet. */
    const copyRows = (picks, now = Date.now(), lines = []) => {
      const rank = p => C.isParlay(p) || p.community ? 2 : isChefPick(p) ? 0 : 1;
      return picks.filter(p => !p.result && Date.parse(p.kickoff) > now && C.dayOf(p.kickoff) === etDay() && !C.isLadder(p)
        && p.status !== 'withdrawn' && !/before its post went out|^Pulled before posting:/.test(p.entryNote || '')
        && !['Line moved', 'Pulled', 'Withdrawn'].includes(C.pickState(p, now).word) && !pickHold(p, lines)
        && (p.community ? p.posted === true && (p.legs || []).some(leg => leg && leg.title) : C.countsPublic(p)))
        .sort((a, b) => rank(a) - rank(b) || String(a.kickoff).localeCompare(String(b.kickoff)));
    };
    const copyPage = (rows, lines = []) => {
      const singles = rows.filter(p => !C.isParlay(p) && !p.community);
      const all = singles.map(playWords).join('\n');
      return `${STYLE}<section class="kt-lede"><a class="kt-back" href="#today">‹ Today</a><p class="date">${esc(C.dayLabel(etDay() + 'T16:00:00Z'))}</p><h1>Copy the card</h1>
        <p class="today-summary">${rows.length ? 'Tap a DraftKings button and the bet is on your slip. On another book, copy it and find the same line. Prices shown are the ones I posted, so check yours before you place it.' : 'Nothing left to copy today. New plays land here as soon as they post.'}</p>
        ${singles.length > 1 ? `<button type="button" class="btn primary" data-copy-bet="${esc(`Kook'n, ${C.dayLabel(etDay() + 'T16:00:00Z')}\n${all}\nkeenkooks.com/#copy`)}">Copy all ${singles.length} straights</button>` : ''}</section>
        ${rows.length ? playCards(rows, { copy: playWords, lines }) : ''}`;
    };
    const copy = async () => {
      const [today, catalog] = await Promise.all([get('app/today.json'), lineData('ALL')]);
      indexGames(today); setPlayExtras(today);
      const lines = (catalog || {}).lines || [];
      const byId = new Map([...(today.picks || []), ...await allPicks().catch(() => [])].map(p => [p.id, p]));
      return copyPage(copyRows([...byId.values()], Date.now(), lines), lines);
    };
    return { copy };
  };
}());
