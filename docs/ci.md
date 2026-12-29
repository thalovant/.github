# Shared CI

Checks that many Thalovant repositories run the same way live here once, and
each repository calls them. A repository keeps its own workflow only for what
is its own: its build, its release, its deployment.

| Shared piece | What it does | Used by |
| --- | --- | --- |
| [`skill-ci.yml`](../.github/workflows/skill-ci.yml) | Lint, intent and package checks, and the test suite of a skill | Skill repositories |
| [`publish-skill.yml`](../.github/workflows/publish-skill.yml) | Publishes a skill's wheel to the marketplace with the run's own GitHub identity, no stored secret | Public skill repositories |
| [`actions/tested-tree`](../actions/tested-tree/action.yml) | Lets a push run skip tests its pull request already passed on the same files | Any repository |
| [`actions/ci-scope`](../actions/ci-scope/action.yml) | Tells a job that a change is prose only, so it skips installs and tests | Any repository |
| [`actions/own-runner`](../actions/own-runner/action.yml) | Sends a long test job to our own machine when it is free, to GitHub's when it is not | Private repositories |
| [`actions/secret-check`](../actions/secret-check/action.yml) | Fails a pull request whose commits contain a credential, before the merge | Any repository |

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
    uses: thalovant/.github/.github/workflows/skill-ci.yml@<commit> # main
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

### A slow suite

A suite that takes long on every Python version can run on one of them in the
pull request and on the others once it is merged:

```yaml
      python-versions: '["3.11", "3.12", "3.14"]'
      pull-request-python-versions: '["3.14"]'
```

Choose the version the hubs run. Every version is still tested on the files
that land, but a fault that only shows on another one is seen on `main`, after
the merge. So look at that run before a release, and leave the input out when
the suite takes a few minutes only.

A merge that changes only prose skips its tests, unless the merge before it
has no successful run on `main` (it was cancelled by this one, or it failed).
It then runs the versions left out, so none is lost between two quick merges.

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
        uses: thalovant/.github/actions/tested-tree@25df5bbf3d5529468e202049143a50a09ebf995a # main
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
        uses: thalovant/.github/actions/tested-tree@25df5bbf3d5529468e202049143a50a09ebf995a # main
        with: { mode: record }
      # ... the tests
```

Leave the marker from one job only, and only in a run that tests everything it
would test on `main`. A job that publishes (an image, a package) keeps
running on the push: only the tests are skipped.

## Long tests on our own machine

GitHub bills a private repository by the minute, and nothing for a job on a
machine of ours. One machine takes the longest test jobs. It may be off or
busy, so nothing depends on it: `own-runner` asks it first, and without an
answer in half a minute the job runs at GitHub as before.

Limits:

- Private repositories only. On a public one a stranger's pull request would
  run on that machine; the action refuses.
- Tests that need no secret only. No deployment, release or signing job.
- An answer is not a reservation, which GitHub does not have. Two runs that ask
  within the same seconds can both be sent to the machine, and one then waits
  for the other's job. So can the versions of one matrix. The wait costs time,
  at most that job's own limit, and no money.
- If the machine is switched off in the middle of a job, that job fails:
  run it again.

A repository needs a runner registered on the machine, and this file as
`.github/workflows/own-runner.yml`:

```yaml
name: Own runner
run-name: Own runner ${{ inputs.asked }}
on:
  workflow_dispatch:
    inputs:
      asked:
        description: Who asks (set by the own-runner action)
        required: true
permissions: {}
jobs:
  here:
    runs-on: thalovant-tests
    timeout-minutes: 1
    steps:
      - run: echo here
```

Then, in the workflow with the long job:

```yaml
jobs:
  where:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      actions: write # starts and cancels that small job; runs no code of the repository
    outputs:
      runs-on: ${{ steps.own.outputs.runs-on }}
    steps:
      - id: own
        continue-on-error: true
        uses: thalovant/.github/actions/own-runner@<commit> # main
  test:
    needs: where
    if: ${{ !cancelled() }}
    runs-on: ${{ needs.where.outputs.runs-on || 'ubuntu-latest' }}
```

## Catching a secret before the merge

GitHub blocks a pushed credential in public repositories. In private ones
that is a paid feature, so the pull request does the check itself, as one
step of a job it runs anyway:

```yaml
      - uses: actions/checkout@<commit> # v7
        with:
          persist-credentials: false
      - uses: thalovant/.github/actions/secret-check@<commit> # main
