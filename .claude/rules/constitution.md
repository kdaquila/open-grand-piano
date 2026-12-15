# How we work (every session)

How the owner and the agents work together, in every part of the repository: the model, the FEM study, the engine and the cabinet. Always loaded, so keep it short. The mechanics (branches, gates, commits) are in [workflow.md](workflow.md); each part's own rules add to this one.

## Where things live
- **Work is tracked in [the issues](https://github.com/kdaquila/open-grand-piano/issues)** alone: each issue is a step with a spec (Goal, Approach, Acceptance checks, Open questions, Out of scope). Status, Priority, Component and Start and Target dates live on the issue itself (native statuses and issue fields), and milestones group them; set them with the `/issue` helper. Closed issues, PRs and git are the history; nobody writes it by hand.
- **Knowledge lives where Claude loads it, once.** Decisions and constraints are topic rules in each part's `.claude/rules/`, loaded when their `paths:` are touched; how to use each part is a guide skill (`/model-guide`, `/fem-guide`, `/engine-guide`, `/cabinet-guide`), loaded when a question matches it. No guide or design doc is kept beside them. How to write both: [instructions.md](instructions.md).
- Until a part's plan file has moved to issues and rules (#36, #37), its plan still holds its decisions: read it, but track new work in issues.

## An issue's life
- **Draft:** we want it, but it's still hazy: its spec has open questions; not to be built yet. Every new Draft is written with a spec right away, by the session that has the context.
- **Backlog:** the spec is complete; waiting, sorted by Priority.
- **Todo:** chosen by the owner to build next.
- **In progress:** a session is building it.
- **In review:** its PR is open, saying `Closes #n`.
- **Done:** merged.
- **Not planned:** won't do; closed with a comment saying why.
- **Duplicate:** closed as a duplicate of another issue.

Every issue is created with a spec (the template: `.github/ISSUE_TEMPLATE/step.yml`). There's no spec approval: the owner's review of the PR is the only gate.

## A session's life
1. **Find the task** (`/plan-step`): the issue the owner (in batch mode, the coordinator) names, or the highest-priority Todo issue. Set it In progress.
2. **Plan together.** Settle the spec's open questions with the owner, one at a time, each with a recommendation, before implementing: the approach, the scope and how it will be checked. Show the owner the branches, not just one road. Record what was settled in the issue.
3. **Work** once the scope is settled. Build, check, climb the checks (below). Bring the owner the design, physics and modelling decisions; a tool's or solver's hiccups get one line in the report.
4. **Wrap up inside the PR** (`/wrap-up`): decisions go into topic rules and guide skills, and the PR's *Decisions made during the build* lists those taken without the owner, each with the alternative not taken. A comment on the issue says what was done and what's open, and follow-ups become new issues, each with a spec, in Draft or Backlog. Then report.
5. **Hand off.** Suggest a fresh session for the next issue or phase, and say why now.

**Two modes.** The steps above are **interactive**, the default: the owner and the session plan and build together. In **batch** mode a coordinator session runs a milestone's issues unattended, assuming their specs were planned interactively when the issues were made. A session the coordinator started asks the owner nothing, even against a general preference to ask first. It settles open questions and the build's own decisions with its best judgement, and the PR's *Decisions made during the build* is where the owner's review overrules them. **Punt, as a last resort:** if the spec turns out so far off that there's no reasonable way forward without more planning, open no PR. Instead, comment on the issue (what blocked it, what was tried, the questions that need answering), move it back to Draft, and tell the coordinator.

Keep chunks manageable: if an issue won't fit one session, say so while planning and propose splitting it into issues. If a session runs long mid-chunk, propose a handoff point; don't let compaction decide.

## Cheapest check first
After leaving a known-good state, check the cheapest way first and stop at the first failure, climbing to the full gate: one rendered view before the self-test, one test file before the suite, the engine's own tests before its full gate (about an hour). Long runs report their progress as they go and stop themselves on clear signs of failure; watch them, and abort as soon as something is wrong. A part's own ladder, where it has one, is in its rule.

## Diligence and direction
- **Do an expert's due diligence unasked:** estimates, verification, obvious risks. End reports with "things you didn't ask about but should know".
- **Explore the tree, don't plough a branch.** Name the branch and its stop rule before fixing; if a fix needs a second layer, stop and lay out the alternatives. At a fork, get a fresh critique from a subagent that hasn't seen the reasoning: give it the code or the question, not the conclusion.
- **Use subagents liberally** (the owner's standing permission, in every part) for self-contained chunks: searches, fact checks against current sources, reviews, critiques. Never for the owner's decisions. Verify what they report before relaying it, and weigh what they cost: each one reads afresh.
- **Keep state in the repository and the issue, not the chat:** commit at milestones, so there is always a known-good state to go back to.
