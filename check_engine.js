/* Open Benchmark Lookup v0.1 - engine checks. Run by check.py:  node check_engine.js
 * Loads the built dataset and the same engine.js the page uses. Exits 1 on any failure. */
const fs = require("fs");
const path = require("path");
const { evaluate } = require("./engine.js");
const DATA = JSON.parse(fs.readFileSync(path.join(__dirname, "data", "benchmarks.json"), "utf8"));

const MA = "ma-mcas-math-g4-2025-spring";
const NAEP = "naep-math-g4-2024-national";
const TX = "tx-staar-math-g4-2025-spring";
let failed = 0;
function check(name, ok, detail) {
  console.log((ok ? "PASS  " : "FAIL  ") + name + (ok || !detail ? "" : "  -> " + detail));
  if (!ok) failed += 1;
}
const quiz = { name: "4th-grade fractions quiz", points_earned: "18", points_possible: "25" };

// Flow 1: valid state raw-score lookup
let p = evaluate({ source: MA, target: MA, scale_form: 1, raw_score: "34" }, DATA);
check("MA form 1 raw 34 -> valid, 501, Meeting Expectations",
  p.status === "valid" && p.benchmark.scaled_score === 501 && p.benchmark.achievement_level === "Meeting Expectations", JSON.stringify(p.benchmark));
check("MA lookup carries all 8 record fields",
  ["assessment", "grade", "administration", "version", "comparison_population", "geography", "source", "reuse_constraints"].every(k => p.record && p.record[k]));
check("MA lookup invents no percentile", p.benchmark.percentile === null);
p = evaluate({ source: MA, target: MA, scale_form: 2, raw_score: "15" }, DATA);
check("MA form 2 raw 15 -> 469, Not Meeting (form 1 gives 470, Partially Meeting)",
  p.benchmark.scaled_score === 469 && p.benchmark.achievement_level_code === "NM");
p = evaluate({ source: MA, target: MA, scale_form: 1, raw_score: "0" }, DATA);
check("MA raw 0 -> 440", p.status === "valid" && p.benchmark.scaled_score === 440);
p = evaluate({ source: MA, target: MA, scale_form: 1, raw_score: "54" }, DATA);
check("MA raw 54 -> 560", p.status === "valid" && p.benchmark.scaled_score === 560);
for (const bad of ["55", "-1", "18.5", "", "abc"]) {
  p = evaluate({ source: MA, target: MA, scale_form: 1, raw_score: bad }, DATA);
  check("MA raw '" + bad + "' -> invalid_input", p.status === "invalid_input", p.status);
}

// Flow 2: national reference panel, no individual score
p = evaluate({ source: "none", target: NAEP }, DATA);
const ref = p.benchmark && p.benchmark.reference;
check("NAEP -> reference panel, average 237", p.status === "reference" && ref.average_scale_score.rounded === 237);
check("NAEP cut scores 214 / 249 / 282",
  ref.cut_scores["NAEP Basic"] === 214 && ref.cut_scores["NAEP Proficient"] === 249 && ref.cut_scores["NAEP Advanced"] === 282);
check("NAEP has 5 percentiles, in rising order",
  ["10th", "25th", "50th", "75th", "90th"].every(k => ref.percentile_scores[k]) &&
  [ "10th", "25th", "50th", "75th", "90th"].map(k => ref.percentile_scores[k].value).every((v, i, a) => i === 0 || v > a[i - 1]));
check("NAEP accepts no individual score", p.accepts_individual_scores === false);
p = evaluate({ source: NAEP, target: NAEP, raw_score: "249" }, DATA);
check("NAEP with an individual score -> refused NO_INDIVIDUAL_SCORES", p.status === "refused" && p.refusal_code === "NO_INDIVIDUAL_SCORES");

// Flow 3: deterministic refusal for an unlinked test
for (const target of [MA, NAEP]) {
  p = evaluate({ source: "other", target, other: quiz }, DATA);
  check("Quiz 18/25 -> " + target + " refused UNLINKED_ASSESSMENT",
    p.status === "refused" && p.refusal_code === "UNLINKED_ASSESSMENT" && p.guardrail_rule === "NO_UNLINKED_RAW_MAPPING");
  check("  refusal gives reason, evidence and alternative (72%)",
    !!p.reason && !!p.required_evidence && /18 of 25 points, 72%/.test(p.allowed_alternative), p.allowed_alternative);
  check("  refusal returns no score or level", !("benchmark" in p));
}
p = evaluate({ source: MA, target: NAEP, scale_form: 1, raw_score: "34" }, DATA);
check("MCAS score -> NAEP refused UNLINKED_ASSESSMENT", p.status === "refused" && p.refusal_code === "UNLINKED_ASSESSMENT");
p = evaluate({ source: "other", target: MA, other: { name: "", points_earned: "", points_possible: "" } }, DATA);
check("Quiz with no name and no points is still refused", p.status === "refused");
const again = JSON.stringify(evaluate({ source: "other", target: MA, other: quiz }, DATA));
check("Refusal is deterministic (same request, same payload)", again === JSON.stringify(evaluate({ source: "other", target: MA, other: quiz }, DATA)));
check("Allow-list holds 0 linking studies in v0.1", Array.isArray(DATA.links) && DATA.links.length === 0);

// Texas: rights-gated, whatever the request
for (const source of ["none", "other", MA]) {
  p = evaluate({ source, target: TX, scale_form: 1, raw_score: "24", other: quiz }, DATA);
  check("Texas with source '" + source + "' -> rights_gated, 0 rows, link out",
    p.status === "rights_gated" && p.rows_shipped === 0 && /^https:\/\/tea\.texas\.gov\//.test(p.link_out) && !("benchmark" in p));
}

console.log(failed ? failed + " engine check(s) FAILED" : "all engine checks passed");
process.exit(failed ? 1 : 0);
