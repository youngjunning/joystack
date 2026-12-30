# joy-arch

**English** | [简体中文](README.zh-CN.md)

An engineering decision skill for Codex that grows business judgment, product choices, technical architecture, and reliable delivery through evidence-backed decisions.

Its working loop is:

> Industry reality → valuable problem → product behavior → system boundaries → delivered outcome → feedback

Use it to understand an industry workflow, grow a vague idea through explicit architecture decisions, assess a product bet, prioritize a first useful slice, compare build/buy options, design and deliver Skills, Agents or digital employees, review architecture, evolve systems, or diagnose runtime performance. It covers users versus buyers/sponsors, incentives, economics per accepted outcome, adoption, model/context/data/tool choices, capability lifecycle, execution and collaboration, business-role operation, evaluation and release. Its minimum-complete change-surface, reuse-ladder and deliberate-ceiling method is limited to non-front-end work. Front-end architecture, UI, interaction, motion and their reviews skip that method and preserve the requested experience; security, accessibility, functional completeness and testing still apply. Progressive work distinguishes verified reality, unresolved choices, deferred ideas, rejected paths, implementation, and acceptance evidence. Narrow technical work stays narrow; a small internal tool does not require a market study or a new graph.

## Use

Bring an open product or technical decision without a shortlist. The skill [researches competing approaches](references/market-and-technical-research.md), identifies the strongest mechanisms for your constraints and explains how to verify the combined design. For example, ask how a small team should handle interrupted background jobs.

Invoke it explicitly:

```text
$joy-arch Review this system architecture, focusing on boundaries, data consistency, capacity, and evolution risks.
$joy-arch Grow this one-sentence product idea into the smallest end-to-end architecture, keeping facts, unresolved choices, deferred ideas, and implementation evidence distinct.
$joy-arch Assess this AI product opportunity: who benefits and pays, what users will adopt, which first slice is worth building, and how to verify its economics and delivery.
$joy-arch Design a digital employee for this business duty: what belongs in Skills, how the Agent runs, how people take over, and what proves the service is ready to operate.
```

Install it globally in Codex:

```bash
npx skills add youngjunning/joystack --skill joy-arch -g
```

For a shared source checkout and local links, see the JoyStack repository README. Keep this Skill directory intact when installing it independently.

## Design

Use [hybrid architecture](references/hybrid-architecture.md) to decide which steps require deterministic execution, model judgment, another provider or human intervention. Check session ownership and recovery before introducing failover.

- `SKILL.md`: invocation, depth selection, and the business → product → system → evidence → delivery workflow.
- `references/business-product.md`: industry workflows, incentives, product promise, prioritization, adoption, economics, and bounded validation.
- `references/progressive-architecture.md`: compact architecture state, local decision slices, walking skeletons, stable-subgraph folding, and implementation feedback.
- `references/systems-delivery.md`: domain invariants, data/distributed systems, AI/Agent control, rollout, and operation.
- `references/ai-engineering.md`: model/context/data/tool choices, Skill lifecycle, Agent execution and collaboration, digital employee operation, layered evals and AI release.
- `references/decision-template.md`: business/product/architecture decision memo and ADR template.
- `references/review-checklist.md`: evidence-led business, product, technical, and delivery review.
- `references/discussion-guide.md`: provisional judgments, productive disagreement, and convergence.
- `references/web-architecture-patterns.md`: Web architecture decision gates, evidence contracts, and a complete coverage map distilled from the 58 JavaScript, React, and Vue skills in PatternsDev.
- `references/cli-architecture.md`: CLI contract, interaction, automation, and cross-platform architecture guidance.
- `references/javascript-runtime-performance.md`: comparable profiling, memory ownership, lifecycle cleanup, bounded caches, hot-path allocation, and evidence rules for JavaScript runtimes.
- `references/framework-source-benchmarks.md`: framework engineering decisions, including pnpm workspace and Changesets release ownership.
- `references/behavior-checks.md`: independent replay scenarios and the limits of the observed evaluation.

## Source note

This project is an original operational synthesis inspired by [“99 Things a Top Architect Should Know”](https://hangzhouhot.com/arch99/) and informed by the decision signals in the 58 Web skills and the JavaScript Performance Patterns skill from [PatternsDev/skills](https://github.com/PatternsDev/skills). Its progressive architecture branch is informed by [Tobi1chi/arch-grower](https://github.com/Tobi1chi/arch-grower), while deliberately avoiding a copied CLI, graph schema, mandatory binary interview, or sub-agent policy. It reorganizes and distills those sources into a decision framework without reproducing their long-form tutorials or code examples.

## License

MIT
