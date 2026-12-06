"""Subject planner: which units you can take next year, and what each degree requirement still needs
(docs/PLAN_MODES.md, section 2). Rules decide, your data stays local, and no AI is involved.

    python scripts/pipeline.py tool planner          (or More..., Semester planning, in the panel)
    python scripts/subject_planner.py --refresh      read the degree and unit pages again (otherwise cached a week)

Reads:
  - config/degree.yaml (private): your degree's planner page, the year you are planning and your year of the degree,
    your interests (they highlight units; they never change what is allowed), corrections to the units you have done;
  - the degree's public planner page and each candidate unit's public page (at Sydney: CUSP), cached in
    state/planner/; read one at a time with a pause between, and never more than once a week unless --refresh;
  - the units you have done: unit codes only, from state/course_inventory.json and your unit configs. No marks or
    grades are read, and nothing about you leaves your computer.
Writes <vault>/00_dashboard/subject_planner.md (share: never): requirement progress, the year's fixed units, and per
semester the units you are eligible for, with the reason any unit isn't, and links to each unit's page and outline.
Always confirm with your faculty: a planner can be wrong.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path

from pipeline_academic.common import CONFIG, STATE, TZ, VAULT, load_units, load_yaml
from pipeline_academic.fsutil import atomic_write_text
from pipeline_academic.paths import UNIT_OUTLINE_URL

# this planner reads Sydney's degree pages, so its outline links keep Sydney's pattern
SYDNEY_OUTLINE_URL = "https://www.sydney.edu.au/units/{code}/{year}-{session}-ND-CC"

CODE = re.compile(r"\b[A-Z]{4}\d{4}\b")
CACHE = STATE / "planner"
MAX_AGE_DAYS = 7
PAUSE_S = 1.0                     # between page requests: one reader, not a crawler
UNIT_PAGE = "https://cusp.sydney.edu.au/students/view-unit-page/alpha/{code}"
BLOCK_HEAD = re.compile(r"^Block (\d+) - (.+?)(?:\s*\(([^)]*)\))?$")


# --- reading the pages --------------------------------------------------------------------------------------------

def fetch(url: str, path: Path, refresh: bool = False) -> str:
    """A public page, from the cache when it is under a week old."""
    if path.exists() and not refresh and (time.time() - path.stat().st_mtime) < MAX_AGE_DAYS * 86400:
        return path.read_text("utf-8", errors="replace")
    time.sleep(PAUSE_S)
    req = urllib.request.Request(url, headers={"User-Agent": "pipeline_academic subject planner (study tool)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        html = r.read().decode("utf-8", errors="replace")
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, html)
    return html


def _text(el) -> str:
    return " ".join(el.get_text(" ", strip=True).split()) if el is not None else ""


def _cp_limits(spec: str) -> tuple[int | None, int | None]:
    lo = re.search(r"Min CP:\s*(\d+)", spec or "")
    hi = re.search(r"Max CP:\s*(\d+)", spec or "")
    return (int(lo.group(1)) if lo else None), (int(hi.group(1)) if hi else None)


def _sessions(text: str) -> list[str]:
    """'Semester 1 For Semester 1 calendar dates ... Semester 2 ...' -> ['S1', 'S2']; 'Do not offer' -> []."""
    if re.search(r"do not offer", text, re.I):
        return []
    return sorted({f"S{n}" for n in re.findall(r"Semester (\d)", text)})


def parse_degree(html: str) -> dict:
    """The degree's planner page: its title, the planner by year and semester, and the blocks (requirement tables)."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, "html.parser")
    # the degree and its version, e.g. "Electrical Engineering (2024)"
    found = s.find(string=re.compile(r"\(20\d\d\)\s*$"))      # its own text, not the breadcrumbs around it
    title = " ".join(str(found).split()) if found else ""
    planner, blocks = {}, []
    for tb in s.find_all("table"):
        head = _text(tb.find_previous(["h1", "h2", "h3", "h4", "strong"]))
        rows = [[_text(c) for c in r.find_all(["td", "th"])] for r in tb.find_all("tr")]
        y = re.match(r"Year (\d) - Semester (\d)", head)
        if y:
            planner[(int(y.group(1)), f"S{y.group(2)}")] = [c for r in rows for c in CODE.findall(" ".join(r))]
            continue
        b = BLOCK_HEAD.match(head)
        if b and rows and rows[0][:1] == ["Unit Code"]:
            lo, hi = _cp_limits(b.group(3) or "")
            units = [{"code": r[0], "name": r[1], "cp": int(r[2]) if r[2].isdigit() else 6, "sessions": _sessions(r[3])}
                     for r in rows[1:] if len(r) >= 4 and CODE.fullmatch(r[0])]
            blocks.append({"n": int(b.group(1)), "name": b.group(2).strip(), "min": lo, "max": hi, "units": units})
    return {"title": title, "planner": planner, "blocks": blocks}


