# What the kitchen learned, 2026-12-01

10348 recorded candidate rows, 7683 distinct game/side/player observations, 10144 graded. Closing line value is how far the market moved toward our side by kickoff; it is the first thing learning trusts.

## Changes this week

- **Climb/alternate-offers** ladderSegments: 0 to 0. Weekly stored pregame alternate offers versus official final boxes.
- **CFB/prop** calibration: 0.16 to 0.18. Calibrated chances predicted the later record better than the raw ones.
- **NFL/prop** calibration: 0.09 to 0.07. Calibrated chances predicted the later record better than the raw ones.
- **researcher** domains: {'preferDomains': ['si.com', 'on3.com', 'abqjournal.com', 'sports.yahoo.com', 'philadelphiaeagles.com', 'chicagobears.com', 'fausports.com', 'ballstatesports.com'], 'avoidDomains': ['startribune.com', 'storage.googleapis.com']} to {'preferDomains': ['si.com', 'on3.com', 'sports.yahoo.com', 'abqjournal.com', 'chicagobears.com', 'philadelphiaeagles.com', 'fausports.com', 'ballstatesports.com'], 'avoidDomains': ['goduke.com', 'startribune.com', 'storage.googleapis.com']}. Which sites the researcher cites keep checking out.
- **CFB/prop:rushYds** twoWay.trust: 1.009 to 0.971. CFB/prop:rushYds trust 1.01 to 0.97.
- **NFL/moneyline** twoWay.trust: 1.063 to 1.035. NFL/moneyline trust 1.06 to 1.03.
- **NFL/prop:car/plus_money** twoWay.trust: 0.93 to 0.96. NFL/prop:car/plus_money trust 0.93 to 0.96.
- **NFL/prop:passYds** twoWay.trust: 0.954 to 0.904. NFL/prop:passYds trust 0.95 to 0.90.
- **NFL/prop:rushYds** twoWay.trust: 0.75 to 0.793. NFL/prop:rushYds trust 0.75 to 0.79.
- **NFL/total/plus_money** twoWay.trust: 0.965 to 0.989. NFL/total/plus_money trust 0.96 to 0.99.

## Direction changes

Owner-approved bounded moves (2026-10-07): they only tighten, pause, shift weight between approved categories, or restore what they tightened. Nothing loosens below the Oct 7 baseline, no market is added, and the record and published plays are untouched.

Applied:
- none

In force now:
- NFL totals: paused as a best bet since 2026-10-08 (research and shadow only); edge bar +8 since None

Report only (nothing loosens):
- Diagnostic only after October31 owner reset: Weekend card back to 5 best bets (since the cut 25-24, 51% vs 49% break-even).
- Diagnostic only after October31 owner reset: Fun tickets back to their usual shape (3 wins in the next 8).
- No Climb rung for 6 straight days with 2+ games. Nothing was loosened.

## Segments (published since their last change)

