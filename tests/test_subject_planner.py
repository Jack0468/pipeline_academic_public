"""The subject planner (docs/PLAN_MODES.md, section 2): the degree's requirements and each unit's rules decide;
your unit codes stay local; no marks are read and no AI is used. Synthetic pages with the real pages' structure;
no network."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline_academic import subject_planner as sp

FIX = Path(__file__).parent / "fixtures" / "planner"


def unit_page(prereq: str = "None", prohib: str = "None", outline_year: int = 2098, code: str = "ABCD4505") -> str:
    return (f"<html><body><p>Credit points</p><p>6</p><p>Enrolment rules</p><p>Prerequisites:</p><p>?</p>"
            f"<p>{prereq}</p>"
            f"<p>Corequisites:</p><p>?</p><p>None</p><p>Prohibitions:</p><p>?</p><p>{prohib}</p>"
            f"<p>Assumed knowledge:</p><p>?</p><p>None</p><p>Learning outcomes</p>"
            f'<a href="/units/{code}/{outline_year}-S1C-ND-CC">View</a>'
            f'<a href="/units/{code}/{outline_year - 1}-S1C-ND-CC">View</a></body></html>')


PAGES = {"ABCD4505": unit_page("ABCD3505"),
         "ABCD5101": unit_page("(ABCD3505 OR ABCD3405) AND ABCD2302", code="ABCD5101"),
         "ABCD5600": unit_page("96cp of 3000-level units", code="ABCD5600"),
         "ABCD5700": unit_page(prohib="ABCD3304", code="ABCD5700"), "ABCD3505": unit_page(code="ABCD3505")}


@pytest.fixture
def planned(sandbox, monkeypatch):
    def fetch(url, path, refresh=False):
        if "view-degree-page" in url:
            return (FIX / "degree.html").read_text("utf-8")
        return PAGES.get(url.rsplit("/", 1)[1], unit_page())

    def no_network(*a, **k):
        raise AssertionError("the planner tests must not use the network")
    monkeypatch.setattr(sp, "fetch", fetch)
    monkeypatch.setattr(sp.urllib.request, "urlopen", no_network)
    (sandbox["config"] / "degree.yaml").write_text(
        "degree_url: https://example.edu/view-degree-page/1\nplan_year: 2099\ndegree_year: 4\n"
        "interests: [optical, antenna]\nalso_done: [ABCD2302]\n", "utf-8")
    (sandbox["state"] / "course_inventory.json").write_text(json.dumps(
        {"units": [{"code": "ABCD3304"}, {"code": "ABCD3505"}, {"code": "ABCD4712"}]}), "utf-8")
    assert sp.main([]) == 0
    return (sandbox["vault"] / "00_dashboard" / "subject_planner.md").read_text("utf-8")


def test_the_degree_page_is_read():
    d = sp.parse_degree((FIX / "degree.html").read_text("utf-8"))
    assert d["title"] == "Example Engineering (2099)"
    assert d["planner"][(4, "S1")] == ["ABCD4712"] and d["planner"][(4, "S2")] == ["ABCD4713"]
    core, electives = d["blocks"]
    assert (core["min"], core["max"], electives["min"], electives["max"]) == (12, 12, 12, 24)
    assert {u["code"]: u["sessions"] for u in electives["units"]}["ABCD5511"] == []      # not offered


def test_a_unit_page_gives_its_rules_and_newest_outline():
    info = sp.parse_unit(PAGES["ABCD5101"])
    assert info["prerequisites"] == "(ABCD3505 OR ABCD3405) AND ABCD2302" and info["prohibitions"] == ""
    assert info["outline"] == "https://www.sydney.edu.au/units/ABCD5101/2098-S1C-ND-CC"


@pytest.mark.parametrize("rule, done, want", [
    ("", set(), (True, [])),
    ("ABCD3505", {"ABCD3505"}, (True, [])),
    ("ABCD3505", set(), (False, ["ABCD3505"])),
    ("(ABCD3505 OR ABCD3405) AND ABCD2302", {"ABCD3405", "ABCD2302"}, (True, [])),
    ("(ABCD3505 OR ABCD3405) AND ABCD2302", {"ABCD3405"}, (False, ["ABCD3505", "ABCD2302"])),
    ("ABCD1001 or ABCD1901", {"ABCD1901"}, (True, [])),
    ("96cp of 3000-level units", set(), (None, [])),       # can't be checked safely: by hand
])
def test_the_prerequisite_rules(rule, done, want):
    assert sp.meets(rule, done) == want


def test_the_page_shows_what_you_can_take_and_why_not(planned):
    page = planned
    assert "share: never" in page and "No marks were read" in page
    assert "| Stream Core | 12 cp | 12 cp | 0 cp |" in page                       # both core units done
    assert "| Stream Electives | 12 cp (up to 24) | 0 cp | 12 cp |" in page
    assert "## Specialisations (optional)" not in page                            # the fixture has none
    assert "- ABCD4713" in page and "- ABCD4712" not in page                     # the year's fixed units, not done yet
    s1 = page.split("## Semester 1 2099")[1].split("## Semester 2 2099")[0]
    assert "| ABCD4505 | Digital Communication Systems | Stream Electives | yes |" in s1
    assert "check the rule by hand: 96cp of 3000-level units" in s1
    s2 = page.split("## Semester 2 2099")[1]
    assert "| ABCD5101 | **Antennas and Propagation** (antenna) |" in s2 and "| yes |" in s2
    assert "prohibited with ABCD3304, which you have done" in s2
    assert "https://www.sydney.edu.au/units/ABCD4505/2099-S1C-ND-CC" in page          # next year's outline link
    assert "## Not offered" in page and "ABCD5511" in page.split("## Not offered")[1]


def test_without_a_degree_config_it_says_how_to_start(sandbox, capsys):
    assert sp.main([]) == 1
    assert "copy config.example/degree.yaml" in capsys.readouterr().out


def test_the_planner_is_a_no_ai_tool_without_a_unit():
    from pipeline_academic import pipeline
    t = {x["id"]: x for x in pipeline.tool_list()}["planner"]
    assert not t["ai"] and t["unit"] is False and t["modes"] == ["planning"]


def test_a_block_with_only_a_maximum_is_an_optional_specialisation():
    """CUSP gives specialisations only a maximum (Max CP: 18): optional, never listed as a requirement."""
    degree = {
        "blocks": [
            {"n": 4, "name": "Stream Core", "min": 12, "max": 12, "units": [{"code": "ABCD3505", "cp": 6}]},
            {
                "n": 15,
                "name": "Specialisation - Telecom Core",
                "min": None,
                "max": 18,
                "units": [{"code": "ABCD3505", "cp": 6}],
            },
            {
                "n": 13,
                "name": "Specialisation - Power Core",
                "min": None,
                "max": 18,
                "units": [{"code": "ABCD3203", "cp": 6}],
            },
        ]
    }
    req = "\n".join(sp.requirement_rows(degree, {"ABCD3505"}))
    assert "Stream Core" in req and "Specialisation" not in req
    opt = sp.optional_rows(degree, {"ABCD3505"})
    assert opt[2] == "| Specialisation - Telecom Core | 6 cp | 18 cp |"          # started ones first
