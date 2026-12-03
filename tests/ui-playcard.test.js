'use strict';
/* What a play may say in each state: Today's card (Dec 3) and the published ticket on its own page. Both read the same
   `standing` and `reasonOf`, so a hold, a closed play or a moved price can't say one thing here and another there. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
globalThis.KRCore = require('../site/core.js');
const { model: M } = require('../site/app.js');
const source = fs.readFileSync('site/app.js', 'utf8');
const part = (start, end) => { const a = source.indexOf(start), b = source.indexOf(end, a); assert.ok(a >= 0 && b > a, `${start} … ${end}`); return source.slice(a, b); };
const shared = part('  const tierOf = (pick, vm) =>', '  const ticket = (pick, opts = {}) =>');
const ticketBody = part('  const ticket = (pick, opts = {}) =>', '  const rail = (rows');
const cardBody = part('  const betAction = (pick, hold, compact) =>', '  const playCards = (rows');

const base = {
  id: 'x', kind: 'props', league: 'NFL', gameId: 'NFL-1', athleteId: '9', market: 'recYds',
  displayTitle: 'Player over 49.5 receiving yards', line: 49.5, direction: 'over', odds: -110,
  book: 'FanDuel', kickoff: '2099-01-01T00:00:00Z', status: 'active',
  probabilityAtPublication: { chance: 0.56, breakEven: 0.524, edgePoints: 3.6, calibrated: true },
};

test('expired prices are standing plays but never look open', () => {
  const vm = M.pickVM({ ...base, expiresAt: '2026-10-01T00:00:00Z' }, Date.parse('2026-10-06T00:00:00Z'));
  assert.equal(vm.mode, 'expired');
  assert.doesNotMatch([vm.status, vm.statusNote].join(' '), /\bopen\b|price expired/i);
  assert.match(shared, /vm\.mode === 'expired' \? 'Posted price may be gone\. Check your book\.'/);
  assert.match(shared, /open: !pick\.result && !hold && entryOpen\(vm\.mode, latest\)/, 'a held or settled play is never open, whatever the latest price says');
  for (const [where, body] of [['ticket', ticketBody], ['card', cardBody]]) assert.match(body, /= standing\(pick, vm, /, `${where} takes its state from the one place`);
  assert.equal(M.entryOpen('open', null), true);
  assert.equal(M.entryOpen('open', {inside:false}), false);
  assert.equal(M.entryOpen('expired', null), false);
  assert.equal(M.entryOpen('expired', {inside:true}), true);
  assert.equal(M.entryOpen('closed', {inside:true}), false);
});

test('closed, pulled and withdrawn states get their state words, never "Still good to"', () => {
  const now = Date.parse('2026-10-06T00:00:00Z');
  const rows = [
    { ...base, entryNote: 'Closed to new entries at 11:45 AM ET: line moved.' },
    { ...base, entryNote: 'Pulled over news before its post went out.' },
    { ...base, status: 'withdrawn' },
  ].map(row => M.pickVM(row, now));
  assert.ok(rows.every(vm => vm.mode === 'closed'));
  assert.ok(rows.every(vm => !/still good/i.test(`${vm.status} ${vm.statusShort}`)));
  assert.match(shared, /: vm\.mode === 'open' \? good : vm\.mode === 'expired' \? 'Posted price may be gone\. Check your book\.' : vm\.statusShort \|\| vm\.status \|\| ''/);
});

test('only an older formula play keeps its number, on its ticket; chance, fair price and edge are on neither the ticket nor the card', () => {
  assert.match(ticketBody, /const projection = pick\.reviewed \? null : pickProjection\(pick\);/, 'a play chosen on its reasons has no number of ours to show');
  assert.match(ticketBody, /isNum\(projection\).*isNum\(pick\.line\)/);
  assert.match(ticketBody, /Book \$\{open \? 'says' : 'said'\}/);
  assert.doesNotMatch(ticketBody + shared + cardBody, /vm\.fair|vm\.edge|fairOdds|vm\.chance|vm\.needs|pctOne/);
  assert.doesNotMatch(shared + cardBody, /pickProjection|pick\.projection|howWeGotIt|probabilityAtPublication|it at<b/, 'the card on Today never shows our number, for any play');
  const explanation = source.slice(source.indexOf('const howWeGotIt ='), source.indexOf('/* A best bet', source.indexOf('const howWeGotIt =')));
  assert.match(explanation, /pickProjection\(pick\)/);
  const pickPage = source.slice(source.indexOf('VIEWS.pick = async'), source.indexOf('/* ---------- Research'));
  assert.match(pickPage, /tape\('My price'/, 'fair price and edge live on the play page');
  assert.match(pickPage, /Price matching our chance/);
});

test('WHY and BUT are the build\'s saved strings, printed as they are', () => {
  assert.match(shared, /const text = pick\.ticketWhy \|\| \(pick\.reviewed \? pick\.reason : ''\) \|\| '';/);
  assert.match(shared, /\(hold && !hold\.afterPosting && HELD_WORDS\.test\(text\)\) \? '' : text;/,
    'a new hold drops suspect words before posting; a delivered play retains its posted WHY');
  assert.match(ticketBody, /say\('WHY', reasonOf\(pick, hold\)\) \+ say\('BUT', but, ' kt-but'\)/);
  assert.match(ticketBody, /const but = hold && !hold\.afterPosting && HELD_WORDS\.test\(pick\.ticketBut \|\| ''\) \? '' : pick\.ticketBut \|\| \(pick\.reviewed \? pick\.risk : ''\);/);
  assert.match(cardBody, /reasonOf\(pick, hold\)/, 'the card prints the same WHY');
  assert.doesNotMatch(ticketBody + shared + cardBody, /whyLines|watchLine|reasoning\.|cautions/);
});

test('delivery detail, notes, cutoff and sources stay on the play page', () => {
  const pickPage = source.slice(source.indexOf('VIEWS.pick = async'), source.indexOf('/* ---------- Research'));
  for (const piece of ['C.deliveryText(pick)', 'pickNotes(pick', 'Was good to', 'sourceLinks', 'data-prop-history', 'data-watch-pick'])
    assert.ok(pickPage.includes(piece), piece);
});

test('ticket hit charts load once, on the play page, when visible', () => {
  assert.match(source, /if \(!box\.closest\('details:not\(\[open\]\)'\)\) loadPropBox\(box\)/);
  assert.match(source, /if \(box\.dataset\.loaded\) return;/);
});

test('a climb rung shows its real stake and payout only, and a fun ticket stays apart', () => {
  assert.match(shared, /\$\{money\(info\.stake\)\} → \$\{money\(info\.payout\)\} if it cashes\./);
  assert.match(ticketBody, /Tracked apart from best bets/);
});

test('a fallback ticket says Full Send while keeping its record separate from Best bets', () => {
  assert.match(shared, /gut_call: 'Full Send'/);
  assert.match(ticketBody, /Full Sends keep their own record/);
  assert.doesNotMatch(ticketBody + shared + cardBody, /Gut call/);
});

test('moneyline chances are never formatted as points against a zero line',()=>{
 const pick={...base,athleteId:null,market:'moneyline',marketType:'moneyline',line:0,
   projection:.4,odds:180,entryNote:'Off the card: owner withdrew after publication.',
   probabilityAtPublication:{rawChance:.401,chance:.363,breakEven:1/2.8,calibration:.35}};
 const original=JSON.stringify(pick);
 const explanation=M.howWeGotIt(pick).join(' ');
 assert.doesNotMatch(explanation,/projects 0\.4|against the 0 line/);
 assert.doesNotMatch(explanation,/40\.1%/);assert.match(explanation,/the price needs 35\.7%/);
 const vm=M.pickVM(pick,Date.parse('2026-10-27T18:00:00Z'));
 assert.doesNotMatch(vm.statusShort,/graded at 0 /);
 assert.match(vm.statusShort,/graded at \+180/);
 assert.equal(JSON.stringify(pick),original);
 assert.match(M.howWeGotIt({...base,projection:60}).join(' '),/projects 60 against the 49\.5 line/);
});
