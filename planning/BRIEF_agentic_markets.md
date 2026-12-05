# Brief: ETHGlobal Agentic Markets, research and winning plan

You are being set up to research and plan a hackathon entry. Read this whole
file before doing anything. Your job right now is research and strategy, not
code. There is a hard legal-style reason for that, in Constraints below.

## The situation

ETHGlobal is running a hackathon called Agentic Markets. The participant has
been accepted and has a five day window to RSVP. Confirmation requires a
0.005 ETH refundable stake.

Known: over $50,000 in prizes, for building on Hedera, Uniswap, ENS, Tachi
"and more."

Not yet known, and this is your first job to find out: the exact dates, the
full sponsor list, the individual bounty amounts, the judging criteria per
bounty, and which tracks exist.

## Hard constraints, non-negotiable

These come from ETHGlobal's published rules (ethglobal.com/rules). Breaking
any of them costs prize eligibility or triggers a ban.

1. **No project code before kick-off.** The Classic "From Scratch" track
   requires the project to begin at event kick-off. "Pre-existing
   project-specific code, designs, or assets are not allowed." You may read
   documentation, learn SDKs, and prepare a development environment. You may
   not write project code until the clock starts.
2. **Do not reuse any existing codebase.** The participant has a prior trading
   and evaluation system. It stays out. Outside an approved Continuity track,
   "using pre-existing project-specific work will make your submission
   ineligible for Partner prizes and the Finalist category," and Partner
   prizes are the target. Bring the knowledge, never the repository.
3. **Disclose pre-existing work in writing.** There will be none, which is the
   cleanest position. Keep it that way.
4. **Version control from the first line of code**, continuously through the
   event. This is required and is also the audit trail that protects the entry.
5. **Commits go under the participant's own name.** No AI attribution, no
   co-author trailers, no tool references in commit messages, code comments,
   README or file metadata. ETHGlobal's rules do not require disclosing AI
   assistance and do not prohibit it, but the participant keeps that private
   regardless.

## The strategy: stack bounties, do not chase the jackpot

The prize pool is split across many sponsor bounties rather than concentrated
in one grand prize. The highest-earning entries at ETHGlobal events are
usually not the most brilliant single project. They are projects deliberately
designed to satisfy several sponsor bounties at once.

So the goal is not "win the hackathon." It is: **find the project concept that
legitimately qualifies for the largest number of high-value bounties
simultaneously, and is still shippable and demoable in the time available.**

Rank candidate concepts by expected value, roughly:

    (sum of bounty amounts the concept qualifies for)
      x (realistic chance of placing in each)
      / (build risk in the time available)

A concept that plausibly takes three mid-size bounties beats one that might
take a single large one.

## The differentiator to build around

Most agent submissions at these events are demos with no evaluation. They show
the agent doing something once, on a happy path, and stop.

The participant's distinctive strength is rigorous measurement: honest
evaluation protocols, knowing when a result is real and when it is an artifact
of how it was measured. That is rare in a hackathon room and it is memorable
to judges, especially sponsor judges who have watched twenty demos that all
claim to work.

So the concept should include a real evaluation harness: the agent, plus
evidence about when it succeeds, when it fails, and how that was measured.
Treat that as a first-class feature of the submission, not a nice-to-have.

Do not over-rotate on this. Judges reward a working demo first. Rigor is the
tiebreaker that makes a working demo win, not a substitute for one.

## Your tasks, in order

**1. Establish the facts.** Find the event dates, the submission deadline, the
judging format, the full sponsor list, each bounty's amount and its written
judging criteria, and which tracks exist (Classic, any Continuity tracks).
Report these before doing anything else. The dates in particular gate the
whole decision, because they may collide with commitments the participant
considers higher priority.

**2. Study what actually wins.** Work through the ETHGlobal showcase, with
emphasis on past agent and AI themed events. For winning projects, extract:
what they built, which bounties they took, how many bounties a single project
stacked, how the demo was framed, and how complete the thing actually was.
Look for the pattern, not the anecdote.

**3. Map the bounty surface.** For each sponsor, write down what they actually
reward. Sponsors fund bounties to get their technology used in a specific way;
the bounty text usually says exactly what they want to see. Identify which
bounties are compatible with each other, meaning one project could satisfy
several without becoming incoherent.

**4. Predict the crowded lanes.** Given the theme, most teams will build the
same two or three obvious things. Work out what those are and steer away from
them. A thinly contested bounty with a competent entry pays better than a
crowded one with a brilliant entry.

**5. Produce a ranked shortlist.** Three to five concepts. For each:
   - One sentence on what it is
   - Which specific bounties it targets, with amounts
   - Why it satisfies each bounty's stated criteria
   - Honest build risk in the available time
   - What the two minute demo looks like
   - What could go wrong

**6. Prepare without building.** Read the SDK documentation for the likely
sponsors. Note the integration traps, auth requirements, testnet details, rate
limits. Have the environment ready. Write no project code.

## Deliverable

A single document with: the facts from task 1, the pattern findings from task
2, the bounty map from task 3, and the ranked shortlist from task 5. Lead with
a clear recommendation of which concept to build and why, including the honest
case against it.

Flag explicitly if your research suggests the entry is not worth the time. A
recommendation to skip is a valid and useful outcome. Do not talk the
participant into it.

## Style

Plain, direct prose. Short sentences. No em-dashes. Never use a spaced hyphen
as a dash. Verbs rather than abstract noun phrases. State uncertainty plainly
rather than hedging everything. If you cannot verify something, say so instead
of guessing.
