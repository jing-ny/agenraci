# AgenRACI v0.3.0 — "verify says what it could not check"

> **Draft for maintainer review. Not released.** The version follows the
> [verification contract](../verification-contract.md#versioning): the exit-code, JSON
> and charter-format changes below ship together in the next minor release. The
> [live approval-gap exercise](#live-approval-gap-exercise) at the end is not recorded
> yet; [RELEASING.md](../../RELEASING.md#live-approval-gap-exercise) requires it before
> the tag, because this release changes verify.

The release that makes `agenraci verify --target github` answer the question it was
always meant to answer: can a change covered by a gated action reach the branch without
approval from someone the charter allows to approve it? Where it cannot read enough to
answer, it now says `incomplete` instead of passing.

Same honest scope: **verify, don't intercept.** AgenRACI reads and reports on your
repository's settings. It never POSTs, PUTs or applies anything, and it never
intercepts actions at runtime.

## What changed

- **Each gated action is judged path by path** (#79). Verify used to collect every
  owner named anywhere in CODEOWNERS and check that the charter's accountable humans
  were among them, so a later rule taking files away, an extra co-owner who may not
  approve, or an owner without write access all passed. Now each gated action declares
  its paths (`github: {paths: [...]}`, CODEOWNERS syntax) and verify follows GitHub's
  last-match precedence over those paths, checks every owner on the winning rule
  against the gate's `approver` role and their write access, and names an example path
  for each problem. The CODEOWNERS file's own owners, GitHub's CODEOWNERS error list,
  required reviews, code-owner review and stale-review dismissal are all part of the
  verdict.

- **Four statuses, defined in a written contract** (#78). Every action is `verified`,
  `drift`, `incomplete` or `not-applicable`, and the run is `verified`, `drift`,
  `incomplete`, `could-not-check` or `nothing-to-verify`. Drift beats incomplete beats
  verified. The rules, with worked examples, are in
  [docs/verification-contract.md](../verification-contract.md).

- **Who can bypass the review is now judged** (#80). Verify reads classic protection's
  `enforce_admins` and `bypass_pull_request_allowances` and each active ruleset's
  `bypass_actors`, expands admins, teams and repository roles to people, and compares
  them with the gate's break-glass holders. Someone outside break-glass who can bypass
  every source of a required review is `drift` (`bypass-actor`). A break-glass holder
  who can bypass is a note, not a failure. Evidence that cannot be read or resolved is
  `incomplete` (`bypass-unchecked`, `bypass-unresolved`), never a pass.

- **Auto-merge is no longer reported as drift** (#81). GitHub auto-merge waits for
  required reviews and checks, so it does not bypass a blocking gate. Verify no longer
  flags it, and `compile` no longer tells you to turn it off.

- **`verify --allow-incomplete`.** Turns an `incomplete` exit 2 into 0 with a warning.
  It never hides drift, and it never passes `could-not-check`.

- **verify Action: `token` and `allow-incomplete` inputs.** Pass an admin-scoped token
  for a full check; the default workflow token cannot read branch protection.

- **`compile --target github`** now emits one CODEOWNERS rule per gated action, owned
  by its approvers, with a last rule for `/.github/CODEOWNERS`, notes where actions'
  paths overlap, and a branch-protection body with `enforce_admins: true` and
  `dismiss_stale_reviews: true`. Actions marked `github: none` are skipped.

- **`verify --format sarif`** (#72). Drift lands in GitHub code scanning as `error`,
  incomplete as `warning`, and the break-glass caveat as `note`, the same way charter
  errors already do with `validate --format sarif`. An `--org` sweep produces one
  document with each result prefixed by its repository.

- **Smaller CLI additions** (#30, #31, #55, #73). `agenraci rules` lists R1–R6 with a
  plain-language gloss. Colour honours `NO_COLOR`, `--no-color`, and switches off when
  output is not a terminal. `verify --org ORG --limit N` sets the listing cap (default
  1000). The SARIF `$schema` now points at the OASIS URL.

- **Docs.** An offline [approval-gap walkthrough](../demo/approval-gap/) shows one gap
  end to end (verified, drift, corrected, incomplete); CI runs every command on that
  page and compares the output line by line. The README and the
  [cookbook](../cookbook/check-your-repo.md) lead with that scenario.

## Upgrade notes

AgenRACI is pre-1.0, and this minor release changes results you may rely on.

- **Expect exit 2 where 0.2.x gave 0.** A live run that cannot read branch protection
  or bypass lists (the default workflow token cannot) is now `incomplete`, exit 2. In
  the Action, pass an admin-scoped `token`, or set `allow-incomplete: "true"` if you
  accept an incomplete check.
- **Map each gated action to its paths.** A gated action with no `github` key is now
  `incomplete` (`no-github-mapping`) instead of being judged over the whole
  repository. Add `github: {paths: [...]}`, or `github: none` for an action that is not
  a GitHub change (a deploy or spending gate, for example).
- **Upgrade before you add the new charter fields.** The `github` keys on actions and
  members are rejected by AgenRACI 0.2.x and earlier, including a pinned
  `jing-ny/agenraci/verify@<old ref>`. `github.paths` rejects CODEOWNERS syntax
  GitHub does not support (`!`, `[ ]`, `\`).
- **JSON output.** New top-level `status`, `evidence` (`live` or `snapshot`) and
  `actions` (one entry per gated action, with its reasons). `ok`, `findings` and
  `unenforceable` are kept for this release and deprecated. `unenforceable` now means
  the *approver* role has no human (it used to mean the *accountable* role).
- **Org sweep exit codes.** A sweep now exits with its worst repository's result: `1`
  on any drift, otherwise `2` if any repository is `incomplete` or `could-not-check`,
  or the listing hit `--limit`. In 0.2.x those cases exited 0.
- **Offline `--settings` exports.** Every field must be stated; an absent field is
  missing evidence (`incomplete`), not a default. Types are strict (`"true"` is not
  `true`), and a wrong type exits 2. The export carries the CODEOWNERS text and its
  path (`codeowners`, `codeowners_path`), plus `codeowners_errors`,
  `dismiss_stale_reviews`, `owner_permissions`, `enforce_admins` and `bypass_actors`.
  See the contract's [evidence sources](../verification-contract.md#5-evidence-sources-and-failures).
- **Classic protection 404s.** Only GitHub's "Branch not protected" 404 means no
  classic protection. Any other 404 on that endpoint is now `incomplete`.

## Known limitations

- Live bypass reading follows GitHub's documented response shapes. Before the live
  exercise below is recorded, it has only been tested against mocked responses.
- Org rulesets whose bypass list the token cannot see, and custom repository roles,
  are reported `incomplete`. Repository role ids are never guessed.
- `require_last_push_approval` is not recorded in the output yet.
- A CODEOWNERS file too large for verify's fixed search budget gives `incomplete`
  (`too-complex`), keeping any drift already proved.
- Charter names are matched to GitHub logins (or the `github` field). Verify cannot
  prove who a person is.
- This repository's own verify job still reports exit 2: `governance/charter.yaml` has
  no `github` mappings yet.
- Runtime connectors (HumanLayer, LangGraph) remain stubs and are not part of this
  release.

## Live approval-gap exercise

To be filled in by the maintainer before tagging, following
[the step-by-step checklist](live-approval-gap-checklist.md). If the record lives in an
issue instead (for example #82), link it here.

```text
AgenRACI version (agenraci --version):
Date, repository, branch:
Token used in steps 1, 2 and 4 (kind and permission, never the token itself):
Token used in step 3:
Step 1 actual status and exit:
Step 2 actual status and exit:
Step 3 actual status and exit:
Step 4 actual status and exit:
Differences from expected, and what was done about them:
```

```bash
pip install --upgrade agenraci
```

Full diff: <https://github.com/jing-ny/agenraci/compare/v0.2.1...v0.3.0>. MIT-licensed.
