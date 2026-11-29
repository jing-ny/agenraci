"""Bypass evidence read live (#80), against mocked `gh api` responses.

Each test serves a branch's classic protection, rulesets, collaborators and team
members from a fake runner, then checks the status verify assigns. The rules
themselves are in docs/verification-contract.md §4.
"""

import base64
import json

import yaml

from agenraci.adapters.github import fetch_live_protection, verify_github
from agenraci.schema import Charter

# alice approves and holds the break-glass role; bob is a developer.
_CHARTER = Charter.model_validate(yaml.safe_load(
    "project: t\n"
    "roles: [owner, dev]\n"
    "members:\n"
    "  - { name: alice, type: human, role: owner }\n"
    "  - { name: bob, type: human, role: dev }\n"
    "actions:\n"
    "  merge_to_main:\n"
    "    responsible: dev\n"
    "    accountable: owner\n"
    "    gate: { approver: owner, on_timeout: block,"
    " break_glass: { who: owner, condition: sev1 } }\n"
    "    github: { paths: ['*'] }\n"))

_REVIEWS = {"required_approving_review_count": 1, "require_code_owner_reviews": True,
            "dismiss_stale_reviews": True}
_RULE = {"type": "pull_request", "ruleset_id": 9, "ruleset_source_type": "Repository",
         "parameters": {"required_approving_review_count": 1,
                        "require_code_owner_review": True,
                        "dismiss_stale_reviews_on_push": True}}
_NOT_PROTECTED = (1, '{"message": "Branch not protected"}',
                  "gh: Branch not protected (HTTP 404)")
_FORBIDDEN = (1, "", "gh: Resource not accessible by integration (HTTP 403)")


def _ok(obj):
    return (0, json.dumps(obj), "")


def _classic(enforce_admins=True, allowances=None, reviews=None):
    rpr = dict(reviews or _REVIEWS)
    if allowances is not None:
        rpr["bypass_pull_request_allowances"] = allowances
    return _ok({"required_pull_request_reviews": rpr,
                "enforce_admins": {"enabled": enforce_admins}})


def _collab(**roles):
    order = ["read", "triage", "write", "maintain", "admin"]
    out = []
    for login, role in roles.items():
        lvl = order.index(role)
        out.append({"login": login, "role_name": role, "permissions": {
            "admin": lvl >= 4, "maintain": lvl >= 3, "push": lvl >= 2,
            "triage": lvl >= 1, "pull": True}})
    return _ok(out)


def _runner(*, owner_type="Organization", protection=None, rules=(0, "[]", ""),
            rulesets=None, collaborators=None, users=None, teams_list=None,
            members=None, calls=None, owner="o", admin=True, perms=None):
    """A fake `gh api` runner. CODEOWNERS is `* @alice`, alice has write."""
    rulesets = rulesets or {}
    members = members or {}

    def run(argv):
        path = argv[-1]
        if calls is not None:
            calls.append(path)
        if path == f"repos/{owner}/r":
            return _ok({"owner": {"login": owner, "type": owner_type},
                        "permissions": {"admin": admin},
                        "allow_auto_merge": False})
        if path.endswith("/branches/main/protection"):
            return protection or _NOT_PROTECTED
        if "/rules/branches/" in path:
            return rules
        if "/rulesets/" in path:
            rid = int(path.rsplit("/", 1)[1])
            return rulesets.get(rid, (1, "", "gh: Not Found (HTTP 404)"))
        if "/contents/.github/CODEOWNERS" in path:
            enc = base64.b64encode(b"* @alice\n").decode()
            return _ok({"type": "file", "encoding": "base64", "content": enc})
        if "/contents/" in path:
            return (1, "", "gh: Not Found (HTTP 404)")
        if "/codeowners/errors" in path:
            return _ok({"errors": []})
        if "/collaborators/alice/permission" in path:
            return _ok({"permission": "write", "role_name": "write"})
        if "/collaborators/" in path and path.endswith("/permission"):
            login = path.split("/")[-2]
            if perms is None or login not in perms:
                return (1, "", "gh: Not Found (HTTP 404)")
            return _ok({"permission": perms[login], "role_name": perms[login]})
        if path.startswith(f"repos/{owner}/r/collaborators?"):
            return collaborators or _FORBIDDEN
        if path.startswith("user/"):
            login = (users or {}).get(int(path.split("/")[1]))
            return _ok({"login": login}) if login else (1, "", "gh: Not Found (HTTP 404)")
        if path.startswith(f"orgs/{owner}/teams?"):
            return teams_list or _FORBIDDEN
        if path.startswith(f"orgs/{owner}/teams/") and "/members" in path:
            slug = path.split("/")[3]
            return _ok([{"login": m} for m in members[slug]]) if slug in members \
                else _FORBIDDEN
        raise AssertionError(f"unexpected call {path}")
    return run