def parse_unit(html: str) -> dict:
    """A unit's page: credit points, enrolment rules, and its offerings with their outline links."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, "html.parser")
    text = "\n".join(line for line in (x.strip() for x in s.get_text("\n").splitlines()) if line and line != "?")

    def rule(name: str) -> str:
        m = re.search(rf"{name}:\s*\n(.*?)\n(?:Corequisites|Prohibitions|Assumed knowledge|Learning outcomes|"
                      rf"Prerequisites)", text, re.S)
        v = " ".join(m.group(1).split()) if m else ""
        return "" if v.lower() in ("none", "") else v
    # the outlines it links (/units/ABCD4505/2026-S1C-ND-CC): the newest year's, on the university's own site
    found = [(m.group(1), a["href"]) for a in s.find_all("a", href=True)
             if (m := re.search(r"/units/[A-Z]{4}\d{4}/(\d{4})-S\dC-ND-CC", a["href"]))]
    newest = max(found)[1] if found else ""
    outline = ("https://www.sydney.edu.au" + newest[newest.index("/units/"):]) if newest else ""
    return {"prerequisites": rule("Prerequisites"), "corequisites": rule("Corequisites"),
            "prohibitions": rule("Prohibitions"), "assumed": rule("Assumed knowledge"), "outline": outline}


# --- the rules ----------------------------------------------------------------------------------------------------

TOKENS = re.compile(r"[A-Z]{4}\d{4}|\(|\)|\band\b|\bor\b|\bAND\b|\bOR\b")


def meets(rule: str, done: set[str]) -> tuple[bool | None, list[str]]:
    """(True or False, the codes still missing) for an AND/OR rule over unit codes; (None, []) when the rule says
    something the planner can't check safely ("96 cp of 3000-level units"): you check it by hand."""
    if not rule.strip():
        return True, []
    rest = re.sub(r"[\[\]{},;.\s]", "", TOKENS.sub("", rule))
    if rest:                                  # anything left besides codes, and, or and brackets
        return None, []
    tokens = [t.upper() if t.lower() in ("and", "or") else t for t in TOKENS.findall(rule)]
    pos = 0

    def expr() -> bool:
        nonlocal pos
        value = term()
        while pos < len(tokens) and tokens[pos] == "OR":
            pos += 1
            value = term() or value
        return value

    def term() -> bool:
        nonlocal pos
        value = atom()
        while pos < len(tokens) and tokens[pos] == "AND":
            pos += 1
            value = atom() and value
        return value

    def atom() -> bool:
        nonlocal pos
        t = tokens[pos]
        pos += 1
        if t == "(":
            v = expr()
            pos += 1                          # the closing bracket
            return v
        return t in done
    try:
        ok = expr()
    except IndexError:
        return None, []
    return ok, ([] if ok else [c for c in CODE.findall(rule) if c not in done])


