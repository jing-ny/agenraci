# Releasing AgenRACI

The 0.1.0 release replaces the `0.1.0a0` PyPI placeholder with the first real
package. Publishing is **tag-driven and reproducible**: a maintainer pushes a
`vX.Y.Z` tag, and the [`publish.yml`](.github/workflows/publish.yml) workflow
builds, checks, and uploads to PyPI. No one runs `twine upload` by hand, and no
API token is stored in the repo (PyPI Trusted Publishing is used instead).

## One-time setup (PyPI Trusted Publishing)

Do this once, before the first tag-driven release. It lets GitHub Actions publish
without any long-lived token.

1. On PyPI, create (or claim) the `agenraci` project — the `0.1.0a0` placeholder
   (a pre-release, so `pip install agenraci` won't pull it) already reserves the name.
2. In the project's **Settings → Publishing**, add a **Trusted Publisher**:
   - Owner: `jing-ny`
   - Repository: `agenraci`
   - Workflow name: `publish.yml`
   - Environment: `pypi`
3. In the GitHub repo, create an **Environment** named `pypi`
   (Settings → Environments). Optionally add required reviewers so a release
   pauses for human approval before the upload step runs.

> Token fallback (only if you choose not to use Trusted Publishing): create a
> PyPI API token, store it as the `PYPI_API_TOKEN` repo secret, and pass
> `password: ${{ secrets.PYPI_API_TOKEN }}` to the publish step. Trusted
> Publishing is preferred because there is no secret to leak or rotate.

## Readiness checklist (gate before tagging)

Everything here must be true on `main` before you cut the tag.

- [ ] **CI is green** on `main` (tests on 3.11 + 3.12; example/template/governance
      charters validate).
- [ ] **README and SPEC agree** — the checker table, the roadmap, and the
      "what it is / isn't yet" scope box all describe the same active rule set,
      with nothing labelled "planned/stub" that has actually shipped.
- [ ] **A second worked example is merged** (`examples/relay/` alongside
      `examples/sprout/`).
- [ ] **A demo asset is linked from the README** (the `docs/demo/` walkthrough;
      render the GIF with `vhs docs/demo/demo.tape` if shipping the animation).
- [ ] **If this release changes verify, the live approval-gap exercise is recorded**
      for this version (see [below](#live-approval-gap-exercise)), and its actual
      results match the expected ones, or the differences are fixed or documented.
- [ ] **Version is bumped** in `pyproject.toml` to the release version (the
      publish workflow refuses to run if the tag and `pyproject` version differ).
- [ ] **The build is clean locally:**
      ```bash
      python -m build
      twine check dist/*
      ```
      Both artifacts must report `PASSED`.
- [ ] **A fresh install works from the built wheel:**
      ```bash
      python -m venv /tmp/agenraci-rc && source /tmp/agenraci-rc/bin/activate
      pip install dist/agenraci-*.whl
      agenraci --version
      agenraci validate examples/sprout/charter.yaml
      deactivate
      ```

## Live approval-gap exercise

The [approval-gap walkthrough](docs/demo/approval-gap/) runs on offline snapshots, so
it cannot show how verify reads a real repository. Before a release that changes
verify, the maintainer runs the same scenario once against a repository the
maintainer controls, and records the results in the release notes (or an issue they
link to). This needs no third-party repository and no production setting change.

The commands for each step are in
[docs/launch/live-approval-gap-checklist.md](docs/launch/live-approval-gap-checklist.md).

**Setup.** A test repository with a `main` branch; two GitHub accounts standing in for
Alice and Bob, both collaborators with write access and their invitations accepted;
a copy of `docs/demo/approval-gap/charter.yaml` with `github: <login>` added to those
two members; classic branch protection applied from `agenraci compile --target github`;
and the CODEOWNERS file from `03-corrected.json` at `.github/CODEOWNERS`, with the real
logins.

| Step | What to do | Expected |
| --- | --- | --- |
| 1. Protected state | `agenraci verify CHARTER --repo OWNER/REPO` with a token that has admin access | `verified`, exit 0 |
| 2. Deliberate drift | Through a pull request that Alice approves, append `*.yml @<bob>` to CODEOWNERS (it becomes line 5), then run step 1 again | `drift` naming CODEOWNERS line 5, exit 1 |
| 3. Insufficient access | Run step 1 with a read-only token, for example a fine-grained token with only Contents and Metadata read (not Bob's, who has write) | `incomplete` naming the settings it could not read, exit 2 |
| 4. Clean up | Revert the step 2 change through a pull request Alice approves, run step 1 again | Same as step 1 |

**Record.**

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

## Cutting the release

Once every box above is checked:

```bash
# 1. Make sure you are on an up-to-date main with the version bump committed.
git checkout main && git pull

# 2. Tag the release. The tag MUST be v<version> matching pyproject.toml.
git tag v0.1.0
git push origin v0.1.0
```

Pushing the tag triggers [`publish.yml`](.github/workflows/publish.yml):

1. **build** — verifies the tag matches the `pyproject` version, builds the sdist
   and wheel, and runs `twine check`.
2. **publish** — uploads to PyPI via Trusted Publishing under the `pypi`
   environment (this is the step a required reviewer can gate).

## After publishing

- [ ] Confirm the release is live: <https://pypi.org/project/agenraci/>.
- [ ] `pip install agenraci` in a clean environment and run
      `agenraci validate examples/sprout/charter.yaml`.
- [ ] Create a GitHub Release for the tag with notes (what shipped, the active
      rule set, known limitations).
- [ ] Bump `pyproject.toml` to the next dev version on `main`.

## Yanking a bad release

If a published version is broken, **do not delete it** (deleting frees the
version number and breaks reproducibility). Instead, `yank` it on PyPI so it stops
being installed by default while remaining available for anyone who pinned it,
then fix forward with a new patch version.
