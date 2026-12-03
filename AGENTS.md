# December 2 longer reasons, uneven timing, team legs and alternate spreads

Reasons. Owner: "I think the reasonings need to be a little better or lengthier maybe ... Im talking on straights." From
the December 3 card every desk-reviewed straight carries `case`: two or three facts of 90 characters or fewer, each with a
number that is already in the review. The main post stays short. The case goes under the play in Discord, in our X reply
above the slip link, and on the site (`scripts/play_case.py`).

Timing on X. Owner: "I dont want people to catch on to when we post plays." Each play waits its own 10 to 18 minutes after
the one before it, set from the play's id so a retry keeps its slot (`post_windows.play_gap`). Keep the noon window after
the 11:30 injury report. Don't schedule plays on round times or equal gaps.

Discord. Once a play is public on X it goes to Discord on its original terms. If the price moved, the post says what the
book has now (`nba_trial_runtime.on_x`). A player since ruled out, or a game that has started, still holds.

Parlays. Owner: "you can take game spreads and ml for parlays too ... you can mixmatch them", then "thunder alt spread would
be better". A ticket leg can be a team: `{"gameId", "team", "market": "moneyline" or "spread", "line" (optional), "reason"}`.
Without `line` it is the book's main spread; another number is that book's stored alternate. Football captures already
store both books' alternates. For NBA run `scripts/nba_alt_shop.py --events <ids> --spreads` first; it prints every rung.
One leg per game, half points only on alternates and football, and one game line in one place a day, like a player.
Prefer an alternate spread a team can cover on an ordinary night to a big main number.

A DraftKings SGP or SGPx boost needs picks from the same game. Our own tickets are one pick per game and never qualify.

# December 2 no leans we don't bet, and one-tap slip links in Discord and on X

Leans. Owner, about a lean we were going to post without betting it: "I think this is a great reason to do a straight but
if we arent taking that bet then why would we post it?" If we like it, it's a play. If it isn't a play, we don't lean on
it. The nightly NBA list and the standalone Prep List post are retired. `scripts/prep_list.py` is now a command the desk
reads before it ranks NBA straights: players whose minutes just changed while the book's number barely moved, with the
old and new minutes, who is out, the results since and the line then and now. Check each lead like any other candidate. A
lead worth playing takes one of the five places and its story becomes the play's reason; the rest are not posted. The X
story command refuses to lean on a line unless `play` names that player's straight already on X today. News with no
side, and "the book caught up, I'm leaving it alone", are fine.

Reasons. At admission an NBA straight's written reason needs at least one number besides the line, in 150 characters or
fewer, and must match the side and line (`nba_reviewed_props.py`). Say what changed.

Links. The owner tapped both test links on a phone: one bet opens as a single and two open as a parlay.
`scripts/slip_links.py` finds the exact player, stat, side and line in SharpAPI's free rows for NBA, NFL and CFB plays at
DraftKings and builds the add-to-slip link, including Daily Doubles and cross-game parlays. #plays shows it in the play.
On X it goes in our own reply under the play, because posts that carry links get fewer views. Any missing or inexact leg,
a same-game ticket, or a FanDuel play gets no link, and the play still posts. If Buffer refuses the reply, the play goes
out without it. Our reply never counts as a comment in the learning data. Keep the @Playbook tag.

# December 2 Discord: #plays is plays only, results go to #recaps

Owner: "So should the one channel just be plays then? Not results." #plays-and-results is now #plays: plays, tickets and
updates to them. #recaps holds every result: the complete morning recap and parlay or Daily Double wins, through
`DISCORD_RECAPS_WEBHOOK_URL` in the private env file. If that is ever blank they fall back to #plays. Saved destinations
still say `plays`, because the results-first gate and older receipts read them; `channel: recaps` on a receipt says where
it went, and a recap correction follows the recap it corrects. This replaces older "Plays & Results" routing for results.

#bet-slips is open to members: they paste a play, name a book and tag GamblyBot, which answers people but ignores our
webhook posts. It has no Administrator access and should not get it back. This does not bring Gambly back to the site.

# December 2 one player, one place covers Secret Santa

Owner: "Im not doubling down." On December 2 the Daily Double took John Collins at 7 a.m. and Secret Santa took the same
leg at 10:15; only the daily desk's prompt knew the rule. Both commands now check it. `secret_santa_ticket.py` refuses a
player already on today's straights, Daily Double or parlays, public or pending. New straights and tickets refuse a
player on a published Secret Santa step (`stored_ticket.santa_refusal`). Whoever posts first keeps the player. Nothing
already public changes, and a later Secret Santa step never frees a used Daily Double or parlay slot.

# December 2 evening card and post view counts

From December 2, one X post around 5:45 p.m. Eastern lists the day's already
posted straights that have not started, at their original prices, with the same
running record as the morning recap (`scripts/tonights_card.py`). It needs at
least three delivered plays, never adds or promises one, and never drops a play
to fit. X only. The recap goes out when few people are reading; this puts the
results in front of them. Read every post's views once, up to 15 a day inside
the unchanged Buffer monthly stop and delivery reserve. Around December 9,
compare the evening card's views with the recap's and the menu's, and keep the
formats people read.

# December 2 dated recaps and the running record

Owner: "People need to see how we are doing" and "put dates on recaps". From the Dec 2 card, the morning recap opens with
its date, record and units ("Wed Dec 2 recap 🍳 4-1 on straights (+3.38u)") and closes with the running record
("Since Nov 29: 15-3 (+11.36u)"). The recap card prints both, and Today's Menu repeats the running line. It starts where
the site's Since Nov 29 view starts and counts every released straight once (`receipts.running_record`). It prints every
day, winning or losing: never hide it on a bad stretch or move its start date. Earlier recaps keep their words and art.

# December 1 injury nights on the Games board: tested, reads stay on

