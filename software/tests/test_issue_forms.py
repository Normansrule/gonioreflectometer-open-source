"""GitHub issue forms: three short forms that ask for what CONTRIBUTING.md says a report needs."""
from pathlib import Path

import yaml

DIR = Path(__file__).resolve().parents[2] / ".github" / "ISSUE_TEMPLATE"
REPO = "https://github.com/Normansrule/gonioreflectometer-open-source"


def forms():
    return {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(DIR.glob("*.yml")) if p.stem != "config"}


def test_three_forms_each_complete():
    f = forms()
    assert sorted(f) == ["1-build-step", "2-software-problem", "3-idea"]
    for name, form in f.items():
        assert form["name"] and form["description"], name
        ids = [b["id"] for b in form["body"] if b["type"] != "markdown"]
        assert len(ids) == len(set(ids)) and 2 <= len(ids) <= 6, name          # short: six fields at most
        for b in form["body"]:
            if b["type"] != "markdown":
                assert b["attributes"]["label"], name


def test_build_form_asks_for_the_step_and_software_form_for_the_command():
    f = forms()
    assert [b["id"] for b in f["1-build-step"]["body"] if b["type"] != "markdown"][0] == "step"
    ids = [b["id"] for b in f["2-software-problem"]["body"] if b["type"] != "markdown"]
    assert {"did", "saw", "system"} <= set(ids)


def test_chooser_points_security_reports_away_from_public_issues():
    cfg = yaml.safe_load((DIR / "config.yml").read_text(encoding="utf-8"))
    urls = [c["url"] for c in cfg["contact_links"]]
    assert f"{REPO}/security/policy" in urls
    assert all(u.startswith((REPO, "https://normansrule.github.io/gonioreflectometer-open-source/")) for u in urls)
