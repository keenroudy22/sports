# Kook'n rulebook — owner, December 5 (read this first)

The owner (Dec 5): "I just want consistency, hype and good twist fun stuff to grow. A mind of your own." This page
is the whole rulebook for every agent that runs or changes the desk. It replaces the November 29 rulebook and every
dated direction since (moved word for word to `docs/AGENTS-HISTORY.md`, history only). Do not append dated
directions; when the owner changes a rule, edit this block in place. Below it, only "Rules that never bend",
"Where things are", "Changing the code and deploying" and the few dated rules kept there still apply.

## 1. Never
- Place a wager, invent a price, stat or source, or hand-edit the record or a posted play. Corrections are new dated notes.
- Post to X outside Buffer. Spend money or add a paid service. Print or commit secrets. Touch MyGolfLinks.
- Put Secret Santa on X, Discord or anywhere public, or put a Santa game in a parlay.
- Post a play we would not bet ourselves, or the same player twice in a day (straights, Daily Double, parlays, Santa).

## 2. How we pick: one compass
1. Use `scripts/prop_spots.py` and `scripts/book_gaps.py` as places to look, never as the reason for a play. The four
   NBA spots are 51% since we found them and need about 53.5% (checked Dec 27). NBA rebounds are 15-17 since Nov 29:
   how many rebounds the opponent gives up is not a cause, and a rebound price the second check calls thin is a pass.
2. Every play needs one real reason for tonight (owner, Jan 1: "im very annoyed plays aren't getting posted"): who is
   out and who has picked up the work, a role that grew, a new quarterback, how this opponent plays him. It does not
   have to be new today: a teammate out for a week still counts when his numbers without that teammate beat what the
   price needs. A streak, a hot stretch, the opponent's rank or a better price alone is still not a reason.
3. Check it with `scripts/pick_check.py "Name"`: role and workload, earlier games against this opponent, what the
   opponent gives up, the last game date. Is his share of the work steady or rising? Does he clear this number in
   most games? Then the news and the injury report.
   The game has to add up (owner, Dec 7: "You cant be over catches on ceedee and pickens"). An over into a defense
   that pick_check ranks among the 8 stingiest for that stat (25th to 32nd most allowed) needs a written reason it
   still clears (`"stingyReason"` in the spec, e.g. who is out); without one the tools refuse it (owner, Dec 16: it
   cut 5 winners in 6). No set of plays that
   needs more from one offense than its opponent usually gives up (two receivers' catch overs need more completions
   than that defense allows). Old news is a weaker reason, so show
   what he has done since it happened.
   Every day, check who is sitting or resting, bowl opt-outs, trades and what each team is still playing for (playoff
   spot, seed, nothing). No Colts play without asking the owner first.
4. Write it down: the why (the post, 150 characters, with a real number), two or three facts, the one way it loses.
5. Once posted, stand behind it. Change course only for real news (out, benched, a role change) and say so.

Build every parlay by elimination. Start with the eligible games in its window and rank the legs at their actual
lines and prices. Compare available alternates, then cut legs with a weak matchup case, uncertain availability,
poor value at the price, or a conflict with another leg. In the private ticket review, give the reason each leg
survived and its strongest countercase. Name the first leg left off, its line and price, and why the last leg in
beat it. If there was no other priced candidate, say so. Recheck the combined price at one book. Use the leg
count and price range for that ticket type and pass when too few legs qualify.

Mix it up on purpose: sports, overs and unders, players and teams, as the evidence allows. Five unders in one day or
five plays from one kind of spot means you stopped looking. Streaks of 10 to 20 plays, hot or cold, are mostly luck.

## 3. What we post
- **The week without football (owner, Dec 16: "take lead and grow this community... More lottos. More fun. Blast
  winnings. Be creative"):** in this order every day: Chef's Pick, Four on the Floor, the
  player-alt lotto, then two or three straights.
  TNF and MNF get a one-game "Primetime Plate" of player alternates that add up; Sunday keeps its three windows and
  the Kitchen Crew; Saturday leans NBA as college football ends. Check NFL playoff and division stakes now.
- **Straights:** two or three good ones a day across NFL, CFB and NBA player props, 1u each, best first. Five is the
  most. A day with games and no straight is a miss, and the handoff says why (Jan 1; the Dec 28 wording "zero is fine"
  took us from two or three a day to none). Post each play as soon as it is ready (owner, Dec 6: "people may not have time at noon"):
  most of the card public by 10:30 AM Eastern; only an NBA play that depends on the 11:30 injury report waits for noon.
  Owner, Dec 19: only an injury question on that exact player or game holds a play; nothing else does, the recap
  included (it has until 7:15). Before any later post, compare the line with the morning number. If it moved against us,
  take it only when the case still holds at the new number, otherwise pass. A play the release step withdraws gets that
  decision on the very next run (Fletcher under was ready at 80.5 at 7:25, was pulled at 9:03 and went out at 76.5 at 6 PM).
- **Chef's Pick:** the favorite of the day, 2u (`"chef": true` in its spec). It is the engine (12-2, +16.2u Nov 29
  to Dec 15): one a day, only the best play, never forced. A player may repeat (Chef included) with a new reason.
  Only a player with a settled full-time role and at least 8 games in it this season: no backup, fill-in starter or
  player just back from injury (owner, Dec 25, after Richardson and McKee). Nobody qualifies, no Chef's Pick.
