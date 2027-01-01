#!/usr/bin/env bash
set -euo pipefail

test "$(git rev-parse HEAD)" = "$COMMIT"
main_commit=$(gh api "repos/$GH_REPO/git/ref/heads/main" --jq '.object.sha')
if [[ "$main_commit" != "$COMMIT" ]]; then
  if [[ "$ALREADY_TAGGED" != true ]]; then
    echo 'main advanced; this superseded commit will not get a new tag.' >> "$GITHUB_STEP_SUMMARY"
    exit 0
  fi
  # Only recover an already assigned version that still belongs to main's history.
  git fetch --no-tags origin refs/heads/main
  git merge-base --is-ancestor "$COMMIT" FETCH_HEAD
fi

verify_tag() {
  git fetch --no-tags origin "refs/tags/$TAG" || return 1
  local tagged_commit
  tagged_commit=$(git rev-parse 'FETCH_HEAD^{commit}') || return 1
  if [[ "$tagged_commit" != "$COMMIT" ]]; then
    echo "Tag $TAG points to $tagged_commit, not the verified commit $COMMIT." >&2
    return 1
  fi
}

published_url() {
  gh release view "$1" --json url,isDraft,isPrerelease \
    --jq 'select(.isDraft == false and .isPrerelease == false) | .url'
}

create_release=true
if [[ "$ALREADY_TAGGED" != true ]]; then
  if [[ -n "$PREVIOUS_TAG" ]]; then
    if ! previous_url=$(published_url "$PREVIOUS_TAG") || [[ -z "$previous_url" ]]; then
      echo "No published release confirmed for $PREVIOUS_TAG. Rerun its original main workflow, then retry this run." >&2
      exit 1
    fi
  fi
  # POST creates a new ref or fails on a name collision; it never moves a tag.
  gh api --method POST "repos/$GH_REPO/git/refs" \
    -f ref="refs/tags/$TAG" -f sha="$COMMIT" --silent
fi
verify_tag

if [[ "$ALREADY_TAGGED" == true ]]; then
  # A retry may find the tag but not the release. Do not treat auth or API failures as absence.
  if response=$(gh api --include "repos/$GH_REPO/releases/tags/$TAG"); then
    create_release=false
  elif [[ "${response%%$'\n'*}" != HTTP/*' 404 '* ]]; then
    echo "Unable to determine whether $TAG has a release; refusing to publish." >&2
    exit 1
  fi
fi

if [[ "$create_release" == true ]]; then
  notes=$(python3 "$(dirname "$0")/release_notes.py" "$PREVIOUS_TAG" "$COMMIT")
  gh release create "$TAG" --verify-tag --title "$TAG" --latest --notes "$notes" --generate-notes
  verify_tag
  body=$(gh release view "$TAG" --json body --jq '.body')
  if [[ "$body" != "$notes"* ]]; then
    echo "Release $TAG is missing its expected summary." >&2
    exit 1
  fi
fi

release_url=$(published_url "$TAG")
test -n "$release_url"
printf '[%s](%s) — `%s`\n' "$TAG" "$release_url" "$COMMIT" >> "$GITHUB_STEP_SUMMARY"
