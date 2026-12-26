#!/usr/bin/env bash
# Scan the commits a pull request adds, one by one, with gitleaks.
#
#   scan.sh <repository path> <base branch> <head commit> <gitleaks> [<config>]
#
# Exit 0: nothing found. Exit 1: a finding, or the scan could not be made.
# gitleaks runs with --redact: no value is printed.
#
# Each commit is read on its own, so a secret added in one commit and removed
# in the next is still found: both commits stay readable on GitHub after a
# squash merge.
set -euo pipefail

repository="$1"
base_ref="$2"
head_sha="$3"
gitleaks="$4"
config="${5:-}"

fail() {
  echo "::error::$1"
  exit 1
}

cd "$repository"

# Fetch the pull request's commits and nothing else. In a shallow checkout
# (the default), the history stops where the base branch begins; one more
# level brings the parents, so the oldest commit is read as a change and not
# as the whole repository.
commits=()
if [ "$(git rev-parse --is-shallow-repository)" = "true" ] &&
  git fetch --quiet --no-tags --shallow-exclude="$base_ref" origin "$head_sha" 2>/dev/null; then
  mapfile -t commits < <(git rev-list "$head_sha")
  git fetch --quiet --no-tags --deepen=1 origin "$head_sha"
else
  # A full checkout, or a server that refused the short fetch.
  depth=()
  if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
    depth=(--unshallow)
  fi
  git fetch --quiet --no-tags "${depth[@]}" origin "$head_sha" \
    "+refs/heads/$base_ref:refs/remotes/origin/$base_ref" ||
    fail "Secret check: the pull request's commits could not be fetched; nothing was scanned."
  mapfile -t commits < <(git rev-list "$head_sha" --not "refs/remotes/origin/$base_ref")
fi

if [ "${#commits[@]}" -eq 0 ]; then
  echo "::notice::Secret check: the pull request adds no commit to $base_ref; nothing to scan."
  exit 0
fi

# gitleaks answers "no leaks found" when git itself fails, so the same git
# call is made first and must succeed.
git log --no-walk --format=%H "${commits[@]}" >/dev/null ||
  fail "Secret check: git could not read the pull request's commits; nothing was scanned."

arguments=(git --redact --no-banner --no-color --verbose --log-opts="--no-walk ${commits[*]}")
if [ -n "$config" ]; then
  arguments+=(--config "$config")
fi

log="$(mktemp)"
status=0
"$gitleaks" "${arguments[@]}" . >"$log" 2>&1 || status=$?
cat "$log"

if grep -q -E '^[0-9]{1,2}:[0-9]{2}(AM|PM) ERR ' "$log"; then
  rm -f "$log"
  fail "Secret check: the scan itself failed (see the lines above); nothing can be said about these commits."
fi
rm -f "$log"

case "$status" in
  0)
    echo "Secret check: ${#commits[@]} commit(s) scanned, nothing found."
    ;;
  1)
    fail "Secret check: a credential was found in this pull request's commits (rule, file and commit above; the value is not printed). Treat it as leaked: replace it where it is used, then remove it from the branch. For a made-up value, add '# gitleaks:allow' to its line or its fingerprint to .gitleaksignore."
    ;;
  *)
    fail "Secret check: gitleaks ended with status $status; nothing can be said about these commits."
    ;;
esac
