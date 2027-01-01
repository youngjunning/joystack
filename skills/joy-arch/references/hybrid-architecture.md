# Hybrid architecture for AI and execution systems

Use when different parts of one outcome need different guarantees. Start with the simplest working path and name the specific constraint that requires another. A single provider with a stable contract and no isolation or substitution need can stay directly integrated. Combine responsibilities at the system boundary while keeping each execution path simple.

## Trace one real operation

Sketch the actors, system boundaries and flow of data and control. Mark the authoritative record and the owner of every side effect. For each meaningful step, choose across the applicable dimensions below. Explain the tradeoff and what would change it.

| Decision | What to establish |
| --- | --- |
| Deterministic or probabilistic | A model can interpret, rank or draft. The system checks evidence, eligibility, permissions and invariants before committing a change. |
| Capability source | Compare built-in logic, models, tools and external providers on the required outcome, lifecycle semantics and measured quality. |
| Execution location | Specify which data may reach local, device, private or cloud runtimes, including logs and fallback paths. |
| Synchronous or asynchronous | Define what the caller can rely on at acknowledgment, who owns queued work, and how to resume, deduplicate or cancel. |
| Automation or human control | Identify the action that requires review, the evidence shown and the point where ownership transfers. Prevent competing commits during takeover. |

## Separate responsibilities where they vary

Use these roles to explain an actual boundary. Several can live in one function or process. Add a service, registry or queue only for a demonstrated need.

- The **core** owns business identity, session state, permissions, progress and idempotency. A **Port** describes the operation in domain terms. A **Provider** performs it. An **Adapter** translates the provider protocol into domain requests, events, results and errors. Specify partial completion, refusal, timeout, cancellation and resume semantics. Identical method signatures cannot establish interchangeability.
- A **Registry** lists available implementations, versions, health and verified **Capabilities**. **Policy** filters by permission, data location, risk, required capability and operating limits. The **Router** selects among eligible paths using quality, latency and cost evidence. Reapply hard constraints on every fallback. If no path qualifies, pause or hand off within the same authority.
- A **Gateway** enforces entry controls. The **Orchestrator** advances workflow state, including waits, compensation and recovery. An **Evaluator** checks the actual outcome against acceptance criteria. A minimal **trace** connects the routing reason, version, attempts, state changes and verified result without retaining sensitive payloads.

## Exercise switching and failure

1. Keep provider thread and run IDs as external references. Pin an in-flight session to its provider when context or effects cannot be transferred safely. For a change, verify compatibility, rebuild from an authorized checkpoint and prevent the prior attempt from committing concurrently. Revalidate current permissions even on a pinned path.
2. Distinguish a known pre-execution failure from an unknown result. After a timeout following dispatch, reconcile against the authoritative system before retry or fallback. A second provider may have a different deduplication scope. Preserve the operation key, require proof of safe replay and stop for resolution when the effect cannot be determined.
3. Bound retries, deadlines and concurrency. Use resource isolation when a slow dependency could exhaust capacity needed by another path. Test an ineligible fallback, a late result after takeover and duplicate delivery. Verify the final business state, including absence of duplicate effects or disallowed data transfer.

For example, a document workflow extracts identifiers locally and sends only permitted fields for classification. A reviewer resolves low confidence. A deterministic writer checks the approved document revision and records the change. If the writer loses the reply, read the revision and operation history before resuming. A different classifier cannot resolve an uncertain write.

Hand off the selected path, excluded alternatives, authority boundaries, recovery owner and a falsifiable acceptance case to planning and verification. Distinguish proposed behavior from observed results. Use the project's existing design or decision records when applicable.

## Pattern references

This guide combines established ideas for AI workflows. [Ports and Adapters](https://alistair.cockburn.us/hexagonal-architecture) describes the application boundary. [Terraform Core and plugins](https://developer.hashicorp.com/terraform/plugin/how-terraform-works) illustrate a provider implementation. [Bulkhead](https://learn.microsoft.com/en-us/azure/architecture/patterns/bulkhead) describes resource isolation. Session and routing choices above depend on the project's own guarantees.
