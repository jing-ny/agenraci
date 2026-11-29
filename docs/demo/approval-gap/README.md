# Walkthrough: does the approval you intended actually hold?

A charter says who must approve each kind of change. GitHub decides who actually can.
This walkthrough shows the gap between the two on one small example, offline, with
files you can run yourself. No token, no network, no GitHub repo needed.

AgenRACI charters use RACI: for each type of action, who is **R**esponsible (does it),
**A**ccountable (owns the outcome), **C**onsulted and **I**nformed. A *gate* adds who
must approve before the action goes through.

> Honest scope: `agenraci verify` reads settings and reports whether they match the
> charter. It never changes GitHub, never watches individual pull requests, and never
> blocks anything at runtime. The four files here are *snapshots*: what they show is
> evidence about the moment they were exported, not about the repo today.

## The files

| File | What it is |
| --- | --- |
| [`charter.yaml`](charter.yaml) | The intended policy |
| [`01-intended.json`](01-intended.json) | Snapshot: the policy is enforced |
| [`02-override-gap.json`](02-override-gap.json) | Snapshot: one added CODEOWNERS line quietly overrides it |
| [`03-corrected.json`](03-corrected.json) | Snapshot: the reviewed correction |
| [`04-incomplete.json`](04-incomplete.json) | Snapshot: the corrected setup, exported without one piece of evidence |