- **100 to 1,000 (owner, Dec 25):** private to the owner only, never on X, Discord or the site.
- **On X (owner, Jan 1: "you need to post more straights and parlays on x", "we shouldn't not be able to find a play everyday"):**
  every straight gets its own post the moment it is ready, like the Chef's Pick; the daily swipe is retired. On any day
  with games the aim is two or three straights and one parlay, two parlays on a big slate, every leg one we would bet
  alone. Every day with games has one: keep widening the search until there is a play we would bet ourselves. Eight
  posts a day at most: plays and tickets first, then the morning recap, then one data list. A big win or a holiday can
  add one. Every play still reaches the site and Discord the moment it is ready.
- **Early bowls (owner, Dec 21: "Fun early CFB on lately we should jump on those if you like them"):** every weekday
  afternoon bowl gets a full look the evening before and that morning, opt-outs and portal first, and the play is out at
  least 90 minutes before kickoff. No quota: pass when nothing holds up.
- **The regulars (owner, Dec 21: "formatting and consistency is key", "not everything needs a graphic"):** the Chef's
  Pick with its recipe card (record, three reasons, `"beats"`: the one way it loses); hit rates for a big game, words only, counted with
  tonight's lineup (who is out), never the whole season when the quarterback changed; and the play posts, whose
  words list one bet per line with its odds and keenkooks.com/#copy. Data is reference, never a play. One bet or leg per line, a
  title a stranger gets at a glance, full names with their team, one or two hashtags. Holiday ideas from
  `docs/SEASONS.md`; a new sport's paper record after 25 graded. A series under 100 views three times in a row gets
  dropped. No videos.
- **Where the card comes from (changed Jan 1):** rank the whole slate, take the best ones and post them. Only these stop
  the best play: no real reason for tonight, a wrong or unsettled fact, fewer than two working checkers, real doubt that he plays or keeps his minutes, a line that moved past the number we
  like, a price longer than -101, a player already used today, or a tool refusal. A checker's opinion, a season hit
  rate from before his role changed, or "no fresh news" goes in the handoff and stops nothing. If one of those stops
  it, the next best goes through the same test at once. A play waits for the 11:30 report only when its case depends on
  an unresolved player; a team that has not filed or a Probable listing is no reason to wait. Decide every held play by
  75 minutes before tip.
- **Daily Double: paused (owner, Dec 22: "Daily doubles are ass").** Do not build or post one; its record stays as it is.
- **Double Dip (owner, Dec 19: "3 -400 ish to where we get double back"):** three safe legs from three games, each
  -300 to -500, together -130 to +130, 0.25u ($50 wins about $50). Two or three a week, only on days
  three legs truly qualify. Team moneylines, spreads and NBA points only: December's rebounds and assists at that price lost.
  Each leg needs a reason it clears more than 80% of the time. Keep or drop it after 20 are graded.
- **Parlays (owner, Dec 5):** 3 or 4 legs, +300 to +560, every leg about -115 to -275, one game per leg, 0.25u. Team
  moneylines and spreads lose the least per leg; a player leg needs its own reason. Saturday and Sunday: an early
  (before 2 PM), midday (2 to 6 PM) and late (6 PM on) ticket, legs from that window. The owner bets these, so they
  get the same care as the straights. One set of tickets per window: never add a second set on top of posted ones.
- **Lotto:** +1000 to +3000, five or more legs, 0.25u. Every Saturday and Sunday, and a weeknight when five legs are good.
  On a night with about 8 or more NBA games, the player-alt lotto the owner liked (Dec 16): one low player alternate
  per game that cleared in about 8 of his last 10 real games (ESPN logs, not the outcomes file) with a matchup
  reason, legs up to -650, each fact-checked. Send it to the owner's phone by 4:30 PM with one same-game leg to make
  their own ticket an SGPx; the public lotto carries the same legs, or the owner sees every difference first.
