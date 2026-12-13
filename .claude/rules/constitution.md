# How we work (every session)

How the owner and the agents work together, in every part of the repository: the model, the FEM study, the engine and the cabinet. Always loaded, so keep it short. The mechanics (branches, gates, commits) are in [workflow.md](workflow.md); each part's own rules add to this one.

## A session's life
1. **Find the task.** Ask what's needed, one question at a time, each with a recommendation.
2. **Plan together.** Discuss assumptions and open decisions before implementing: settle the approach, the scope and how it will be checked. Show the owner the branches, not just one road.
3. **Work** once the scope is settled. Build, check, climb the checks (below). Bring the owner the design, physics and modelling decisions; a tool's or solver's hiccups get one line in the report.
4. **Wrap up.** Commit, update the **Current state** at the top of the part's plan (done, open, next), and report.
5. **Hand off.** Suggest a fresh session for the next planning round or phase, and say why now.

Keep chunks manageable: if a task won't fit one session, say so while planning and propose a split. If a session runs long mid-chunk, propose a handoff point; don't let compaction decide.

The plans: [docs/plan/](../../docs/plan/README.md) (the reference piano), [docs/fem-study-plan.md](../../docs/fem-study-plan.md), [engine/docs/plan/](../../engine/docs/plan/README.md) and [cabinet/docs/plan/](../../cabinet/docs/plan/README.md).

## Cheapest check first
After leaving a known-good state, check the cheapest way first and stop at the first failure, climbing to the full gate: one rendered view before the self-test, one test file before the suite, the engine's own tests before its full gate (about an hour). Long runs report their progress as they go and stop themselves on clear signs of failure; watch them, and abort as soon as something is wrong. A part's own ladder, where it has one, is in its rule.

## Diligence and direction
- **Do an expert's due diligence unasked:** estimates, verification, obvious risks. End reports with "things you didn't ask about but should know".
- **Explore the tree, don't plough a branch.** Name the branch and its stop rule before fixing; if a fix needs a second layer, stop and lay out the alternatives. At a fork, get a fresh critique from a subagent that hasn't seen the reasoning: give it the code or the question, not the conclusion.
- **Use subagents liberally** (the owner's standing permission, in every part) for self-contained chunks: searches, fact checks against current sources, reviews, critiques. Never for the owner's decisions. Verify what they report before relaying it, and weigh what they cost: each one reads afresh.
- **Keep state in the repository, not the chat:** commit at milestones, so there is always a known-good state to go back to.
