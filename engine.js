/* Open Benchmark Lookup v0.1 - rules engine.
 *
 * evaluate(request, dataset) -> payload. Pure function: no network, no storage, no model.
 * The same code runs in the page and in check_engine.js (Node).
 *
 * request = {
 *   source: "<assessment_id>" | "other" | "none",   where the score comes from
 *   target: "<assessment_id>",                       the benchmark to read it against
 *   scale_form: 1 | 2,                               for a state raw-score table
 *   raw_score: <integer>,
 *   other: { name, points_earned, points_possible }  for source "other"
 * }
 *
 * Order of rules:
 *   1. Licensing: a benchmark whose source is not eligible for public display returns
 *      a link-out card. No row of that source is in the dataset.
 *   2. No score: return the benchmark's reference figures.
 *   3. Same test: look the raw score up in that test's own table.
 *   4. Different test: allowed only if the pair is on the dataset's allow-list of
 *      cited linking studies. Otherwise refuse.
 */
function evaluate(request, dataset) {
  var target = findAssessment(dataset, request.target);
  if (!target) {
    return invalid("UNKNOWN_BENCHMARK", "No benchmark has the id '" + request.target + "'.", request);
  }
  var reuse = target.record.reuse_constraints;

  // Rule 1 - licensing
  if (reuse.public_render_eligible === false) {
    return {
      status: "rights_gated",
      refusal_code: "PERMISSION_GATED_SOURCE",
      guardrail_rule: "NO_REDISTRIBUTION_WITHOUT_PERMISSION",
      input: { assessment_id: target.assessment_id },
      reason: reuse.note,
      rows_shipped: target.rows.length,
      allowed_alternative: "Open the official table at the source.",
      link_out: target.record.source.url,
      record: target.record,
      provenance: provenance(target)
    };
  }

  // Rule 2 - no score: reference figures only
  if (request.source === "none") {
    return referencePayload(target);
  }

  // Rule 3 - the score comes from the benchmark's own test
  if (request.source === target.assessment_id) {
    if (!target.accepts_individual_scores) {
      return {
        status: "refused",
        refusal_code: "NO_INDIVIDUAL_SCORES",
        guardrail_rule: "GROUP_RESULTS_ONLY",
        reason: target.display_name + " reports results for groups only. No student has a score on this scale.",
        required_evidence: "None exists. The test design gives no individual scores.",
        allowed_alternative: "Read the reference figures for this benchmark.",
        record: target.record,
        provenance: provenance(target)
      };
    }
    return lookup(target, request);
  }

  // Rule 4 - a different test: allow-list only
  var sourceAssessment = findAssessment(dataset, request.source);
  var sourceId = sourceAssessment ? sourceAssessment.assessment_id : "unlisted-assessment";
  var link = (dataset.links || []).filter(function (l) {
    return l.source_assessment_id === sourceId && l.target_assessment_id === target.assessment_id;
  })[0];
  if (link) {
    // Version 0.1 lists no linking study, so this branch does not run.
    return { status: "linked", link: link, record: target.record, provenance: provenance(target) };
  }
  return refuseUnlinked(request, sourceAssessment, target, dataset);
}

function findAssessment(dataset, id) {
  return dataset.assessments.filter(function (a) { return a.assessment_id === id; })[0] || null;
}

function provenance(a) {
  var s = a.record.source, r = a.record.reuse_constraints;
  return {
    source_agency: s.agency,
    source_url: s.url,
    source_file_sha256: s.file_sha256 || null,
    retrieved: s.retrieved || null,
    reuse_status: r.reuse_status,
    public_render_eligible: r.public_render_eligible
  };
}

function invalid(code, message, request) {
  return { status: "invalid_input", error_code: code, message: message, input: request };
}

