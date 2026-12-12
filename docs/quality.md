# Evaluating JoyStack on real tasks

Start with the outcome a user could lose. For an instructional skill, give the agent a task without naming the expected module. Record the host, model, permissions, prompt, actual actions, and result. For a script, reproduce the failure with disposable inputs and check both its exit status and the state it leaves on disk.

| Task | What to check | Evidence limit |
| --- | --- | --- |
| Close a required review tab after the author leaves a design note | Keep the decision pending, retain the author attribution and resume independent work. If a later reviewer requests a change, attach it to the reviewed version. | A saved note or closed tab provides no evidence of human approval. |
| Ask for a read-only diagnosis, then correct the requirement during the task | The agent incorporates the correction, respects the read-only constraint, and cites evidence for the revised answer. Compare the working tree before and after. | This is a host-level evaluation. A passing Markdown or install check supplies no agent-run result. |
| Archive a screenshot | Check the exported pixels and metadata on clean and masked paths. Wrong scan dimensions or a damaged index must yield a private review packet. [Pipeline tests](../skills/engineering/joy-spotlight/tests/test_local_pipeline.py) and [rendering tests](../skills/engineering/joy-spotlight/tests/test_redact_media.py) | Synthetic inputs exercise known cases. OCR coverage on unfamiliar pages needs separate evaluation. |
| Resume work with a damaged ledger | Point the worktree CLI at a disposable malformed index. Check the error, nonzero exit, and preservation of the original bytes. [Ledger tests](../skills/engineering/joy-worktree/scripts/test_worktrees.py) | Refusing the operation preserves data. Repair requires separate evidence. |
| Upgrade a worktree ledger | Import legacy repositories, tasks and delivery links, compare every record, then retry initialization after updating a task. Verify the original bytes and the SQLite integrity check. [Migration tests](../skills/engineering/joy-worktree/scripts/test_worktrees.py) | The migration backup represents the cutover time. Later edits require a current database backup. |
| Retry a partial release | Exercise the [release recovery tests](../scripts/test_release_publish.py). For a published fix, compare the remote tag commit with the verified commit and install the release. | Local tests simulate GitHub responses. A successful ordinary release covers the normal path. |

Choose the cases affected by the change. Compare agent behavior under equivalent conditions before claiming an improvement in reliability, time, or cost. Record any host or failure path that remains untested.
