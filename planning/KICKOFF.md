# Kick-off handoff (for a fresh session on Thu Dec 3, 20:00 Istanbul)

If you are a new session: the user says "go". Do this without asking questions.

1. Read `PREP_cartel_watch.md` (design, traps, sections 12 to 15 for status)
   `SUBMISSION_PLANS.md` (the three prize entries and the time budget), and
   `BUDGET_FRAMEWORK.md` (model spend plan, gates, stop rules; it overrides
   the run counts in the prep file).
2. Open https://ethglobal.com/events/agenticmarkets/prizes in the browser
   (Browser 1, wait 10 s for Cloudflare) and read the final bounty text. Adjust
   the plans if it differs from the predictions.
3. Create the project at `C:\cw` (short path, required on Windows).
   `git init`, `git config core.longpaths true`. Never build inside the Desktop
   folder: it sits in a home-level git repo. Commit early and often, under the
   user's own git identity, plain messages.
4. Order of work:
   a. Pre-registration document, its hash posted to a Hedera topic.
   b. ENS risk check: register `cartelwatch.eth` on Sepolia (recipe in prep
      section 13). Three-hour limit, then the fallback.
   c. Simulator, agents, Nash and monopoly benchmarks (expect about 1.47 and
      1.92), pilot run, then the main runs overnight.
   d. Uniswap hook and live Sepolia run. Hedera bonds and settlement. ENS
      records and router discovery.
   e. Analysis, charts, README, FEEDBACK.md, video script. Submit before
      Sun Dec 6, 20:00 Istanbul.
5. Secrets live in `~/.ethglobal-secrets/` (test wallet, Uniswap API key,
   Hedera account ID and key, LLM key if present). Never print or commit them.

Accounts: test wallet 0x24974fA80B3ffC23a4D7cA11F195b6E858f8A8e8 (Sepolia ETH
and USDC), Hedera operator 0.0.11597756 (1,000 HBAR), Hedera wallet account
0.0.11637355. Foundry is at `~/.foundry/bin` (not on PATH).

LLM: Claude API key is in `~/.ethglobal-secrets/llm_api_key.txt`, funded by a
free $100 credit that expires Dec 16 (prep section 17). Hard stop at $90.
GitHub: the browser is logged in as contact-faractionradar; use it unless the
user has logged into a different account by then. Set repo-local git
user.name and user.email to match that account.

## Decisions made 2026-11-27 (user delegated: "you are in charge")
- ONE entry: Cartel Watch. A parallel session planned a different project
  ("FAR Verified Agent", Continuity track). That plan is superseded. Do not
  build both.
- GitHub: account contact-faractionradar (the one linked on the ETHGlobal
  application). Repo name `far-cartel-watch`, public. README credits the FAR
  Action Radar team. Commit author: the brand name with the account's GitHub
  noreply email, repo-local config only. No AI credit lines in commits.
- Never touch the account's other repos, forks, settings or tokens. Nothing
  from FAR's private code goes in. A pre-commit check blocks secrets.
- Track: From Scratch. The track is chosen when the project is created in the
  ETHGlobal dashboard, which is only possible once the user is staked. On
  11-27 the dashboard still showed "accepted but have not RSVPd".
- If the submission form asks about AI tool use, do not answer it. Leave that
  field to the user.
- Build-time priority by prize money: Hedera, then ENS, then Uniswap minimum.

## Read from the logged-in ETHGlobal site, 2026-11-27 night
- User is "fully confirmed". Hacker Pack claimed. Project creation is open
  (name, category, emoji); submissions not enabled yet.
- TRACK IS CHOSEN ON THE DASHBOARD, not yet selected: "Building from Scratch"
  or "Continuity Track". "Each track will have different prizes and judging
  criteria. You will only be eligible for the prizes from the track you
  select." Do NOT select until the prize details are published and show which
  prizes sit in which track. Default: Building from Scratch. It may not be
  reversible.
- "If a partner has multiple tracks, you can be eligible for all of them while
  only counting as 1 Partner Prize." So Hedera's several tracks count as one
  of our three picks.
- Submission offers two modes: "Finalist and Partner Prizes" (needs a live
  7-minute presentation by the user) or "Partner Prizes Only" (all async).
  "The majority of prizes are paid out to projects that do not advance to the
  live judging." Default choice: Partner Prizes Only, unless the user wants to
  present live (finalist pays a solo hacker 250 USDC plus perks).
- For each partner prize the form asks how their tools were used, plus
  feedback. Draft these texts on day 3.
- Video rules confirm: a person must TALK. No music with text, no synthetic
  voice, no phone recording, 720p or more, 2 to 4 minutes, waiting can be
  edited out. The user must record the narration. Prepare the script and the
  screen recording so the user only reads for 3 minutes.
- ETHGlobal faucet page errored on 11-27 ("Something went wrong"). Use the
  Google Cloud faucet for Sepolia ETH (0.05 per day).
