# Live approval-gap exercise: step-by-step

[RELEASING.md](../../RELEASING.md#live-approval-gap-exercise) asks the maintainer to run
the [approval-gap walkthrough](../demo/approval-gap/) once against a real repository
before any release that changes verify, and to record the results. This page spells
that out as commands to copy. RELEASING.md stays the rule; if the two ever disagree,
follow RELEASING.md and fix this page.

Plan for about an hour, most of it account setup. Nothing here touches a production
repository or a third-party repository.

## 0. What you need

- [ ] **Three GitHub accounts.** Your own (it owns the test repository) and two test
      accounts standing in for Alice and Bob. Keep your own account separate from
      both: with branch protection on, nobody can approve their own pull request, and
      step 5 needs an admin who is neither of them. Below, `<owner>`, `<alice>` and
      `<bob>` are those three logins.
- [ ] **A public test repository** under your account, for example
      `<owner>/agenraci-live-test`. Branch protection on a private repository owned by
      a personal account needs a paid plan; a public repository with no real content
      avoids that.
- [ ] **The `gh` CLI**, signed in as `<owner>` (`gh auth status`). Its token has admin
      access to your own repository, which steps 1, 2 and 4 need.
- [ ] **Python 3.11 or later** and AgenRACI installed from the commit you intend to
      tag, not from PyPI:

      ```bash
      python -m venv /tmp/agenraci-live && source /tmp/agenraci-live/bin/activate
      pip install "git+https://github.com/jing-ny/agenraci@<commit-sha>"
      agenraci --version
      ```

      Note the commit SHA next to the version in the record. `--version` should print
      the version you are about to tag; a development version means the commit is
      from before the version bump.

## 1. Set up the test repository

1. Create the repository with a README, so `main` exists:

   ```bash
   gh repo create <owner>/agenraci-live-test --public --add-readme
   gh repo clone <owner>/agenraci-live-test && cd agenraci-live-test
   ```

2. Invite both test accounts with write access, then accept each invitation while
   signed in as that account (github.com → the invitation email, or the repository
   page):

   ```bash
   gh api repos/<owner>/agenraci-live-test/collaborators/<alice> --method PUT -f permission=push
   gh api repos/<owner>/agenraci-live-test/collaborators/<bob> --method PUT -f permission=push
   ```

   Verify reads each code owner's access, so a pending invitation shows up as a
   problem in step 1.

3. Commit the CODEOWNERS file from `03-corrected.json`, with the real logins. Do this
   before turning on protection, so it can go straight to `main`:

   ```bash
   mkdir -p .github
   cat > .github/CODEOWNERS <<'CODEOWNERS'
   /config/              @<bob>
   *.yml                 @<bob>
   /deploy/              @<alice>
   /.github/CODEOWNERS   @<alice>
   CODEOWNERS
   git add .github/CODEOWNERS && git commit -m "Add CODEOWNERS" && git push
   ```

4. Make the charter copy. Outside the test repository, copy
   `docs/demo/approval-gap/charter.yaml` from the AgenRACI checkout to
   `live-charter.yaml` and add the logins to the two human members:

   ```yaml
   members:
     - { name: alice,      type: human, role: release_manager, github: <alice> }
     - { name: bob,        type: human, role: platform,        github: <bob> }
     - { name: deploy-bot, type: agent, role: deployer, model: claude-opus-4-8 }
   ```

   Then check it: `agenraci validate live-charter.yaml` must pass.

5. Compile it and apply the branch protection it prints. Use its branch-protection
   JSON only; the CODEOWNERS is already in place from step 3.

   ```bash
   agenraci compile live-charter.yaml --target github > compiled.txt
   sed -n '/BEGIN protection.json/,/END protection.json/p' compiled.txt | sed '1d;$d' > protection.json
   cat protection.json   # expect enforce_admins true, 1 review, code-owner review, stale dismissal
   gh api repos/<owner>/agenraci-live-test/branches/main/protection --method PUT --input protection.json
   ```

## 2. Run the four steps

Run every command from the folder that holds `live-charter.yaml`. After each run, note
the status line and the exit code. Saving the JSON too keeps the evidence:

```bash
R=<owner>/agenraci-live-test
agenraci verify live-charter.yaml --repo $R; echo "exit=$?"
agenraci verify live-charter.yaml --repo $R --format json > stepN.json
```

| Step | What to do | Expected |
| --- | --- | --- |
| 1. Protected state | Run verify with your own `gh` sign-in (make sure `GH_TOKEN` is not set: `unset GH_TOKEN`) | `verified`, exit 0 |
| 2. Deliberate drift | As `<bob>` (or `<owner>`), open a pull request that appends `*.yml @<bob>` to `.github/CODEOWNERS` as line 5. `<alice>` approves it, then merge it. Run step 1 again | `drift` naming CODEOWNERS line 5, exit 1 |
| 3. Insufficient access | Create a fine-grained token (Settings → Developer settings → Fine-grained tokens) for this repository only, with **Contents: Read-only** and nothing else (Metadata read is added automatically). Run step 1 with it: `read -rs GH_TOKEN && export GH_TOKEN`, paste, then run, then `unset GH_TOKEN` | `incomplete` naming the settings it could not read, exit 2 |
| 4. Clean up | Revert the step 2 change through a pull request `<alice>` approves, merge it, run step 1 again | Same as step 1 |

Why each step should come out that way, from the offline walkthrough and the code:

- **Step 2:** the last matching rule wins, so line 5 makes `<bob>` the only owner of
  `deploy/*.yml`, and Bob is not an approver for deploy changes. Verify names an
  example path such as `deploy/.yml`; a real `deploy/prod.yml` is affected the same
  way.
- **Step 3:** without admin access GitHub will not show branch protection, so the
  review settings come out unread. The exact list of unread settings depends on what
  the token can see; the status and exit code are what the record needs.

## 3. Optional step 5: an admin who can bypass

This release is the first to judge who can bypass the review (#80), and that code has
only run against mocked GitHub responses. One more run checks it against GitHub
itself. It is not in RELEASING.md's table; record it under "Differences" if anything
is unexpected.

1. Turn admin enforcement off: `gh api repos/$R/branches/main/protection/enforce_admins --method DELETE`
2. Run step 1 again. **Expected:** `drift` (`bypass-actor`) naming `@<owner>`, exit 1.
   You are a repository admin and not a break-glass holder in the charter (Alice is),
   so you could merge a deploy change without her approval.
3. Turn it back on: `gh api repos/$R/branches/main/protection/enforce_admins --method POST`,
   and run step 1 once more (expect `verified`, exit 0).

## 4. Record the results

Paste this into the release notes (`docs/launch/release-notes-vX.Y.Z.md`) or an issue
they link to. Write down token kinds and permissions, never a token itself.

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

If a result differs from the expected one, keep the output (the saved JSON), and fix
the difference or document it before tagging. Do not change an expectation just to
make it match.

## 5. Afterwards

- [ ] Delete the fine-grained token from step 3.
- [ ] Delete or archive the test repository, or keep it for the next release.
