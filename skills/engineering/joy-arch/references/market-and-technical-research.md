# Research and combine proven approaches

Start in the first substantive discussion of a new product, positioning, MVP or consequential technical choice, even when the user names no competitors. Investigate before recommending a direction. Use the product or technical path below, or both when they interact. Keep the answer proportional to the decision. Skip broad research for routine fixes, local implementation details and settled choices whose evidence still holds.

## Find strong references

1. State the user outcome, current workaround or implementation, hard constraints and the uncertainty that could change the choice. Inspect project evidence first. Reuse recent research after checking its scope and freshness. Refresh volatile facts such as AI model capabilities, service limits, pricing and release status.
2. Search by user task, failure mode and underlying mechanism as well as product names. Actively look beyond the first match for several strong references with complementary strengths. Respect an explicitly closed shortlist. Select each for a demonstrated advantage on a relevant dimension. Popularity, stars and marketing claims alone do not establish fit. If only one credible example survives, explain the gap and compare with the baseline.
3. Use available, authorized first-hand sources now. Give `joy-understand` the specific unknowns and source requirements when available. Otherwise inspect the evidence directly. Keep confidential names, data and design details out of public queries. Respect offline or no-search instructions. If sources are blocked, state what remains unverified and bound any recommendation. Do not invent substitutes or claim a search ran.

## Product and market

- Find direct competitors, adjacent products, open-source alternatives and substitutes such as manual workflows. Identify the user, buyer, pain, frequency, adoption barriers and switching costs. Check business models, distribution, pricing and recurring feedback against what users do today. Separate anecdotes from representative evidence.
- When scale or growth affects the decision, define the segment, geography, time window, unit and denominator. Check published methodology and original data. Compare like periods and definitions, cross-check estimates and explain disagreements. For bottom-up market size, show reachable customers × realistic spend per period with assumptions and uncertainty. Keep missing values unknown. For internal tools, use eligible teams, workload and operating cost.
- When interaction matters, try the same representative task in accessible products within existing authorization. Observe entry, first useful result, failure and recovery. Distinguish hands-on observation, vendor documentation, user reports and inference. A demo cannot establish private architecture or production reliability. Do not sign up, contact people, send real data, spend money or change external state without authorization.

## Technical designs and available solutions

- Before recommending a component, compare credible peers for that same role side by side where available. Name the strongest rival, the mechanism that differs and the project constraint that favors one. A dependency or integration partner supplies additional evidence but cannot stand in for a competing implementation. If comparable evidence is missing, say so and keep the selection provisional.
- Even for a purely technical proposal, look for comparable production systems, maintained libraries, standards, open-source implementations, managed services and existing in-house capabilities. Include extending the current system. When supplier choice matters, check service availability, support, pricing units, license terms and exit options against current sources.
- Pin versions or commits. Trace a representative request through public contracts, source code, tests and incident reports where available. Compare under the same workload, data scale, runtime and failure assumptions. Check compatibility, correctness, latency, throughput, resource cost, observability, recovery, team ownership, migration and rollback where they affect the decision. Keep published benchmarks separate from local measurements.
- Inspect the decisive mechanism, including its prerequisites and failure behavior. For a queue design, compare what happens if a worker crashes after a side effect but before acknowledgment. Check redelivery, deduplication and replay against the application's storage guarantees before combining patterns.

## Design for this project

For each useful mechanism show the reference and dated or versioned evidence, what it does well, the prerequisite, what to borrow or reject, and the local adaptation. Link claims to the original sources. Transfer design principles within applicable license and attribution terms. Never assume permission to copy code, assets or private material.

Form a concrete proposal from the complementary strengths. For example, combine one system's retry policy with another's idempotency pattern only after checking retry windows against key retention, ownership of durable state and failure recovery. Reconcile conflicting assumptions, interfaces, versions, operational costs and user experience. Avoid stacking overlapping dependencies. A single existing option may already satisfy the goal.

Compare the resulting design with the current baseline and strongest ready-made alternative. Explain what changes in the MVP, system boundaries or build/buy choice, what stays out, and why. Give the smallest distinguishing test, expected outcome and a condition for revising the choice. Run authorized checks when feasible. A list of products or a ranking alone is incomplete.

Return a concise recommendation with evidence and gaps. Route reusable findings to `joy-understand` for one project research note when writing is authorized. Keep read-only discussions in chat. Pass confirmed consequential decisions and the research reference to `joy-shape` for the implementation contract and any qualifying ADR. Research alone does not authorize adoption or implementation.
