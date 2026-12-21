#!/usr/bin/env bash
# Publish result files to the `seedface-data` branch, where the web app reads them.
#   publish-data.sh SRC DEST [SRC DEST ...]
# DEST is a path inside the data branch, e.g. runs/abc123.json.
# Uses the credentials actions/checkout left in this repo, so the job needs
# `permissions: contents: write`. Creates the branch on first use and retries
# if another run pushed at the same time.
set -euo pipefail

BRANCH="${DATA_BRANCH:-seedface-data}"
[ $(( $# % 2 )) -eq 0 ] && [ $# -gt 0 ] || { echo "usage: $0 SRC DEST [SRC DEST ...]" >&2; exit 2; }
ARGS=("$@")
for ((i = 0; i < ${#ARGS[@]}; i += 2)); do
  [ -f "${ARGS[i]}" ] || { echo "missing file: ${ARGS[i]}" >&2; exit 1; }
  case "${ARGS[i+1]}" in /*|*..*) echo "bad destination: ${ARGS[i+1]}" >&2; exit 2 ;; esac
done

ROOT="$(git rev-parse --show-toplevel)"
WT="$(mktemp -d)/data"
export GIT_AUTHOR_NAME="seedface-bot" GIT_COMMITTER_NAME="seedface-bot"
export GIT_AUTHOR_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"
export GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"

for attempt in 1 2 3 4 5; do
  rm -rf "$WT"; git -C "$ROOT" worktree prune
  if git -C "$ROOT" fetch --quiet --depth 1 origin "refs/heads/$BRANCH" 2>/dev/null; then
    git -C "$ROOT" worktree add --quiet --detach "$WT" FETCH_HEAD
  else
    echo "Creating branch $BRANCH"
    git -C "$ROOT" worktree add --quiet --detach "$WT"
    git -C "$WT" checkout --quiet --orphan "data-$$-$attempt"
    git -C "$WT" rm -rfq --ignore-unmatch .
    git -C "$WT" clean -fdxq
    printf '%s\n' "# Seedface data" "" \
      "Backtest results (runs/) and daily scan signals (signals/) written by the GitHub workflows" \
      "and read by the Seedface web app. Made by machine; no need to edit." > "$WT/README.md"
    # stop Vercel from trying to build this branch
    mkdir -p "$WT/web"
    printf '%s\n' '{"git":{"deploymentEnabled":false},"ignoreCommand":"exit 0"}' > "$WT/web/vercel.json"
  fi
  for ((i = 0; i < ${#ARGS[@]}; i += 2)); do
    mkdir -p "$WT/$(dirname "${ARGS[i+1]}")"
    cp "${ARGS[i]}" "$WT/${ARGS[i+1]}"
  done
  git -C "$WT" add -A
  if git -C "$WT" diff --cached --quiet; then echo "Nothing new to publish."; exit 0; fi
  git -C "$WT" commit --quiet -m "data: ${ARGS[1]}${GITHUB_RUN_ID:+ (run $GITHUB_RUN_ID)}"
  if git -C "$WT" push --quiet origin "HEAD:refs/heads/$BRANCH"; then
    echo "Published to $BRANCH: $(for ((i = 1; i < ${#ARGS[@]}; i += 2)); do printf '%s ' "${ARGS[i]}"; done)"
    exit 0
  fi
  echo "Push raced with another run; retrying ($attempt)"; sleep $((attempt * 3))
done
echo "Could not publish after 5 tries" >&2; exit 1
