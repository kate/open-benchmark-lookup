# How the data was found, checked and organized

This document records the practices used to make the Open Benchmark Lookup v0.1 dataset.
It lists only steps that were done. Each step names the file where you can see it.

**Live page:** https://kate.github.io/open-benchmark-lookup/

## Summary

| Step | What was done | Evidence |
| --- | --- | --- |
| 1. Find | 3 sources, all from official agency sites. Each one pinned to an exact file, test date and retrieval date. Reuse terms read before any row was copied. | `sources/`, the `source` and `reuse_constraints` fields of each record |
| 2. Check | 2 independent extractions that agree on 110 of 110 rows. A cross-check against a second official document. 62 automated checks on every release build. | `check.py`, `check_engine.js`, `checks/` |
| 3. Organize | The same 8 fields on every record. One script builds the dataset, the downloads and the page. A source that may not be copied ships 0 rows. | `build.py`, `data/benchmarks.json` |

## 1. Find

**Official sources only.** Each source comes from the agency that publishes it. No mirror or third-party copy was used.

| Source | Agency | Where it came from |
| --- | --- | --- |
| Massachusetts MCAS conversion workbook, Spring 2025 | Massachusetts Department of Elementary and Secondary Education (DESE) | `doe.mass.edu`, linked from the 2025 MCAS results page |
| NAEP 2024 grade 4 mathematics, national figures | National Center for Education Statistics (NCES) | The NAEP data service |
| Texas STAAR conversion table, Spring 2025 | Texas Education Agency (TEA) | `tea.texas.gov`. Linked only; not copied. |

**Each source is pinned.** A record names the exact address, the worksheet, the test date (administration) and the retrieval date. The Massachusetts workbook also has a SHA-256 hash, which is a fingerprint of the file. `check.py` fails if the file in `sources/` stops matching that hash.

**Site rules were followed.**

- The Massachusetts site's `robots.txt` asks for 15 seconds between requests. Requests waited 16 seconds.
- The policy page that states the Massachusetts reuse terms refused two automated readers (HTTP 403). No workaround was used. A person read the page in a browser.

**Reuse terms were read before any row was copied.** The result is in each record's `reuse_constraints` field:

- Texas requires written approval to copy. The dataset ships 0 Texas rows and a link to the official file.
- The Massachusetts terms are ambiguous in 2 ways. Both are stated in the record and on the page. See "What the process caught".
- NAEP figures are U.S. federal statistical data.

## 2. Check

**Two independent extractions.** The Massachusetts table was read from the workbook twice.

- Extraction A: `build.py` reads the workbook's XML directly.
- Extraction B: a separate AI-assisted pass in its own session, saved as `checks/extraction_b_ma_g4_math.csv`.
- `check.py` compares them row by row. 110 of 110 rows agree.

**A second official document.** The 4 level names and their score ranges (440 to 469, 470 to 499, 500 to 529, 530 to 560) match the values recorded from the 2024 MCAS technical report.

**Structure tests.** For each of the 2 test forms:

- raw scores run from 0 to 54 with no gap;
- the scaled score never falls as the raw score rises;
- every scaled score is inside 440 to 560;
- every row's level matches the range its scaled score is in.

**NAEP figures.** The average and the 5 percentiles equal the saved data service response in `sources/`. The percentages at or above Basic and Proficient equal the published 76% and 39%.

**Rules engine tests.** `check_engine.js` runs the same `engine.js` file the page runs. It tests the valid lookup, the reference figures, the refusal, the Texas link-only result and the input errors.

**Restricted content tests.** `check.py` confirms that 0 Texas rows and 0 Texas cut scores are in the page or the downloads. The script stores hashes of the 3 Texas values, not the values.

**A test of the test.** On 2026-12-12 a Texas cut score was planted in a download file. `check.py` failed, as designed. The file was then restored.

**Release gate.** `build.py --release` stops if any shipped source has an open reuse question. `check.py --release` runs 62 checks and exits with an error if any one fails.

**After publishing.** The live site was tested, not only the local build:

- the served page equals the built file, byte for byte;
- the page opens with no login;
- each of the 3 downloads equals its file in this repository, by hash;
- the page makes 0 network requests after it loads.

## 3. Organize

**The same 8 fields on every record:** `assessment`, `grade`, `administration`, `version`, `comparison_population`, `geography`, `source` and `reuse_constraints`.

**Each record says who a score is compared with.** Where a source prints no percentile, the result says `percentile: null`. No percentile is estimated.

**A comparison between two tests needs evidence.** The dataset has an allow-list of cited linking studies (`links`). v0.1 lists 0, so every cross-test comparison is refused with a stated reason.

**A source that may not be copied ships 0 rows.** `build.py` removes the rows of any record whose `public_render_eligible` value is `false`.

**One script builds everything.** `build.py` reads `sources/` and writes the dataset, the 2 CSV downloads and the page. No generated file is edited by hand. A rebuild changes 0 bytes.

**Every change is a commit.** The history of this repository shows each change and its reason.

## What the process caught

| # | What was found | What changed |
| --- | --- | --- |
| 1 | Texas was the first choice for the lookup. The reuse check found that TEA requires written approval to copy. | Texas ships 0 rows and a link. Massachusetts became the lookup. |
| 2 | The Massachusetts reuse policy names a different state office, and it does not define "unaltered" for an extract. | The record says `linked_policy_ambiguous`. The page shows both gaps. It does not claim permission. |
| 3 | A draft example said raw score 28 maps to scaled score 500. The source table says 492. | Examples on the page come only from rows read from the source file. |
| 4 | The first live test found 1 network request: the browser asked the host for a site icon. | The page now carries an empty inline icon. The count is 0. |
| 5 | The check script listed the 3 Texas cut scores it tests for. | The script now stores their hashes. |

## Known limits

- The NAEP cut scores (214, 249, 282) come from published NCES and NAGB pages. They are not in the saved response.
- The Massachusetts workbook labels scale form 2 "special form" and does not define it.
- v0.1 covers grade 4 math only: 1 state lookup, 1 national reference, 1 link-only record.
- The Massachusetts reuse terms are ambiguous. See the README, "Reuse status of each source".

## Repeat the checks

Python 3 standard library only, plus Node.

```bash
python3 build.py --release
```

```bash
python3 check.py --release
```