def status(unit: dict, info: dict, done: set[str]) -> tuple[str, str]:
    """('eligible' | 'needs' | 'prohibited' | 'check', why) for a unit you haven't done."""
    hit = [c for c in CODE.findall(info.get("prohibitions", "")) if c in done]
    if hit:
        return "prohibited", f"prohibited with {', '.join(hit)}, which you have done"
    ok, missing = meets(info.get("prerequisites", ""), done)
    if ok is None:
        return "check", f"check the rule by hand: {info['prerequisites']}"
    if not ok:
        joined = " or ".join(missing) if " OR " in info["prerequisites"].upper() else ", ".join(missing)
        return "needs", f"needs {joined}"
    return "eligible", ""


# --- what you have done -------------------------------------------------------------------------------------------

def units_done(settings: dict) -> set[str]:
    """Unit codes only: the course inventory, your unit configs (a unit whose exam is over counts as done), and the
    corrections in degree.yaml (`also_done`, `not_done`). No marks or grades are read."""
    done: set[str] = set()
    inv = STATE / "course_inventory.json"
    if inv.exists():
        rows = json.loads(inv.read_text("utf-8")).get("units") or []
        rows = rows.values() if isinstance(rows, dict) else rows
        done |= {str(r.get("code", "")).upper() for r in rows if r.get("code")}
    from pipeline_academic.common import exam_over
    done |= {u["code"] for u in load_units() if exam_over(u)}
    done |= {str(c).upper() for c in settings.get("also_done") or []}
    return done - {str(c).upper() for c in settings.get("not_done") or []}


# --- the page -----------------------------------------------------------------------------------------------------

def outline_link(code: str, year: int, session: str) -> str:
    sem = {"S1": "S1C", "S2": "S2C"}.get(session, session)
    return (UNIT_OUTLINE_URL or SYDNEY_OUTLINE_URL).format(code=code, year=year, session=sem)


def interest_hits(name: str, interests: list[str]) -> list[str]:
    return [w for w in interests if w.lower() in name.lower()]


def requirement_rows(degree: dict, done: set[str]) -> list[str]:
    """Blocks with a minimum: what the degree requires, and how much of it is still to do."""
    rows = ["| Requirement | Needed | Done | Still to do |", "|---|---|---|---|"]
    for b in (x for x in degree["blocks"] if x["min"] is not None):
        have = sum(u["cp"] for u in b["units"] if u["code"] in done)
        rows.append(
            f"| {b['name']} | {b['min']} cp"
            + (f" (up to {b['max']})" if b["max"] and b["max"] != b["min"] else "")
            + f" | {have} cp | {max(b['min'] - have, 0)} cp |"
        )
    return rows


def optional_rows(degree: dict, done: set[str]) -> list[str]:
    """Blocks with only a maximum (specialisations): optional; how far you are into each, started ones first."""
    blocks = [b for b in degree["blocks"] if b["min"] is None and b["max"] is not None]
    have = {b["name"]: sum(u["cp"] for u in b["units"] if u["code"] in done) for b in blocks}
    rows = ["| Specialisation part | Done | Up to |", "|---|---|---|"]
    for b in sorted(blocks, key=lambda x: (-have[x["name"]], x["n"])):
        rows.append(f"| {b['name']} | {have[b['name']]} cp | {b['max']} cp |")
    return rows if blocks else []


def semester_rows(cands: list[dict], session: str, year: int, interests: list[str]) -> list[str]:
    here = [c for c in cands if session in c["sessions"]]
    order = {"eligible": 0, "needs": 1, "check": 2, "prohibited": 3}
    here.sort(key=lambda c: (order[c["status"]], not c["hits"], c["code"]))
    rows = ["| Unit | Name | Counts towards | Can you take it | Links |", "|---|---|---|---|---|"]
    for c in here:
        name = f"**{c['name']}** ({', '.join(c['hits'])})" if c["hits"] else c["name"]
        can = {"eligible": "yes", "needs": c["why"], "check": c["why"], "prohibited": c["why"]}[c["status"]]
        links = (f"[unit page]({UNIT_PAGE.format(code=c['code'])}) · "
                 f"[{year} outline]({outline_link(c['code'], year, session)})")
        if c.get("outline"):
            links += f" · [latest outline]({c['outline']})"
        rows.append(f"| {c['code']} | {name} | {', '.join(c['blocks'])} | {can} | {links} |")
    return rows if len(rows) > 2 else ["None offered in this semester."]