The owner asked us to make the NBA game number injury-aware "if we should". We replayed about 2,700 NBA games
(2024-25 through Nov 30, 2026, with ESPN box scores) two ways. An injury-adjusted number (each missing player's recent
Game Score above replacement, scaled to points and tuned on 2024-25) moved closer to Vegas and trimmed the spread miss
by about 0.2-0.3 points, but it picked no more winners (2025-26: 70.0% to 70.1-70.5%; this season 67.1% to 65-66%) and
its spread leans still landed about 50%. Our injury-blind number already picks winners about as often as the closing
line. Games missing a 25-minute player went like any other night: 68% winners either way, spread leans about 49%,
totals about 51% over the close. So the baseline stays, and the board no longer holds leans or upset alerts on injury
nights. The card lists who is out and says our number does not adjust for injuries and has not been hurt by it. Do
not rebuild an injury adjustment without new evidence that it picks more winners or beats the close.

# December 1 FanDuel NBA alternates and best-book tickets

The owner asked to shop NBA ticket legs ("Whatever you need to do lets get it done") after finding
Kris Murray over 5.5 rebounds at -182 on FanDuel while our stored DraftKings alternate was -192.
The captures stay at sixteen reads and keep reading DraftKings alternates only. FanDuel alternates
are read on demand: `scripts/nba_alt_shop.py --events A,B` (or `--players "Name,Name"`), under the
run lock, before building an NBA ticket. It makes at most four free reads at the same 5.2-second
pace, asked by event with the SharpAPI ids each capture now saves in `alt-coverage.json`
(`sharpEvents`). It stores rungs in `data/nba-capture/alt-quotes` under the same checks: identity,
-1000 to +200, and the rung must sit on that book's main-line ladder. Then it commits only that
folder. `--book draftkings` reads a game the captures have not reached; `--stats` narrows the
markets. A read that stops early drops its last event-and-market group, so a half-read ladder never
becomes the newest one. `stored_ticket.py` prices NBA legs at either book. `"book": "best"`
builds the ticket at each book through every gate and keeps the higher combined price; a tie stays
at DraftKings and a ticket stays at one book. `pick_check` lists both books' rungs. The NBA fun
ledger and grader take FanDuel tickets under the FanDuel rules on file
(`nba_prop_settlement.FANDUEL_RULES`).
# December 1 Monday market receipt

The owner approved a weekly post showing whether the market agreed with us. From Monday Dec 7, `close_receipt.post`
(called from `receipts.growth_posts`) queues one text post at 10:45 AM Eastern for the previous Monday-to-Sunday
week. It shows how many posted plays the market moved toward after we posted, against us, or held (from
`closing_line.py`), the week's record, and the biggest move our way by name. It posts in a bad week too, needs at
least five plays with a closing price, and counts as one of the day's automated X posts.

# December 1 smarter straights: the market's move counts

The owner: "some of the best bets weve taken today have turned for the worst in odds.. dont love that" and "lets
be smarter about straights then." `nba_reviewed_props.offer_from` now refuses an NBA side that the market has
turned against since it opened: a full point against the side, or four points of its no-vig chance at the same line,
measured from the first stored main quote for that player, stat and book (`opening_quote`, `moved_against`). The
desk's NBA straights wait for the 11:30 AM official injury report (a one-week test from Dec 2). Points overs need a
role change, and the card balances overs and unders. Judge the test with `closing_line.py --days 7`.

# December 1 Climb page

The owner said the Climb page "looks off. Looks negative." It now tells the story first. The top is the road from
$50 to $1,000 with the best climb marked, the status (on break, live step, or next step) and the best climb. Then
come highlights: steps cashed, longest run, best climb, banked. Every climb is a card with its path of hits and
misses and how high it got; the best climb opens first and each card lists all its steps. Lifetime wagered,
returned and net dollars stay on the page in a plain ledger line. No step, loss or dollar is hidden.

# December 1 Results view since Nov 29

The owner asked for a view of results since the Nov 29 rebuild. Results shows "Since the new kitchen opened · Nov 29"
above the calendar on the default season view: Best bets, All plays and Fun tickets from Nov 29 Eastern on, using
the calendar's own ledgers and posted-price unit math, with an early-sample note. It is a view, never a restart:
every earlier play still counts in the season record, and no record counting changed.

# December 1 Games board

The owner wants the game section back: projections with leans and highlighted favorites, fun and easy to read.
Games is back in the main menu (Today, Games, Players, Results, Climb, Join). Its Board tab shows every NFL, CFB,
NBA and CBB game with our projected score and winner pick (highlighted), the Kook'n and fair Vegas win chances, and
the book spread, total and moneyline. A lean chip shows where our number differs by at least a point on the spread
or 1.5 on the total. An upset alert shows when our winner is the market underdog. Each card also lists posted plays
and ticket legs in that game, NBA rotation players listed Out or Doubtful, and the line move since the first line we
recorded. Each league shows the real record of every read beside it: football from this season's pregame forecasts,
basketball replayed over past seasons. Leans and upset alerts need a line checked within four hours, before the
start; an older line shows its age and no lean. Leans are research, never plays, and are never ranked by gap. This
replaces the Nov 30 "no leans" display rule for the board only.

# December 1 NBA alternate reads

The owner approved ("yes add the nba alt reads") up to four more free SharpAPI reads per NBA
prop capture: sixteen in all, at the same 5.2-second pace inside the same 150-second limit, on
the same free account and existing capture windows, with no new job. They read DraftKings
alternate points, rebounds and assists (`is_main_line=false`) by event, so NBA tickets can use
lower overs the way the owner's winning football tickets do. One game carries about 250
alternate rows, mostly long shots, so four reads cover about three games; tonight's games
rotate through the day's captures, least recently read first (`data/nba-capture/alt-coverage.json`).
Only rungs priced -1000 to +200 that sit on the main line's own ladder are stored, in
`data/nba-capture/alt-quotes` (append-only, dated files). `stored_ticket` prices an NBA leg
whose line differs from the DraftKings main line from that store: over only, at most four
hours old, still on the current main line's ladder, with every NBA hard hold, role and
projection check. `pick_check.py` lists the stored alternate overs for each player.

