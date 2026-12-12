#!/usr/bin/env python3
"""Open Benchmark Lookup v0.1 - export script.

Reads the two source files in sources/ and writes:
  data/benchmarks.json                       the dataset (machine-readable)
  data/ma_mcas_g4_math_spring_2025.csv       the Massachusetts table
  data/naep_2024_g4_math_national.csv        the NAEP national reference figures
  index.html                                 the self-contained page (dataset + engine inlined)

Standard library only. No network access.

  python3 build.py            build (the page shows a DRAFT banner if a reuse check is open)
  python3 build.py --release  refuses to build unless every record that ships rows or figures
                              has public_render_eligible == true

public_render_eligible is a recorded decision, not a legal finding. reuse_status and the note
say what the source's terms are, including any gap (see the Massachusetts record).

Rule enforced here, not by hand: a record with public_render_eligible == false ships 0 rows.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "sources"
OUT = ROOT / "data"
RETRIEVED = "2026-12-12"

MA_XLSX = SRC / "ma_mcas_spring_2025_conversion.xlsx"
MA_SHEET = "spr.2025 gr. 3-8 ELA, math, STE"
MA_URL = "https://www.doe.mass.edu/mcas/2025/results/spring-conversion.xlsx"
MA_INDEX_URL = "https://www.doe.mass.edu/mcas/results.html?yr=2025"

NAEP_JSON = SRC / "naep_2024_g4_math_national.json"
NAEP_API_URL = (
    "https://www.nationsreportcard.gov/Dataservice/GetAdhocData.aspx?type=data"
    "&subject=mathematics&grade=4&subscale=MRPCM&variable=TOTAL&jurisdiction=NT,NP"
    "&stattype=MN:MN,PC:P1,PC:P2,PC:P5,PC:P7,PC:P9,ALC:BB,ALC:AB,ALC:AP,ALC:AD&Year=2024"
)

TX_URL = ("https://tea.texas.gov/data-reports/student-assessment-results/"
          "raw-score-conversion-tables/2025-staar-4-math-rsss.pdf")

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# -- minimal .xlsx reader (an .xlsx file is a zip of XML) ---------------------

def read_xlsx(path: Path) -> dict[str, list[dict[str, str | None]]]:
    z = zipfile.ZipFile(path)
    shared: list[str] = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target")
            for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    sheets: dict[str, list[dict[str, str | None]]] = {}
    for s in wb.find("m:sheets", NS):
        target = rels[s.get("{%s}id" % NS["r"])].lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        rows = []
        for row in ET.fromstring(z.read(target)).iter("{%s}row" % NS["m"]):
            cells: dict[str, str | None] = {}
            for c in row.findall("m:c", NS):
                col = re.match(r"[A-Z]+", c.get("r")).group(0)
                v = c.find("m:v", NS)
                kind = c.get("t")
                if kind == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
                elif v is None:
                    val = None
                elif kind == "s":
                    val = shared[int(v.text)]
                else:
                    val = v.text
                cells[col] = val
            rows.append(cells)
        sheets[s.get("name")] = rows
    return sheets


# -- Massachusetts ------------------------------------------------------------

def ma_record() -> dict:
    sheets = read_xlsx(MA_XLSX)
    rows = []
    for c in sheets[MA_SHEET]:
        if c.get("A") == "04" and c.get("B") == "Math":
            rows.append({"scale_form": int(c["C"]), "raw_score": int(c["D"]),
                         "scaled_score": int(c["E"]), "achievement_level": c["F"]})
    rows.sort(key=lambda r: (r["scale_form"], r["raw_score"]))

    level_set = []
    for c in sheets["Achievement Levels"]:
        m = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", c.get("A") or "")
        if m and c.get("B") and c.get("C"):
            level_set.append({"code": c["C"], "label": c["B"],
                              "scaled_min": int(m.group(1)), "scaled_max": int(m.group(2))})

    forms = []
    for form, label in ((1, "standard form"), (2, "special form")):
        raws = [r["raw_score"] for r in rows if r["scale_form"] == form]
        forms.append({"scale_form": form, "label": label,
                      "raw_min": min(raws), "raw_max": max(raws), "row_count": len(raws)})

    return {
        "assessment_id": "ma-mcas-math-g4-2025-spring",
        "kind": "state_raw_score_table",
        "display_name": "Massachusetts MCAS - Grade 4 Mathematics - Spring 2025",
        "accepts_individual_scores": True,
        "record": {
            "assessment": "Massachusetts Comprehensive Assessment System (MCAS) Mathematics",
            "grade": "4",
            "administration": "Spring 2025",
            "version": ("Two scale forms, as the source labels them: 1 = standard form, "
                        "2 = special form. The source file does not define 'special form'."),
            "comparison_population": (
                "None. The level compares a score with the Massachusetts grade 4 expectations, "
                "not with other students. The source prints no percentile."),
            "geography": "Massachusetts",
            "source": {
                "agency": "Massachusetts Department of Elementary and Secondary Education (DESE)",
                "title": ("Raw-to-Scaled Score Conversion Tables: Spring 2025 English Language "
                          "Arts, Mathematics, Science and Technology/Engineering, and Civics Tests"),
                "url": MA_URL,
                "listed_on": MA_INDEX_URL,
                "worksheet": MA_SHEET,
                "file_sha256": sha256(MA_XLSX),
                "retrieved": RETRIEVED,
            },
            "reuse_constraints": {
                "reuse_status": "linked_policy_ambiguous",
                "public_render_eligible": True,
                "note": (
                    "DESE's policy page links to the 2006 Mass.gov EOHHS policy permitting free, "
                    "unaltered redistribution. Two ambiguities remain: the policy text names "
                    "EOHHS rather than DESE, and 'unaltered' is undefined for reformatted numeric "
                    "extracts. Values are reproduced unchanged from the official workbook."),
                "eligibility_basis": (
                    "Owner decision (Kate, 2026-12-12): ship with the policy gap flagged. "
                    "No statement found restricts reuse of this file. This is not an open-data "
                    "license. The data is free of charge and credits DESE."),
                "policy_url": "https://www.mass.gov/policy-statement/permissions-to-reproduce-content-or-images",
            },
        },
        "scale": {"name": "MCAS scaled score", "min": 440, "max": 560},
        "level_set": level_set,
        "comparison_scope": "state",
        "percentile_published": False,
        "forms": forms,
        "verification": (
            "Two independent extractions of the 110 rows agree (see check.py). Each row's level "
            "matches the scaled-score range printed on the workbook's Achievement Levels sheet."),
        "rows": rows,
    }


# -- NAEP ---------------------------------------------------------------------

def naep_record() -> dict:
    raw = json.loads(NAEP_JSON.read_text())
    by = {(r["jurisdiction"], r["stattype"]): r["value"] for r in raw["result"]
          if r["year"] == 2024 and r["errorFlag"] in (0, None)}

    def v(stat):
        value = by[("NT", stat)]
        return {"value": round(value, 2), "rounded": int(round(value))}

    return {
        "assessment_id": "naep-math-g4-2024-national",
        "kind": "national_reference",
        "display_name": "NAEP - Grade 4 Mathematics - 2024 - National",
        "accepts_individual_scores": False,
        "record": {
            "assessment": "National Assessment of Educational Progress (NAEP) Mathematics",
            "grade": "4",
            "administration": "2024",
            "version": "Composite mathematics scale (NAEP data service subscale code MRPCM)",
            "comparison_population": (
                "A national sample of grade 4 students tested in 2024 (NAEP jurisdiction "
                "'National', code NT). NAEP tests a sample and reports results for groups only."),
            "geography": "United States",
            "source": {
                "agency": "National Center for Education Statistics (NCES)",
                "title": "NAEP Data Service, 2024 grade 4 mathematics, national results",
                "url": NAEP_API_URL,
                "file_sha256": sha256(NAEP_JSON),
                "retrieved": RETRIEVED,
                "cut_scores_source": "https://nces.ed.gov/nationsreportcard/about/achieve.aspx",
            },
            "reuse_constraints": {
                "reuse_status": "us_federal_statistical_data",
                "public_render_eligible": True,
                "note": ("Data published by a U.S. federal statistical agency. NCES publications "
                         "state that their content is in the public domain unless noted. "
                         "Credit NCES as the source."),
            },
        },
        "scale": {"name": "NAEP mathematics scale (grade 4)", "min": 0, "max": 500},
        "level_set": [
            {"code": "BB", "label": "Below NAEP Basic", "scaled_min": 0, "scaled_max": 213},
            {"code": "B", "label": "NAEP Basic", "scaled_min": 214, "scaled_max": 248},
            {"code": "P", "label": "NAEP Proficient", "scaled_min": 249, "scaled_max": 281},
            {"code": "A", "label": "NAEP Advanced", "scaled_min": 282, "scaled_max": 500},
        ],
        "comparison_scope": "national",
        "reference": {
            "average_scale_score": v("MN:MN"),
            "cut_scores": {"NAEP Basic": 214, "NAEP Proficient": 249, "NAEP Advanced": 282},
            "percentile_scores": {
                "10th": v("PC:P1"), "25th": v("PC:P2"), "50th": v("PC:P5"),
                "75th": v("PC:P7"), "90th": v("PC:P9"),
            },
            "percent_of_students": {
                "below NAEP Basic": v("ALC:BB"),
                "at or above NAEP Basic": v("ALC:AB"),
                "at or above NAEP Proficient": v("ALC:AP"),
                "at NAEP Advanced": v("ALC:AD"),
            },
        },
        "scope_notes": [
            "NAEP reports no score for an individual student, school or classroom.",
            "NAEP Proficient is NAEP's own standard. NCES states that it is not the same as "
            "meeting a state's grade-level expectations.",
            "These figures describe the national sample in 2024 only.",
        ],
        "verification": (
            "Average, percentiles and percentages come from the saved NAEP Data Service response. "
            "The rounded average (237) and the percentages at or above Basic (76) and Proficient "
            "(39) match the published 2024 report card. Cut scores 214, 249 and 282 were confirmed "
            "by a search of NCES and NAGB pages on 2026-12-12; they are not in the saved response."),
        "rows": [],
    }


# -- Texas (rights-gated: metadata and a link only) ---------------------------

def tx_record() -> dict:
    return {
        "assessment_id": "tx-staar-math-g4-2025-spring",
        "kind": "rights_gated",
        "display_name": "Texas STAAR - Grade 4 Mathematics - Spring 2025",
        "accepts_individual_scores": True,
        "record": {
            "assessment": "State of Texas Assessments of Academic Readiness (STAAR) Mathematics",
            "grade": "4",
            "administration": "Spring 2025",
            "version": "English and Spanish forms, as the source labels the table",
            "comparison_population": (
                "Not shipped. The official table prints a percentile for each raw score."),
            "geography": "Texas",
            "source": {
                "agency": "Texas Education Agency (TEA)",
                "title": "STAAR Raw Score Conversion Table, Grade 4 Mathematics, Spring 2025",
                "url": TX_URL,
                "retrieved": None,
            },
            "reuse_constraints": {
                "reuse_status": "permission_gated",
                "public_render_eligible": False,
                "note": (
                    "TEA's site policy (read 2026-07-11) says all content on the site is "
                    "copyrighted by TEA. Parties other than Texas schools and Texas residents "
                    "must 'get written approval from TEA to copy materials'. This dataset "
                    "therefore ships 0 rows of the table and links to the official file."),
                "policy_url": "https://tea.texas.gov/about-tea/welcome-and-overview/site-policies",
            },
        },
        "comparison_scope": "state",
        "rows": [],
    }


# -- assemble -----------------------------------------------------------------

def build_dataset() -> dict:
    assessments = [ma_record(), naep_record(), tx_record()]

    # Licensing rule, enforced in code: a record that is not eligible ships no rows.
    for a in assessments:
        if a["record"]["reuse_constraints"]["public_render_eligible"] is False:
            a["rows"] = []
            a.pop("reference", None)

    blockers = [
        f"{a['assessment_id']}: reuse status is "
        f"'{a['record']['reuse_constraints']['reuse_status']}'"
        for a in assessments
        if (a.get("rows") or a.get("reference"))
        and a["record"]["reuse_constraints"]["public_render_eligible"] is not True
    ]
    return {
        "dataset": {
            "name": "Open Benchmark Lookup",
            "version": "0.1",
            "built": RETRIEVED,
            "release_status": "draft_not_for_publication" if blockers else "release_ready",
            "release_blockers": blockers,
            "contains_student_records": False,
        },
        "assessments": assessments,
        # Allow-list of documented linking studies. A score moves from one test's scale
        # to another's only if a pair is listed here with its cited study.
        "links": [],
        "refusal_rule": {
            "guardrail_rule": "NO_UNLINKED_RAW_MAPPING",
            "text": ("A comparison between two different tests is allowed only when a cited "
                     "linking study for that pair is on the allow-list. Version 0.1 lists "
                     "0 studies, so every cross-test comparison is refused."),
        },
    }


def write_outputs(ds: dict) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / "benchmarks.json").write_text(json.dumps(ds, indent=2) + "\n")

    ma = ds["assessments"][0]
    names = {lv["code"]: lv["label"] for lv in ma["level_set"]}
    with (OUT / "ma_mcas_g4_math_spring_2025.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["assessment_id", "assessment", "grade", "administration", "geography",
                    "scale_form", "raw_score", "scaled_score", "achievement_level_code",
                    "achievement_level", "source_url", "source_file_sha256", "reuse_status"])
        rec = ma["record"]
        for r in ma["rows"]:
            w.writerow([ma["assessment_id"], rec["assessment"], rec["grade"],
                        rec["administration"], rec["geography"], r["scale_form"],
                        r["raw_score"], r["scaled_score"], r["achievement_level"],
                        names[r["achievement_level"]], rec["source"]["url"],
                        rec["source"]["file_sha256"],
                        rec["reuse_constraints"]["reuse_status"]])

    naep = ds["assessments"][1]
    with (OUT / "naep_2024_g4_math_national.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["assessment_id", "measure", "label", "value", "rounded"])
        ref = naep["reference"]
        w.writerow([naep["assessment_id"], "average_scale_score", "national average",
                    ref["average_scale_score"]["value"], ref["average_scale_score"]["rounded"]])
        for label, cut in ref["cut_scores"].items():
            w.writerow([naep["assessment_id"], "cut_score", label, cut, cut])
        for label, val in ref["percentile_scores"].items():
            w.writerow([naep["assessment_id"], "percentile_score", label,
                        val["value"], val["rounded"]])
        for label, val in ref["percent_of_students"].items():
            w.writerow([naep["assessment_id"], "percent_of_students", label,
                        val["value"], val["rounded"]])

    template = (ROOT / "page.template.html").read_text()
    engine = (ROOT / "engine.js").read_text()
    payload = json.dumps(ds, separators=(",", ":")).replace("</", "<\\/")
    csv_files = json.dumps({
        "ma": (OUT / "ma_mcas_g4_math_spring_2025.csv").read_text(),
        "naep": (OUT / "naep_2024_g4_math_national.csv").read_text(),
    }).replace("</", "<\\/")
    html = template
    for marker, value in (("/*__ENGINE__*/", engine), ("/*__DATASET__*/", payload),
                          ("/*__CSV__*/", csv_files)):
        if html.count(marker) != 1:
            sys.exit(f"template must contain {marker} exactly once")
        html = html.replace(marker, value)
    (ROOT / "index.html").write_text(html)


def main() -> None:
    release = "--release" in sys.argv[1:]
    ds = build_dataset()
    blockers = ds["dataset"]["release_blockers"]
    if release and blockers:
        sys.exit("RELEASE REFUSED. Open reuse checks:\n  - " + "\n  - ".join(blockers))
    write_outputs(ds)
    ma, naep, tx = ds["assessments"]
    print(f"built: {len(ma['rows'])} Massachusetts rows, "
          f"{len(naep['reference']['percentile_scores'])} NAEP percentiles, "
          f"{len(tx['rows'])} Texas rows")
    print(f"release status: {ds['dataset']['release_status']}")
    for b in blockers:
        print(f"  open reuse check: {b}")


if __name__ == "__main__":
    main()