def _verify(**kw):
    repo = f"{kw.get('owner', 'o')}/r"
    prot = fetch_live_protection(repo, "main", runner=_runner(**kw))
    report = verify_github(_CHARTER, prot)
    [action] = report.actions
    return report, {r.code for r in action.reasons}, action


def test_genuinely_protected_classic_branch_is_verified():
    report, codes, _ = _verify(protection=_classic())
    assert report.status == "verified" and codes == set()


def test_absent_allowances_on_a_readable_classic_rule_mean_none():
    # GitHub shows the rule only to an admin-level token, so an absent
    # bypass_pull_request_allowances object is "none configured", not "hidden".
    report, _, _ = _verify(protection=_classic(allowances=None))
    assert report.status == "verified"


def test_classic_allowance_for_an_ineligible_user_is_drift():
    report, codes, _ = _verify(
        protection=_classic(allowances={"users": [{"login": "bob", "id": 2}],
                                        "teams": [], "apps": []}),
        collaborators=_collab(alice="admin", bob="write"))
    assert report.status == "drift" and "bypass-actor" in codes
    assert any("@bob" in f.message and "classic" in f.message for f in report.findings)


def test_classic_allowance_for_an_app_is_drift():
    report, _, _ = _verify(
        protection=_classic(allowances={"apps": [{"slug": "deployer", "id": 5}]}),
        collaborators=_collab(alice="admin"))
    assert report.status == "drift"
    assert any("app deployer" in f.message for f in report.findings)


def test_admins_not_enforced_with_an_ineligible_admin_is_drift():
    report, _, _ = _verify(protection=_classic(enforce_admins=False),
                           collaborators=_collab(alice="admin", bob="admin"))
    assert report.status == "drift"
    assert any("@bob" in f.message and "admins" in f.message for f in report.findings)


def test_admins_not_enforced_in_a_personal_repo_owned_by_break_glass():
    report, codes, _ = _verify(owner_type="User", owner="alice",
                               protection=_classic(enforce_admins=False),
                               collaborators=_collab(alice="admin", bob="write"))
    assert report.status == "verified" and codes == {"break-glass-bypass"}


def test_admins_not_enforced_and_collaborators_unreadable_is_incomplete():
    report, codes, _ = _verify(protection=_classic(enforce_admins=False))
    assert report.status == "incomplete" and "bypass-unresolved" in codes


def test_default_token_cannot_read_classic_or_ruleset_bypass():
    report, codes, action = _verify(
        protection=_FORBIDDEN, rules=_ok([_RULE]),
        rulesets={9: _ok({"id": 9, "name": "protect main"})})  # bypass omitted
    assert report.status == "incomplete" and codes == {"bypass-unchecked"}
    text = " ".join(r.message for r in action.reasons)
    assert "admin access" in text and "'protect main'" in text


def test_classic_rule_holds_everyone_even_if_a_ruleset_list_is_hidden():
    # Rulesets stack with the classic rule: bypassing one source is not enough.
    report, codes, _ = _verify(
        protection=_classic(), rules=_ok([_RULE]),
        rulesets={9: _ok({"id": 9, "name": "org baseline"})})
    assert report.status == "verified" and codes == set()


def test_bypass_of_the_only_source_requiring_code_owner_review_is_drift():
    # Classic requires a review but not code owners; the ruleset adds code-owner
    # review, and bob can bypass it.
    classic = _classic(reviews={"required_approving_review_count": 1,
                                "require_code_owner_reviews": False,
                                "dismiss_stale_reviews": True})
    report, _, _ = _verify(
        protection=classic, rules=_ok([_RULE]),
        rulesets={9: _ok({"id": 9, "name": "owners", "bypass_actors": [
            {"actor_id": 2, "actor_type": "User", "bypass_mode": "pull_request"}]})},
        users={2: "bob"}, collaborators=_collab(alice="admin", bob="write"))
    assert report.status == "drift"
    [finding] = report.findings
    assert "@bob" in finding.message and "code-owner review" in finding.message
    assert "pull_request" in finding.message


def test_ruleset_team_bypass_is_expanded_to_its_members():
    calls = []
    report, _, _ = _verify(
        protection=None, rules=_ok([_RULE]),
        rulesets={9: _ok({"id": 9, "name": "main", "bypass_actors": [
            {"actor_id": 44, "actor_type": "Team", "bypass_mode": "always"}]})},
        teams_list=_ok([{"id": 44, "slug": "release"}]),
        members={"release": ["alice", "bob"]},
        collaborators=_collab(alice="admin", bob="write"), calls=calls)
    assert report.status == "drift"
    assert any("@bob" in f.message and "team @o/release" in f.message
               for f in report.findings)
    assert "orgs/o/teams/release/members?per_page=100" in calls


