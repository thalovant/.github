# Shared CI

Checks that many Thalovant repositories run the same way live here once, and
each repository calls them. A repository keeps its own workflow only for what
is its own: its build, its release, its deployment.

| Shared piece | What it does | Used by |
| --- | --- | --- |
| [`skill-ci.yml`](../.github/workflows/skill-ci.yml) | Lint, intent and package checks, and the test suite of a skill | Skill repositories |
| [`actions/tested-tree`](../actions/tested-tree/action.yml) | Lets a push run skip tests its pull request already passed on the same files | Any repository |
| [`actions/ci-scope`](../actions/ci-scope/action.yml) | Tells a job that a change is prose only, so it skips installs and tests | Any repository |

## A skill repository

One file, `.github/workflows/ci.yml`:

```yaml
name: CI

on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  actions: read
  pull-requests: read

# A newer commit replaces the run of the older one.
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: true

jobs:
  ci:
    uses: thalovant/.github/.github/workflows/skill-ci.yml@main
    with:
      python-versions: '["3.11", "3.12", "3.14"]'
      install: "-e '.[test]'"
      test-command: "python -m pytest -q"
```

Always write `install:` out, even when it equals the default: the skill
release workflow reads the repository's workflows to learn whether the tests
need the `test` extra.

The inputs are listed at the top of [`skill-ci.yml`](../.github/workflows/skill-ci.yml).
A second suite that needs its own install (a lifecycle or end-to-end test)
goes in `runtime-python-versions`, `runtime-install` and `runtime-command`.

## Not testing the same files twice

A pull request run tests GitHub's trial merge of the branch into `main`. If
nothing else lands before the merge, the commit on `main` holds exactly the
files that run tested, and the push run would repeat it.

`tested-tree` closes that gap. The pull request run leaves a marker named
after the Git tree it tested; the push run looks for the marker of its own
tree in the merged pull request's last successful run of the same workflow. On
a match it skips its tests. If `main` moved in between, the trees differ and
everything runs. Any doubt (no pull request, a failed run, an expired marker,
no answer from GitHub) also runs everything.

`skill-ci.yml` does this by itself. In a workflow of your own:

```yaml
jobs:
  gate:
    if: github.event_name == 'push'
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions: { contents: read, actions: read, pull-requests: read }
    outputs:
      tested: ${{ steps.tree.outputs.tested }}
    steps:
      - id: tree
        continue-on-error: true
        uses: thalovant/.github/actions/tested-tree@main
        with: { mode: check }

  test:
    needs: gate
    if: ${{ !cancelled() && needs.gate.outputs.tested != 'true' }}
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@<commit> # pin by commit
      - if: github.event_name == 'pull_request'
        continue-on-error: true
        uses: thalovant/.github/actions/tested-tree@main
        with: { mode: record }
      # ... the tests
```

Leave the marker from one job only, and only in a run that tests everything it
would test on `main`. A job that publishes (an image, a package) keeps
running on the push: only the tests are skipped.

## What every workflow should have

- `concurrency` with `cancel-in-progress: true` for pull requests, so a new
  push stops the run of the commit it replaces. Never cancel a job that
  publishes or deploys half way.
- `timeout-minutes` on every job. GitHub's default is six hours.
- `permissions` at the top, starting from `contents: read`.
- `push` limited to `main` (and tags) when `pull_request` is also a trigger;
  otherwise every push to a branch with a pull request builds twice.
- Actions pinned by commit, with the version in a comment.
- Values that come from outside (a pull request title, a branch name, an
  input) passed through `env:`, never written into a `run:` script.

## What stays in each repository

- **Publishing and signing.** An image signature and a skill release are
  accepted because they come from one named workflow in one named repository.
  Moving that job to a shared file would change the identity being checked.
- **Anything that needs a secret.** Nothing in this repository reads one.

## Changing a shared workflow

This repository is public, and every caller follows `main`: a merge here
changes the checks of every repository that calls it, at once. Shared files
hold no secret, no private repository name and no internal address. Try a
change from one repository first by pointing its `uses:` at your branch, then
open the pull request here.
