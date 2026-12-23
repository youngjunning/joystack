---
name: joy-spotlight
license: MIT
description: Capture and privately archive UI screenshots with local OCR and redaction. For interaction recordings, capture continuous video using the host recorder and verify explanations on every output frame. 界面截图本机脱敏归档，连续录屏逐帧覆盖动作或状态说明。
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# JoyStack Spotlight

Turn an actual product flow into a screenshot or recording that lets a viewer understand what the product does. The result can stand alone or be used in any presentation, document, page, or message. Interface implementation belongs to the product's design and engineering workflow; prose belongs to the writing workflow.

## Choose the deliverable

- **Product screenshot:** show the product state or detail the viewer needs to understand. Capture the whole relevant UI first, then crop to keep context and text readable.
- **Interaction recording:** show a task from input through visible result. Capture the real UI and preserve the sequence of actions.
- **Edited demo video:** choose one representative task and the steps needed to show its result. Set the aspect ratio, duration, and playback format for the intended viewing surface; add captions, a loop, or a final CTA when useful. A useful sequence is starting state → user action → visible system response → result. Keep controls legible at the displayed size. Trim waiting time without changing the order or inventing an outcome; label simulated data and accelerated playback.

Record the product version or environment, capture date, demonstrated task, and the observed result. Mark simulated data and edited demonstrations. A polished reconstruction must be labeled as such; do not present generated UI as a live screenshot.

## Record and explain the entire interaction

When the user asks for a recording of the full flow, start an actual browser, app, or screen recorder before the first action. Keep it running until the final state has been observed. Browser screencasts can emit frames on visual changes. Preserve the capture timestamps and hold the last visible frame while the page is static. Label the capture surface, test fixtures, any gaps, and any edited timing accurately. A slideshow assembled from state screenshots is a separate deliverable. Archive meaningful screenshots separately with the same capture group when available.

Add a visible explanation to **every exported video frame**, including the opening view, idle periods, and the final view. Describe the action, the visible response, or what the current state proves. Keep one caption across consecutive frames with the same meaning and change it when the action or state changes. Write captions from observed evidence and apply the same privacy review to that text. Burn captions into the export and keep them clear of controls, status text, and other evidence. Add a caption area outside the captured content if the interface has no safe space.

Before delivery, confirm that the caption timeline covers the first through the last decoded frame with no uncovered frame or ambiguous overlap. Check the exported pixels at the start and end and on both sides of each caption change. Record the verified coverage with the output. If continuous capture or caption verification is unavailable, report the missing evidence with the artifact.

## Archive screenshots from every UI automation task

Whenever browser or app automation performs a page operation, use this skill and archive at least one actual observed screenshot that makes the task understandable. Save the initial state needed to explain the task, a consequential choice or approval screen, the result after the action, and any failure that explains a change of course when those states occur. Capture each distinct state once; ordinary clicks, loading spinners, and repeated unchanged pages do not need copies. Use the automation tool's supported screenshot export and save the actual observed pixels. If the tool cannot export a local image, report that gap rather than describing a screenshot as archived.

On a restricted host, verify that the resolved shared ledger, archive and raw staging directories are authorized private locations before capture. Supply `--root` and `--staging-root` when overriding the legacy defaults. Install the matching `joy-stack` core. For independent mounts, set `JOYSTACK_CORE_SKILL_DIR` to its discovered directory. `JOYSTACK_HOME` controls the ledger location.

Before capturing, frame the relevant UI and avoid credential entry, access keys, tokens, personal messages, or unrelated desktop content. Run the local pipeline for the normal path; do not open the image in Codex merely to complete routine capture, OCR, redaction, verification, or archival.

```bash
python3 scripts/local_pipeline.py --input /path/to/capture.png --consume-input --project "project" --task "task" --step "visible result" --environment pre --outcome success --capture-group-id "task-flow" --state result --sequence-index 3 --what-visible "The completed settings screen" --what-proves "The selected option persisted after reload" --why-captured "Keep evidence for the implementation article" --known-gaps "Production was not tested" --suggested-caption "The verified local result" --article-topic "Agent reliability"
python3 scripts/local_pipeline.py --capture-screen --project "project" --task "task" --step "visible result" --environment pre --outcome success
python3 scripts/archive.py find --project "project" --query "result" --verify
```

Prefer `--input --consume-input` when the automation tool can export the relevant page pixels into a disposable local file. This explicit flag moves that file into the owner-only staging packet so the caller path does not retain a second raw copy; do not use it for a user-owned source that must be preserved. Use `--capture-screen` only when the intended page is visibly foregrounded and unrelated desktop content is absent. The pipeline runs macOS Vision locally for sensitive text, label-adjacent values, personal names, faces, and barcodes, applies opaque masks, strips metadata, rescans the result, and archives it under `~/.joystack/spotlight` with searchable metadata. Ordinary public and demo URLs remain readable; credential-bearing URL parameters, private network addresses and internal hostnames still trigger masks. Previously masked archives are not reversible and need a new capture if the visible text matters.

