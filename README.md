# JoyStack

[Changelog](https://joystack.youngjunning.com/changelog/) · [Technology choices](skills/joy-select/references/choices.md)

For releases and production deployments, JoyStack [keeps the official site in sync](skills/joy-stack/references/stack-contract.md#官网同步). Update affected pages and changelog sources, then check the public entry point against the shipped version or deployment date. Report any gap separately from the product rollout.

Public site: [joystack.youngjunning.com](https://joystack.youngjunning.com). Its source is in [`site/`](site/), and the module list is built from [`catalog.json`](catalog.json).

**English** | [简体中文](README.zh-CN.md)

JoyStack is a set of engineering and long-term learning Skills for coding agents. Describe a goal, and the agent selects the capabilities it needs: understanding, planning, implementation, verification, debugging, review, and Git delivery. When you explicitly ask to learn systematically, it can also maintain a mission-driven teaching workspace with sources, lessons, practice, and learning records. Straightforward changes and one-off explanations stay short.

It runs with the host's existing model, tools, and permissions. It does not provide a separate agent runtime or require another Skill suite. Available actions depend on the host and the project's authorization.

## Get started

Every Monday, [JoyStack evolution](.github/workflows/evolution.yml) collects upstream changes and tests candidate patches against public cases. [Review the evidence](docs/quality.md#scheduled-evolution) in Actions. The job cannot change reviewed baselines or publish skills.

For skill improvements, use the [paired evaluation workflow](skills/joy-test/references/ai-agent-evals.md#候选版本对照) to check regressions and independent safety vetoes before promoting a candidate. Feedback experiments stop on baseline errors or vetoes and repeat each qualifying candidate before review. With explicit consent, [submit a draft PR](skills/joy-evolve/references/contributing.md) after local review or preapprove a specific rule for automatic submission. Feedback and reports stay local.

Connect [field outcomes](skills/joy-evolve/references/field-cycle.md) to detect corrections, rework and recurring failures, generate competing changes and track outcomes after merge. Interrupted trials restart in a fresh directory on the next matching trigger. Late corrections preserve the original task count. Collection requires a configured host. Every 100 distinct top-level invocations, JoyStack checks the signed-in GitHub account and may invite you to star the project. Only explicit consent triggers a write. Run `python3 skills/joy-stack/scripts/stars.py mute` to turn reminders off.

For implementation requests, JoyStack completes and verifies the authorized scope in the current task. It can break work into steps without deferring deliverables. If one step is blocked, it finishes independent work and reports the specific gap. Explicit requests for analysis only or phased delivery take precedence.

When you delegate improvements, you review the results and decide material trade-offs. The agent checks the evidence, implements compatible improvements together, chooses among equivalent approaches and verifies the outcome. If a choice requires your judgment or permission, it explains the recommendation and consequences while continuing independent work.

“What else could improve?” continues work covered by an active delegation. Asked on its own, it calls for advice. A pause or narrower scope stays in effect. If you reserved a decision for yourself, the agent asks only when the current outcome depends on it. See the [follow-up trials](docs/quality.md#follow-up-trials).

For structured output, [test one field at a time](skills/joy-test/references/scoring.md). The report separates the share of cases tested from the share of faults detected. Candidates cannot qualify through a retry of unchanged files or reuse feedback as independent test input.

**Install in your project.** From its root, run this with an authenticated GitHub CLI that supports `gh skill`.

```bash
gh skill install youngjunning/joystack --all --agent codex --scope project --pin v1.0.0
```

Start a new Codex session and ask it to trace a behavior you care about, identify the code that controls it and name the smallest relevant test. For an example with a known answer, use JoyStack's repository:

```bash
gh repo clone youngjunning/joystack
cd joystack
gh skill preview youngjunning/joystack joy-stack
gh skill install youngjunning/joystack --all --agent codex --scope project
```

Start a new Codex session in that directory and give it this regression to investigate:

> Two people open the same task. One removes its delivery link. The other edits the task name in a stale tab. Will saving that name send the deleted link back? Find the code that decides which links the frontend submits, run the smallest relevant test, and tell me what the result covers. Leave the files untouched.

Check the answer yourself. The frontend sends new or changed links, so changing only the task name produces an empty link update list. Run the command below from the repository root with Node.js 18 or later to reproduce both test cases. They exercise the frontend diff. Concurrent saves in two real browsers need separate verification. [Implementation](skills/joy-git/scripts/worktree_delivery_links.mjs) · [Tests](skills/joy-git/scripts/test_worktree_delivery_links.mjs)

```bash
node --test skills/joy-git/scripts/test_worktree_delivery_links.mjs
```

The pinned installation above reproduces 1.0.0. Omit `--pin` to select the latest release. [Browse releases](https://github.com/youngjunning/joystack/releases).

**Install for other hosts with the Skills CLI.** The following commands require Node.js with `npx` and prompt you to choose a host. [Skills CLI documentation](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)

For a project-level installation, run this from the target project:

```bash
npx skills add youngjunning/joystack
```

For use across projects, choose a global installation:

```bash
npx skills add youngjunning/joystack -g
```

Select the modules and target host when prompted, and check the installation scope and location. On platforms that only support file imports, follow the platform's workflow to import each complete Skill directory, including its supporting files. Installation does not run project tasks, initialize runtime data, or perform Git delivery.

## Everyday use

There is no need to memorize or invoke each module. Describe the task and its constraints, for example:

- "Explain how the upload path works today. Do not change code yet."
- "Fix intermittent failures when uploading large files and add a regression test."
- "Check whether this change meets the original goal, then reverify the issues found."
- "List these repositories' worktrees, their purposes, and cleanup conditions. Do not delete anything yet."
- "Prepare a handoff so the next session can continue. Do not commit this time."
- "Use this directory to teach me Rust over time, one short lesson at a time, and record only what I demonstrate I learned."

The agent selects from the Skills available in its host. Missing modules, tools, permissions, or an independent reviewer must be reported; checks that were not run must not be presented as passed.

Give the agent standing permission in your user or project instructions to commit and push verified changes in small increments. JoyStack hands each independently verified change to [joy-git](skills/joy-git/SKILL.md), which commits only task changes, checks the approved remote branch after pushing, and reports the result for each repository. Project rules and instructions for the current task still apply.

You can add constraints, correct a requirement, or ask for progress while work is in flight. JoyStack replans the remaining work and resumes open goals after answering a side question. An explicit pause, cancellation, or replacement stops the original goal. See the [task continuity contract](skills/joy-stack/references/task-continuity.md).

## Engineering capabilities

The `joy-stack` entry point and [shared contract](skills/joy-stack/references/stack-contract.md) set priorities across modules. Put correctness, completeness, and depth of analysis first. Then remove duplicate work and unnecessary calls. Optimize token use only at equal quality. A host using a standalone module may skip the shared contract. You can put these priorities in the host's global instructions.

Leave room to explore when learning, researching, designing, making architecture decisions, or distilling knowledge. For example, a screenshot can locate a problem in a recording, but judging a transition takes the footage before and after it. See the [scenario guide](skills/joy-token/references/optimization.md).

| Module | When to use it | Main result |
| --- | --- | --- |
| [joy-stack](skills/joy-stack/SKILL.md) | Multi-project design, underspecified work, an interruption, verification, continuation, or an explicit long-term teaching workspace | Selects modules, gives the project release order, resumes open work, or maintains the learning mission, lessons, practice, and evidence |
| [joy-token](skills/joy-token/SKILL.md) | Oversized context, repeated calls, or an explicit savings request | Reuses valid evidence, investigates gaps, and compares host usage at equal quality |
| [joy-understand](skills/joy-understand/SKILL.md) | Behavior, causes, impact, or conversational alignment is unclear | Current facts, sources, inferences, unknowns, and restored shared context |
| [joy-select](skills/joy-select/SKILL.md) | Choose or replace a framework, service or dependency | Compare the baseline with peers, test recovery, identify exit costs and route to implementation skills |
| [joy-arch](skills/joy-arch/SKILL.md) | A consequential business, product, technical, or AI architecture choice is open | Comparable options, a system boundary, and an outcome that can be verified |
| [joy-shape](skills/joy-shape/SKILL.md) | Product opportunities, scope, open decisions, specifications/tickets, recurring workflows, or acceptance criteria are unresolved | [Evidence-based opportunities](skills/joy-shape/references/product-discovery.md), an implementable goal, questionnaire, workflow spec, vertical tickets/decision map separating research from decisions, agent docs, and acceptance criteria |
| [joy-build](skills/joy-build/SKILL.md) | The implementation goal is clear | A small, feedback-ready change with local verification |
| [joy-test](skills/joy-test/SKILL.md) | Testing strategy, TDD, affected test selection, Web/API acceptance or Agent evals | Test implementation, selection rationale, execution evidence, failure classification and quality governance; not overall delivery approval |
| [joy-evolve](skills/joy-evolve/SKILL.md) | A verified failure or field outcome calls for improving a skill | [Run feedback experiments](skills/joy-evolve/references/experiments.md) with the [joy-test scoring engine](skills/joy-test/references/scoring.md). Review diagnoses, candidate patches, rejected trials and the local dashboard before publishing. |
| [joy-prisma](skills/joy-prisma/SKILL.md) | Prisma models, client or contract generation, queries, transactions, soft deletion and upgrades | Provider mappings, generated artifacts, verified callers and rollback tests |
| [joy-pg](skills/joy-pg/SKILL.md) | PostgreSQL storage, constraints, SQL migrations, privileges and pending changes | Verified types, indexes, descriptions and per-environment evidence with RDS/DMS guidance |
| [joy-mysql](skills/joy-mysql/SKILL.md) | MySQL storage, collations, SQL migrations, slow queries and InnoDB locks | Physical constraints, verified changes, session privileges, plans and blocking evidence |
| [joy-bullmq](skills/joy-bullmq/SKILL.md) | Build, review, or troubleshoot BullMQ queues and workers | Native queue controls, review of duplicate mechanisms and detached follow-up work, and evidence for idempotency and recovery |
| [joy-spotlight](skills/joy-spotlight/SKILL.md) | Browser or app interactions | Locally redacted screenshots that keep ordinary public links and corroborated product titles readable, plus continuous recordings with visible explanations on every output frame. Scan or indexing failures produce a private review packet. |
| [joy-verify](skills/joy-verify/SKILL.md) | A release, public API change, or delivery result needs evidence | Release readiness, route and permission checks, and per-check evidence gaps |
| [joy-debug](skills/joy-debug/SKILL.md) | Something fails, logs are missing, or builds and deployments slow down | Reproduction, source coverage or performance diagnosis, and regression protection |
| [joy-review](skills/joy-review/SKILL.md) | A change needs independent inspection | Findings and a review verdict against the original goal |
| [joy-loop](skills/joy-loop/SKILL.md) | A behavioral change (including release logic) needs review, fixes, and reverification | APPROVE or BLOCKED after a bounded review cycle |
| [joy-govern](skills/joy-govern/SKILL.md) | Documentation, tests, tracker setup/triage, rules, or Git hygiene need maintenance | Evidence-backed maintenance and triage findings with minimal actions |
| [joy-git](skills/joy-git/SKILL.md) | Git delivery, conflicts, or worktree management | Task-only commits and pushes, base freshness, worktree inventory and handoff, and guarded cleanup |
| [joy-continue](skills/joy-continue/SKILL.md) | Work continues across sessions, pauses, or changes hands | Refreshes code and tracker state, preserving stable identities, the frontier, open goals, key decisions, their rationale, and when to reconsider them |

Modules are discovered and loaded by Skill name from the current host, without requiring adjacent installation directories. Each Skill resolves its own `references/`, `scripts/`, and assets from its entrypoint directory. Links in this README are for browsing source files.

`joy-arch` was promoted from `joyally-arch` in the public `youngjunning/joyally-skills` repository, retaining its MIT license and source attribution. It owns consequential architecture decisions; `joy-shape` turns the chosen direction into an implementation contract.

### Testing work

[Joyally Skills](https://github.com/youngjunning/joyally-skills) organizes specialist skills by deliverable. Specialists own domain decisions and acceptance criteria. Govern [evaluates reusable engineering methods](skills/joy-govern/references/skill-promotion.md) for adoption across projects. Spotlight keeps images in the private archive. Its searchable index shares the JoyStack SQLite ledger with worktrees and delivery links.

Before creating a Skill, JoyStack looks for strong existing Skills, checks their sources and licenses, and compares them on the same task. It integrates proven methods into its own guides. The `vendor` exception covers development Skills such as shadcn that must track an official tool and its project conventions.

joy-test owns testing strategy, test-first development, affected test selection, unit/integration/contract tests and critical E2E journeys, Web/API/accessibility environments, property/fuzz/mutation tests, AI/Agent evals and test quality. Run the smallest checks that cover the change and its risks. Expand to a full suite when the user requests it, the current action requires it, or a concrete risk needs broader coverage. joy-build owns product implementation, joy-verify aggregates delivery evidence, and joy-loop retains the same review loop. If joy-test is missing, use available tools only for claims they can prove, report uncovered required test gates, and never auto-install it or treat a passing build as passing tests.

The module moved from joyally-test on November 24, 2026. Use joy-test as the installation identity; its five testing references and source attribution are included without requiring the retired entrypoint. See [testing source review](skills/joy-test/references/source-review.md).

## How work is handled

The continuously maintained [method completion record](skills/joy-stack/references/matt-method-completion.md) maps review, diagnosis, domain/module design, decision discovery, specs and tickets, tracker governance, agent documentation, conflict resolution, research, and architecture audits to existing modules. On 2026-12-12, the complete `teach` contract was also integrated into the explicit [teaching workspace](skills/joy-stack/references/teaching-workspace.md). Those original entries are no longer runtime dependencies, and ordinary explanations do not create persistent learning state.

In a project where the agent may write, [engineering records](skills/joy-stack/references/stack-contract.md#工程记录) follow existing conventions. Without a convention, `joy-understand` saves reusable research with sources in `docs/research/YYYY-MM-DD-slug.md`. As decisions settle, `joy-shape` records confirmed domain terms in `GLOSSARY.md` and works with `joy-arch` to document costly, non-obvious tradeoffs in numbered architecture decision records (ADRs) starting at `docs/adr/0001-slug.md`. Each file starts with its first entry. Ordinary questions and read-only reviews leave the project unchanged.

When discussing a product direction or consequential technical design, `joy-arch` starts [market and technical research](skills/joy-arch/references/market-and-technical-research.md) without waiting for a shortlist. It compares competing workflows or implementations, explains which mechanisms fit together and proposes a test against the current approach. Routine fixes stay local.

For [open-source selection](skills/joy-arch/references/market-and-technical-research.md#open-source-selection), it checks current adoption, maintenance, implementation quality, fit, license and supply chain, and replacement cost before recommending a project or dependency.

When a task spans models, deterministic actions, multiple providers or human review, [hybrid architecture](skills/joy-arch/references/hybrid-architecture.md) traces who owns each decision and what can safely resume after failure. A stable single path can stay simple.

For work that runs repeatedly, joy-shape's [recurring workflow design](skills/joy-shape/references/recurring-workflows.md) defines triggers, states, necessary human decisions, recovery, and an implementation-ready specification. joy-loop continues to own the independent review cycle for code changes.

JoyStack uses the [HERO scope review](skills/joy-stack/references/hero-integration.md) when building, reviewing, and verifying changes. Report defects reachable through supported use, then keep fixes proportional to their trigger. Each new state, abstraction, or compatibility layer needs a current use case. After a rename, keep an alias only for a supported use case and state when it can be removed. Keep control ownership and progress distinct from the business lifecycle. See the [minimal design guidance](skills/joy-stack/references/stack-contract.md#最小设计). Project-required security, migrations, and review still apply. Task continuity keeps authorized work moving when a detail does not block it.

- **Establish scope first.** Current code, configuration, and runtime state are the sources of truth. Historical summaries are pointers, not current evidence. Other tasks' files and uncommitted changes are preserved.
- **Keep the user's goal moving.** Do not reject a request merely because it is unfamiliar, complex, cross-module, or missing non-critical detail. When a real safety, authorization, privacy, legal, irreversible-action, or capability boundary applies, state it plainly, complete the safe independent portion, and offer the closest actionable alternative. Ask only for the smallest decision that would change the result, cost, external impact, or irreversibility.
- **Match checks to risk.** Small changes do not require the full suite of workflows. Behavioral changes use `joy-loop` for independent review, fixes, and reverification; unresolved important issues retain a clear blocking reason.
- **Check consequential choices before building.** JoyStack routes material trade-offs to `joy-arch` for a like-for-like comparison, carries the decision evidence and conditions for reconsideration into implementation, and checks the outcome against those same criteria. [Plan decision check](skills/joy-stack/references/stack-contract.md#方案决策检查)
- **Revisit a rejected design when a premise changes.** Keep settled work moving while comparing alternatives through one interface. Save a replay recipe outside production. If a caller, input list or scoring rule changes, check whether another example still supports the choice and whether any input now contradicts it. [Run the cache comparison](skills/joy-test/references/decision-replay.md)
- **Find decisions affected by a Git change.** The agent checks planned paths before editing, then scans actual changes, including both sides of renames. It follows matching lines back to current and previous decision records. [Try the read-only scanner](skills/joy-stack/references/decision-impact.md)
- **Review missing watches.** Even on a clean checkout, the scanner suggests tracked files mentioned in old decisions and cites the lines to check. Maintainers decide which references represent actual premises.
- **Follow renamed files.** For a missing watched file, review the old declaration, Git rename evidence and proposed destination. Existing coverage is reported without adding a duplicate watch.
- **Review directory moves.** When all files move together with their relative paths intact, the scanner groups their rename evidence, suggests a new directory watch and counts additional tracked files it would cover.
- **Review split directories.** Group moved files by destination, check what stayed behind and investigate unmatched paths. Shared destinations get individual file suggestions to avoid covering unrelated files.
- **Link split timelines.** Across multiple commits, follow the first-parent migration order, file destinations, and monitoring-scope changes while retaining unpaired evidence. [Cross-commit split timelines](skills/joy-stack/references/decision-impact.md#回看跨提交的拆分时间线)
- **Follow the change through dependents and documentation.** Verify affected consumer paths and ship updates to existing project docs and examples with the changes they describe. [Dependent checks](skills/joy-stack/references/stack-contract.md#依赖方影响检查) · [Project documentation](skills/joy-stack/references/stack-contract.md#项目文档同步)
- **Report evidence separately.** Tests, builds, commits, pushes, deployments, and real business outcomes are confirmed independently. Success at one step does not prove the next step is complete.
- **Deliver within authorization.** Platform permissions are the upper bound; project rules and the user's current request govern specific actions. Authorized automatic delivery proceeds normally. Installing Skills does not grant permission to commit, push, merge, delete, or publish.

See the [suite contract](skills/joy-stack/references/stack-contract.md) for detailed inputs, outputs, and handoff conditions. When a like-for-like comparison confirms a better replacement, migration effort is planning information rather than a veto. Move directly to migration with regression, rollback, and target-environment checks.

## Worktree management

`joy-git` covers creation, purpose registration, continuation, and cleanup decisions as one task-directory lifecycle. Its helper uses native Git and the Python 3.9+ standard library. Install the core `joy-stack` together with each ledger client. Run `python3 skills/joy-stack/scripts/ledger.py status` for a read-only summary, or append `--json` for an agent.

Work in the current checkout by default. A dirty or diverged checkout, a large task, or an expected PR does not justify a new worktree. Propose one only when a person currently asks for it, or when the current checkout is demonstrably unsafe and no existing worktree is reusable. An agent-proposed plan must review every existing worktree and separately rule out exact-path staging, a task branch in the current checkout, patch transfer, and waiting for the current checkout. The preview binds those findings plus the main worktree, target ref, exact dirty paths, and expected handback route before a person confirms the displayed plan. A request to create a worktree starts planning; wait for confirmation after showing the exact plan, including for host-managed creation.

A session can work on multiple projects. Each project keeps its first selected worktree for that session. You can inspect other worktrees read-only. To continue work in a different worktree for the same project, start a new session rooted there. Final replies list the skills actually used and the verified Git status for each repository checked.

Decide worktrees, working branches, PRs/MRs, and non-Git release or change objects separately. Keep using a long-lived working branch when that is the project convention; completing a worktree, commit, or push does not create a PR/MR or platform change object by default. PRs/MRs still follow project or user requirements plus head/base and review gates. Non-Git release or change objects also require a separately verified target, ownership, environment, risk, rollback path, and authorization.

Submit an authorized PR or MR from the project's selected worktree after verifying the source commit against the remote head. If the platform requires a different worktree, hand the submission off to a new session in that directory.

For a JoyStack-created worktree, verify adoption into the target and hand the result back to the project's main worktree. If the main worktree needs changes, perform them in a new session rooted there. For a Codex-managed worktree, Codex owns creation, snapshots, and cleanup. JoyStack records task and delivery facts without requiring a Local handoff. Mark it with `register --source codex-managed`. JoyStack `close` rejects that source, and adopted worktrees need explicit ownership verification before removal. A path under `$CODEX_HOME/worktrees` does not establish who manages it.

The task ledger defaults to **`.joystack/state` under the user home directory resolved by the current environment**. New worktrees default to Codex's `$CODEX_HOME/worktrees` (`~/.codex/worktrees` when unset). The environment determines home; it is not a hard-coded account path or inferred from the working directory or workspace.

```text
~/.joystack/
└── state/
    ├── joystack.sqlite3
    ├── exports/
    ├── runtime/
    ├── logs/
    ├── backups/
    └── recovery/

$CODEX_HOME/worktrees/
└── <repo>-<repository-id>/<task-slug>/
```

- The CLI and web UI share one SQLite ledger. The `#board` view counts explicitly registered tasks by stage, regardless of whether work happens in the main worktree or a linked worktree; people maintain tasks in the page, and agents use `ledger.py board list/create/update`. The project filter includes registered repository names and projects named on board tasks, so an existing repository can be selected before its first task is created. The board supports project, owner and keyword filters, adding a task in a column, and moving cards between stages by drag and drop or the edit form. Worktree inventory and delivery links remain in their own view. Creating or registering a worktree does not create a board task, and its state is not a task stage or a live Git or platform check. Use `ledger.py local-model summary` to read historical model records. Final replies link the verified ledger page. For an old state directory, stop ledger clients, preview `ledger.py migrate-state`, then run it with `--apply`. Run `worktrees.py init` to import legacy JSON. Desktop readers use `exports/worktrees.json`.
- Board tasks may link an application ID or an exact function application name. An owning adapter can write open change snapshots, available terminal status counts, and an observation time; page refresh reads that local snapshot and never changes the task stage. The public board does not contain platform credentials or query internal services.
- A configured delivery adapter adds a read-only attention view to the local workbench. Each item shows the affected version, reason, supporting details, and next action. The view reads the latest [local projection](skills/joy-stack/references/global-home.md#delivery-attention) and shows when each item was observed.
- The local workbench defaults to `http://127.0.0.1:8765/`. Repeated launches reuse the same server and print its URL without opening another browser page; an occupied port is reported instead of silently choosing a random one.
- The local `#timeline` first lists projects, then shows the selected project's most recent records by day. Type filters separate tasks, worktrees, change snapshots, and Codex sessions. Changes observed in one board snapshot are folded into one expandable card; unlinked changes remain at project level rather than appearing to belong to a worktree. Repositories with the same name stay separate; board tasks with an ambiguous repository are listed as unassigned. Each top-level Codex session shows its latest user question and message, with the latest 50 messages available on expansion for the last seven days. Subagent sessions, tool output, attachments, and injected workspace instructions are excluded. Each type displays up to 200 recent records and indicates when older records are omitted. Task and worktree stages are current ledger snapshots, not a complete event history or proof of a merge. The read-only view does not refresh Git or Aone status.
- Creation plans do not write by default and return a `plan_id` bound to normalized parameters and the observed refs. After a person confirms that exact plan, `worktrees.py create --apply --human-confirmed --confirmation-evidence ... --expected-plan-id ...` rejects drift before writing, then records the task, session, base commit, target branch, confirmation evidence, and cleanup conditions. Reusing an existing worktree does not trigger this creation gate.
- The inventory covers registered or explicitly selected repositories, Codex's worktree root, and the old grouped layout under `.joystack/worktrees`. It does not discover legacy flat folders. `scan` saves observed facts in a separate JSON snapshot; unknown purposes, unresolved folders, read failures, and unchecked occupancy remain explicit.
- Existing directories and Codex-managed worktrees are not automatically moved or claimed. Sharing a directory does not make Codex manage JoyStack-created worktrees. Age alone can prompt review, not deletion.
- After a repository move, repair linked worktrees with Git. Once a worktree is natively removed and its path is absent, `forget --replacement-repo` verifies that the new repository no longer registers it before retiring a stale record.
- Run `python3 skills/joy-git/scripts/worktree_web.py` to open the local web ledger. It groups status by repository, scans an explicit repository, and registers or updates task purpose through the CLI. The server runs in the background; repeat the command to reopen it or add `--stop` to stop it. The page does not create or delete worktrees.
- The local workbench displays redacted Spotlight images as a searchable gallery with a full-size viewer and a download action for the archived image. Images stay in the private local archive and are read through a session-protected loopback endpoint; raw captures and filesystem paths are not exposed. On macOS, `python3 skills/joy-git/scripts/worktree_web.py --install-service` enables a login service that restarts after exit at `http://127.0.0.1:8765/` (`--port` changes the port); `--remove-service` removes it.
- Cleanup plans do not delete directories. A desktop UI can claim, update, and preview through this CLI without editing the ledger itself. Actual cleanup rechecks the reviewed HEAD and target commit, adopted work, unsaved files, retention reasons, and active sessions and processes.

An explicit `JOYSTACK_HOME` configuration can override the data root. Restricted platforms supply an allowed path boundary through `JOYSTACK_WORKSPACE` or `--workspace`. That boundary does not redefine home: an incompatible default location must be reported rather than silently relocated to the working directory. Path checks do not replace the platform sandbox or exempt native side effects such as Git hooks.

See the [worktree lifecycle](skills/joy-git/references/worktrees.md) for operations and the [global directory contract](skills/joy-stack/references/global-home.md) for paths and platform adaptation.

## Updating

Before updating, check the installation source, project or global scope, and any local customizations. Preserve changes that need to be kept. Do not use an overwrite to resolve conflicts or delete `.joystack` or existing worktrees.

### Installed with the Skills CLI

From the original project directory, update every JoyStack module and add newly published modules in one command:

```bash
npx skills add youngjunning/joystack --skill '*' -y
```

For a global installation, use:

```bash
npx skills add youngjunning/joystack -g --skill '*' -y
```

These commands install the complete current module set from JoyStack only and overwrite existing skills with the same names. `-y` skips confirmation and uses the agents detected by the CLI. Add `-a codex` to target Codex only. Back up local customizations first, or omit `-y` to review the overwrite summary. `npx skills update -g` updates global skills from **every source**, so it is not the JoyStack-only command. See the [Skills CLI reference](https://github.com/vercel-labs/skills/blob/main/docs/commands.md).

### Used from a source checkout

If the installed Skill entrypoints link to a local JoyStack repository, inspect that checkout first. After preserving changes that need to be kept and confirming the upstream, update by fast-forward:

```bash
git status --short --branch
git pull --ff-only
```

Stop if history has diverged or conflicts require a decision; do not force an overwrite. Symlinks resolve to the updated source. If the installation uses copies, synchronize the reviewed Skill directories using the original installation workflow.

### Imported through a platform

Obtain the selected version again, back up local customizations, and use the platform's update or replacement workflow to import each complete Skill directory. Keep supporting references, scripts, LICENSE, and NOTICE files together; do not mix versions of unknown provenance. If the platform has no update action, do not uninstall the old version on your own.

After updating, check that the host can discover the required modules. Reload requirements depend on the host. Skill files and `.joystack` runtime data are managed separately: updates do not automatically clear records, move directories, or rerun historical tasks.

## Versions and releases

**Public compatibility.** The public contract covers catalogued Skill names, documented CLI commands, existing JSON receipt fields and their meanings, and upgrades of persisted task and capture records. Compatible additions can ship in a minor release. Removing an entrypoint, changing the meaning of an exit code or requiring an incompatible data migration calls for a major release.

**Upgrading from a version with `joy-worktree`.** Install `joy-stack`, `joy-git`, and `joy-spotlight` at the same tag. Use the CLI and workbench entrypoints in `joy-git` and keep your existing SQLite ledger and private archives. If an existing macOS service points to the old directory, follow the [service migration steps](skills/joy-git/references/worktrees.md#本地网页台账).

**Upgrading from 0.x.** Spotlight callers must handle exit `4` (`cleanup_required`): the redacted record is committed, but private staging cleanup failed. Use the returned record once and clean up the named packet locally. Exit `3` still requests private review. [Spotlight receipts](skills/joy-spotlight/SKILL.md) · [Storage and migration](skills/joy-stack/references/global-home.md)

The [`main` release workflow](.github/workflows/release.yml) runs repository validation and tests, then tags the verified commit as `vX.Y.Z` and publishes notes on [GitHub Releases](https://github.com/youngjunning/joystack/releases). Stable tags are the version source of truth; there is no manually maintained version file. The first version is `v0.1.0`.

For user-facing changes, add one or more `Release-Note: <user impact>` lines to the commit body. The workflow groups notes since the previous stable tag, uses commit subjects as a fallback and retains the GitHub changelog.

- After the first release, commits since the last stable tag determine the largest bump: a Conventional Commit `!` or a `BREAKING CHANGE:` / `BREAKING-CHANGE:` marker bumps major, `feat:` or `feat(scope):` bumps minor, and other commits, including documentation and workflow changes, bump patch. Closely spaced pushes may be grouped into a single release.
- Runs publish serially and do not assign a new version to superseded commits. Reruns cannot duplicate a release. If tag creation succeeded but publishing failed, rerun that commit's original Actions run to publish the same tag as long as the commit is still in `main` history, then retry the current `main` run. The workflow does not skip an unpublished stable tag to create a newer version. Failed validation cannot publish. A manual run from `main` requires no version input.

## Development and verification

The [quality guide](docs/quality.md) lists observable outcomes for read-only tasks, screenshot redaction, damaged ledgers, and release retries. Choose the cases affected by the change and record what still requires a real host.

On November 23, 2026, JoyStack selectively incorporated tstack methods for semantic refresh of old changes, takeover credit, problem-first PR communication, observation versus merge gates, and bounded review lifecycles. These extend existing modules: no Full Send/Stop controllers, watcher runtime, or mandatory three-provider council were added. See the [integration record](skills/joy-stack/references/tstack-integration.md) for mappings, twelve cases and evidence limits, and the [implementation plan](docs/plans/2026-11-23-tstack-integration.md). Static contract tests do not establish real PR/MR or multi-model execution success.

`skills/` contains the maintained module sources; `catalog.json` is the catalog. Run these commands from the repository root:

Run these commands in an active Python virtual environment.

```bash
python3 -m pip install Pillow PyYAML==6.0.3
python3 scripts/validate.py
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 -m unittest discover -s skills/joy-git/scripts -p 'test_*.py'
```

Validation checks module metadata, catalog consistency, bundled resources, and the public-content boundary. Tests cover independent mounts and worktree management. On restricted platforms, test temporary directories follow the workspace rules.

When changing capabilities, update the module contracts, catalog, and both READMEs. Preserve author metadata, attribution, and license files. Report only the verification actually performed; documentation and local tests do not substitute for acceptance in the target platform.

## Sources and license

An upstream sync integrates useful methods into existing JoyStack skills. Review all tracked sources unless a scope is given, test the behavior and record skipped changes before advancing each reviewed baseline. This includes checking for edits during diff reads and measuring combined optimizations together.

Maintainers can check updates from the [last reviewed upstream commits](skills/joy-stack/references/upstreams.json) with `python3 scripts/upstream_diff.py matt`. The [review protocol](skills/joy-stack/references/integration-sources.md) explains when to advance a base commit.

After the [cross-upstream review](skills/joy-stack/references/integration-sources.md), JoyStack distinguishes author notes from reviewer findings, checks fixes proposed in another PR against the target branch, and compares old and new behavior on the same input during refactors.

The [December upstream review](skills/joy-stack/references/matt-pocock-integration.md) explains how JoyStack selects actionable children of a decision map, carries acceptance criteria from a parent spec into implementation, and detects mocks that disagree with the real dependency.

JoyStack is distributed under the [MIT License](LICENSE).

- Engineering-method sources have separate records: [Matt Pocock Skills](skills/joy-stack/references/matt-pocock-integration.md), [Lauren Tan's pstack](skills/joy-stack/references/pstack-integration.md), and [Theo Browne's tstack](skills/joy-stack/references/tstack-integration.md). Each records provenance, the reviewed snapshot, current method mapping, exclusions, and evidence limits. Unknown original versions remain unknown; a fresh review snapshot is not presented as historical provenance. The [current Matt/pstack comparison](docs/research/2026-11-23-matt-pstack-current-comparison.md) separates coverage, gaps, and recommendations not yet implemented.
- The `joy-stack` teaching workspace is adapted from Matt Pocock's `teach`; its [fixed source, NOTICE, and MIT license](skills/joy-stack/references/teaching/NOTICE.md) ship with the reference. The integration adds explicit routing and JoyStack boundaries without importing an upstream runtime.
- [Oil dev skills](https://github.com/oil-oil/oil-dev-skills) is a method source only, never an installed, invoked, optional execution or fallback dependency. JoyStack and existing host tools provide the capabilities. See the [oil integration record](skills/joy-stack/references/oil-dev-integration.md) and the complete [integration index](skills/joy-stack/references/integration-sources.md).
- The user-supplied [oil-ui-pro 0.39.0 review](skills/joy-stack/references/oil-ui-pro-integration.md) is a bounded source review. Its public methods are already covered by existing modules. The archive had no license or public source baseline, so JoyStack does not copy, install, invoke, or depend on its package, scripts, or assets.
- `joy-loop` is adapted from `sol-loop` in [t3dotgg/tstack](https://github.com/t3dotgg/tstack/tree/11e37a74d0a6868c121cd0910ab2b3bd9873b92a), retains the [upstream MIT license](skills/joy-loop/LICENSE), and documents its original author and adaptation scope in [NOTICE](skills/joy-loop/NOTICE.md).
- `joy-token` adapts selected ideas from [codex-token-skills](https://github.com/lokikill123/codex-token-skills) across models and hosts. Cache use, reasoning controls, and usage measurement depend on the actual interface. Its [source record](skills/joy-token/references/sources.md) identifies the reviewed snapshot, optional official examples, and measurement limits. Cache hits, total tokens, and billing savings require separate evidence.

These references are not runtime dependencies. JoyStack can be used without installing the upstream suites.
