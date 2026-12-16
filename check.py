#!/usr/bin/env python3
"""Open Benchmark Lookup v0.1 - check script.

  python3 build.py && python3 check.py        checks a draft build
  python3 check.py --release                  also fails if any reuse check is open

Checks the built files against the sources, against a second independent extraction,
and against values recorded from a second official document. Exits 1 on any failure.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FAILED = 0
COUNT = 0  # checks run by this script; the Node engine checks are counted from their output

# Pinned on 2026-12-12 when the workbook was downloaded from doe.mass.edu.
MA_SHA256 = "9bc68286e12e48709056260fd2efcfed0bdd882eb7a29c7fd99aab18df9ac606"
# Independent values: the Massachusetts grade 4 level ranges as recorded from a second
# official document (Next-Generation MCAS, 2024 MCAS technical report).
MA_LEVELS_EXPECTED = [("Not Meeting Expectations", 440, 469),
                      ("Partially Meeting Expectations", 470, 499),
                      ("Meeting Expectations", 500, 529),
                      ("Exceeding Expectations", 530, 560)]
# SHA-256 of each Texas grade 4 cut score. None of the 3 values may appear in shipped files.
# Hashes are stored, not the values, so this repository holds no Texas score data.
TX_CUT_HASHES = {
    "3e6ce2279a7dc8bb898363593479217081596b07dafc8947fe7ca11ad723ce56",
    "6ed255bcd55046343338a717f96b055b531cf7afd739e03c7f26f57ba3d51218",
    "9e2d999a438d4dc3a1ccdafa1a02c99cbf3716717dcd7b5c75376c194444fba2",
}


def check(name: str, ok: bool, detail: str = "") -> None:
    global FAILED, COUNT
    COUNT += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or not detail else f"  -> {detail}"))
    if not ok:
        FAILED += 1


def main() -> None:
    release = "--release" in sys.argv[1:]
    ds = json.loads((ROOT / "data" / "benchmarks.json").read_text())
    ma, naep, tx = ds["assessments"]
    html = (ROOT / "index.html").read_text()

    print("-- Massachusetts table")
    src = ROOT / "sources" / "ma_mcas_spring_2025_conversion.xlsx"
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    check("source workbook matches the pinned SHA-256", digest == MA_SHA256, digest)
    check("dataset records the same SHA-256", ma["record"]["source"]["file_sha256"] == MA_SHA256)

    rows = ma["rows"]
    a = [(r["scale_form"], r["raw_score"], r["scaled_score"], r["achievement_level"]) for r in rows]
    with (ROOT / "checks" / "extraction_b_ma_g4_math.csv").open() as f:
        b = [(int(r["scale_form"]), int(r["raw_score"]), int(r["scaled_score"]),
              r["achievement_level"]) for r in csv.DictReader(f)]
    check("extraction A equals independent extraction B (110 rows)",
          a == b and len(a) == 110, f"A={len(a)} rows, B={len(b)} rows")

    for form in (1, 2):
        fr = [r for r in rows if r["scale_form"] == form]
        check(f"form {form}: 55 rows, raw scores 0 to 54 with no gap",
              [r["raw_score"] for r in fr] == list(range(55)))
        scaled = [r["scaled_score"] for r in fr]
        check(f"form {form}: scaled scores rise with raw score and stay in 440 to 560",
              scaled == sorted(scaled) and min(scaled) == 440 and max(scaled) == 560)

    levels = [(lv["label"], lv["scaled_min"], lv["scaled_max"]) for lv in ma["level_set"]]
    check("level names and ranges equal the second official document",
          levels == MA_LEVELS_EXPECTED, str(levels))
    by_code = {lv["code"]: lv for lv in ma["level_set"]}
    bad = [r for r in rows
           if not by_code[r["achievement_level"]]["scaled_min"] <= r["scaled_score"]
           <= by_code[r["achievement_level"]]["scaled_max"]]
    check("every row's level matches its scaled-score range", not bad, str(bad[:3]))
    record_fields = ["assessment", "grade", "administration", "version",
                     "comparison_population", "geography", "source", "reuse_constraints"]
    for rec in ds["assessments"]:
        check(f"{rec['assessment_id']}: all 8 record fields present",
              all(rec["record"].get(k) for k in record_fields))
    check("administration is pinned to Spring 2025", ma["record"]["administration"] == "Spring 2025")
    ma_reuse = ma["record"]["reuse_constraints"]
    check("Massachusetts reuse gap is flagged: status is linked_policy_ambiguous and the note "
          "names both gaps (EOHHS, 'unaltered')",
          ma_reuse["reuse_status"] == "linked_policy_ambiguous"
          and "EOHHS rather than DESE" in ma_reuse["note"] and "'unaltered' is undefined" in ma_reuse["note"])
    check("the page never shows the ambiguous policy as a clean permission",
          'if (status === "linked_policy_ambiguous") return "Shown with a flagged policy gap";' in html)

    with (ROOT / "data" / "ma_mcas_g4_math_spring_2025.csv").open() as f:
        csv_rows = list(csv.DictReader(f))
    check("CSV download holds the same 110 rows",
          [(int(r["scale_form"]), int(r["raw_score"]), int(r["scaled_score"]),
            r["achievement_level_code"]) for r in csv_rows] == a)

    print("-- NAEP 2024 national reference")
    raw = json.loads((ROOT / "sources" / "naep_2024_g4_math_national.json").read_text())
    nt = {r["stattype"]: r["value"] for r in raw["result"]
          if r["jurisdiction"] == "NT" and r["year"] == 2024}
    ref = naep["reference"]
    check("average equals the saved NAEP response and rounds to 237",
          ref["average_scale_score"]["value"] == round(nt["MN:MN"], 2)
          and ref["average_scale_score"]["rounded"] == 237)
    pct = {"10th": "PC:P1", "25th": "PC:P2", "50th": "PC:P5", "75th": "PC:P7", "90th": "PC:P9"}
    check("5 percentile scores equal the saved NAEP response",
          all(ref["percentile_scores"][k]["value"] == round(nt[s], 2) for k, s in pct.items()))
    check("percentile scores are 191 / 215 / 240 / 262 / 280",
          [ref["percentile_scores"][k]["rounded"] for k in pct] == [191, 215, 240, 262, 280])
    check("cut scores are 214 / 249 / 282",
          list(ref["cut_scores"].values()) == [214, 249, 282])
    check("published 2024 figures match: 76% at or above Basic, 39% at or above Proficient",
          ref["percent_of_students"]["at or above NAEP Basic"]["rounded"] == 76
          and ref["percent_of_students"]["at or above NAEP Proficient"]["rounded"] == 39)
    check("NAEP record accepts no individual score and ships no rows",
          naep["accepts_individual_scores"] is False and naep["rows"] == [])

    print("-- Texas (rights-gated)")
    check("Texas record: public_render_eligible is false and 0 rows",
          tx["record"]["reuse_constraints"]["public_render_eligible"] is False and tx["rows"] == [])
    shipped = {"index.html": html}
    for p in sorted((ROOT / "data").iterdir()):
        shipped[f"data/{p.name}"] = p.read_text()
    hits = [name for name, text in shipped.items()
            if any(hashlib.sha256(n.encode()).hexdigest() in TX_CUT_HASHES
                   for n in set(re.findall(r"\b\d{4}\b", text)))]
    check("0 Texas cut scores in the page or the downloads", not hits, str(hits))
    check("0 Texas standards text (TEKS) in the page or the downloads",
          not any("TEKS" in t for t in shipped.values()))

    print("-- Page")
    m = re.search(r'<script type="application/json" id="dataset">(.*?)</script>', html, re.S)
    check("dataset inside index.html equals data/benchmarks.json",
          bool(m) and json.loads(m.group(1)) == ds)
    loads = re.findall(r"<script[^>]+src=|<link\b(?! rel=\"icon\" href=\"data:,\">)|<img\b|<iframe\b|fetch\(|XMLHttpRequest|"
                       r"@import|url\(|sendBeacon|WebSocket|localStorage|sessionStorage|"
                       r"document\.cookie", html)
    check("page loads nothing from the network and stores nothing", not loads, str(loads))
    check("no build marker left in index.html", "/*__" not in html)

    print("-- Methods section")
    n = len(rows)
    stated = re.search(r'<span id="agree-count">(\d+) of (\d+)</span>', html)
    check("methods section states the real row count for the two extractions",
          bool(stated) and stated.groups() == (str(n), str(n)), str(stated and stated.groups()))
    check("METHODS.md exists and the page links to it",
          (ROOT / "METHODS.md").is_file() and "/blob/main/METHODS.md" in html)

    print("-- AI use")
    # The methods text says the build has no AI in it and opens no network connection.
    # build.py may import these 8 standard-library modules and nothing else.
    allowed = {"csv", "hashlib", "json", "re", "sys", "zipfile", "xml", "pathlib"}
    tree = ast.parse((ROOT / "build.py").read_text())
    used = set()
    for node_ in ast.walk(tree):
        if isinstance(node_, ast.Import):
            used |= {a.name.split(".")[0] for a in node_.names}
        elif isinstance(node_, ast.ImportFrom):
            used.add((node_.module or "").split(".")[0])
    extra = sorted(used - allowed - {"__future__"})
    check("build.py imports only its 8 standard-library modules (no AI or network library)",
          not extra, str(extra))
    anchor = "how-ai-was-used-and-what-limited-it"
    heading = "## How AI was used, and what limited it\n"
    check("the page's AI section links to a heading that exists in METHODS.md",
          f"METHODS.md#{anchor}" in html and 'id="ai-use"' in html
          and heading in (ROOT / "METHODS.md").read_text())

    print("-- Rules engine (Node)")
    node = subprocess.run(["node", str(ROOT / "check_engine.js")], capture_output=True, text=True)
    print(node.stdout.rstrip())
    check("engine checks pass", node.returncode == 0, node.stderr.strip()[:300])

    print("-- Release gate")
    blockers = ds["dataset"]["release_blockers"]
    if release:
        check("no open reuse check (release)", not blockers, "; ".join(blockers))
    else:
        print(f"INFO  release status: {ds['dataset']['release_status']}"
              + (f" ({'; '.join(blockers)})" if blockers else ""))

    # The page, the README and METHODS.md state how many checks a release run makes.
    # Total = this script's checks + the Node engine checks + this check itself.
    # A plain run skips 1 check (the release gate), so it is added back.
    engine_count = len(re.findall(r"^(?:PASS|FAIL)", node.stdout, re.M))
    total = COUNT + engine_count + 1 + (0 if release else 1)
    on_page = re.search(r'<span id="check-count">(\d+)</span>', html)
    in_readme = re.search(r"runs (\d+) checks", (ROOT / "README.md").read_text())
    in_methods = re.search(r"runs (\d+) checks", (ROOT / "METHODS.md").read_text())
    said = [m.group(1) if m else None for m in (on_page, in_readme, in_methods)]
    check(f"page, README and METHODS.md state the real number of checks ({total})",
          said == [str(total)] * 3, str(said))

    print()
    print(f"{FAILED} check(s) FAILED" if FAILED else "ALL CHECKS PASSED")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