- Exit `0` with `status: archived`: the redacted record was committed and its private staging packet was removed. Continue without loading the image.
- Exit `4` with `status: cleanup_required`: the redacted record already exists. Retain its ID and report the staging cleanup failure. Retry only cleanup of the indicated packet after checking ownership and location. Keep the image closed; resubmitting the input can duplicate the archive.
- Exit `3` with `status: review_required`: the script retained an owner-only packet under `~/.joystack/spotlight-staging`. Only then may Codex inspect the packet, starting with `redacted.png` when present and opening the raw `capture.png` only if the warning cannot otherwise be resolved. Resolve or withhold the capture; never treat this status as archived.
- Check `reason_codes` on `review_required`. A scan-dimensions mismatch leaves the capture in private staging. `archive_index_failed` preserves the packet when the archive database cannot accept the record. Diagnose the index before retrying. Still exports flatten transparency onto white and discard embedded source metadata, including ICC profiles. A PNG with a grayscale or truecolor transparency key at a depth other than eight bits returns `unsupported_transparency`. Use a trusted eight-bit export or withhold the capture.

Every successful archive writes the image and portable JSON sidecar, then indexes the same record in the private SQLite ledger at `~/.joystack/state/joystack.sqlite3`. Populate the writing context when it is known: what is visible, what the pixels prove, why the screenshot was kept, remaining gaps, a possible caption, and article topics. Use `capture_group_id`, `state`, and `sequence_index` to keep a UI flow together. SQLite is the search and relationship source; sidecars remain the recovery source. Read [SQLite screenshot ledger](references/sqlite-ledger.md) when migrating legacy records, linking captures, recording article use, or querying the schema.

Use `--outcome before|success|failure|pending` to describe only what the screenshot proves. Add `--url` only when the URL has no credential or sensitive query string. When writing later, search the archive by project, task, keyword, or `--since YYYY-MM-DD`; `--json` returns metadata for scripts. Open the retrieved image and apply the privacy gate below before placing it in an article. Do not treat an earlier screenshot as proof of the current live state.

When importing an older screenshot, pass its known original date with `--captured-at YYYY-MM-DD`; otherwise the helper uses the current time as both capture and archive time. The metadata keeps `captured_at` and `archived_at` separate.

## Capture and privacy gate

1. Prefer a demo account or fixture data that contains no real customer, employee, account, or credential values. Inspect the entire capture surface, including browser chrome, tabs, notifications, menus, hover states, autocomplete, URLs, cursor tooltips, and the surrounding desktop.
2. Capture locally through `local_pipeline.py`, or explicitly consume a disposable automation export with `--input --consume-input`. The normal pipeline keeps raw pixels only in an owner-only staging packet and never uploads or commits them; it never silently deletes an input without the consume flag.
3. Let the local macOS Vision scanner find structured sensitive values, labeled identifiers, credential URL parameters, private network addresses, faces, and barcodes without printing recognized text. Keep headings, navigation, buttons, and field labels readable. Use the detected value's glyph bounds when available and check only the closest compatible value for a standalone field label. For recordings, extract every frame and run an equivalent local pipeline. Every exported frame needs equivalent coverage.
4. Let the local renderer apply constant, fully opaque RGB covers and strip source metadata. The default is quiet gray `#E9EDF1`; blur, mosaic, transparency, and generated repairs are not allowed because they do not guarantee removal.
5. Let the pipeline rescan the exported pixels. A clean rescan archives without Codex visual inspection. Scanner warnings, invalid output, residual regions, or local tool failures must return `review_required`; inspect only that private packet and widen masks, replace the source with safe demo data, or withhold the capture.
6. Before publishing or sharing an archived item, separately validate current relevance, dimensions, legibility, captions, and source-specific restrictions. The private automatic archive is writing source material, not proof that an image is ready for external distribution.

When a documentation heading is mistaken for a person's name, compare it with the separate product label visible in the same capture. The scanner uses that match for supported product-title shapes and checks a complete heading elsewhere before trusting a clipped heading at the right edge. Credential and field-value checks still apply. Re-capture to replace a previously masked screenshot.

Image generation may create decorative illustrations or clearly labeled mockups. For evidence screenshots, use pixel-preserving crop and opaque masks: generative edits can silently change visible text, URLs, counts, or controls. Keep raw captures and manifests out of published artifacts. The exported file contains newly encoded pixels and no source metadata; verify the actual output rather than relying on the rendering command alone.

## Manual helper mode

Use these lower-level helpers only after `review_required`, for recordings not yet supported by the automatic still-image pipeline, or during a separate publication review. They are not part of the ordinary `archived` path. The helpers use pixel coordinates in the source image or video. `scan_macos.swift` emits candidate regions without recognized text; no deterministic scanner can classify every identity or visual secret, so ambiguous text blocks return `review_required` instead of being silently treated as safe.

```bash
swift scripts/scan_macos.swift capture.png > masks.json
python3 scripts/redact_media.py --input capture.png --output capture-redacted.png --masks masks.json
python3 scripts/redact_media.py --input demo.mp4 --output demo-redacted.mp4 --masks video-masks.json
```

The Python renderer requires Pillow for still images and FFmpeg/FFprobe for recordings. A region has `x`, `y`, `width`, `height`, `mode: "solid"`, and optional opaque `color: "#RRGGBB"`; video regions can also set `start` and `end` in seconds. Omit times to cover the full clip. The renderer rejects invalid bounds, mosaic, and alpha colors, and writes output without source metadata. Its completed run proves only that specified regions were overwritten; manual visual review applies only to this helper mode or later publication work, not to a clean automatic `archived` result.

For example, `{"regions":[{"x":120,"y":44,"width":180,"height":36,"mode":"solid","color":"#E9EDF1"}]}` irreversibly covers a sensitive value at that location. A full-duration video mask uses the same region without `start` or `end`. Candidate OCR output is a starting manifest; merge overlapping regions and widen them before rendering. For high-risk exports, verify with two synthetic inputs that differ only inside the covered area: their exported pixels must be identical.
