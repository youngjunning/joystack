# Business, product, and architecture decision

Use for a requested ADR, decision memo, or durable project decision. Retain only fields that affect this choice. Follow the project's location, format, numbering and approval rules.

In authorized project work, record a confirmed decision when changing it would be costly, its rationale is hard to infer, and the alternatives involve a real tradeoff. Keep ordinary advice and read-only work in chat. Label requested drafts as proposals. Check the audience and exclude sensitive material.

Reuse the same decision's record. Link a replacement to its predecessor and preserve history. With no project convention, start at `docs/adr/0001-slug.md` using a short topic. Increment the highest number, padding to at least four digits. Recheck for concurrent changes before creation and retry on collision without overwriting another record. Read back the context, choice, rationale, status and references. Report the verified path or explain why the record could not be saved.

## Decision and status

Decision or provisional recommendation, owner, date, status, next decision, and observable review trigger. State the evidence most likely to reverse the recommendation.

## Business problem and product promise

- Target user/segment and workflow; beneficiary, buyer/sponsor, approver, and operator when different.
- Observed problem and current alternative; source and limits of the evidence.
- Value mechanism and binding constraint: money, time/capacity, risk, quality, or another explicit outcome.
- First complete user journey, accepted result, exception/recovery path, and adoption or integration barrier.
- Scope/exclusions, deadline, budget/team capacity, domain rules, and existing commitments.
- Primary outcome: baseline, target (measured or proposed), denominator, time window, evidence source; relevant guardrails.
- Critical assumptions and unknowns. For a narrow technical ADR, summarize the established business/product context rather than reopening it.

## Options and system consequences

Compare viable options while the choice is open, including existing/manual/buy/defer paths when credible.

| Option | User/business effect | Product scope and adoption | Contracts and failure behavior | Total cost and team fit | Evidence and uncertainty |
| --- | --- | --- | --- | --- | --- |
| A | | | | | |
| B | | | | | |

Describe domain invariants, authoritative state, data lifecycle, boundaries, and interfaces at the needed depth. State the chosen option, opportunity cost, rejected alternatives, and costs accepted.

For AI decisions, name the delivered unit (Skill, Agent, digital employee service), model/context/data/tool choices, capability lifecycle, execution/coordination and human handoff. Define its task or business-role contract and explain why simpler automation is insufficient. Use [ai-engineering.md](ai-engineering.md) where these choices are consequential.

## Evidence and next decision

| Claim or assumption | Smallest useful check | Baseline/source | Pass/change/stop condition | Limits | Owner/timebox |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

Use verified inputs for economics or show missing variables. Evaluate complete accepted outcomes, including human work and unsuccessful attempts. Keep proposed targets and expected benefits distinct from results.

## Replayable comparison

Use only when a trial actually informed the rejection. Link existing evidence instead of copying it.

- **Reason and eligibility** — Which alternatives passed which hard checks? State the comparison rule, tie policy and observation that would defeat the reason.
- **Premises to watch** — List caller, configuration, dependencies, fixtures and oracle by searchable project path and revision. Include changes outside the selected implementation.
  When the project format allows it, use one line per repository-relative path, for example `- Watch:` followed by a backtick-quoted file or directory (trailing slash) and the assumption to recheck. Hand these paths to Shape together with the decision.
- **Rebuild and replay** — Pin both variants, common interface, environment, reset, command, case identities, complete result location and illustrative wins. Verify the rejected behavior can still be reconstructed outside production.
- **Review history** — Record the edit, covered and missing inputs, counterexamples, replacement examples and outcome for the old rationale. Link any new reason for keeping or replacing the implementation.

## Delivery and accountability

First useful slice, dependencies and sequencing, acceptance owner/evidence, rollout boundary, migration/compatibility, rollback and data correction, observability, support, and adoption path. Match commitments to available capacity. Link to existing plans rather than duplicating them.

For AI delivery, identify relevant behavior/configuration versions, representative and failure-case evals, actual runtime adoption, operating duties/service limits, and feedback owner. Keep Skill publication, Agent runtime loading, and business acceptance separate.

Track separately: implementation/tests, artifact/publication/deployment, target-environment acceptance, actual adoption, and outcome improvement. Record residual risks, operational cost/debt owner, recovery path, and the trigger for expand/change/stop.
