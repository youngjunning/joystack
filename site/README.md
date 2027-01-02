# JoyStack site

The homepage and `/changelog/` read the first 30 public GitHub releases on page load. Only stable published versions are shown. This handles releases published after Vercel builds the commit. Keep one change per `Release-Note:` line and start proposed plans with 下一版计划. The comparison URL comes from the release workflow. Older versions and the no-script fallback link to GitHub. No credentials are required.

Vercel builds also save a best-effort public snapshot. Simulate with `VERCEL=1 python3 site/build.py`. Offline builds use an empty array. Block the GitHub API to test the snapshot warning and check the history link with an empty snapshot. After a release compare the homepage tag, first log entry, notes and comparison link with the public GitHub Release. Run `node --test scripts/test_releases.mjs` for the feed checks.

Run `python3 site/build.py` to generate `site/_build/`. The site is static and its module list comes from the repository catalog. Vercel runs this build and publishes the generated directory.

Preview with `python3 -m http.server --directory site/_build --bind 127.0.0.1`. The home page exposes the project install command. The workflow examples link to module IDs generated from the catalog. Keep all four paths and the install anchor stable. With JavaScript disabled, all examples and module summaries remain readable.

Run `python3 -m unittest discover -s scripts -p test_site.py` before delivery. Also check copying the command, switching examples, following module links, searching with and without matches, and keyboard navigation on narrow and wide screens.

The custom domain is configured in Vercel. Set the DNS record to the value Vercel gives for `joystack.youngjunning.com`. Verify the domain and HTTPS before redirecting the former `/joystack` pages.

The homepage runs the repository's deliveryLinkChanges function against three sample inputs in the browser. The build copies that module verbatim. Compare the inputs with `node --test skills/joy-git/scripts/test_worktree_delivery_links.mjs` and exercise each button after deployment. This checks the payload a client would send. No model, database or second browser session participates. The related agent workflow and prompt illustrate how a developer can investigate their own project.

The homepage hero runs independently of the regression example. Compare frames without resizing or moving the pointer. Pause with the keyboard, scroll past the canvas and back, and check that it stays paused. With reduced motion enabled the first frame is static until the visitor chooses playback. Check narrow screens for clipped trails and text contrast.