Each `.json` file is AgenRACI's own offline export shape, described in the
[cookbook](../../cookbook/check-your-repo.md#offline-mode---settings-exportjson). It is
not GitHub's branch-protection body.

## Run it

```bash
pip install agenraci            # or, from a clone: pip install -e .
agenraci validate docs/demo/approval-gap/charter.yaml
agenraci verify docs/demo/approval-gap/charter.yaml --settings docs/demo/approval-gap/02-override-gap.json
```

The outputs below are checked against the code by `tests/test_demo_walkthrough.py`, so
if the implementation changes, the test fails until this page is updated.

## 1. Intended policy

An AI agent, `deploy-bot`, may change the deploy configuration under `deploy/`. No such
change reaches `main` until Alice, the release manager, approves it. Bob is a platform
engineer who owns other configuration; he is not an approver for deploys.

```yaml
  change_deploy_config:
    responsible: deployer          # the agent writes the change
    accountable: release_manager   # Alice answers for what ships
    gate:
      approver: release_manager    # Alice's approval is the one that counts
      on_timeout: block            # no approval, no merge
      break_glass: { who: release_manager, condition: sev1_incident, requires_after_review: true }
    github: { paths: ["/deploy/"] }   # deploy changes live under deploy/
```

`github.paths` tells verify which files the action covers, in CODEOWNERS syntax.

## 2. Observed evidence, before anything goes wrong

`01-intended.json` records a branch that requires one approving review, requires
code-owner review, dismisses stale approvals, enforces the rules for admins, and has no
bypass actors. Its CODEOWNERS file is:

```text
/config/              @bob
/deploy/              @alice
/.github/CODEOWNERS   @alice
```

Both Alice and Bob have write access.

<!-- verify: 01-intended.json exit=0 -->
```text
$ agenraci verify docs/demo/approval-gap/charter.yaml --settings docs/demo/approval-gap/01-intended.json
AgenRACI verify (github): approval-gap  (branch main, settings docs/demo/approval-gap/01-intended.json, snapshot: evidence about when it was exported)
  ✓ verified change_deploy_config
Member names (or their `github` handles) are taken as GitHub logins by convention.

VERIFIED — the observed settings enforce every judged action's approval, as of this read.
```

Exit code **0**. Every file under `deploy/` is owned only by Alice, and the CODEOWNERS
file itself is owned only by Alice, so nobody else can change who approves.

## 3. The gap: one added line

Later, Bob asks to review every YAML file in the repo, and a line is appended at the
end of CODEOWNERS (`02-override-gap.json`):

```text
/config/              @bob
/deploy/              @alice
/.github/CODEOWNERS   @alice
*.yml                 @bob
```

It looks harmless: the `/deploy/` rule still names Alice. But GitHub uses the **last**
rule that matches a file, so every `deploy/*.yml` file is now owned by Bob alone. Bob
can approve a deploy change on his own, and Alice is never asked.

<!-- verify: 02-override-gap.json exit=1 -->
```text
$ agenraci verify docs/demo/approval-gap/charter.yaml --settings docs/demo/approval-gap/02-override-gap.json
AgenRACI verify (github): approval-gap  (branch main, settings docs/demo/approval-gap/02-override-gap.json, snapshot: evidence about when it was exported)
  ✗ drift change_deploy_config
      - drift: a change to `deploy/.yml` (in `/deploy/`): CODEOWNERS line 4 (*.yml) lists @bob, who is not an eligible approver, so @bob can satisfy code-owner review.
Member names (or their `github` handles) are taken as GitHub logins by convention.

DRIFT — 1 action(s) are not enforced the way the charter declares.
```

Exit code **1** (drift). The finding names the rule that causes it (line 4) and the
shortest path it affects. `deploy/.yml` is that shortest path; a real file such as
`deploy/prod.yml` is affected the same way. The checker in v0.2.1 and earlier passed
setups like this, because it only checked that owner names appear somewhere in
CODEOWNERS (example 2 in the [verification contract](../../verification-contract.md#7-examples)).

## 4. The reviewed correction

Bob keeps his YAML review everywhere except `deploy/`. The `/deploy/` rule moves below
the `*.yml` rule so it wins for deploy files, and the rule for the CODEOWNERS file stays
last (`03-corrected.json`):

```text
/config/              @bob
*.yml                 @bob
/deploy/              @alice
/.github/CODEOWNERS   @alice
```

<!-- verify: 03-corrected.json exit=0 -->
```text
$ agenraci verify docs/demo/approval-gap/charter.yaml --settings docs/demo/approval-gap/03-corrected.json
AgenRACI verify (github): approval-gap  (branch main, settings docs/demo/approval-gap/03-corrected.json, snapshot: evidence about when it was exported)
  ✓ verified change_deploy_config
Member names (or their `github` handles) are taken as GitHub logins by convention.

VERIFIED — the observed settings enforce every judged action's approval, as of this read.
```

Exit code **0**. This is a configuration GitHub supports today: classic branch
protection plus an ordered CODEOWNERS file. Have someone other than the change author
review the CODEOWNERS change before it merges, since the file decides who approves.

## 5. An incomplete case, labelled as one

`04-incomplete.json` is the corrected setup exported by a token that could not read
Alice's access (`"alice": null` under `owner_permissions`). Verify does not assume she
has write access. GitHub ignores a code owner without write access, so it cannot tell
whether her rules count:

<!-- verify: 04-incomplete.json exit=2 -->
```text
$ agenraci verify docs/demo/approval-gap/charter.yaml --settings docs/demo/approval-gap/04-incomplete.json
AgenRACI verify (github): approval-gap  (branch main, settings docs/demo/approval-gap/04-incomplete.json, snapshot: evidence about when it was exported)
  ~ incomplete change_deploy_config
      - incomplete: CODEOWNERS line 3 (/deploy/) lists @alice, whose write access could not be read.
      - incomplete: CODEOWNERS line 4 (/.github/CODEOWNERS) lists @alice, whose write access could not be read.
Member names (or their `github` handles) are taken as GitHub logins by convention.

INCOMPLETE — the guarantee could not be established for 1 action(s); this is not a pass.
```

Exit code **2**. `incomplete` is never a pass. Supply the missing evidence (here, an
export from a token that can read collaborator permissions), or accept the gap knowingly
with `--allow-incomplete`, which exits 0 and prints a warning:

<!-- verify: 04-incomplete.json exit=0 allow-incomplete -->
```text
$ agenraci verify docs/demo/approval-gap/charter.yaml --settings docs/demo/approval-gap/04-incomplete.json --allow-incomplete
AgenRACI verify (github): approval-gap  (branch main, settings docs/demo/approval-gap/04-incomplete.json, snapshot: evidence about when it was exported)
  ~ incomplete change_deploy_config
      - incomplete: CODEOWNERS line 3 (/deploy/) lists @alice, whose write access could not be read.
      - incomplete: CODEOWNERS line 4 (/.github/CODEOWNERS) lists @alice, whose write access could not be read.
Member names (or their `github` handles) are taken as GitHub logins by convention.

INCOMPLETE — the guarantee could not be established for 1 action(s); this is not a pass.
warning: --allow-incomplete set; exiting 0 although verification is incomplete.
```

`--allow-incomplete` never hides drift: run it on `02-override-gap.json` and it still
exits 1.

## Exit codes

| Exit | Meaning |
| --- | --- |
| `0` | Every judged action is verified, or nothing maps to GitHub |
| `1` | Drift: some change can merge without an approval the charter requires |
| `2` | Incomplete or could-not-check: a guarantee could not be established. Never a pass and never a fail |

## What a snapshot cannot tell you

- **It is a point in time.** An admin can change protection or CODEOWNERS a minute after
  the export. Verify says nothing about what merged before or after it.
- **It is only as good as the export.** Verify trusts the fields as written. A field
  that is missing is reported as missing evidence, but a field that is wrong is not
  detected.
- **Bypass is kept out of the way here.** All four snapshots say admins are enforced and
  there are no bypass actors, so the result does not depend on how verify judges
  bypass. Who can skip the review is a separate question; see
  [#80](https://github.com/jing-ny/agenraci/issues/80) and the cookbook.
- **Names are logins by convention.** Verify takes `alice` and `bob` in the charter to be
  the GitHub accounts `@alice` and `@bob`. It cannot prove who a person is.

## Doing the same against a live repo

```bash
GH_TOKEN=<token with admin access to the repo> \
  agenraci verify docs/demo/approval-gap/charter.yaml --repo OWNER/REPO
```

Live mode needs the `gh` CLI and a token that can see the repo. Reading branch
protection needs admin access; with less, the settings it cannot read come out
`incomplete`, and the run exits 2. Without `gh`, or for a repo the token cannot see, the
result is could-not-check, also exit 2. See the
[cookbook](../../cookbook/check-your-repo.md#step-4-verify) for the full list.

On `main` today a live run never reports `verified` for a gated action with a human
approver: it does not read who can bypass the review yet, so it adds this line and
exits 2 until [#80](https://github.com/jing-ny/agenraci/issues/80) ships:

```text
      - incomplete: who can bypass the review requirement was not read (bypass evidence lands with #80).
```

The live behaviour of this walkthrough has not been recorded against a configured
repository yet. That exercise is a release step; see
[RELEASING.md](../../../RELEASING.md#live-approval-gap-exercise).