```

- **What it reads.** Each commit the pull request adds, one by one, and what a
  merge commit adds by itself (a conflict resolved by hand). A secret added in
  one commit and removed in the next is still found: both commits stay
  readable after a squash merge. What `main` already had is not read again.
  The default shallow checkout is enough; the step fetches the rest of the
  history.
- **What it says.** The rule, the file and the commit. The value is never
  printed (`gitleaks --redact`).
- **What to do on a finding.** Treat the credential as leaked: replace it
  where it is used, then remove it from the branch. For a made-up value, add
  `# gitleaks:allow` to its line, or its fingerprint to `.gitleaksignore`.
- **Rules.** gitleaks' own by default, also when the repository holds a
  `.gitleaks.toml`; `config:` names a file to use instead. The scan fails, and never passes, when it could not
  be made: gitleaks alone answers "no leaks found" when git fails.
- **Other events.** On a push the step only installs gitleaks and gives its
  path (`outputs.gitleaks`), so a workflow that scans in its own way uses the
  same version and checksum.

`actions/secret-check/test.sh` proves these answers on throwaway
repositories; the Lint workflow here runs it.

## What every workflow should have

- `concurrency` with `cancel-in-progress: true` for pull requests, so a new
  push stops the run of the commit it replaces. Never cancel a job that
  publishes or deploys half way.
- `timeout-minutes` on every job. GitHub's default is six hours.
- `permissions` at the top, starting from `contents: read`.
- `push` limited to `main` (and tags) when `pull_request` is also a trigger;
  otherwise every push to a branch with a pull request builds twice.
- Actions pinned by full commit, with the version in a comment, and on the
  approved list of action pins. This includes the shared files of this
  repository.
- Values that come from outside (a pull request title, a branch name, an
  input) passed through `env:`, never written into a `run:` script.

## What stays in each repository

- **Publishing and signing.** An image signature or a package upload is
  accepted because it comes from one named workflow in one named repository.
  Moving that job to a shared file would change the identity being checked.
  The marketplace is the exception: its API expects a public skill to come
  through `publish-skill.yml` here ([below](#releasing-a-public-skill)).
- **Anything that needs a secret.** Nothing in this repository reads one.

## Releasing a public skill

The skill's own `release.yml` builds and tests the wheel on a version tag, then
one job hands it to [`publish-skill.yml`](../.github/workflows/publish-skill.yml):

```yaml
  marketplace:
    needs: build
    permissions:
      id-token: write
    uses: thalovant/.github/.github/workflows/publish-skill.yml@<commit> # main
    with:
      artifact: distributions
      filename: ${{ needs.build.outputs.filename }}
      sha256: ${{ needs.build.outputs.sha256 }}
      package: ${{ needs.build.outputs.package }}
      version: ${{ needs.build.outputs.version }}
      channel: ${{ needs.build.outputs.channel }}
```

- **No secret.** The job asks GitHub for a token that lives five minutes and
  says which repository, tag and workflow is running. The API checks it.
- **Give `id-token: write` to this job only.** A job that runs the skill's code
  must not be able to ask for that token.
- **What the API requires:** the repository is in Thalovant's organization and is
  the one registered for the skill (its `source_url`), the run is on the tag `v<version>` of the wheel, started
  by a tag push or by hand from the tag itself, on a GitHub-hosted runner, and
  through this workflow.
- **What fails the job:** an artifact that does not hold exactly the wheel the
  build validated, a skill the marketplace does not know, and any refusal.
  Uploading the same wheel again from the same commit is not an error.

`tests/test_publish_skill.py` runs the workflow's script against a stand-in for
the API; the Lint workflow here runs it.

## Changing a shared workflow

This repository is public. Shared files hold no secret, no private repository
name and no internal address.

Every caller names a shared file by commit, like any other action:

```yaml
uses: thalovant/.github/.github/workflows/skill-ci.yml@<commit> # main
```

`<commit>` is the full 40-character commit of `main` here, and `# main` is the
comment the supply-chain check expects for it. A branch name such as `@main`
is refused by that check. So a merge here changes nothing by itself:

1. Try the change from one repository, with its `uses:` pointed at the commit
   of your branch, then open the pull request here.
2. After the merge, add the new commit of `main` to the approved list of
   action pins.
3. Move the callers to that commit. The checks of a repository change only
   when its own `uses:` line does.

The shared workflow names the two shared actions the same way, so changing an
action takes two merges: first the action, then the workflow line that points
at it. This repository has no Dependabot file; pins are moved by hand.
