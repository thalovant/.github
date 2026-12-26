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

# main moves on after the branches started.
git -C "$work/source" switch --quiet main
echo "later" >>"$work/source/notes.txt"
git -C "$work/source" add notes.txt
commit -m "main 4"
git -C "$work/source" config uploadpack.allowAnySHA1InWant true

merge_main() {
  git -C "$work/source" -c user.name=test -c user.email=test@example.invalid \
    merge --quiet --no-edit main
}

# The leaky branch again, with main merged into it afterwards.
git -C "$work/source" switch --quiet -c leaky-merged "$leaky"
merge_main
leaky_merged="$(git -C "$work/source" rev-parse HEAD)"

# The clean branch with main merged into it.
git -C "$work/source" switch --quiet -c clean-merged "$clean"
merge_main
clean_merged="$(git -C "$work/source" rev-parse HEAD)"

# A branch whose token exists only in the merge commit that resolves a conflict.
git -C "$work/source" switch --quiet -c conflict main~1
echo "ours" >>"$work/source/notes.txt"
git -C "$work/source" add notes.txt
commit -m "ours"
merge_main >/dev/null 2>&1 || true
printf 'line 1\nline 2\nline 3\nlater\ntoken = "%s"\n' "$made_up" >"$work/source/notes.txt"
git -C "$work/source" add notes.txt
commit -m "merge main, resolved by hand"
conflict="$(git -C "$work/source" rev-parse HEAD)"

# A token already on main, brought in by a merge: not this pull request's.
git -C "$work/source" switch --quiet main
printf 'token = "%s"\n' "$made_up" >"$work/source/old.ini"
git -C "$work/source" add old.ini
commit -m "main 5"
git -C "$work/source" switch --quiet -c inherits "$clean"
merge_main
inherits="$(git -C "$work/source" rev-parse HEAD)"

# The leaky branch with a gitleaks file that names one unrelated rule only.
git -C "$work/source" switch --quiet -c own-rules "$leaky"
printf '[[rules]]\nid = "other"\nregex = "nothing-like-this"\n' >"$work/source/.gitleaks.toml"
git -C "$work/source" add .gitleaks.toml
commit -m "own rules"
own_rules="$(git -C "$work/source" rev-parse HEAD)"
git -C "$work/source" switch --quiet main

found="a credential was found"
none="commit(s) scanned, nothing found"
failed=0
# expect <name> <exit status> <message> <head> <depth> [<config>]
expect() {
  local name="$1" wanted="$2" message="$3" head="$4" depth="$5" config="${6:-}" status=0 checkout
  local arguments=(--quiet --no-tags)
  if [ "$depth" != "full" ]; then
    arguments+=(--depth "$depth")
  fi
  checkout="$(mktemp -d "$work/checkout.XXXXXX")"
  git clone "${arguments[@]}" "file://$work/source" "$checkout"
  # As actions/checkout leaves it: the files of the pull request.
  if git -C "$checkout" fetch --quiet --no-tags --depth 1 origin "$head" 2>/dev/null; then
    git -C "$checkout" checkout --quiet --detach FETCH_HEAD
  fi
  bash "$here/scan.sh" "$checkout" main "$head" "$gitleaks" "$config" >"$work/output.txt" 2>&1 || status=$?
  if [ "$status" = "$wanted" ] && grep -q -F "$message" "$work/output.txt" &&
    ! grep -q -F "$made_up" "$work/output.txt"; then
    echo "ok      $name"
  else
    echo "FAILED  $name: status $status, wanted $wanted with \"$message\""
    sed "s/$made_up/<the made-up token was printed>/" "$work/output.txt"
    failed=1
  fi
}

printf 'this is not = [ toml\n' >"$work/broken.toml"

for depth in 1 full; do
  expect "a token added then removed is found ($depth)" 1 "$found" "$leaky" "$depth"
  expect "it is still found after main is merged into the branch ($depth)" 1 "$found" "$leaky_merged" "$depth"
  expect "a token written while resolving a conflict is found ($depth)" 1 "$found" "$conflict" "$depth"
  expect "ordinary commits pass, and only the two are read ($depth)" 0 "2 $none" "$clean" "$depth"
  expect "they pass after main is merged into the branch ($depth)" 0 "3 $none" "$clean_merged" "$depth"
  expect "a token main already had is not this branch's ($depth)" 0 "3 $none" "$inherits" "$depth"
done
expect "a gitleaks file in the checkout does not switch the rules off" 1 "$found" "$own_rules" 1
expect "a broken configuration is a failed scan, not a finding" 1 "the scan itself failed" "$clean" 1 "$work/broken.toml"
expect "a commit that does not exist fails, it does not pass" 1 "could not be fetched" 0123456789012345678901234567890123456789 1

exit "$failed"