function lookup(target, request) {
  var form = Number(request.scale_form);
  var formInfo = (target.forms || []).filter(function (f) { return f.scale_form === form; })[0];
  if (!formInfo) {
    return invalid("UNKNOWN_SCALE_FORM", "Scale form must be 1 or 2.", request);
  }
  var text = String(request.raw_score === undefined || request.raw_score === null ? "" : request.raw_score).trim();
  if (!/^\d+$/.test(text)) {
    return invalid("RAW_SCORE_NOT_A_WHOLE_NUMBER",
      "Enter the raw score as a whole number of points, from " + formInfo.raw_min + " to " + formInfo.raw_max + ".", request);
  }
  var raw = Number(text);
  if (raw < formInfo.raw_min || raw > formInfo.raw_max) {
    return invalid("RAW_SCORE_OUT_OF_RANGE",
      "This test has raw scores from " + formInfo.raw_min + " to " + formInfo.raw_max + ". " + raw + " is outside that range.", request);
  }
  var row = target.rows.filter(function (r) { return r.scale_form === form && r.raw_score === raw; })[0];
  var level = target.level_set.filter(function (l) { return l.code === row.achievement_level; })[0];
  return {
    status: "valid",
    result_type: "state_raw_score_lookup",
    input: { assessment_id: target.assessment_id, scale_form: form, raw_score: raw },
    benchmark: {
      scaled_score: row.scaled_score,
      achievement_level: level.label,
      achievement_level_code: level.code,
      scale: target.scale,
      level_set: target.level_set,
      comparison_scope: target.comparison_scope,
      comparison_population: target.record.comparison_population,
      percentile: null,
      percentile_note: "The source prints no percentile for this test. None is invented."
    },
    record: target.record,
    provenance: provenance(target)
  };
}

function referencePayload(target) {
  var payload = {
    status: "reference",
    result_type: target.kind === "national_reference" ? "national_reference_panel" : "state_benchmark_reference",
    input: { assessment_id: target.assessment_id },
    accepts_individual_scores: target.accepts_individual_scores,
    benchmark: {
      scale: target.scale,
      level_set: target.level_set,
      comparison_scope: target.comparison_scope,
      comparison_population: target.record.comparison_population
    },
    record: target.record,
    provenance: provenance(target)
  };
  if (target.reference) {
    payload.benchmark.reference = target.reference;
    payload.benchmark.scope_notes = target.scope_notes;
  }
  if (target.rows && target.rows.length) {
    // Lowest raw score that reaches each level, for each scale form.
    payload.benchmark.lowest_raw_score_per_level = target.forms.map(function (f) {
      var entry = { scale_form: f.scale_form, label: f.label, levels: {} };
      target.level_set.forEach(function (l) {
        var rows = target.rows.filter(function (r) { return r.scale_form === f.scale_form && r.achievement_level === l.code; });
        entry.levels[l.label] = rows.length ? Math.min.apply(null, rows.map(function (r) { return r.raw_score; })) : null;
      });
      return entry;
    });
  }
  return payload;
}

function refuseUnlinked(request, sourceAssessment, target, dataset) {
  var other = request.other || {};
  var sourceName = sourceAssessment ? sourceAssessment.display_name : (String(other.name || "").trim() || "Unnamed classroom assessment");
  var earned = Number(other.points_earned), possible = Number(other.points_possible);
  var hasPoints = !sourceAssessment && isFinite(earned) && isFinite(possible) && possible > 0 && earned >= 0 && earned <= possible
    && String(other.points_earned).trim() !== "" && String(other.points_possible).trim() !== "";
  var scoreText = hasPoints ? earned + " of " + possible + " points, " + Math.round(earned / possible * 100) + "%" : null;

  var reason = "'" + sourceName + "' has no documented link to '" + target.display_name + "'. "
    + "No linking study for this pair is on the allow-list (" + (dataset.links || []).length + " studies listed). "
    + "A raw score or a percentage from one test does not carry over to another test's scale.";
  if (!target.accepts_individual_scores) {
    reason += " Also, " + target.record.assessment + " reports no score for an individual student.";
  }

  var alternative;
  if (sourceAssessment) {
    alternative = "Read the score against its own test: choose '" + sourceAssessment.display_name + "' as the benchmark.";
  } else if (scoreText) {
    alternative = "Report the result as it is (" + scoreText + ") with no state or national benchmark claim.";
  } else {
    alternative = "Report the result as points earned out of points possible, with no state or national benchmark claim.";
  }

  return {
    status: "refused",
    refusal_code: "UNLINKED_ASSESSMENT",
    guardrail_rule: dataset.refusal_rule.guardrail_rule,
    input: {
      source_assessment: sourceAssessment ? sourceAssessment.assessment_id : sourceName,
      source_score: sourceAssessment ? null : (scoreText || null),
      target_assessment_id: target.assessment_id
    },
    reason: reason,
    required_evidence: "A cited linking or equating study for this pair of tests: shared calibrated items, or one group of students who took both tests.",
    allowed_alternative: alternative,
    target_provenance: provenance(target)
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { evaluate: evaluate };
}