# December 1 Prep List replaces the hit-rate list

The owner: "smart calculated plays with real reasons not just because they've been hot." From
Dec 2 the noon NBA list post is the Prep List (`scripts/prep_list.py`): for each game, the player
whose last three games ran 4+ minutes over his season average while a rotation teammate is Out or
Doubtful, with tonight's main line. Names in the words, research only, at most one per team.

# December 1 keenkooks.com and ticket captions

The owner moved the site back to its own domain: https://keenkooks.com/ (Cloudflare DNS, GitHub
Pages custom domain on keenroudy22/sports). `x_post.SITE` is the single base for card, feed and
share links; `x_post.LEGACY_SITE` keeps historical keenroudy.com/sports comparisons working. New
cards print keenkooks.com; cards already drawn are cached and never redrawn, so posted art keeps
its original footer. Ticket captions published from Dec 1 15:00Z carry no units line: the card's
"$50 PAYS $X" is the stake example (owner: "We dont need to put .25u and then put 50 in the pic").

# December 1 daily parlay +300 to +500

The owner: "Think about the parlays I've been hitting, 50->300 and 100->500... those have been
the big winners", and "I'd rather have alts and be closer to 300 odds to be safer." The daily
parlay is +300 to +500 every day (stored_ticket `fun` refuses longer); long prices belong only
to the weekend lotto. Three to six legs from different games, every leg -200 or shorter except
one conviction leg down to -130 (owner: "if you have full confidence in a spread or money line
then we can make that a leg... do what you think to win"): on the owner's Nov 27-30 slips every
winner used legs of -195 or shorter and every loser carried a coin-flip leg (ECU -137, SMU -136)
or too many legs. Saturday and Sunday allow up to three slate parlays, early (before 2 PM ET),
midday (2-6 PM) and late (6 PM on), one per window (`gates.weekend_parlay_window`); a ticket
spanning windows stays the day's only parlay. Lottos stay on big weekend slates (owner: "worth
attempting on big slate days"). Earlier tickets keep their posted terms.

# December 1 closing-price tracking

A season of stored NBA prices showed the last pre-game price is right: sides the market moved
five or more points against won 47% when their morning price promised 54%. Beating the close
is the earliest honest sign of an edge. `scripts/closing_line.py --days 14` (read-only, stored
captures only) compares each posted straight with the last same-book quote before its start,
by league, market and side; `--save` writes the private work/closing-line.json. It never
changes a record. NBA plays reach Discord minutes after admission, so a pre-post price hold
would almost never fire; measure first, then decide on pick timing.

# December 1 line shopping

The owner: "You need to check other markets for better lines." Every reviewed straight compares
the captured DraftKings and FanDuel numbers for the same player, stat and side
(`scripts/line_shop.py`). The same price at an easier number, or a better price at the same
number, always wins; otherwise the books' own no-vig prices decide whether an easier number is
worth its extra juice, and the chosen book stands within one cent per dollar. NBA reviewed
straights may now post at FanDuel; an NBA spec without a book takes the best number, and a
named worse book, or a reason written for another line, is refused with the better offer
named. Football names its book and is refused the same way. FanDuel NBA props grade from the
official full-game stats (void if the player never plays); its free Bet Protect bonus-bet
refunds are promotions, not settlement. NBA tickets stay at DraftKings main lines.

# December 1 searchable names on X

The owner: people search teams and players on X, so posts should name them, with valuable
information. X search reads the words, not the card. The morning straight recap lists every
straight by player with its result when the full list fits X (misses always visible), else the
short summary. Cashed tickets name each leg. NBA picks name the teams as fans search them
("Pistons at Hawks"), with abbreviations only when the caption would not otherwise fit.
Every new post names the real players and teams it is about and carries one verified fact.

# November 30 five straights a day, out early

The owner's daily card is five straights across every sport, the Chef's Pick included. Five is the whole
day, not a floor: from December 1 the reviewed NFL/CFB and NBA admission commands refuse a sixth
(`daily_checklist.cap_refusal`). A primetime game's play takes one of the five and is chosen with the
morning card, not added in the evening. Earlier days keep their posted cards unchanged.

# Current rulebook — owner, November 29 (read this first)

The owner replaced the accumulated selection rules with this one-page rulebook. It supersedes every dated
direction below (October 7 through November 28) wherever they differ on selection, evidence, holds, products,
cadence or posting volume. Everything below this block is history, except these parts, which still apply:
"Rules that never bend", "Where things are", "Changing the code and deploying" and the privacy, append-only
record and receipt rules. The older dated Secret Santa rules are history too (see Secret Santa below). Do not
append new dated directions to this file. When the owner changes a rule, edit this block in place.

**Goal.** Post plays every day on time, grade them honestly and grow @keenkooks on X. A day with games and no
posted play is a failed day.

**Products: the owner's daily standard (Nov 30).** Every day with games. `scripts/daily_checklist.py` shows
what today's card has and what is still needed; run it at the start of every operator run.
- Five straights: player props (NFL, CFB, NBA), 1u each. More on a big slate only when they clearly qualify.
- Chef's Pick: the favorite of the five, 2u, one per day. Add `"chef": true` to its football or NBA spec so it
  is admitted at 2u and named before it can post. `scripts/daily_chef_review.py --pick ID` upgrades an unsent
  queued football play instead.
- Daily Double: two favorites (three at most) from different games, as close to even money as the slate allows,
  −140 to +140, 0.25u. `scripts/stored_ticket.py --style daily-double`.
- Daily parlay: three to six favorites from different games (each leg -200 or shorter, one conviction leg to -130),
  +300 to +500, 0.25u. `scripts/stored_ticket.py` (style fun). Saturday and Sunday get one each for the early,
  middle and late slates. Any ticket is all NFL, all CFB or all NBA, or NBA legs with football ones (owner, Dec 3);
  a mixed one lives in the NBA ticket ledger. Never the day's straight players.
- The Climb: optional, only when a great step shows up (owner, Nov 30). One open step at a time, NFL/CFB
  alternate-line legs from different games, priced from stored leg prices. Its ledger sets the
  format: the current full-rollover run takes one or two legs at −220 to −200. `scripts/stored_ticket.py --climb`.
- Lotto (owner, Dec 3: "1-3k odds randomly. And especially on big slate football days"): +1000 or longer, five to
  sixteen legs (one per game), 0.25u, at most one a day, any day. Saturday and Sunday get a full-slate one.
  `scripts/stored_ticket.py --style lotto`.
- Paused for new picks: moneylines, spreads, totals, CBB sides and first-quarter parlays. Already-posted plays
  grade normally.
- Secret Santa (owner, Nov 30): the owner's private paper challenge, website only, never posted. Its own task
  runs on the one-page prompt in work/owner-prompts/secret-santa-prompt-2026-11-30.md: one player, or two from
  different games, priced -270 or better, one step open at a time, no waiting for injury reports.
  The owner let the plan shift odds (Nov 30): aim near -200 a step, so about 16 wins reach $10,000 and roughly
  a dozen days can pass. -270 stays the shortest ordinary price; only a step whose win return reaches $10,000 may
  be shorter (`secret_santa.finishes`). The page's Gingerbread Build (`secret_santa.route`) bakes one house piece
  per win, shows tonight's piece in the oven and lists every step on a recipe card; plan rows are projections,
  never picks. The owner wants Kook'n's own kitchen ideas here, not copies of other accounts' graphics.
  `scripts/secret_santa_ticket.py --spec PATH [--publish]` prices the legs from the stored capture (a two-game
  ticket is the legs multiplied, as the book prices it), validates and publishes only if the site build accepts it.
- Holidays and big events (owner, Nov 30): each gets an original Kook'n-kitchen theme, never a copy of another
  account's format. The calendar, ideas and build status live in `docs/SEASONS.md`. December cards wear the
  holiday kitchen (`ticket_kit.holiday`: Santa hat and snow, from the card's own publish time).
- Graphics (owner, Nov 30): "Always be creative. If you don't like the way something looks switch it up." Parlay
  cards (Chef's Special, Daily Double) hang each leg as its own order ticket on the kitchen rail
  (`ticket_cards.rail_card`, two rails for 4–6 legs): the player, the bet and the leg price. Longer tickets use
  the poster slip. No units or stake on parlay art, only props, prices and "$50 PAYS $X". That exact example is
  the only dollar phrase the privacy guard allows. Straight player-prop cards keep the big player photo and no why.
- Exposure: 7u on an ordinary day and 8u on a big slate, so the standard card always fits.
- One player, one place: never the same player on a straight and a ticket, or on two tickets, the same day.
  The ticket and straight routes refuse it.

**Checks.** The operator runs at 6:00, every 30 minutes from 7:00 to 12:00, then 2:30, 5:00 and 7:30 Eastern.
Post plays as soon as they qualify, before lines move. Each window still posts at least 60 minutes before its
first start.

**Selection.** Rank the whole slate, then post. Price comes first: compare DraftKings, FanDuel and Kalshi's free
public prices for the same player and stat, and take the best available number. One book clearly off the others
is the strongest sign. Then weigh current role and volume, the opponent, and weather for outdoor football. The
model projection is only a tie-breaker; the books have beaten it in every NFL prop market.

**Every NBA pick and leg (owner, Nov 30).** Run `scripts/pick_check.py "Player Name"` first: minutes trend, who is
out on both teams, how the line moved today, the last ten games. The NBA route refuses (1) a play our own
projection contradicts by a real margin (1 point for points, half a unit otherwise; ticket legs too), (2) an
under right after a minutes jump (last game at 1.3x his usual minutes), (3) a play whose role sentence ignores a
rotation teammate listed Out, and (4) a reason that is only a hit rate. "Lean unders" is a lean, never a rule.

**The only holds.**
- The player is listed Out, Doubtful, on IR or inactive, or the team says they won't play. Questionable: skip
  unless the team says they're expected to play.
- No current DraftKings or FanDuel price, or the line moved past the number (re-rank at the new number).
- The game has started, the play contradicts another posted play, or the same player is already posted today.

Nothing else holds a play. A player absent from the injury report is available. Books void a prop when the player
doesn't play, so don't wait for inactives. A countercase is recorded in one line; it is not a hold.

**Admission commands.** NFL and CFB player props: write a spec and run
`scripts/football_reviewed_props.py --spec PATH` to preview, then add `--queue` to admit to the private release queue
(the five-minute worker releases it). It skips the model price bar and keeps only the holds above. NBA props use
`scripts/nba_reviewed_props.py`. Tickets: `scripts/stored_ticket.py --spec PATH [--style fun|daily-double|lotto]`, then
`--queue`; each leg is priced from the stored capture and the ticket price is the legs multiplied, labeled as such.
Climb steps use the same spec with `--climb`.
Do not write one-off admission scripts or append quotes to the capture stores by hand.

**Deadlines.** Each window's plays post at least 60 minutes before its first start. At the deadline, post the
top-ranked plays that clear the holds. Never move a deadline. The morning recap goes first, but a stuck recap never
blocks plays after 10:00 Eastern.

**Posting.** Site, Discord, then X through Buffer, using the installed workflow. A play is posted only with its X
link, Discord message ID and site row. One phone alert per posted play. The first publication is final. Plays,
tickets (Daily Double, parlay, lotto) and Climb steps are never capped. Everything else (the recap, Today's Menu, win posts, research) is
at most four automated X posts a day. Losses go in the morning recap.
**Today's Menu** (`scripts/todays_menu.py`): the desk posts it on X by itself at 10:15 Eastern on game days, after
the recap: yesterday's straight record, today's slate and a quote of yesterday's best win. It never names an
unposted play. X only.
**X editor** (owner, Nov 30: "posting data that people want"): its own GPT task reads `scripts/story_digest.py`
(streaks at tonight's exact line, today's line moves, the official Out list) and writes up to three stories a day in
Kook'n's voice. `scripts/x_story.py --spec PATH --queue` checks each one. Accuracy first: the editor cites digest leads by id and
every number in the post must be one of those leads' exact numbers, recomputed from the desk's own stores at queue
time and again before scheduling (a changed lead drops the story). Also the post check, length, one "21+ only"
line, no links or promises, three a day, no subject twice a day. The desk schedules it like any house post. X only.
**Every game tonight** (`scripts/every_game.py`): on NBA days the desk posts one list by itself around noon
Eastern: for each game, the starter's main-line prop whose side hit at least 7 of the last 10 (and 60% of the
season) at tonight's exact line and price. Research, not a play; never a hypothetical threshold. X only.
The older generic research posts (projection sheets, NBA projection and team-trend cards, the "numbers" and
matchup research cards) are retired from Nov 30: they drew about 30 to 90 views and read as random.
Captions are first person: the desk's templates build them from the reviewed reason. No website links.

**Fun and growth.** One themed post a week built around an occasion: holidays, rivalry games, primetime, playoffs,
the Super Bowl, March Madness or a player milestone. Test one new thing at a time and judge it after a week by
views, replies and follows.

**Learning.** Every Tuesday, grade by market, over or under, price band and whether our price beat the close. After
50 plays, stop a market that is losing money and losing to the close, and give more room to markets that beat it.
Change one selection rule a week and write down why.

**Who does what.** Scheduled Codex tasks operate the desk and report. They change code only when a bug blocks
today's posting, through the deploy recipe below; anything else goes in the handoff as a bug. One builder changes
code at a time.

---

# Running and changing the desk

## What this is

An automated sports picks desk for college football (CFB) and the NFL, entertainment only. It publishes plays to
https://keenkooks.com/ (this repo, GitHub Pages; old keenroudy.com/sports links redirect) and posts them to X as @keenkooks through Buffer, and grades
every play in public, win or lose. Nobody should read anything here as betting advice, and nothing the desk writes
may say otherwise.

Three things run it, none of them an AI chat:
1. **launchd on the owner's Mac Studio** runs `~/.config/keenroudy/run.sh` (copy: `deployment/mac/`): the desk run
   at 6:45, 8:30 and 11:45 AM, 5:30, 9:00 and 11:30 PM Eastern (plus 7:30 and 2:45 PM Sunday and 6:50 PM Sunday, Monday, Thursday),
   an extra Climb settlement/qualification scan at 10:00 AM, 1:30, 4:00 and 8:00 PM, the pre-post check every 30
   minutes, the Discord mirror every 5 minutes, the heartbeat at 7:15 AM, and the weekly review Tuesday 10:30 AM. The run settles and closes plays, builds the
   board, judges candidates through `scripts/gates.py`, publishes reports to `research/`, pushes, and schedules X
   posts in Buffer. Posted official plays reach Plays & Results about 10-15 minutes before X; community slips and
   bad beats use the separate wins webhook. Approved research mirrors to #research-and-trends after X is confirmed
   live. Other post types do not mirror. Cards are uploaded as durable
   Discord attachment rather than left as a temporary site embed. Logs:
   `~/Library/Logs/KeenRoudy/run-YYYY-MM-DD.log` (times in UTC).
2. **GitHub Actions** (`.github/workflows/publish.yml`) on a schedule and on every push: captures scores, odds and
   prop prices, publishes model forecasts, grades against the close, builds the site and the cards, and deploys.
3. **Routed models on the Mac**: Ollama `qwen3.8:27b` (override: `KEENROUDY_LLM_MODEL`) weighs verified facts. The
   deterministic, sourced templates are the live prose by default, so routine cards do not spend local-model calls
   merely rewording them. Optional guarded rewriting uses `qwen3.5:9b-mlx` only when `KEENROUDY_LLM_POLISH=1`; judgment
   never falls through to it. The live web researcher uses `codex exec` with `gpt-6-sol` at low reasoning by default.
   The local homepage editor selects exact research notes after social scheduling. The weekly review uses the local
   27B model to select exact evidence excerpts, with a deterministic packet fallback.
   Only an explicit `review.py --codex` uses the cloud review model at medium reasoning. Named researcher/review
   settings live in `deployment/mac/env.example`.

Your job as the agent is what a person would do: answer the owner's questions, change the code, deploy it safely,
watch the runs, and fix what breaks.

## Talking to the owner

- Plain words, short sentences, the answer first. No jargon ("CLV", "calibration") without saying what it means.
- Use they/them for the owner.
- Standing authority is KOOKN-AUTOPILOT (October 11), its later corrections and newer direct owner decisions.
  Money, changes to record counting, and legal/referral decisions return to the owner. Within the approved
  free-stack, honesty and risk limits, implement operational fixes and bounded experiments without asking the
  owner to reapprove them. Older review/window restrictions are history, not new approval gates.
- Say plainly when something failed, including your own mistakes, and what you did about it.

## Product continuity: finish, verify, carry forward

Before continuing product work, read `docs/PRODUCT-IMPLEMENTATION.md` and `docs/product-status.json`. The dated
plan is the design baseline; the tracker holds release evidence; the status file is the finite outstanding-work
queue. Do not restart the audit or silently drop work when the owner changes model or sends another prompt.
Honor their latest priority, preserve unrelated changes, and give unfinished items a stable ID, owner, specific
next action and observable completion condition. Mark an item shipped only after its stated verification and
successful release, with evidence. Never substitute “later” or a queued publish for completion.

The existing weekly review includes this queue deterministically, even if the local model omits it. A missing,
invalid or stale queue must be visible, not reported as all done. The review surfaces work; it does not grant
permission to change code, publish new categories, spend money or activate paid access. External/time gates stay
explicit until real evidence clears them. The current operating-policy summary is in the implementation tracker;
this file remains the authority when a summary and rule disagree.

## Rules that never bend

- **Separate from MyGolfLinks (MGL).** Never touch `com.mygolflinks.*`, `~/.mgl`, `~/.config/mgl`, `~/Library/Logs/MGL`,
  or the `cd2324-lgtm` GitHub login. Everything sports lives in the `keenroudy22` account.
- **Every commit and push as `keenroudy22`:** `GH_CONFIG_DIR=/Users/keen/.config/keenroudy/gh GIT_CONFIG_NOSYSTEM=1`.
- **The record is append-only.** Never hand-edit `research/*.json`, `site/data/forecasts.json`,
  `market-observations/*.json`, `tests/integrity-ledger.json` or any store's `ledger.json`, and never rewrite a
  published pick. A correction is a new dated report. `tests/test_integrity.py` hashes everything published.
- **Never invent a price, a stat or a source.** No price, no pick. No scraping sportsbook sites.
- **Secrets stay in `~/.config/keenroudy/env`** (names: `deployment/mac/env.example`) and GitHub Actions secrets. Never
  print, log, commit or paste a key. Never enter a password or answer an account-security prompt; the owner does that.
- **Python standard library only** in the repo. Node only for the site's tests.
- **X:** posts go through Buffer only. No browser automation on X, ever unattended. Never delete a post that went out
  (the owner decides). The owner pins big wins by hand from the phone ping.
- **Discord result routing (owner, 2026-10-12):** one-way publisher only. The append-only site record remains the source of truth.
  Plays & Results gets posted official plays and their official settled-result updates, keeping each public play's
  release and outcome in one feed. Community/public slips and community bad beats go to #wins-and-bad-beats via
  `DISCORD_WINS_WEBHOOK_URL`; losses appear only in the end-of-slate
  Final on X. Nothing else mirrors to Plays & Results. Image cards are uploaded so an old message cannot lose its
  art when generated site files roll forward. The eight-day site-image guarantee applies only to recent receipts
  and cards still referenced by the site (owner, 2026-10-08). Older missing art outside that set is logged and
  skipped: never regenerate a posted attachment, fetch from an expired URL, or fail a build over a historical
  card the site no longer references. A recent referenced image must retain its original bytes or fail closed.
  Once Discord publishes a play it is public and stays in the record. A
  hard-news pull before X gets a Discord update and cancels X, but never erases the play. The webhook stays in
  `~/.config/keenroudy/env`, never the repo or a log. Arb alerts are explicitly not official plays and may go only
  to Discord under the separate Arb Radar rule.
- **Owner FanDuel wins (owner, 2026-10-07; OWNER-DECISIONS item 18):** after the Kitchen Ticket cutover
  and posting-plan work, the existing five-minute Discord job may post new winning-slip screenshots that the
  owner places in `/Users/keen/Documents/ChatGPT/Kook'n/chef-wins/` to #wins-and-bad-beats through
  `DISCORD_WINS_WEBHOOK_URL`, with exactly `🧑‍🍳 The chef's own ticket cashed ✅ Personal ticket, not a Kook'n best bet. 21+`.
  Post each image once, at most three per day; deduplicate by file hash, skip non-images, and keep the seen-file
  in git-ignored `work/`. Never commit the images or post them to X, Plays & Results or the public record. If
  the wins webhook is unset, hold the files and alert the owner once. Add replay and routing tests before enabling.
- **Deploy only while holding the run lock** `~/.config/keenroudy/run.lock` (below), never mid-run.
- **Do not change how the record counts** without telling the owner the before and after numbers.
- **Keep the operating stack free.** Do not add a paid service, increase a metered request budget or buy reach
  without the owner's approval. Build the audience with free plays first; a paid tier and compliant bonus links are
  future options only after the owner explicitly decides to launch them.

## Rules still in force from before the rulebook

These dated owner directions still apply. Every other dated direction moved to `docs/AGENTS-HISTORY.md` (history only, including the October plan in `docs/KOOKN-PLAN.md`, owner, 2026-10-09, and the Autopilot authority). Do not add new dated directions here; edit the rulebook at the top instead.

### November 28 public plays and fallback research

The first public appearance on X, Discord or the site fixes the original play, price, book and stake for grading. When news changes, append a timestamped factual update and link the original. Preserve every published original and receipt through settlement under its book rules. A later mirror can identify the original terms and current context. A prepublication hold requires an exact reason, another supported book or a named different game researched in the same review, and a next scheduled check. Send phone notifications only for actual posted plays.

### November 27 Secret Santa through Christmas

Run 3 starts with a new simulated $20 after Gilmer’s official Run 2 loss. The site-only target is $10,000 by December 25 Eastern. Start reviewing tickets for the November 28 slate. Twenty full wins at a combined −270 turn $20 into $10,909.71 with cent rounding. Plan for five qualifying tickets per seven-day window and allow eight pass days overall. Favor two lower alternate thresholds that each player can reach on ordinary workload, even when efficiency is modest. Compare a lower rush or receiving number and a receptions alternative where offered. Record a realistic path in carries or catches, the opportunity in a quieter comparable game, and how the matchup affects it. Check whether one explosive play drove a historical hit. A qualifying better price is welcome. The number of tickets is a plan, never a publication quota.

During the existing overnight prep and morning review, compare player alternates across supported sports. Choose two players in different games. For each player, verify current role and comparable carries, targets or minutes, current availability and limits, the opposing matchup, weather where relevant, and the strongest reason the leg could lose. Check both exact individual quotes and the actual combined full-game unboosted price at one book. Prepare backups. Pass if either leg or joint price fails. Start another step only after the last ticket settles. Keep ordinary picks, X, Discord and phone alerts independent of this paper challenge.

Append the new-format ticket to the existing original ledger only after validating its two legs against scripts/secret_santa.py and its regression fixtures. Save checkedAt, book, odds, quoteUrl, quoteVerified, unboosted and a short reader-facing reason. Each leg retains the original player/team/game IDs, side, line, stat, selection, matchup, start time, book, odds and book URL. Save checkedAt, workload, availability, matchup, countercase and primary roleSource, matchupSource and availabilitySource in each leg’s review. Use the complete same-book slip, never computed or boosted odds. Test and verify the unlisted page before calling the ticket posted. Keep accounts, private screenshots and private model methods out of tracked data. Grade once from the stored official finals. One losing leg ends the run. A confirmed DNP/push removes a leg in this paper experiment; a single surviving winner returns its frozen individual price. Missing evidence stays pending. Any further restart requires new owner direction.

### November 26 Secret Santa player props

Review player-prop singles for Secret Santa starting November 27. Compare actual
offered alternates and their unboosted prices. Verify current participation,
workload, opponent, weather where relevant, game time and settlement support.
Keep the site-only paper record and its existing price and timing rules.
For full-game NFL/CFB player entries use market `player`, the official
`athleteId` and `teamId`, stat `rec`, `recYds`, `rushYds` or `passYds`, and
the book's exact over/under line (25+ yards corresponds to over 24.5).
An absent or ambiguous stat needs reconciliation. Preserve historical picks.

### November 24 Secret Santa

Secret Santa is a site-only paper rollover through December 25 Eastern.
Review the slate for one favorite single priced near -400, within -350 to -450,
after completing the ordinary daily card review. Verify the exact unboosted book
quote, news, matchup and game time before adding the original to
`data/secret-santa.json`. An early selection requires a complete review of that
window. A second selection can qualify only after the first settles, with a
fresh review and time to deploy before the later game. A pass is allowed.
Keep the simulated $20 start, roll wins in full, carry a push forward and end
the run on a loss. Use the official stored finals to grade. Publish only to the
unlisted `/sports/secret-santa/` route through the existing Pages workflow.
Exclude this challenge from social delivery, phone pushes, the regular card,
records and feeds. No real account information, stake or transaction belongs
in this experiment.

The owner approved one fresh $20 paper run after the Nov 24 Western Michigan
loss. Preserve the original entry and final in the history. The explicit
`restartAfter` entry takes effect only after the exact preceding game grades
as a loss. The next qualifying play is Run 2 Step 1. Any later restart requires
another owner direction.

### November 16 community accounting privacy

The GitHub repository is public. Personal dollar accounting and source receipts
belong in `~/.config/keenroudy/community-private/`, never in tracked files.
The original `community.json` and `community-results.jsonl` were preserved there
byte-for-byte before migrating current public inputs. Keep those private sources
append-only. `community_record.append(row)` now appends privately and publishes
only the derived unit settlement to `data/community-settlements.jsonl`.
The public `data/community.json` contains exact ticket terms and public units only.
Do not add personal dollar fields, bet IDs or private source notes to it.
Historical public Git commits and sent social attachments are not erased by this
migration; do not claim that they were or rewrite that history automatically.

For future attended Buffer confirmations, record actual observed image URLs via
`buffer_web.confirm_sent(..., observed_images=[...])`; use an empty list when the
Sent post has no image, and leave it unverified when it was not inspected. Never
copy the intended card URL into this evidence without observing the attachment.
Missing media is a delivery gap, not authorization to duplicate a Sent post.

## Where things are

| What | Where |
|---|---|
| The desk's own clone (the runs work here; do not edit by hand) | `~/Projects/sports` (branch `main`) |
| Your working copy for changes | `~/Projects/sports-dev` (git worktree of the same repo, branch `dev`) |
| Wrapper, settings, lock, drafts, failed reports | `~/.config/keenroudy/` (`run.sh`, `env`, `run.lock`, `x-drafts/`, `failed/`, `pending/`) |
| launchd jobs | `~/Library/LaunchAgents/com.keenroudy.sports.{run,ladder,results,precheck,discord,heartbeat,review}.plist` (copies in `deployment/mac/`) |
| Logs | `~/Library/Logs/KeenRoudy/` (`run-YYYY-MM-DD.log`, `launchd.*.log`, `ALERT.txt` when the heartbeat found a problem) |
| Post log (every X post, Buffer id, tweet id, metrics) | `data/x-posted.json` |
| Learning (what the desk learned, weekly) | `data/learning/` (`policy.json`, `REPORT.md`) |
| Site source / built data | `site/` / `site/data/app/` (built, not committed) |
| Operating guide and history | `DESK.md`; what the accounts we follow post: `docs/X-NOTES.md`; edges: `docs/EDGE.md` |
| Private arb rules and feed evaluation | `docs/ARB-RADAR.md` |

Handy commands (from `~/Projects/sports`):
- `~/.config/keenroudy/run.sh doctor`: versions, identities, which settings are set (never their values).
- `~/.config/keenroudy/run.sh py scripts/buffer_post.py plan`: what the next run would schedule on X.
- `~/.config/keenroudy/run.sh py scripts/buffer_post.py reconcile`: record what became of past posts.
- `~/.config/keenroudy/run.sh py scripts/ladder.py`: where the ladder stands and the rung it would build now.
- `GH_CONFIG_DIR=/Users/keen/.config/keenroudy/gh gh run list -R keenroudy22/sports -L 10`: the hosted runs.

## Changing the code and deploying (exactly)

1. Work in `~/Projects/sports-dev` on branch `dev`. First bring it up to date:
   `git -C ~/Projects/sports-dev fetch -q origin && git -C ~/Projects/sports-dev rebase origin/main`.
2. Change the code, add or update tests, and pass both suites in the development worktree, then repeat them from
   a clean export that contains the current Git-visible files but no generated `site/data/app/`:
   `cd ~/Projects/sports-dev && /opt/homebrew/bin/python3 -m unittest discover -s tests` and
   `cd ~/Projects/sports-dev && node --test tests/*.test.js`, then
   `cd ~/Projects/sports-dev && /opt/homebrew/bin/python3 scripts/clean_export_tests.py`. Do not use `run.sh py` for
   these: that wrapper deliberately changes into the production checkout. The clean-export gate catches hidden
   dependencies on ignored build output before a fresh hosted checkout does.
   After building the site, run `python3 scripts/publication_guard.py`. The hosted workflow also checks the exact
   upload folder before publishing. Unknown file families and known private artifacts/credential fields stop the
   upload; never weaken the guard just to copy owner-only evidence into the site. `docs/PUBLIC-PAYLOADS.md` lists
   the reviewed public families. This is not a paywall, license clearance or complete secret scanner.
3. Rehearse against isolated stored inputs, without any feed/model calls or production writes:
   `cd ~/Projects/sports-dev && /opt/homebrew/bin/python3 scripts/rehearse.py --slot HHMM`.
   Use the current scheduled window, not a fabricated future instant. This copies the desk inputs to a fresh
   temporary workspace, executes the real `run.py` dry-run there, blocks network/process calls and outside writes,
   and retains the log, reports and `result.json` there. Require exit 0 and outcome `ok`; inspect any denied outside
   write/private-state access. Missing network-only evidence is expected and must never be invented to make the
   rehearsal pass. This tests stored-input behavior, not fresh prices, current injury verification or real delivery.
   `run.py --dry-run --no-llm` alone is **not offline**: live scoreboard/news/weather paths and optional rendering
   may still run, and it can leave drafts/pending/failed files in the shared private desk. Do not use that command
   as an isolated test. Do not delete a real failure report to clean up a rehearsal.
4. Commit on `dev` as keenroudy22, ending the message with an attribution line for the agent that wrote it.
5. Release the committed candidate through the repository entry point:
   `/opt/homebrew/bin/python3 scripts/deploy.py` from `~/Projects/sports-dev`.
   It holds `~/.config/keenroudy/release.lock` as a release lease, takes the ordinary
   run lock only to synchronize and promote, and runs every full Python/Node,
   clean-export, build/feed, payload/record/NBA/public-boundary/asset/SVG and real-slot
   offline rehearsal gate outside the posting lock.
   The clean-export gate is `/opt/homebrew/bin/python3 scripts/clean_export_tests.py`;
   its failure stops promotion just like either full suite. Each lock wait is bounded to
   fifteen minutes; never steal a legitimate lock. Dirty checkouts stop with changes
   preserved. Concurrent head changes or a rejected push require synchronization
   and all gates again, at most three attempts. Only the exact clean tested heads
   may fast-forward production and push. A failed gate stops promotion and preserves
   evidence; diagnose bounded causes before retrying. Do not substitute an ad hoc
   `/tmp` executor or the runtime ticket-release suite for these deployment gates.
   On a busy day the desk can commit faster than the gates finish and all three attempts race; then rerun with
   `--hold-run-lock`, which keeps the run lock for one full gate run (about 25 minutes, desk runs wait) so the
   tested heads cannot move. Every gate still runs.
   The returned `pushed-needs-hosted-live` receipt is not a successful deployment.
   If production contains stopped-run captures, inspect and preserve them using
   the existing capture/immutable-store recovery before retrying; never discard data.
6. Watch the publish run until it passes (`gh run watch <id> --exit-status`), then check the live site at phone
   width (375 px): no sideways scroll, no console errors, and no rendered `did not load` error state.

## Posts and graphics

Everything that goes to X, its exact words, its card and when it posts is in **`docs/POSTS.md`**, with example cards
in `docs/examples/` (Pick of the Day, player prop, lotto, ladder step, receipt, the Save this sheet). The short
version: tweets are short and human (the play, price and book, "I have it at 47.", the ask, @Playbook, the tag); every
play and house post carries its card (`scripts/pick_card.py`, drawn by the hosted build into `site/data/cards/`);
nothing posts until its card is live; no straight-play units on X (a receipt may identify a fun ticket as 0.25u);
new post types need the owner's yes. Preview before changing
anything: `python3 scripts/pick_card.py <pick id>`, `python3 scripts/x_post.py draft <pick id>`,
`run.sh py scripts/buffer_post.py plan`.

## Weekly review (Tuesdays, automatic)

A launchd job, `com.keenroudy.sports.review` (Tuesday 10:30 AM Eastern; copy in `deployment/mac/`), runs
`scripts/review.py`: it gathers the week from the desk's own records (run logs, the post log, the record, the ladder,
the GitHub runs, `line_timing.py`), has the local model select a brief from that evidence read-only, saves it to
`~/Library/Logs/KeenRoudy/review-<date>.md` (the facts in `review-packet-<date>.md`). The Tuesday desk run saves and
pushes the deterministic ten-line learning note; the review job uses `--no-push`, so the owner gets one weekly note,
not two. It changes no public record or published play. To run it by hand:
`~/.config/keenroudy/run.sh py scripts/review.py` (`--no-codex` for the packet only, `--no-push` to skip the phone,
`--codex` for an explicitly requested cloud review).

## When something breaks

- **"STOPPED: ... fails validation"**: a report broke a rule in `scripts/refresh.py validate_report`; the report is
  kept in `~/.config/keenroudy/failed/`. Fix the code that wrote it, test, deploy. Never edit the report to pass.
- **A run left files uncommitted** (`data/odds`, `data/prop-odds`): commit them as captures and push under the lock.
- **"git fetch raced another git client"**: another app refreshed the repo; the run retries by itself.
- **A post did not go out**: `run.sh py scripts/buffer_post.py reconcile` shows the error; the phone gets an alert.
- **The local model is down** (`curl -s localhost:11434/api/version`): the desk falls back to templates and rules.
- **The web researcher fails**: `codex login status`; the desk keeps running without it.