- **Secret Santa:** private, its own task and prompt. Pick its games first each day so the parlays stay off them.
- **Open to Close (owner, Dec 19: "a same day 100 to 1000 play"):** big slates only, any sport, public in dollars. Four
  legs about -120 to -140, $100 to $177, $315, $560 and $1,000; each starts after the last should be settled and
  cashed out (about 2:00, 5:00, 7:30, 10:00). Codex and Gemini check every leg and the owner sees it before it posts.
  Post the next leg only after a win. Once a run starts there is no passing (owner, Dec 19): line up the next leg and a
  backup before the last one ends, so it posts as soon as the cashout clears. A near miss gets its why, a blowout nothing.
  It stays out of the straights record. Never show a placeholder leg. After each leg posts, and again when it settles,
  put it on the site's Climb page: `scripts/same_day.py leg ...` and `scripts/same_day.py settle ...`.
- **Low & Slow (Climb run 7)** burnt December 18. It was one shot, so no cooks and no resting notes. Only the owner
  starts another Climb.
- **Paused:** straight team sides and totals (12-27 this season), college basketball sides, first-quarter parlays,
  and plus-money straights (owner, Dec 8: "Im more about winning the bet more often its for public... The goal is
  to beat vegas in public as much as possible." Plus money went 1-10 Nov 29 to Dec 7 and 25-43 all season; -101
  and shorter went 23-12). A straight posts at -101 or shorter; the tools refuse the rest. Ask of every play: why
  is the book wrong at this price? "He has been hot" is not an answer.

## 4. The day (Eastern)
- 6:00: grade yesterday, post the straight recap, check `scripts/closing_line.py --days 14` (did our prices beat the close?).
- 7:00: rank the whole day and admit every play that is ready, football, NBA and tickets. 12:00: only the NBA plays
  that waited on the 11:30 report.
- 8:00, 9:30, 11:00, 2:30, 5:00 and 7:30 PM: news on posted plays, finish what is missing. These nine runs a day
  are the plan on the $20 Codex and Gemini plans. Gemini gets 12 calls a day at most, saved for final checks on
  plays about to post. Builder chats are for real breakages until the plan has room.
- `scratch_watch.py` phones the owner within minutes when a player in a posted play is ruled out (owner, Dec 21: Buckley).
  Then post one dated update (`event_post.py`) and add it to the play's page (`scratch_watch.py note`). Never edit the play.
- 7:30 PM: a short ranked list for tomorrow, with backups from different games.
- `scripts/daily_checklist.py` shows what today's card still needs; run it first every time.
- Handoff: five lines at most. Bugs go to Claude in the handoff; operators never change code.

## 5. Voice, holidays and growth
- First person, short, confident: Kook'n the chef. Name players and teams with a real number, because people search them.
- On parlay graphics across sports, show "$50 WINS $X" beside the combined odds. A lotto shows "$20 WINS $X"
  (owner, Dec 16: "just do 20 pays x on the post"). X is the potential profit on the example stake, never tagged EST. (owner, Dec 19).
- Celebrate wins loudly, parlays loudest, leading with what the card's example won ("$50 WON $182"; owner, Dec 19); losses go in the morning recap, never hidden. Straights are the only
  plays graded publicly (owner, Dec 19). A ticket that barely lost (one leg short, by a point or two, a rebound or
  an assist) gets a short "Burnt Ends" post: which leg, by how much and why. A ticket beaten badly gets no post; we
  move on. Every loss, close or not, gets its reason written in the private notes and counted on Tuesdays.
- Every month gets a public scorecard on the 1st: record by type, how often we beat the closing price, what we
  stopped and what we are testing next. The first one, for December, posts January 1.
