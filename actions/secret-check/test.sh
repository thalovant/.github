#!/usr/bin/env bash
# Self-test of scan.sh on throwaway repositories. No network: the "origin" is
# a local repository, and the token planted is made up on the spot.
#
#   test.sh <gitleaks>
set -euo pipefail

gitleaks="$(realpath "$1")"
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "${work:?}"' EXIT
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null

commit() {
  git -C "$work/source" -c user.name=test -c user.email=test@example.invalid commit --quiet "$@"
}

git init --quiet --initial-branch=main "$work/source"
for number in 1 2 3; do
  echo "line $number" >>"$work/source/notes.txt"
  git -C "$work/source" add notes.txt
  commit -m "main $number"
done

# A branch that adds a token and removes it in its next commit.
made_up="ghp_$(head -c 200 /dev/urandom | base64 -w0 | tr -dc 'A-Za-z0-9' | cut -c1-36)"
git -C "$work/source" switch --quiet -c leaky
printf 'token = "%s"\n' "$made_up" >"$work/source/settings.ini"
git -C "$work/source" add settings.ini
commit -m "add settings"
git -C "$work/source" rm --quiet settings.ini
commit -m "remove settings"
leaky="$(git -C "$work/source" rev-parse HEAD)"

# A branch that adds two ordinary commits.
git -C "$work/source" switch --quiet -c clean main
for number in 1 2; do
  echo "clean $number" >>"$work/source/other.txt"
  git -C "$work/source" add other.txt
  commit -m "clean $number"
done
clean="$(git -C "$work/source" rev-parse HEAD)"

# main moves on after both branches started.
git -C "$work/source" switch --quiet main
echo "later" >>"$work/source/notes.txt"
git -C "$work/source" add notes.txt
commit -m "main 4"
git -C "$work/source" config uploadpack.allowAnySHA1InWant true

failed=0
expect() {
  local name="$1" wanted="$2" checkout="$3" head="$4" depth="$5" status=0
  if [ "$depth" = "full" ]; then
    git clone --quiet --no-tags "file://$work/source" "$work/$checkout"
  else
    git clone --quiet --no-tags --depth "$depth" "file://$work/source" "$work/$checkout"
  fi
  bash "$here/scan.sh" "$work/$checkout" main "$head" "$gitleaks" >"$work/output.txt" 2>&1 || status=$?
  if [ "$status" = "$wanted" ] && ! grep -q -F "$made_up" "$work/output.txt"; then
    echo "ok      $name"
  else
    echo "FAILED  $name: status $status, wanted $wanted"
    sed "s/$made_up/<the made-up token was printed>/" "$work/output.txt"
    failed=1
  fi
}

expect "a token added then removed is found (shallow checkout)" 1 leaky-shallow "$leaky" 1
expect "a token added then removed is found (full checkout)" 1 leaky-full "$leaky" full
expect "ordinary commits pass (shallow checkout)" 0 clean-shallow "$clean" 1
expect "ordinary commits pass (full checkout)" 0 clean-full "$clean" full
expect "a commit that does not exist fails, it does not pass" 1 missing 0123456789012345678901234567890123456789 1

# Only the pull request's commits are read: two for the clean branch, not the
# whole repository.
git clone --quiet --no-tags --depth 1 "file://$work/source" "$work/count"
bash "$here/scan.sh" "$work/count" main "$clean" "$gitleaks" >"$work/output.txt" 2>&1 || true
if grep -q "Secret check: 2 commit(s) scanned" "$work/output.txt"; then
  echo "ok      only the two commits of the branch are read"
else
  echo "FAILED  only the two commits of the branch are read"
  cat "$work/output.txt"
  failed=1
fi

exit "$failed"
