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
work="$(mktemp -d)"
trap 'rm -rf "${work:?}"' EXIT

# The whole history of the two branches, before the range is computed. A
# shallow one can stop at a merge of the base branch and hide the commits the
# branch made before it.
depth=()
if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
  depth=(--unshallow)
fi
git fetch --quiet --no-tags "${depth[@]}" origin "$head_sha" \
  "+refs/heads/$base_ref:refs/remotes/origin/$base_ref" ||
  fail "Secret check: the pull request's commits could not be fetched; nothing was scanned."

git rev-list --parents "$head_sha" --not "refs/remotes/origin/$base_ref" >"$work/commits" ||
  fail "Secret check: git could not list the pull request's commits; nothing was scanned."

# A merge of more than two branches cannot be merged again by git, so it is
# read against its first parent (which can also show lines of the base).
ordinary=()
octopus=()
while read -r -a line; do
  if [ "${#line[@]}" -gt 3 ]; then
    octopus+=("${line[0]}")
  else
    ordinary+=("${line[0]}")
  fi
done <"$work/commits"
count=$((${#ordinary[@]} + ${#octopus[@]}))

if [ "$count" -eq 0 ]; then
  echo "::notice::Secret check: the pull request adds no commit to $base_ref; nothing to scan."
  exit 0
fi

# Without --config, gitleaks reads a .gitleaks.toml of the checkout, which can
# switch its own rules off.
if [ -z "$config" ]; then
  config="$work/default-rules.toml"
  printf '[extend]\nuseDefault = true\n' >"$config"
fi

status=0
# scan <how to read a merge> <commit>...
scan() {
  local merges="$1" result=0
  shift
  # gitleaks answers "no leaks found" when git itself fails, so the same git
  # call is made first and must succeed.
  git log -p -U0 --no-walk "--diff-merges=$merges" "$@" >/dev/null ||
    fail "Secret check: git could not read the pull request's commits; nothing was scanned."
  "$gitleaks" git --redact --no-banner --no-color --verbose --config "$config" \
    --log-opts="--no-walk --diff-merges=$merges $*" . >"$work/colored" 2>&1 || result=$?
  # gitleaks colors its log lines even with --no-color.
  sed $'s/\033\\[[0-9;]*m//g' "$work/colored" >"$work/log"
  cat "$work/log"
  if grep -q -E '^[0-9]{1,2}:[0-9]{2}(AM|PM) (ERR|FTL) ' "$work/log"; then
    fail "Secret check: the scan itself failed (see the lines above); nothing can be said about these commits."
  fi
  if [ "$result" -gt "$status" ]; then
    status="$result"
  fi
}

# "remerge" shows what a merge commit adds by itself (a conflict resolved by
# hand), and not what it brings from the base branch.
if [ "${#ordinary[@]}" -gt 0 ]; then
  scan remerge "${ordinary[@]}"
fi
if [ "${#octopus[@]}" -gt 0 ]; then
  scan first-parent "${octopus[@]}"
fi

case "$status" in
  0)
    echo "Secret check: $count commit(s) scanned, nothing found."
    ;;
  1)
    fail "Secret check: a credential was found in this pull request's commits (rule, file and commit above; the value is not printed). Treat it as leaked: replace it where it is used, then remove it from the branch. For a made-up value, add '# gitleaks:allow' to its line or its fingerprint to .gitleaksignore."
    ;;
  *)
    fail "Secret check: gitleaks ended with status $status; nothing can be said about these commits."
    ;;
esac