def render(degree: dict, cands: list[dict], fixed: list[str], done: set[str], settings: dict) -> str:
    year, interests = int(settings["plan_year"]), [str(x) for x in settings.get("interests") or []]
    url = settings["degree_url"]
    L = ["---", "type: subject planner", "source: generated", "share: never", "---", "",
         f"# Subject planner: {degree['title'] or 'your degree'}, {year}", "",
         f"> [!info] From [your degree's planner page]({url}), read {datetime.now(TZ):%d %b %Y}. Units you have done: "
         f"{len(done)} (unit codes from your course inventory and unit configs; correct them in config/degree.yaml). "
         "No marks were read and nothing left your computer. **Confirm your choices with your faculty**: a planner "
         "can be wrong, and the official rules are the authority.", "",
         "## What each requirement still needs", "", *requirement_rows(degree, done), ""]
    optional = optional_rows(degree, done)
    if optional:
        L += ["## Specialisations (optional)", "", "Each is optional: completing one names it on your transcript. "
              "Started ones first.", "", *optional, ""]
    if fixed:
        L += [f"## Already set for year {settings.get('degree_year', '?')} of your degree", "",
              *[f"- {c}" for c in fixed], ""]
    for session, label in (("S1", "Semester 1"), ("S2", "Semester 2")):
        L += [f"## {label} {year}: units you could take", "", *semester_rows(cands, session, year, interests), ""]
    gone = sorted(c["code"] for c in cands if not c["sessions"])
    if gone:
        L += ["## Not offered", "", ", ".join(gone), ""]
    if interests:
        L += [f"_Your interests ({', '.join(interests)}) only highlight units; they don't change what is allowed._", ""]
    return "\n".join(L)


# --- putting it together ------------------------------------------------------------------------------------------

def candidates(degree: dict, done: set[str], settings: dict, refresh: bool) -> list[dict]:
    """Every unit in the degree's blocks you haven't done, with its rules, offerings and status."""
    by_code: dict[str, dict] = {}
    for b in degree["blocks"]:
        for u in b["units"]:
            if u["code"] in done:
                continue
            c = by_code.setdefault(u["code"], {**u, "blocks": []})
            c["blocks"].append(b["name"])
    interests = [str(x) for x in settings.get("interests") or []]
    for code, c in sorted(by_code.items()):
        info = parse_unit(fetch(UNIT_PAGE.format(code=code), CACHE / "units" / f"{code}.html", refresh)) \
            if c["sessions"] else {}
        c["status"], c["why"] = status(c, info, done) if c["sessions"] else ("check", "not offered")
        c["outline"] = info.get("outline", "")
        c["hits"] = interest_hits(c["name"], interests)
    return list(by_code.values())


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--refresh", action="store_true", help="read the degree and unit pages again")
    ap.add_argument("--unit", nargs="*", help=argparse.SUPPRESS)          # (the panel's tool call passes one)
    a = ap.parse_args(argv)
    path = CONFIG / "degree.yaml"
    if not path.exists():
        print(f"  FAIL no {path.name} in your config folder: copy config.example/degree.yaml there and set your "
              "degree's planner page")
        return 1
    settings = load_yaml(path) or {}
    settings.setdefault("plan_year", date.today().year + 1)
    degree = parse_degree(fetch(settings["degree_url"], CACHE / "degree.html", a.refresh))
    done = units_done(settings)
    cands = candidates(degree, done, settings, a.refresh)
    year_codes = [c for s in ("S1", "S2") for c in degree["planner"].get((int(settings.get("degree_year", 0)), s), [])]
    fixed = [c for c in dict.fromkeys(year_codes) if c not in done]
    dst = VAULT / "00_dashboard" / "subject_planner.md"
    dst.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(dst, render(degree, cands, fixed, done, settings))
    ok = sum(c["status"] == "eligible" for c in cands)
    print(f"  ok subject planner: {ok} unit(s) you can take, {len(cands) - ok} with a condition -> {dst.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