def test_ruleset_team_whose_members_cannot_be_read_is_incomplete():
    report, codes, _ = _verify(
        protection=None, rules=_ok([_RULE]),
        rulesets={9: _ok({"id": 9, "name": "main", "bypass_actors": [
            {"actor_id": 44, "actor_type": "Team", "bypass_mode": "always"}]})},
        teams_list=_ok([{"id": 44, "slug": "release"}]),
        collaborators=_collab(alice="admin", bob="write"))
    assert report.status == "incomplete" and "bypass-unresolved" in codes


def test_repository_role_id_is_never_guessed():
    # GitHub's API does not say which role an id is, so only people who could
    # hold any role are considered, and anyone outside break-glass is unknown.
    rs = {9: _ok({"id": 9, "name": "main", "bypass_actors": [
        {"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]})}
    report, codes, _ = _verify(protection=None, rules=_ok([_RULE]), rulesets=rs,
                               collaborators=_collab(alice="admin", bob="write"))
    assert report.status == "incomplete" and "bypass-unresolved" in codes
    report, codes, _ = _verify(protection=None, rules=_ok([_RULE]), rulesets=rs,
                               collaborators=_collab(alice="admin", bob="read"))
    assert report.status == "verified" and codes == {"break-glass-bypass"}


def test_organization_ruleset_with_a_hidden_bypass_list_is_incomplete():
    rule = dict(_RULE, ruleset_source_type="Organization")
    report, codes, action = _verify(protection=None, rules=_ok([rule]),
                                    rulesets={9: _ok({"id": 9, "name": "org"})})
    assert report.status == "incomplete" and codes == {"bypass-unchecked"}
    assert "(organization)" in action.reasons[0].message


def test_empty_bypass_lists_read_no_collaborators():
    calls = []
    _verify(protection=_classic(), rules=_ok([_RULE]),
            rulesets={9: _ok({"id": 9, "name": "main", "bypass_actors": []})},
            calls=calls)
    assert not any("collaborators?" in c for c in calls)


def test_personal_repo_owner_counts_as_an_admin_even_if_unlisted():
    # repo o/r is owned by the user "o", who is not a break-glass holder.
    report, _, _ = _verify(owner_type="User", protection=_classic(enforce_admins=False),
                           collaborators=_collab(alice="admin"))
    assert report.status == "drift"
    assert any("@o " in f.message for f in report.findings)


def test_same_app_on_classic_and_ruleset_lists_is_one_actor():
    # Classic names the app by slug, the ruleset only by id: still one app,
    # which bypasses both sources.
    report, _, _ = _verify(
        protection=_classic(allowances={"apps": [{"slug": "deployer", "id": 7}]}),
        rules=_ok([_RULE]),
        rulesets={9: _ok({"id": 9, "name": "main", "bypass_actors": [
            {"actor_id": 7, "actor_type": "Integration", "bypass_mode": "always"}]})},
        collaborators=_collab(alice="admin"))
    assert report.status == "drift"
    assert any("app deployer" in f.message for f in report.findings)


def test_bypass_user_missing_from_the_listing_is_looked_up():
    # The listing can miss access granted another way, such as an org role.
    allow = {"users": [{"login": "carol", "id": 3}]}
    report, _, _ = _verify(protection=_classic(allowances=allow),
                           collaborators=_collab(alice="admin"), perms={"carol": "write"})
    assert report.status == "drift"
    assert any("@carol" in f.message for f in report.findings)
    report, _, _ = _verify(protection=_classic(allowances=allow),
                           collaborators=_collab(alice="admin"), perms={"carol": "none"})
    assert report.status == "verified"
    report, codes, _ = _verify(protection=_classic(allowances=allow),
                               collaborators=_collab(alice="admin"))
    assert report.status == "incomplete" and "bypass-unresolved" in codes


def test_empty_ruleset_list_from_a_non_admin_token_is_not_trusted():
    report, codes, _ = _verify(
        protection=None, rules=_ok([_RULE]), admin=False,
        rulesets={9: _ok({"id": 9, "name": "main", "bypass_actors": []})})
    assert report.status == "incomplete" and codes == {"bypass-unchecked"}


def test_code_owner_review_with_zero_approvals_still_holds_admins():
    # Admins are not enforced on classic, but a ruleset nobody bypasses still
    # needs a code owner's approval, so the review is not skipped.
    rule = dict(_RULE, parameters=dict(_RULE["parameters"],
                                       required_approving_review_count=0))
    report, codes, _ = _verify(
        protection=_classic(enforce_admins=False), rules=_ok([rule]),
        rulesets={9: _ok({"id": 9, "name": "owners", "bypass_actors": []})},
        collaborators=_collab(alice="admin", bob="admin"))
    assert report.status == "verified", codes
