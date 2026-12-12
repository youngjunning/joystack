# SQLite screenshot ledger

JoyStack stores this index in `~/.joystack/state/joystack.sqlite3` alongside worktrees and delivery links. Images and sidecars stay under the private archive root.

The default private archive is `~/.joystack/spotlight`. Review packets use `~/.joystack/spotlight-staging`. To relocate an earlier archive containing a standalone `spotlight.sqlite3`, first import that index with `ledger.py spotlight --root OLD_ARCHIVE import-index`. Then preview `ledger.py migrate-spotlight` and run `ledger.py migrate-spotlight --apply`. The migration moves the archive and packet directories and updates indexed paths and JSON sidecars.

Upgrade all writers before cutover. Run `python3 scripts/archive.py import-index` to import the old `spotlight.sqlite3` in the selected archive root. The transaction preserves IDs, topics, relations, article usages and searchable text. Subsequent archive operations use the shared file. The old database is retained as a cutover backup. Each archive root has its own search scope inside the shared file. Each archived image keeps a same-name JSON sidecar as a portable manifest and recovery source. Neither the database nor the sidecars are publication-ready assets.

## Capture context

New captures can record:

- source: `project`, `task`, `step`, `environment`, URL, page title, viewport, repository, branch, and commit;
- evidence: `what_visible`, `what_proves`, `why_captured`, `known_gaps`, and `suggested_caption`;
- flow: `capture_group_id`, `state=before|choice|result|failure`, and `sequence_index`;
- writing discovery: repeated `article_topic` values.

Use short factual descriptions. `what_proves` must describe only what the pixels establish. Put missing verification or states outside the frame in `known_gaps`.

## Tables

- `captures`: image identity, source, evidence context, flow position, integrity hash, and local paths.
- `capture_topics`: article topics attached to a capture.
- `capture_relations`: explicit links between screenshots in the same or related flows.
- `article_usages`: where a screenshot was later used, including placement and final caption.
- `captures_fts`: FTS5 search projection over writing-oriented fields. The ledger prefers the trigram tokenizer and falls back to `unicode61` when trigram is unavailable.

## Commands

Migrate legacy sidecars without rewriting them:

```bash
python3 scripts/archive.py migrate --verify
```

The command derives a stable `legacy_*` capture ID from each sidecar path. Repeating it updates the same rows instead of creating duplicates. Legacy rows retain empty fields where the old sidecar did not record writing context.

Search the ledger:

```bash
python3 scripts/archive.py find --project project --query "what the screenshot proves" --verify --json
python3 scripts/archive.py find --capture-group-id checkout-flow --state result --json
python3 scripts/archive.py find --article-topic "Agent reliability" --json
```

Link two captures:

```bash
python3 scripts/archive.py relate --source CAPTURE_ID --target CAPTURE_ID --type result --note "Visible result after the choice"
```

Record article use:

```bash
python3 scripts/archive.py use --capture-id CAPTURE_ID --article-id ARTICLE_ID --article-path content/posts/example.md --placement "Verification section" --caption "The final verified state"
```

## Privacy and recovery

The archive root is owner-only; images, sidecars, and the SQLite database are owner-readable. URL query strings and fragments remain forbidden. Keep a private SQLite backup of the shared ledger for full recovery, including relationships and article usages. Use `migrate --verify` to rebuild capture records from sidecars. The database does not store raw OCR text.
