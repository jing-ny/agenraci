# AgenRACI — who's allowed to do what, and who's accountable, on a team of humans and AI agents

[![CI](https://github.com/jing-ny/agenraci/actions/workflows/ci.yml/badge.svg)](https://github.com/jing-ny/agenraci/actions/workflows/ci.yml)
[![charter checked](https://github.com/jing-ny/agenraci/actions/workflows/charter.yml/badge.svg)](https://github.com/jing-ny/agenraci/actions/workflows/charter.yml)
[![PyPI](https://img.shields.io/pypi/v/agenraci.svg)](https://pypi.org/project/agenraci/)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> When an AI agent does something on your team — ships code, sends a message,
> spends money — and no human pressed the button, **who is accountable?**
> AgenRACI is one plain-language file that answers that up front, for every kind
> of action: who may do it, who signs off, and who owns the outcome.

**Current development focus:** three maintainer trials of the GitHub approval
verification that v0.3.0 delivers. See the [next-round plan](PLAN.md) and
[contributor entry points](CONTRIBUTING.md#current-contribution-priorities).

**Current verification limitations:** since v0.3.0, the checker judges each gated action
path by path against the designated approvers, and judges who can bypass the review
([#80](https://github.com/jing-ny/agenraci/issues/80)), as the
[contract](docs/verification-contract.md) defines. Reading branch protection and bypass
lists needs an admin-level token; with the default workflow token a live check reports
`incomplete`, never a pass. Releases before v0.3.0 compared selected protection settings
and owner names mentioned anywhere in CODEOWNERS, so a pass from them does not establish
path-specific approval or the designated gate approver.

For decades, teams have used **RACI** — a simple chart of who is *Responsible,
Accountable, Consulted, and Informed* for each kind of work. RACI quietly assumes
a person starts every task. AI agents break that assumption: they can act on
their own, but someone human must still answer for what they do.

**AgenRACI brings RACI into the age of AI agents.** You write one file — a
*charter* — that lists, for each type of action on your team:

- who **does** it (Responsible),
- who is **accountable** (exactly one person or role),
- who must be **consulted** or kept **informed**,
- who has to **approve** it first, and
- what happens if the one who should act is **unavailable**.

A built-in checker reads the charter and flags the gaps before they bite: an
action with no one accountable, two people who both think they're in charge, or
an approval step that could quietly stall forever.

```bash
pip install agenraci
agenraci init                    # writes a commented charter.yaml to edit
agenraci validate charter.yaml   # check it holds together
```

Cloned the repo instead? Validate a bundled example directly:
`agenraci validate examples/sprout/charter.yaml`.

Prefer to try it without installing? A **paste-and-check playground** runs the
real checker in your browser (nothing uploaded) — see
[`docs/playground/`](docs/playground/).

New here? Start with the essay: [**Why AgenRACI**](docs/why-agenraci.md) — the
accountability gap, why classic RACI breaks under agentic AI, and how this fits
ISO/IEC 42001 and the EU AI Act.

Already running agents (LangGraph, CrewAI, Claude subagents)? The cookbook
[**From a running agent team to a charter**](docs/cookbook/from-agents-to-a-charter.md)
shows what to literally write, mapping graph nodes → roles → accountable owners.

## See it catch a gap

**An approval that is not actually required.** The charter says an AI agent's deploy
changes need Alice's approval. One line appended to CODEOWNERS (`*.yml @bob`) quietly
makes Bob the only owner of every `deploy/*.yml` file, because GitHub uses the last
matching rule. `verify` reads an offline snapshot of the settings and names the rule
(excerpt; this needs AgenRACI from `main`, not yet released):

<!-- excerpt: 02-override-gap.json -->
```text
$ agenraci verify docs/demo/approval-gap/charter.yaml --settings docs/demo/approval-gap/02-override-gap.json
  ✗ drift change_deploy_config
      - drift: a change to `deploy/.yml` (in `/deploy/`): CODEOWNERS line 4 (*.yml) lists @bob, who is not an eligible approver, so @bob can satisfy code-owner review.
DRIFT — 1 action(s) are not enforced the way the charter declares.
```

The [approval-gap walkthrough](docs/demo/approval-gap/) runs offline in a minute: the
intended policy, the evidence, the finding, the reviewed correction, and an
`incomplete` case. It checks a snapshot you supply, not your live repo, and it does
not block anything at runtime.

**A charter that contradicts itself.** Two roles both think they're accountable for
shipping code — the checker catches it (rule **R1**), and the one-line fix passes:

![AgenRACI catching a two-accountable conflict, then passing once fixed](docs/demo/demo.gif)

```text
$ agenraci validate docs/demo/charter-broken.yaml
✗ R1 single accountable
    - A2_ship_code: has 2 accountable roles (builder, reviewer) — exactly one is required.
FAIL — 1 issue(s) found.

$ agenraci validate docs/demo/charter-fixed.yaml
✓ R1 single accountable
PASS — charter is a valid operating constitution.
```

Full walkthrough + a recordable GIF script: [`docs/demo/`](docs/demo/).

## What AgenRACI is (and isn't) yet

**Today, AgenRACI validates charters, generates configuration scaffolds, and checks
whether GitHub enforces each gated action's approval**, for one repository or an
organization, reporting drift or what it could not check. The
GitHub comparison has the coverage limitations noted above.

It does not intercept actions or enforce approvals at runtime. Generated agent
instructions are guidance; GitHub configuration scaffolds require human review.
Runtime connectors are deferred until real usage establishes a need.

## The gap we fill

Today, RACI is mostly applied at the *governance* level — the boardroom and
compliance question of "who answers for the AI system as a whole" (the concern
behind standards like ISO/IEC 42001 and the EU AI Act). What's missing is the
*operating* level: a precise, machine-checkable charter for the day-to-day, where
the AI agents themselves hold real roles and the rules can be verified by a tool
instead of living in a slide deck. That everyday accountability — for the exact
moment an agent acts on its own — is what AgenRACI covers.

## The core model (three independent questions)

Most "who does what" confusion comes from mixing up three different questions.
AgenRACI keeps them separate:

| Question        | What it asks                      | Example |
|-----------------|-----------------------------------|---------|
| **Function**    | What do you *do*?                 | Orchestrate, Build, Advise, Investigate, Review, Watch |
| **Permission**  | What may you *touch*?             | `edit_code`, `merge`, `deploy`, `spend`, … granted **or explicitly denied** |
| **Authority**   | Whose call *wins* in a conflict?  | Each action's `accountable`, plus gate `escalate_to` for timeouts |

The proof they're separate: a **domain expert can be _accountable_ for a fact,
_denied_ the right to touch code, yet able to _block_ a merge on correctness
grounds** — all at once, none implying the others.

### Roles are defined once; members are assigned

You don't rewrite the rules for every agent. Define a small **set of roles**
(orchestrator, engineer, domain expert, researcher, reviewer, monitor) once, then
*assign* humans and agents to them. Adding an agent is a one-line appointment, not
a new rulebook.

### One accountable per action — no gaps, no turf wars

List the **types of action** in your project (not individual tasks), and require
each to have exactly one accountable role. Nobody accountable = a gap; two people
accountable = a turf war. The checker catches both.

### Escape hatches so the rules never deadlock

People aren't always online — and neither are agents. So every approval step must
say what happens on timeout (`block`, `escalate to someone`, or, only for
explicitly low-risk actions, `proceed`), and must have a `break_glass` emergency
path. Any blocked-but-confident actor gets a `suggestion_route` so their input
isn't silently dropped. `proceed` on timeout is a guarded opt-in — allowed only on
an action explicitly marked low-risk — so "low risk" can never become a quiet
backdoor for an agent to act unsupervised.

## The checker (v0.1)

| Rule | Checks |
|------|--------|
| **R1** | single accountable — every action type has exactly one `accountable` |
| **R2** | coverage — no unused permissions; no action uses an undeclared permission |
| **R3** | no contradiction — no role both grants and denies the same permission |
| **R4** | gate completeness — every approval step has a timeout rule + emergency path; every blocking `deny` has a `suggestion_route` |
| **R5** | low-risk gating — `proceed` on timeout only on an action marked low-risk |
| **R6** | acyclic authority — gate `escalate_to` timeouts never form a loop, so a decision can't escalate forever without anyone able to settle it |

## CLI

```bash
agenraci init [path]                             # write a commented starter charter (default: charter.yaml)
agenraci rules                                   # list each checker rule (R1-R6) and what it means
agenraci validate <charter.yaml> [more.yaml...]  # parse + check, with a per-rule report
agenraci validate --explain <charter.yaml>       # ...and a plain-language fix under each failure
agenraci validate --format github <charter>      # ...and ::error annotations for GitHub Actions
agenraci schema                                  # print the charter JSON Schema (for editor autocomplete)
agenraci compile --target claude <charter> -o .  # emit .claude/agents/ definitions + a CLAUDE.md snippet
agenraci compile --target github     <charter>   # emit CODEOWNERS + branch-protection checklist + applyable protection.json
agenraci verify  --target github     <charter> --repo OWNER/REPO  # check a live repo enforces the charter (--org ORG sweeps a whole org, --limit N caps the listing, --format sarif uploads drift to code-scanning)
agenraci compile --target humanlayer <charter>   # placeholder in v0.1
agenraci compile --target langgraph  <charter>   # placeholder in v0.1
```

All commands emit ANSI colour only to a terminal; set `NO_COLOR=1` or pass `--no-color` to force plain output (piped/redirected output is plain automatically).

The `claude` target makes the charter *operative* for a [Claude Code](https://claude.com/claude-code)
team: it generates one `.claude/agents/<member>.md` per agent member — role
boundaries, explicit "never do X" denials, who signs off on what — plus a
governance snippet for `CLAUDE.md`. Two people collaborating with their own
agents compile the same charter and both sides' agents carry the same rules.
(Still honest scope: these are config files the runtime already reads, not
runtime interception. This repo's own `.claude/agents/` follows exactly this
pattern.)

A freshly `init`'d charter carries a `# yaml-language-server: $schema=` line, so
editors with the YAML language server (e.g. VS Code + the Red Hat YAML
extension) give you autocomplete and inline validation as you type.

## Keep the charter honest in CI

A charter only protects you if it stays valid as it changes. Two ways to enforce
that automatically:

**GitHub Action** — fail a PR that breaks the charter:

```yaml
# .github/workflows/charter.yml
on: [push, pull_request]
jobs:
  charter:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: jing-ny/agenraci@v0.1.1
        with:
          charter: charter.yaml      # a path, or a glob like 'governance/*.yaml'
```

A failing charter shows up as a file-level annotation in the PR's "Files
changed" tab (the Action runs `validate --format github`), not just buried in
the run log.

**"charter checked" badge** — once that workflow is in place, show it off in
your README so every reader can see the charter passes:

```markdown
[![charter checked](https://github.com/<you>/<repo>/actions/workflows/charter.yml/badge.svg)](https://github.com/<you>/<repo>/actions/workflows/charter.yml)
```

(This repo wears its own: the badge at the top runs AgenRACI's Action on
`governance/charter.yaml` — we govern ourselves with the same check.)

**GitHub Action (verify)** — check that your repo's branch protection actually
matches what the charter declares:

```yaml
# .github/workflows/charter.yml  (add a second job alongside the validate job)
  verify:
    runs-on: ubuntu-latest
    continue-on-error: true   # see auth caveat below
    steps:
      - uses: actions/checkout@v4
      - uses: jing-ny/agenraci/verify@<ref>
        with:
          charter: charter.yaml          # path to your charter
          repo: ${{ github.repository }} # OWNER/REPO (default)
          branch: main                   # protected branch (default)
          token: ${{ secrets.ADMIN_PAT }} # default: the workflow token (see below)
          allow-incomplete: "false"      # "true" passes an incomplete check with a warning
          python-version: "3.12"         # Python version (default)
```

This Action runs `agenraci verify --target github` against your repo's live
branch protection and CODEOWNERS. Each gated action with a `github` mapping is judged
`verified`, `drift` or `incomplete`; one with `github: none` is listed as
`not-applicable`. It fails on drift (for example, a CODEOWNERS rule lets someone the
charter doesn't allow approve the action's paths) and on an incomplete check (a
guarantee could not be established, such as a gate whose approver role has no human
member, since GitHub code owners must be people). See the limitations above.

Exit codes: `0` = verified (or nothing to verify), `1` = drift, `2` = incomplete or
could-not-check. `allow-incomplete: "true"` turns an incomplete `2` into `0` with a
warning; it never hides drift and never passes could-not-check.

**Scope reminder.** The verify Action is read-only. It never POSTs to GitHub
and never intercepts or enforces actions at runtime. It tells you whether
drift exists; it does not fix it.

**Auth caveat.** Reading live branch protection via `gh api` requires admin
permission on the repo. The default `GITHUB_TOKEN` usually does **not** have
it, so an out-of-the-box run typically exits 2 (incomplete), not 1
(drift). To get a real drift check, pass an admin-scoped token (for example
a PAT stored as a repository secret) in the `token` input, as in the snippet above.

Without that token, `continue-on-error: true` prevents an exit 2 from turning the
build red and being misread as a charter violation. This
is exactly what AgenRACI's own dogfood `verify` job does.

For a step-by-step walkthrough of the full compile → apply → verify loop (with
worked examples and exit-code explanations), see
[**Check your repo**](docs/cookbook/check-your-repo.md).

**pre-commit hook** — catch it before it's even committed:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/jing-ny/agenraci
    rev: v0.1.1
    hooks:
      - id: agenraci-validate        # checks staged charter.yaml / charter.yml files
```

`agenraci validate` takes one or more paths, so a single call checks every
charter in the repo and exits non-zero if any fails. For a step that another
tool or dashboard should parse, add `--format json` to get one machine-readable
object per charter (`{charter, project, ok, rules: [...]}`) instead of the human
report — one JSON object per line when you pass several charters. Add `--explain`
too if JSON consumers should receive each failing rule's plain-language fix as an
`explanation` field on the finding objects.

**Code-scanning alerts** — `--format sarif` emits a single SARIF 2.1.0 document
you can upload so charter failures show up in a repo's Security tab. Add these
steps to a job that has `agenraci` installed (`pip install agenraci`):

```yaml
      - run: agenraci validate governance/charter.yaml --format sarif > charter.sarif
        continue-on-error: true            # upload the report even when the charter fails
      - uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: charter.sarif
```

(Findings are file-level: the checker points at a *target* — an action or role
name — not a source line, so each alert lands on the charter file.)

## Repository layout

```
agenraci/
├── README.md            # this file
├── SPEC.md              # the three questions, RACI rules, file format, checker rules
├── agenraci/            # the Python package (schema, checker, cli, connectors,
│                        #   and the starter template `agenraci init` writes)
├── governance/          # AgenRACI's own charter — the project governs itself
├── examples/autopilot/    # ★ flagship: an autonomous coding team (1 human + 4 agents)
├── examples/hello-world/  # the smallest meaningful charter (1 human + 1 agent)
├── examples/blog/         # one step up: a gate + separation of powers (1 human + 2 agents)
├── examples/sprout/       # a complete worked example (2 humans + 6 agents)
├── examples/relay/        # an all-agent worked example (5 agents, 0 humans)
└── tests/                 # one test per rule + known-good / known-bad charters
```

## Roadmap

- **Shipped:** charter validation (R1–R6), Claude Code and GitHub configuration
  generation, live/offline GitHub verification, and org-wide scanning in v0.2.1. In
  v0.3.0: the [verification contract](docs/verification-contract.md), path-by-path
  approval checks, bypass evidence, `incomplete` results instead of silent passes,
  corrected auto-merge handling, and a reproducible
  [approval-gap walkthrough](docs/demo/approval-gap/).
- **Next round:** run three maintainer trials and decide on further investment from
  what they show.
- **Deferred:** runtime connectors, GitLab, dashboards, and broader governance features.
  Further investment depends on useful findings and retained usage.

The [active plan](PLAN.md) contains issues, dependencies, acceptance criteria, and
investment decision rules. No later versions or dates are committed.

## FAQ

**Isn't this just RBAC?**
No. Permission ("what may you touch") is only *one* of AgenRACI's three axes.
Role-based access control answers that one question and stops there. AgenRACI also
separates **Function** (what you do) and **Authority** (whose call wins in a
conflict), and — the part RBAC has no concept of — it centers a single
**accountable** owner for each *type* of action. RBAC can tell you an agent is
allowed to call `deploy`; it can't tell you who answers for the deploy, who had to
sign off first, or what should happen if that approver goes dark. A charter can be
denied a permission yet still be accountable for the outcome — those are different
axes, and conflating them is exactly the gap AgenRACI exists to close.

**Why not just use HumanLayer / LangGraph / CrewAI?**
Use them — they're solving a different layer. Those frameworks *run* agents and can
pause them to wait for a human sign-off. AgenRACI sits one level up: it's the file
that says, *for this specific team*, who is allowed to do what, who owns each
outcome, and who breaks a tie — independent of which runtime you use. The charter
is framework-agnostic on purpose. Turning a charter into the live gates those tools
enforce (starting with a HumanLayer connector) is on the roadmap; today AgenRACI
defines and checks the rules those runtimes would enforce.

**Is this vaporware?**
No. v0.1 *writes and checks* a charter today: a real file format, an automatic
checker with rules R1–R6, worked examples, and a template — all of which you
can run from a clone of this repo (`pip install -e .` then
`agenraci validate examples/sprout/charter.yaml`). What it does
*not* do yet is intercept actions or enforce approvals at runtime; that's stated
plainly in [What AgenRACI is (and isn't) yet](#what-agenraci-is-and-isnt-yet)
above and tracked on the roadmap, not dressed up as a current capability.

## License

MIT — see [LICENSE](LICENSE).
