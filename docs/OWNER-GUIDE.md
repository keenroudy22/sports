# How to talk to Kook'n's helpers (for the owner)

You don't need special words. Talk to them like you talk to Claude. A few habits make them much better.

## Which one to open
| You want | Open | Where |
|---|---|---|
| Today's plays, a parlay, the Tasting Menu, "why did X happen?" | **Codex** | Codex app, project **Kook'n** |
| A bug fixed or something new built | **Codex** (a new chat) | Codex app, project **Kook'n**: "work in ~/Projects/sports-dev" |
| A second opinion on a play, injury news, "is this a good leg?" | **Gemini** | Antigravity, project **sports-dev** |
| A code change checked before it ships | **Gemini** | Antigravity, project **sports-dev**: "review Codex's change" |

The Codex **Kook'n** project is the folder `~/Documents/ChatGPT/Kook'n`; its AGENTS.md now opens by sending Codex to
the rulebook and this guide. Use one chat per job (today's card, a bug, the menu) so each stays short.

## Starting a chat (paste this first line every time)
- **Codex:** "Read the rulebook at the top of AGENTS.md and docs/TAKEOVER.md first. Then: ..."
- **Gemini:** "Read GEMINI.md first. Then: ..."

## Things you can just say
- "What's on today's card and what's still missing?" (it runs `daily_checklist.py`)
- "Find me a Tasting Menu course for tonight. Any sport. Tell me the legs and why before you post it."
- "Post a Sunday late parlay." / "No lotto today."
- "Why did the Pickens post get canceled?" (it reads the logs and the handoff)
- "The site looks broken" or "Discord didn't get the play": it checks the hosted build and the logs.
- "Fix the bugs in today's handoff." (builder chat; it tests, has Gemini review, then releases)
- "Change the rule: ..." It edits the rulebook at the top of AGENTS.md and tells you the before and after.
- Gemini: "Review the diff Codex just made. Real bugs only."

## What they will always ask you about
Money, how the record counts, anything legal, new paid services, and deleting a post that went out. Everything
else is theirs to decide (your Dec 5 words: "A mind of your own").

## If something seems off
- Say exactly what you saw ("the X post for Lamb never went out") and paste the screenshot. They fix faster from
  specifics.
- If a helper says it's done, ask "show me the proof": the X link, the Discord message, or the passed hosted run.
- If Codex and Gemini disagree on a play, Codex decides (it runs the desk); Gemini's note is the second opinion.