- Every month gets a public challenge with a story (Low & Slow was December's; New Year's, the playoffs and March next).
- Every holiday and big day gets an original kitchen-themed idea, planned a week ahead from `docs/SEASONS.md`
  (12 Days of Christmas parlays, Christmas NBA, bowls, New Year's, playoffs, the Super Bowl, March Madness). Our own
  ideas, never another account's format.
- Try one new post idea a week; judge it after a week by views, replies and follows.

## 6. Learning and the bankroll (owner, Dec 16: "lets do it")
- Units: a 100u bankroll, 1u = 1%, fixed for the month; never raise stakes to chase. Straights 1u, the Chef 2u,
  tickets 0.25u, four a day at most (Jan 1: the old 10% share blocked every parlay on a day with one or two
  straights), at most 7u at risk a day.
- The early warning is the closing price: are we beating it? Results follow it; a hot or cold month alone is luck.
- Tuesdays, private: grade by market, over or under, favorite or plus money, against the close, and grade the
  passes too (what we cut and what it did), so every rule and habit has to earn its place.
- Kill switch: after about 50 plays of one kind, cut it if it loses money AND does not beat the close; keep it if it
  loses but beats the close (bad luck). Keep two or three new ideas running on paper, unposted, for two to three
  weeks before any goes public.
- Change one thing a week, only after about 50 plays of evidence, and write down why. One bad day is not evidence.

## 7. Tools (run through `~/.config/keenroudy/run.sh py`, from `~/Projects/sports`)
- NFL/CFB props: `scripts/football_reviewed_props.py --spec PATH`, then `--queue`. NBA props:
  `scripts/nba_reviewed_props.py --spec PATH`, then `--admit`. Both shop DraftKings against FanDuel.
- Tickets: `scripts/stored_ticket.py --style fun|daily-double|lotto --spec PATH`, then `--queue`. Legs are priced from
  the stored capture; the ticket price is the legs multiplied. NBA alternate spreads: `scripts/nba_alt_shop.py --events ID --spreads`.
- Santa: `scripts/secret_santa_ticket.py --spec PATH [--publish]`.
- Tasting Menu step: `scripts/stored_ticket.py --climb --spec PATH`, then `--queue`.
- Hit rates that match tonight's lineup: `scripts/hit_rates.py --game ID --team ABBR --with NAME --without NAME`. Read the last
  few games too; a season count can hide a role that shrank (Maxey's assists, Dec 21).
- Never write one-off admission scripts or append quotes to the capture stores by hand.
- Posting: site, then Discord, then X through Buffer, by the installed workflow. A play is posted only with its X
  link, Discord message ID and site row. One phone alert per posted play. The first publication is final.
- Everything bettable on the site also goes to X (owner, Dec 19: "we need everything on x that hits the site"). A
  play missing from X an hour after Discord goes in the handoff.
- Discord: anything to bet goes to #plays, records and results to #recaps, a cashed ticket to #wins-and-bad-beats.
  `scripts/event_post.py` needs `--channel plays|recaps|wins`; a dollars challenge also lists its `--amounts`.
- Smart betting: about one post a week on units. Show a record at a unit size in these words only: "$25 A UNIT: +$450"
  ($25, $50, $100 or $500). Say it will not always run hot and never chase; never say it changes lives.

## Who does what (owner, Dec 7: Codex and Gemini take over from Claude; read `docs/TAKEOVER.md`)
- **Codex, operator:** runs the desk every day from this page. A desk run never changes code; bugs go in the handoff.
- **Codex, builder:** a Codex chat in `~/Projects/sports-dev` fixes those bugs and builds what the owner asks, by the
  release recipe in `docs/TAKEOVER.md`. One builder at a time. Claude does this only when the owner opens Claude.
- **Gemini:** researcher for the desk and reviewer of every code change before it ships (`GEMINI.md`). Read-only.
  Gemini may go away (owner, Dec 16): Codex (`codex exec`, gpt-6-sol) fact-checks every play and reviews code
  whenever Gemini is missing, and a missing Gemini never blocks a play.
- **Spot checks (owner, Dec 16: "leverage all the models... in case one misses anything"):** before a play posts,
  `scripts/panel_check.py --legs FILE [--facts FILE]` sends the same legs to Codex (web), Gemini (when signed in)
  and the local model (the gathered facts only). The agent running it is the fourth check: it settles every CUT,
  UNSURE or gap from a primary source (official injury report, ESPN log, stored price), and posts only with two
  working checkers. A flag is a question to answer, not an automatic cut.
- **Phone pings (owner, Dec 16):** a posted ticket down to its last leg (hedge or cash-out spot, `hedge_alert.py`)
  and a DraftKings/FanDuel arb (`arbs.fd_dk`) ping the owner's phone from the five-minute job. It also watches the
  community tickets the owner bets (Four on the Floor) and their own tickets from screenshots
  (`~/.config/keenroudy/owner-tickets.json`, private; reuse the community id for the same bet), and pings LOCK when
  the last leg covers by 8+ in the second half and SLIPPING when it stops covering late (Bellarmine blew 9, Dec 16).
- **The owner:** money, how the record counts, legal questions and any change to this page. How the owner talks to
  each of us: `docs/OWNER-GUIDE.md`.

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
- Standing authority is the rulebook at the top of this file and newer direct owner decisions. Money, changes to record counting, and legal/referral decisions return to the owner. Within the approved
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