- CFB/moneyline (min edge 1): published 2-4, -2.40u; near misses 0-0, +0.00u
- CFB/moneyline/plus_money (min edge 1): published 0-8, -8.00u; near misses 0-0, +0.00u
- CFB/parlay/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- CFB/prop:passYds (min edge 5): published 2-0, +1.88u; near misses 3-9, -6.37u
- CFB/prop:rec (min edge 5): published 2-0, +2.20u; near misses 5-11, -6.56u
- CFB/prop:rec/plus_money (min edge 5): published 5-4, +2.04u; near misses 0-0, +0.00u
- CFB/prop:recYds (min edge 5): published 2-1, +0.70u; near misses 12-10, +0.63u
- CFB/prop:recYds/plus_money (min edge 5): published 0-0, +0.00u; near misses 0-0, +0.00u
- CFB/prop:rushYds (min edge 5): published 1-2, -1.12u; near misses 13-11, +0.39u
- CFB/prop:rushYds/plus_money (min edge 5): published 2-0, +2.08u; near misses 0-0, +0.00u
- CFB/spread (min edge 1): published 1-2, -1.05u, closing line value -0.17 points (90% -0.33 to +0.00, n 3); near misses 0-0, +0.00u
- CFB/spread/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- CFB/total (min edge 1): published 17-20, -4.10u, closing line value +0.19 points (90% -0.12 to +0.54, n 37); near misses 0-0, +0.00u
- CFB/total/plus_money (min edge 1): published 1-1, +0.00u, closing line value -2.00 points (90% -2.00 to -2.00, n 2); near misses 0-0, +0.00u
- NFL/moneyline (min edge 1): published 1-0, +0.93u; near misses 0-0, +0.00u
- NFL/moneyline/plus_money (min edge 1): published 0-1, -1.00u; near misses 0-0, +0.00u
- NFL/parlay/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/prop:att (min edge 5): published 2-0, +1.94u, closing line value +0.00 points (90% +0.00 to +0.00, n 1); near misses 0-0, +0.00u
- NFL/prop:att/plus_money (min edge 5): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/prop:car (min edge 5): published 1-2, -1.10u, closing line value +0.00 points (90% +0.00 to +0.00, n 3); near misses 0-0, +0.00u
- NFL/prop:car/plus_money (min edge 5): published 1-2, -0.96u, closing line value -0.67 points (90% -1.00 to -0.33, n 3); near misses 0-0, +0.00u
- NFL/prop:cmp (min edge 5): published 0-1, -1.00u, closing line value +0.00 points (90% +0.00 to +0.00, n 1); near misses 0-0, +0.00u
- NFL/prop:cmp/plus_money (min edge 5): published 0-2, -2.00u, closing line value +0.00 points (90% +0.00 to +0.00, n 2); near misses 0-0, +0.00u
- NFL/prop:passYds (min edge 5): published 0-0, +0.00u; near misses 0-1, -1.00u, closing line value -8.00 points (90% -8.00 to -8.00, n 1)
- NFL/prop:rec (min edge 5): published 5-2, +2.76u, closing line value +0.00 points (90% +0.00 to +0.00, n 6); near misses 0-1, -1.00u, closing line value +0.00 points (90% +0.00 to +0.00, n 1)
- NFL/prop:rec/plus_money (min edge 5): published 8-13, -3.24u, closing line value +0.00 points (90% +0.00 to +0.00, n 21); near misses 0-0, +0.00u
- NFL/prop:recYds (min edge 5): published 9-3, +5.37u, closing line value +0.64 points (90% -0.18 to +1.64, n 11); near misses 3-1, +1.76u, closing line value +0.75 points (90% -1.50 to +3.00, n 4)
- NFL/prop:recYds/plus_money (min edge 5): published 1-1, +0.05u, closing line value -2.00 points (90% -2.00 to -2.00, n 2); near misses 0-0, +0.00u
- NFL/prop:rushYds (min edge 5): published 0-3, -3.00u, closing line value -1.33 points (90% -3.33 to +1.00, n 3); near misses 0-0, +0.00u
- NFL/prop:rushYds/plus_money (min edge 5): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/spread (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/spread/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/total (higher-bar caution): published 0-4, -4.00u, closing line value -0.50 points (90% -1.00 to +0.12, n 4); near misses 25-22, +1.23u, closing line value +0.19 points (90% +0.00 to +0.41, n 47)
- NFL/total/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u

## Two-way Autopilot learning

- Applied trust:CFB/prop:rushYds: CFB/prop:rushYds trust 1.01 to 0.97.
- Applied trust:NFL/moneyline: NFL/moneyline trust 1.06 to 1.03.
- Applied trust:NFL/prop:car/plus_money: NFL/prop:car/plus_money trust 0.93 to 0.96.
- Applied trust:NFL/prop:passYds: NFL/prop:passYds trust 0.95 to 0.90.
- Applied trust:NFL/prop:rushYds: NFL/prop:rushYds trust 0.75 to 0.79.
- Applied trust:NFL/total/plus_money: NFL/total/plus_money trust 0.96 to 0.99.
- Waiting for a second Tuesday: trust:CFB/moneyline (CFB/moneyline trust 0.95 to 0.97).
- Waiting for a second Tuesday: trust:CFB/moneyline/plus_money (CFB/moneyline/plus_money trust 0.94 to 0.89).
- Waiting for a second Tuesday: trust:CFB/prop:passYds (CFB/prop:passYds trust 0.87 to 0.89).
- Waiting for a second Tuesday: trust:CFB/prop:rec (CFB/prop:rec trust 0.93 to 0.96).
- Waiting for a second Tuesday: trust:CFB/prop:recYds (CFB/prop:recYds trust 1.01 to 1.00).
- Waiting for a second Tuesday: trust:CFB/total/plus_money (CFB/total/plus_money trust 1.00 to 1.01).
- Waiting for a second Tuesday: trust:NFL/prop:att (NFL/prop:att trust 0.96 to 0.91).
- Waiting for a second Tuesday: trust:NFL/prop:car (NFL/prop:car trust 0.88 to 0.92).
- Waiting for a second Tuesday: trust:NFL/prop:cmp (NFL/prop:cmp trust 1.07 to 1.02).
- Waiting for a second Tuesday: trust:NFL/prop:cmp/plus_money (NFL/prop:cmp/plus_money trust 0.94 to 0.93).
- Waiting for a second Tuesday: trust:NFL/prop:rec/plus_money (NFL/prop:rec/plus_money trust 1.00 to 0.98).
- Waiting for a second Tuesday: trust:NFL/prop:recYds (NFL/prop:recYds trust 0.98 to 0.96).
- Waiting for a second Tuesday: trust:NFL/prop:recYds/plus_money (NFL/prop:recYds/plus_money trust 1.09 to 1.06).
- Waiting for a second Tuesday: trust:NFL/spread (NFL/spread trust 0.95 to 0.96).
- Waiting for a second Tuesday: trust:NFL/spread/plus_money (NFL/spread/plus_money trust 1.03 to 0.99).

## Player chances

- CFB/prop: 5324 graded projections; our favoured side came in 52.8% against a raw 60.5%; tested shrink k 0.18 (previous: 0.16).
- NFL/prop: 6065 graded projections; our favoured side came in 50.9% against a raw 61.4%; tested shrink k 0.07 (previous: 0.09).

## What each rule refused

- bar-4: 109 graded, 52-57, -12.39u, closing line value -0.01 points (90% -0.46 to +0.39, n 35)
- best_quote_by_ev: 227 graded, 91-134-2, -53.94u, closing line value -0.42 points (90% -0.59 to -0.26, n 222)
- card_cap: 1746 graded, 892-848-6, -50.72u, closing line value +0.10 points (90% +0.04 to +0.16, n 1312)
- cfb_jurisdiction: 47 graded, 25-22, +1.20u, closing line value -0.37 points (90% -0.77 to +0.05, n 31)
- daily_exposure: 1487 graded, 753-731-3, -93.53u, closing line value +0.01 points (90% -0.05 to +0.07, n 1153)
- expiry_ok: 20 graded, 12-8, +2.51u
- fresh_quote: 547 graded, 307-240, -14.17u, closing line value +0.05 points (90% -0.11 to +0.20, n 168)
- held: 3122 graded, 1633-1473-16, -86.91u, closing line value -0.09 points (90% -0.14 to -0.04, n 1474)
- lean_daily_cap: 26 graded, 11-15, -4.67u, closing line value -0.50 points (90% -0.86 to -0.14, n 26)
- lean_edge: 8 graded, 3-5, -2.26u, closing line value -1.25 points (90% -2.62 to -0.12, n 8)
- lean_nothing_against: 527 graded, 259-266-2, -34.19u, closing line value +0.11 points (90% -0.00 to +0.23, n 522)
- learned_pause: 272 graded, 113-154-5, -49.22u, closing line value -0.14 points (90% -0.29 to +0.02, n 272)
- longshot_one_per_day: 0 graded, 0-0, +0.00u
- moneyline_projection_agreement: 389 graded, 113-276, -46.85u
- not_duplicate: 72 graded, 28-44, -16.75u, closing line value +0.10 points (90% -0.08 to +0.29, n 64)
- one_book: 3183 graded, 1646-1531-6, -209.45u, closing line value +0.12 points (90% +0.05 to +0.19, n 1607)
- plan_selection: 2730 graded, 1330-1396-4, -240.06u, closing line value +0.13 points (90% +0.08 to +0.18, n 2585)
- player_overlap: 121 graded, 71-50, +14.03u, closing line value +0.19 points (90% -0.09 to +0.47, n 102)
- player_projection_sanity: 2 graded, 2-0, +1.43u, closing line value +0.00 points (90% +0.00 to +0.00, n 1)
- prop_calibrated_value: 1091 graded, 556-535, -66.78u, closing line value +0.47 points (90% +0.37 to +0.56, n 805)
- prop_context: 28 graded, 6-22, -14.82u, closing line value -0.21 points (90% -0.46 to -0.04, n 24)
- prop_injury_clear: 33 graded, 15-18, -4.13u, closing line value +0.21 points (90% -0.24 to +0.73, n 33)
- prop_market_not_trailing: 723 graded, 371-352, +6.72u, closing line value +0.47 points (90% +0.37 to +0.58, n 719)
- prop_not_in_longshot: 162 graded, 88-74, +5.65u, closing line value +0.14 points (90% -0.09 to +0.37, n 132)
- prop_one_per_player: 16 graded, 9-7, +1.09u, closing line value +0.00 points (90% -0.64 to +0.64, n 11)
- prop_price_floor: 5 graded, 2-3, -2.15u, closing line value +0.67 points (90% +0.00 to +1.00, n 3)
- prop_raw_edge: 127 graded, 62-65, -20.21u, closing line value +0.00 points (90% -0.06 to +0.06, n 84)
- prop_settled_role: 93 graded, 35-58, -27.33u, closing line value +0.00 points (90% -0.25 to +0.26, n 92)
- prop_window_cap: 160 graded, 78-82, -16.01u, closing line value +0.31 points (90% +0.12 to +0.50, n 160)
- qb-change-recent: 39 graded, 14-25, -12.69u, closing line value -0.06 points (90% -0.32 to +0.21, n 34)
- qb_available: 43 graded, 15-27-1, -12.90u, closing line value +0.16 points (90% -0.30 to +0.59, n 43)
- side_in_private_review: 2 graded, 1-1, -0.26u
- straight_price_margin: 64 graded, 23-41, -18.68u, closing line value -0.17 points (90% -0.29 to -0.05, n 58)
- ticket_research: 0 graded, 0-0, +0.00u
- totals_policy: 195 graded, 92-103, -16.92u, closing line value +0.02 points (90% -0.14 to +0.16, n 195)
- two_sided_straight: 22 graded, 9-13, -4.47u, closing line value +0.36 points (90% -0.04 to +0.73, n 22)
- withdrawn_quote: 8 graded, 4-4, +0.97u, closing line value +0.00 points (90% +0.00 to +0.00, n 7)
- x_window: 865 graded, 456-405-4, -22.30u, closing line value +0.03 points (90% -0.06 to +0.12, n 308)

## The judge

- published: 144 graded, 65-79, -14.17u, closing line value -0.02 points (90% -0.22 to +0.17, n 104)
- argues against: 32 graded, 9-23, -13.84u, closing line value +0.02 points (90% -0.31 to +0.36, n 29)
- rule of thumb: 1940 graded, 1021-907-12, -36.53u, closing line value -0.07 points (90% -0.13 to -0.02, n 1008)
- unsure: 10 graded, 4-6, -2.32u, closing line value -1.10 points (90% -1.70 to -0.50, n 10)

## Sources the researcher cited

- 1069thefan.com: 7 of 8 checked out
- 146.freechallenge.14.racing.cbssports.com: 0 of 2 checked out
- 49ers.com: 6 of 7 checked out
- abc7.com: 1 of 1 checked out
- abcnews.com: 2 of 2 checked out
- abqjournal.com: 30 of 34 checked out
- accsports.com: 4 of 5 checked out
- admin.theacc.com: 3 of 5 checked out
- ajc.com: 8 of 8 checked out
- amp.nfl.com: 5 of 8 checked out
- aol.com: 3 of 3 checked out
- appstatesports.com: 4 of 4 checked out
- arizonasports.com: 10 of 10 checked out
- arizonawildcats.com: 7 of 8 checked out
- astateredwolves.com: 2 of 2 checked out
- atlantafalcons.com: 4 of 4 checked out
- attheroost.com: 3 of 3 checked out
- azcardinals.com: 6 of 7 checked out
- azdesertswarm.com: 2 of 2 checked out
- ballstatesports.com: 15 of 17 checked out
- baylorbears.com: 4 of 6 checked out
- bceagles.com: 1 of 1 checked out
- bengals.com: 10 of 13 checked out
- bgsufalcons.com: 2 of 2 checked out
- bigten.org: 2 of 2 checked out
- bluehens.com: 3 of 3 checked out
- boston.com: 3 of 3 checked out
- buffalobills.com: 15 of 15 checked out
- bythebelt.com: 1 of 1 checked out
- ca.sports.yahoo.com: 1 of 1 checked out
- cbssports.com: 1 of 1 checked out
- cfb-model-lab.vercel.app: 3 of 3 checked out
- chicagobears.com: 22 of 23 checked out
- chiefs.com: 2 of 2 checked out
- clemsontigers.com: 1 of 1 checked out
- clevelandbrowns.com: 7 of 9 checked out
- clickondetroit.com: 2 of 2 checked out
- cmuchippewas.com: 7 of 7 checked out
- colts.com: 4 of 6 checked out
- commanders.com: 9 of 12 checked out
- conven.org: 7 of 7 checked out
- csurams.com: 4 of 4 checked out
- cubuffs.com: 2 of 3 checked out
- cuse.com: 3 of 4 checked out
- d1hg55pco9dr97.cloudfront.net: 1 of 1 checked out
- d1iubivivot1gj.cloudfront.net: 2 of 2 checked out
- d1tacpi2k4cwvj.cloudfront.net: 2 of 3 checked out
- d3h8hkdb4o069q.cloudfront.net: 2 of 2 checked out
- dailyillini.com: 2 of 2 checked out
- dailylobo.com: 1 of 1 checked out
- dallascowboys.com: 7 of 9 checked out
- data.clemsontigers.com: 0 of 2 checked out
- davecampbells.com: 3 of 3 checked out
- db5y6jlvyeaqj.cloudfront.net: 5 of 5 checked out
- denverbroncos.com: 9 of 10 checked out
- denvergazette.com: 10 of 10 checked out
- deseret.com: 7 of 7 checked out
- detroitlions.com: 2 of 2 checked out
- df5u1lzgdv707.cloudfront.net: 3 of 3 checked out
- ecupirates.com: 2 of 2 checked out
- espn.com: 6 of 6 checked out
- evanscutchmorepress.com: 3 of 3 checked out
- expressnews.com: 5 of 7 checked out
- fausports.com: 15 of 18 checked out
- fightingillini.com: 1 of 1 checked out
- fiusports.com: 4 of 4 checked out
- floridagators.com: 9 of 10 checked out
- fox11online.com: 1 of 1 checked out
- fox32chicago.com: 1 of 1 checked out
- fox34.com: 2 of 2 checked out
- gamedaynd.com: 1 of 1 checked out
- gazette.com: 3 of 4 checked out
- georgiadogs.com: 9 of 9 checked out
- georgiastatesports.com: 2 of 2 checked out
- giants.com: 11 of 12 checked out
- goairforcefalcons.com: 3 of 3 checked out
- goarmywestpoint.com: 5 of 5 checked out
- goaztecs.com: 5 of 6 checked out
- gobearcats.com: 3 of 3 checked out
- gobearkats.com: 9 of 9 checked out
- gobison.com: 1 of 1 checked out
- goblueraiders.com: 6 of 6 checked out
- gobulldogs.com: 4 of 6 checked out
- gocards.com: 2 of 4 checked out
- goccusports.com: 3 of 3 checked out
- goducks.com: 1 of 1 checked out
- goduke.com: 1 of 5 checked out
- gofrogs.com: 1 of 1 checked out
- goheels.com: 8 of 10 checked out
- gohuskies.com: 2 of 2 checked out
- golobos.com: 2 of 2 checked out
- gophersports.com: 3 of 3 checked out
- gopsusports.com: 2 of 2 checked out
- gotigersgo.com: 12 of 12 checked out
- gousfbulls.com: 13 of 17 checked out
- goutsa.com: 5 of 6 checked out
- gowyo.com: 2 of 2 checked out
- gozips.com: 5 of 8 checked out
- hawkeyesports.com: 5 of 6 checked out
- hokiesports.com: 1 of 1 checked out
- hoosierhuddle.com: 5 of 6 checked out
- hornetsports.com: 5 of 5 checked out
- hottytoddy.com: 6 of 8 checked out
- houstonchronicle.com: 4 of 4 checked out
- houstontexans.com: 13 of 18 checked out
- huskers.com: 2 of 2 checked out
- insidethehall.com: 5 of 7 checked out
- iuhoosiers.com: 7 of 9 checked out
- jaguars.com: 10 of 11 checked out
- jaxstatesports.com: 7 of 7 checked out
- jmusports.com: 1 of 1 checked out
- kait8.com: 1 of 1 checked out
- kcci.com: 1 of 1 checked out
- kentstatesports.com: 12 of 13 checked out
- kolotv.com: 3 of 3 checked out
- kstatesports.com: 4 of 4 checked out
- ksuowls.com: 3 of 3 checked out
- kwqc.com: 1 of 1 checked out
- ky3.com: 2 of 2 checked out
- latechsports.com: 4 of 4 checked out
- libertyflames.com: 1 of 1 checked out
- march2thepod.substack.com: 3 of 3 checked out
- masslive.com: 0 of 1 checked out
- meangreensports.com: 6 of 9 checked out
- mgoblue.com: 7 of 7 checked out
- miamidolphins.com: 3 of 3 checked out
- miamihurricanes.com: 3 of 3 checked out
- miamiredhawks.com: 17 of 17 checked out
- miamistudent.net: 5 of 5 checked out
- minutemancommand.com: 0 of 3 checked out
- missouristatebears.com: 4 of 5 checked out
- mutigers.com: 2 of 4 checked out
- nationalfootballpost.com: 3 of 4 checked out
- navysports.com: 8 of 8 checked out
- nbcmiami.com: 0 of 2 checked out
- ncfootballnews.com: 2 of 2 checked out
- nevadawolfpack.com: 4 of 4 checked out
- neworleanssaints.com: 6 of 8 checked out
- newson6.com: 1 of 1 checked out
- newyorkjets.com: 3 of 3 checked out
- nfl.com: 9 of 12 checked out
- nmstatesports.com: 9 of 9 checked out
- nusports.com: 1 of 1 checked out
- odusports.com: 4 of 4 checked out
- ohiobobcats.com: 14 of 14 checked out
- okstate.com: 2 of 2 checked out
- olemisssports.com: 2 of 2 checked out
- on3.com: 49 of 59 checked out
- osubeavers.com: 3 of 5 checked out
- packers.com: 4 of 5 checked out
- panthers.com: 8 of 8 checked out
- patriots.com: 13 of 20 checked out
- philadelphiaeagles.com: 18 of 19 checked out
- phlsportsnow.com: 1 of 1 checked out
- pittsburghpanthers.com: 3 of 3 checked out
- purduesports.com: 2 of 2 checked out
- ragincajuns.com: 2 of 2 checked out
- raiders.com: 3 of 4 checked out
- riceowls.com: 1 of 1 checked out
- rolltide.com: 1 of 1 checked out
- s3.us-east-2.amazonaws.com: 2 of 2 checked out
- seahawks.com: 15 of 17 checked out
- secsports.com: 0 of 1 checked out
- seminoles.com: 0 of 1 checked out
- si.com: 113 of 125 checked out
- sicem365.com: 3 of 3 checked out
- sjsuspartans.com: 1 of 1 checked out
- smumustangs.com: 9 of 9 checked out
- soflobulls.com: 2 of 4 checked out
- soonersports.com: 14 of 14 checked out
- southernmiss.com: 6 of 7 checked out
- sports.ksl.com: 1 of 2 checked out
- sports.mynorthwest.com: 1 of 1 checked out
- sports.yahoo.com: 36 of 39 checked out
- staging-aws.sports.yahoo.com: 1 of 1 checked out
- startribune.com: 0 of 5 checked out
- statenews.com: 2 of 2 checked out
- static.clubs.nfl.com: 0 of 1 checked out
- steelers.com: 12 of 15 checked out
- storage.googleapis.com: 0 of 5 checked out
- sunbeltsports.org: 1 of 1 checked out
- sundevildaily.com: 1 of 1 checked out
- supertalk.fm: 3 of 3 checked out
- techlunchpail.com: 2 of 3 checked out
- temple-news.com: 0 of 2 checked out
- tennesseetitans.com: 5 of 9 checked out
- theacc.com: 12 of 12 checked out
- theclemsoninsider.com: 7 of 7 checked out
- thedailyhoosier.com: 3 of 4 checked out
- thekeyplay.com: 3 of 3 checked out
- thepostathens.com: 9 of 9 checked out
- therams.com: 18 of 24 checked out
- thescore.com: 4 of 4 checked out
- thesundevils.com: 8 of 8 checked out
- tide1009.com: 1 of 1 checked out
- toledoblade.com: 0 of 2 checked out
- troytrojans.com: 10 of 10 checked out
- tucson.com: 2 of 2 checked out
- tulanegreenwave.com: 2 of 2 checked out
- tulsahurricane.com: 9 of 11 checked out
- txst.com: 4 of 4 checked out
- uabsports.com: 3 of 3 checked out
- ubbulls.com: 4 of 4 checked out
- ucfknights.com: 2 of 3 checked out
- uclabruins.com: 6 of 6 checked out
- uconnhuskies.com: 4 of 4 checked out
- uhcougars.com: 1 of 2 checked out
- ulmwarhawks.com: 3 of 3 checked out
- umassathletics.com: 6 of 6 checked out
- underdogdynasty.com: 9 of 10 checked out
- unlvrebels.com: 3 of 3 checked out
- usajaguars.com: 2 of 2 checked out
- usctrojans.com: 2 of 2 checked out
- usforacle.com: 1 of 2 checked out
- utahstateaggies.com: 1 of 1 checked out
- utahutes.com: 2 of 2 checked out
- utepminers.com: 4 of 5 checked out
- utrockets.com: 3 of 3 checked out
- utsports.com: 2 of 2 checked out
- vikings.com: 2 of 2 checked out
- virginiasports.com: 2 of 2 checked out
- wdrbwave.com: 2 of 2 checked out
- whsv.com: 4 of 4 checked out
- wjr.com: 2 of 2 checked out
- wkusports.com: 11 of 11 checked out
- wmubroncos.com: 0 of 2 checked out
- wndu.com: 3 of 3 checked out
- woub.org: 4 of 4 checked out
- wsbtv.com: 1 of 1 checked out
- wvmetronews.com: 5 of 5 checked out
- wvusports.com: 3 of 3 checked out
- www2.kusports.com: 3 of 3 checked out

## Posts

- reason kind injury: 7 posts, 5.82 engagements per thousand views
- reason kind market: 1 posts, 4.26 engagements per thousand views
- reason kind none: 27 posts, 6.15 engagements per thousand views
- reason kind other: 12 posts, 5.75 engagements per thousand views
- reason kind role: 2 posts, 0.0 engagements per thousand views
- reason kind stats: 9 posts, 5.2 engagements per thousand views

## Which posts and which hours

- announcement: 1 posts, 0.0 engagements per thousand views
- book: 1 posts, 32.26 engagements per thousand views
- cashed: 29 posts, 7.01 engagements per thousand views
- cbb-pick: 2 posts, 9.06 engagements per thousand views
- community: 20 posts, 9.16 engagements per thousand views
- conversation: 4 posts, 22.6 engagements per thousand views
- menu: 4 posts, 0.0 engagements per thousand views
- nba-trial: 8 posts, 4.84 engagements per thousand views
- news: 1 posts, 0.0 engagements per thousand views
- play: 58 posts, 5.63 engagements per thousand views
- receipt: 35 posts, 6.41 engagements per thousand views
- research: 34 posts, 4.61 engagements per thousand views
- sheet: 8 posts, 2.66 engagements per thousand views
- before 9 AM: 23 posts, 5.14 engagements per thousand views
- 9 to 11 AM: 64 posts, 7.79 engagements per thousand views
- 11 AM to 2 PM: 57 posts, 5.45 engagements per thousand views
- 2 to 6 PM: 29 posts, 7.05 engagements per thousand views
- after 6 PM: 32 posts, 5.1 engagements per thousand views

## Card themes by the same post category

- book / legacy: 1 posts, 32.26 engagements per thousand views (small sample)
- cashed / legacy: 20 posts, 5.24 engagements per thousand views
- cbb-pick / legacy: 2 posts, 9.06 engagements per thousand views (small sample)
- community / legacy: 16 posts, 6.19 engagements per thousand views
- menu / legacy: 4 posts, 0.0 engagements per thousand views (small sample)
- nba-trial / legacy: 8 posts, 4.84 engagements per thousand views
- play / legacy: 58 posts, 5.63 engagements per thousand views
- receipt / legacy: 33 posts, 6.8 engagements per thousand views
- research / legacy: 28 posts, 5.6 engagements per thousand views
- sheet / legacy: 8 posts, 2.66 engagements per thousand views

## Matchup-supported leans

- 364 graded, distinct matchup-supported observations. Reporting only; this changes no gate.
- NFL/CFB: player defense-vs-position and opponent-quality splits are active.
- NBA/CBB: team projections are active; player defense-vs-position is not live yet.
- EPL/MLS: team-level score and market shadows only.
- MLB: scores and market collection only; no batter-vs-pitcher lean yet.
- NHL: scores and market collection only; no skater/goalie lean yet.
- NFL WR over recYds vs bottom-half defense: 20-18, -0.09u (n 38).
- NFL WR over rec vs bottom-half defense: 21-9, +9.77u (n 30).
- NFL WR under rec vs top 10 defense: 12-11, -2.11u (n 23).
- NFL WR under recYds vs top 10 defense: 14-8, +4.49u (n 22).
- NFL TE over recYds vs bottom-half defense: 9-13, -4.96u (n 22).
- NFL RB over rushYds vs bottom-half defense: 10-8, +0.88u (n 18).
- NFL RB over recYds vs bottom-half defense: 8-10, -2.64u (n 18).
- NFL QB over att vs bottom-half defense: 9-7, +0.67u (n 16).
- NFL QB under cmp vs top 10 defense: 7-6, +0.28u (n 13).
- NFL QB over cmp vs bottom-half defense: 7-6, +0.21u (n 13).
- NFL TE under rec vs top 10 defense: 9-3, +3.29u (n 12).
- NFL QB under passYds vs top 10 defense: 8-4, +3.14u (n 12).
- NFL RB over car vs bottom-half defense: 5-7, -2.77u (n 12).
- NFL QB over passYds vs bottom-half defense: 4-8, -4.44u (n 12).
- NFL TE over rec vs bottom-half defense: 4-8, -4.50u (n 12).
- NFL QB over rushYds vs bottom-half defense: 4-7, -3.49u (n 11).
- NFL RB under car vs top 10 defense: 7-3, +3.08u (n 10).
- NFL QB under att vs top 10 defense: 5-5, -0.54u (n 10).
- NFL RB over rec vs bottom-half defense: 5-5, -0.82u (n 10).
- NFL RB under rec vs top 10 defense: 4-4, -0.13u (n 8).
- NFL players over recYds vs bottom-half defense: 4-2, +1.65u (n 6).
- NFL players over rec vs bottom-half defense: 3-1, +2.03u (n 4).
- NFL RB under rushYds vs top 10 defense: 3-1, +1.67u (n 4).
- NFL players over rushYds vs bottom-half defense: 1-3, -2.12u (n 4).
- CFB WR under rec vs top-half defense: 3-0, +3.58u (n 3).
- NFL players under rec vs top 10 defense: 2-1, +0.29u (n 3).
- CFB WR over rec vs bottom-half defense: 2-0, +2.42u (n 2).
- NFL players under rushYds vs top 10 defense: 1-1, -0.07u (n 2).
- NFL players under recYds vs top 10 defense: 1-1, -0.09u (n 2).
- CFB RB over rushYds vs bottom-half defense: 1-0, +1.08u (n 1).
- NFL QB under rushYds vs top 10 defense: 1-0, +0.88u (n 1).
- NFL RB under recYds vs top 10 defense: 1-0, +0.88u (n 1).
- NFL TE under recYds vs top 10 defense: 1-0, +0.88u (n 1).
- NFL WR over rushYds vs bottom-half defense: 1-0, +0.88u (n 1).
- NFL QB under car vs top 10 defense: 1-0, +0.72u (n 1).
- CFB WR under recYds vs top-half defense: 0-1, -1.00u (n 1).
- NFL QB over car vs bottom-half defense: 0-1, -1.00u (n 1).
- NFL players under att vs top 10 defense: 0-1, -1.00u (n 1).
- NFL players over car vs bottom-half defense: 0-1, -1.00u (n 1).
- NFL players over passYds vs bottom-half defense: 0-1, -1.00u (n 1).
- NFL players under passYds vs top 10 defense: 0-1, -1.00u (n 1).

## Released multi-leg tickets

- 23 released and graded tickets. Unreleased ideas are excluded.
- Climb / 2-leg / all alternates: 5-3-0-0, -0.09u on 8 with stored units (n 8).
- Fun ticket / 2-leg / all alternates: 2-1-0-0, +0.28u on 3 with stored units (n 3).
- Climb / 1-leg / all alternates: 0-2-0-0, -0.50u on 2 with stored units (n 2).
- Climb / 2-leg / main lines: 1-0-0-0, +0.18u on 1 with stored units (n 1).
- Fun ticket / 4-leg / all alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 7-leg / all alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 8-leg / all alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 3-leg / main lines: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 5-leg / main lines: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 4-leg / mixed alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 5-leg / mixed alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 6-leg / mixed alternates: 1-0-0-0, +1.74u on 1 with stored units (n 1).
- Fun ticket / 3-leg / unclassified: 0-1-0-0, units unavailable (n 1).

## Engagement scorecard

- 205 measured posts; 134 human interactions across 31114 impressions; 4.31 per thousand.
- announcement: 1 posts, 0.0 per thousand (small sample)
- book: 1 posts, 32.26 per thousand (small sample)
- cashed: 29 posts, 8.02 per thousand
- cbb-pick: 2 posts, 8.96 per thousand (small sample)
- community: 20 posts, 2.97 per thousand
- conversation: 4 posts, 21.05 per thousand (small sample)
- menu: 4 posts, 0.0 per thousand (small sample)
- nba-trial: 8 posts, 4.63 per thousand
- news: 1 posts, 0.0 per thousand (small sample)
- play: 58 posts, 4.52 per thousand
- receipt: 35 posts, 6.39 per thousand
- research: 34 posts, 3.48 per thousand
- sheet: 8 posts, 3.76 per thousand

## The number against the close (season to date)

- CFB v1: 706 games, total miss 13.05 vs the close's 12.29
- CFB v2.0: 259 games, total miss 12.72 vs the close's 12.3
- CFB v2.1: 443 games, total miss 13.16 vs the close's 12.33
- NFL v1: 164 games, total miss 11.35 vs the close's 10.26
- NFL v2.0: 60 games, total miss 11.34 vs the close's 10.1
- NFL v2.1: 102 games, total miss 11.03 vs the close's 10.36

## Prop formula review

Earlier 60% of kickoff dates train; later dates test. Both error scores must improve. Repeated retrospective evaluation; future shadow results required before promotion. Counts are prop observations, not independent games; no ROI claim without captured prices.

p = 0.5 + k * (raw - 0.5); k = w*k_market + (1-w)*k_league; w = n_train/(n_train+300)

- CFB/prop:passYds: 419 earlier / 294 later observations; later-game squared probability error 0.2476 league / 0.2487 pooled; keep league formula.
- CFB/prop:rec: 656 earlier / 682 later observations; later-game squared probability error 0.2478 league / 0.2478 pooled; shadow candidate.
- CFB/prop:recYds: 1024 earlier / 872 later observations; later-game squared probability error 0.2496 league / 0.2497 pooled; keep league formula.
- CFB/prop:rushYds: 772 earlier / 605 later observations; later-game squared probability error 0.2510 league / 0.2516 pooled; keep league formula.
- NFL/prop:att: 195 earlier / 100 later observations; later-game squared probability error 0.2509 league / 0.2505 pooled; shadow candidate.
- NFL/prop:car: 348 earlier / 194 later observations; later-game squared probability error 0.2512 league / 0.2509 pooled; shadow candidate.
- NFL/prop:cmp: 196 earlier / 103 later observations; later-game squared probability error 0.2512 league / 0.2517 pooled; keep league formula.
- NFL/prop:passYds: 189 earlier / 99 later observations; later-game squared probability error 0.2511 league / 0.2507 pooled; shadow candidate.
- NFL/prop:rec: 1176 earlier / 699 later observations; later-game squared probability error 0.2495 league / 0.2490 pooled; shadow candidate.
- NFL/prop:recYds: 1176 earlier / 695 later observations; later-game squared probability error 0.2500 league / 0.2500 pooled; keep league formula.
- NFL/prop:rushYds: 578 earlier / 317 later observations; later-game squared probability error 0.2495 league / 0.2498 pooled; keep league formula.


## Silent results shadows

- These observations changed no play, card, post, record, gate or request budget.
- R0: 10339 raw rows, 7679 distinct
- R1: observation active; public behavior unchanged
- R2: observation active; public behavior unchanged
- R3: 11 prop markets observed
- R4: observation active; public behavior unchanged
- R5: 0 heavy alternates observed; default unchanged
- R6: observation active; public behavior unchanged
- R7: observation active; public behavior unchanged
