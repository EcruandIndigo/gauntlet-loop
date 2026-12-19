# Evidence Strategies

Choose the strongest affordable evidence for each criterion. Prefer direct outcome evidence
over activity traces and prose.

## Code And APIs

- Reproduce the original failure before editing when feasible.
- Run focused tests, then the relevant broader suite, static checks, and build.
- Exercise the existing public interface instead of only internal helpers. Derive the expected result from the user outcome independently of builder logs or a generated client/specification. For persistent state, reload or use a separate readback to verify the final state. Do not add an API solely to test a UI.
- Inspect test quality: real implementation paths, meaningful assertions, negative cases,
  retries, concurrency, and failure handling.
- Protect accepted tests and graders from builder edits unless the contract explicitly makes
  a test change part of the task.
- Record command, exit code, environment assumptions, and raw output.

## Interfaces And Games

- Run the actual product in a browser or target runtime.
- Capture stable desktop and mobile viewports plus important interactive states.
- Check console errors, loading, empty/error states, keyboard paths, accessibility, and
  performance where relevant.
- Compare reference and candidate at equivalent viewport, content, state, and capture timing.
- Use pixel or trace checks for regressions when visual sameness is a requirement; use model
  judgment for craft only after functional gates pass.

## Documents And Presentations

- Render the artifact and inspect every page or slide when short; sample explicitly when long.
- Check clipping, overlap, broken tables, missing glyphs, headings, citations, and links.
- Verify facts and source links separately from visual quality.
- Compare like with like: same artifact type, audience, length, and purpose.

## Research And Data

- Preserve query scope, source URLs, access dates, raw inputs, and transformations.
- Prefer primary sources for consequential claims and seek disconfirming evidence.
- Verify calculations independently and distinguish sourced facts from inference.
- Do not let stylistic polish compensate for missing provenance or contradictory data.

## Security Or High-Risk Work

- Add an explicit threat or abuse-case pass only for the affected surface.
- Require deterministic policy and authorization gates before semantic review.
- Keep secrets and private data out of critic packets and persistent evidence.
- Stop before external, irreversible, production, financial, or account actions unless exact
  authority is already recorded.

## Judge Reliability

Model critics are fallible. Use these controls when their verdict matters:

- conceal authorship and builder identity;
- use a fresh context for each retry;
- ground every finding in a criterion and inspectable evidence;
- randomize pairwise order and repeat with A/B order swapped;
- record disagreement instead of averaging it away;
- calibrate subjective rubrics with concrete examples when available;
- never allow a model judge to override deterministic failures or human gates.

## Coupling And Integration

Parallelize discovery and read-only criticism freely when independent. Parallelize edits only
when ownership is disjoint and integration is explicit. Treat shared schemas, public APIs,
global styles, rendering pipelines, migrations, and build configuration as coupled until
proven otherwise. After every merge or handoff, rerun affected criteria and then the
whole-artifact integration gate.

Review specification compliance and engineering standards as separate questions: a change may satisfy one and fail the other. Tie each finding to the actual contract or applicable project convention.

## Evaluate a reusable workflow change

For an Astra or other model migration, start with the current skill. Freeze positive/negative
triggers, matching tasks, success criteria, budget, and a separate held-out set. Change one
instruction at a time in staging; compare the same model and effort with equivalent fresh
contexts and tasks only when those settings are verifiable. Include a stale pass after an edit,
a forked reviewer, insufficient approval, a legitimate one-cycle pass, and a trivial edit that
should bypass the loop. Report observed wins, regressions, and unproven results. Fixture or
schema passes are not evidence of model behavior. If a matched run isn't available, say so.

Methods: local Skill Evaluation (matched and held-out comparisons); Dr. Codex 1.3.1 clean
final review and Grand Rounds evidence reconciliation; [OpenAI's Astra skill guidance](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra)
and [GPT-6.3 guidance](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.3-astra).
These are methods, not authority to launch agents, upload examples, or deploy.
