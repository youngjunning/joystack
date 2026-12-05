# Package boundaries for products and automation systems

Use when a product is adding independently consumed packages, migrating a library from another repository, or debating names such as SDK, runtime, agent, CLI, and kit. Start with actual callers and deployment units; the folder tree is the result of those decisions.

## Name the artifact by what it does

| Term | Contract and owner | Typical form | Split signal |
| --- | --- | --- | --- |
| SDK | Client API used by another program; translates calls and errors without secretly owning the remote task or resource lifecycle. | Installable library with explicit imports and types. | A real external caller needs a stable API or release cadence. |
| Runtime | Code or process that executes a loop, command, or workflow and owns its live state, cancellation, and recovery. | Deployable service or embeddable engine; say which one. | It needs an independent host, authority, resource budget, or lifecycle. |
| Agent | A concrete decision loop with model, context, tools, and task completion contract. | Runtime module or installable package when reused. | A second task or host consumes the same loop contract; otherwise keep it local. |
| CLI | Human/script command surface, exit codes, output format, and configuration. | Package with a `bin` entry, usually a thin client of the SDK or service. | Users need terminal or CI entry independent of the application. |
| Adapter/provider | Binds a public contract to one browser, device, cloud, protocol, or model backend. | Internal module first; separate package when dependencies or adoption differ. | A second implementation or consumer proves a stable extension seam. |
| Kit | Curated bundle of examples, templates, commands, or ready-made integrations; it does not imply a runtime boundary. | Documentation or distribution bundle. | Use only when the bundle has a named audience and support promise; otherwise choose a precise artifact name. |

A package may contain runtime code; a running runtime is still a process with separate deployment and operational evidence. A shared type file is not automatically an SDK. A command that starts an Agent is not automatically a second Agent implementation. Avoid creating empty packages to make the repository resemble a target diagram.
Repository build or release scripts are maintainer tooling; they do not satisfy a user-facing CLI contract. Create a CLI only for a real terminal caller, then keep it a thin front end to the same authorized operations used by programmatic callers.

## Derive the package graph

1. Inventory current callers, deployables, entrypoints, lockfiles, published artifacts, and versions. Mark each as source-only, built, published, installed, or accepted by a target user. Record existing imports and compatibility promises before moving files.
2. Draw the smallest useful dependency graph. Keep public client contracts toward the edge, implementation and environment adapters behind explicit exports, and deployable applications outside the installable package set. Shared protocol/types become a package when more than one real build needs versioned compatibility, not merely to avoid a relative import.
3. Split when at least one boundary has evidence: independent consumers, runtime/platform dependency isolation, ownership or trust boundary, release cadence, or failure containment. If none exists, use modules in one package. Keep optional model, browser, or native dependencies out of default imports; give adapters explicit subpaths or packages.
4. Choose one package manager and lockfile for one install boundary. Preserve the existing product build and release chain unless a measured constraint justifies migration. A workspace manager links local packages; it does not define product responsibility or prove publishability.
5. Specify package exports, supported hosts, dependency/peer policy, SemVer and migration window. Verify clean install, build, tests, type/runtime entrypoints, tarball allowlist, exact registry artifact, and a real consumer separately. A passing workspace test can hide missing shipped files or undeclared dependencies.

When several packages truly form one release unit, version them together; when consumers upgrade on different schedules, use independent versions and explicit compatible ranges. A convenience `kit` or umbrella package must not become an implicit dependency on every runtime, model, browser, or native driver.

## Migrate a published package without two owners

Select a clean source commit and the last verified registry artifact as distinct baselines. Move source, tests, notices, build instructions, and release provenance to the new owner; preserve the old public name through a documented wrapper or compatibility release if active consumers depend on it. First prove the new package can build and pack independently. Then publish and read back the exact artifact, upgrade consumers, run their target acceptance, and only then stop the old publication path. Keep uncommitted or unpublished upstream work visible and forward-port it before claiming parity. Moving files, renaming a package, publishing it, and adopting it are separate gates.

## Evidence and sources

- [npm workspaces](https://docs.npmjs.com/cli/using-npm/workspaces/) and [pnpm workspaces](https://pnpm.io/workspaces) describe two workspace mechanisms; choose by the repository's installed toolchain and target build, not by a generic monorepo preference.
- [Node package entry points](https://nodejs.org/api/packages.html#package-entry-points) defines explicit `exports` and subpath boundaries; [npm package fields](https://docs.npmjs.com/cli/configuring-npm/package-json/) covers `bin`, `files`, and peer dependencies.
- [npm pack](https://docs.npmjs.com/cli/pack/) supports a dry run of shipped files. [Changesets versioning and publishing](https://github.com/changesets/changesets/blob/main/site/guide/versioning-and-publishing.md) separates version changes from publication; neither replaces registry and consumer acceptance.
