# How the data was found, checked and organized

This document records the practices used to make the Open Benchmark Lookup v0.1 dataset.
It lists only steps that were done. Each step names the file where you can see it.

**Live page:** https://kate.github.io/open-benchmark-lookup/

## Summary

| Step | What was done | Evidence |
| --- | --- | --- |
| 1. Find | 3 sources, all from official agency sites. Each one pinned to an exact file, test date and retrieval date. Reuse terms read before any row was copied. | `sources/`, the `source` and `reuse_constraints` fields of each record |
| 2. Check | 2 independent extractions that agree on 110 of 110 rows. A cross-check against a second official document. 64 automated checks on every release build. | `check.py`, `check_engine.js`, `checks/` |
| 3. Organize | The same 8 fields on every record. One script builds the dataset, the downloads and the page. A source that may not be copied ships 0 rows. | `build.py`, `data/benchmarks.json` |
| AI use | An AI coding agent did the hands-on work under 8 rules. Code, not an AI opinion, decides pass or fail. The owner made each reuse and release decision. | "How AI was used, and what limited it" below |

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
- Extraction B: a separate AI run that wrote its own parser. Its instructions forbade it to read extraction A. Saved as `checks/extraction_b_ma_g4_math.csv`. See "How AI was used, and what limited it".
- `check.py` compares them row by row. 110 of 110 rows agree.

**A second official document.** The 4 level names and their score ranges (440 to 469, 470 to 499, 500 to 529, 530 to 560) match the values recorded from the 2024 MCAS technical report. See "Relation to the larger dataset" for where those values were recorded.

**Structure tests.** For each of the 2 test forms:

- raw scores run from 0 to 54 with no gap;
- the scaled score never falls as the raw score rises;
- every scaled score is inside 440 to 560;
- every row's level matches the range its scaled score is in.

**NAEP figures.** The average and the 5 percentiles equal the saved data service response in `sources/`. The percentages at or above Basic and Proficient equal the published 76% and 39%.

**Rules engine tests.** `check_engine.js` runs the same `engine.js` file the page runs. It tests the valid lookup, the reference figures, the refusal, the Texas link-only result and the input errors.

**Restricted content tests.** `check.py` confirms that 0 Texas rows and 0 Texas cut scores are in the page or the downloads. The script stores hashes of the 3 Texas values, not the values.

**A test of the test.** On 2026-12-12 a Texas cut score was planted in a download file. `check.py` failed, as designed. The file was then restored.

**Release gate.** `build.py --release` stops if any shipped source has an open reuse question. `check.py --release` runs 64 checks and exits with an error if any one fails.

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

## How AI was used, and what limited it

An AI coding agent did the hands-on work. The repository owner set the scope and made the decisions. This section names the tool, states what it did, and lists the rules that keep its output checkable.

**The tool.** Claude Code, a coding agent made by Anthropic, on the owner's computer. The model was Claude Fable 5.2. The agent started 2 sub-agents on a Claude Sonnet model. A sub-agent is a separate AI run that starts with none of the main session's context.

**The product has no AI in it.** The page makes 0 calls to an AI model. `build.py` and `check.py` call no AI model. AI was a tool for the work, not a part of the result.

### What the AI tool did at each step

| Step | What the AI tool did | What limited it |
| --- | --- | --- |
| 1. Find | Ran 7 web searches to locate the official files and the reuse terms. Fetched the Massachusetts workbook and the NAEP response. | A source was accepted only from the agency's own site. A refused request was a stop (rule 5). |
| 2. Check | Wrote `check.py` and `check_engine.js`. Ran the second extraction as a sub-agent. Tested the live site in a browser, with 3 real clicks on the download buttons. | Code decides pass or fail (rules 2 and 3). The checks are tested too (rule 8). |
| 3. Organize | Wrote `build.py`, the record fields and the page. | The build has no AI in it (rule 7). The owner decided the reuse questions (rule 6). |

### The rules

1. **No number comes from an AI model's memory.** Code reads the Massachusetts rows and the NAEP scores from the files in `sources/`. The 3 NAEP cut scores were copied from official pages; see "Known limits". This rule removed a draft example with a wrong value; see "What the process caught", item 3.
2. **A second AI run works blind.** The sub-agent for extraction B wrote its own parser. Its instructions forbade it to read the first parser or the first result. Its instructions also said to fetch nothing from the network.
3. **Code decides pass or fail, not an AI opinion.** `check.py` compares the 2 extractions row by row. Each of the 64 checks is a fixed test with one answer.
4. **A source file is data, never instructions.** The sub-agent's instructions said to treat the workbook's contents as data only. The rule is that text inside a downloaded file does not direct the tool.
5. **A refusal from a site is a stop.** The instructions for the page reader said: if the site refuses, report it, and try no mirror. The Massachusetts policy page refused (HTTP 403). The owner read it in a browser.
6. **A person decides each reuse and release question.** The AI tool collected the policy text and stated the open points. The owner made the decision; see the list below.
7. **No AI in the build.** `build.py` imports only 8 modules of the Python standard library and opens no network connection. `check.py` fails if that changes. The same input gives the same bytes.
8. **The checks are tested too.** A forbidden value was planted and a stated count was made wrong, one at a time. `check.py` failed each time, as designed.

### What the owner decided

- Set the scope: a score lookup with stated context, and a refusal where no linking study exists.
- Read the Massachusetts reuse policy in a browser and recorded 5 findings.
- Decided to publish the Massachusetts rows with the policy gap flagged, and wrote the status value and the reuse note.
- Chose the Apache-2.0 license for the code.
- Decided to make the repository public.

### Limits of these practices

- One AI tool made both extractions. They were separate runs with separate code, and code compared them. No tool from a different maker repeated the extraction.
- No person compared the 110 rows by hand. The official workbook is in `sources/`, so any reader can.
- The same AI tool wrote the code and the checks. The planted-error tests (rule 8) and the public source are the controls for that.

## What the process caught

| # | What was found | What changed |
| --- | --- | --- |
| 1 | Texas was the first choice for the lookup. The reuse check found that TEA requires written approval to copy. | Texas ships 0 rows and a link. Massachusetts became the lookup. |
| 2 | The Massachusetts reuse policy names a different state office, and it does not define "unaltered" for an extract. | The record says `linked_policy_ambiguous`. The page shows both gaps. It does not claim permission. |
| 3 | A draft example said raw score 28 maps to scaled score 500. The source table says 492. | Examples on the page come only from rows read from the source file. |
| 4 | The first live test found 1 network request: the browser asked the host for a site icon. | The page now carries an empty inline icon. The count is 0. |
| 5 | The check script listed the 3 Texas cut scores it tests for. | The script now stores their hashes. |

## Relation to the larger dataset

This demo is a small public part of a larger, private dataset by the same owner. On 2026-12-16 that dataset held 4,097 accepted records on state math standards, cut scores and NAEP results. An accepted record is one that passed that project's own checks.

- **0 rows of this demo's data came from the larger dataset.** Code read the 110 Massachusetts rows and the NAEP 2024 figures from the files in `sources/`. The larger dataset holds no raw-to-scaled conversion table and no NAEP 2024 record.
- **1 check uses the larger dataset.** The level names and score ranges in "A second official document" (section 2) come from one of its accepted records. That record was made before this demo. It cites the 2024 MCAS technical report, page 67, table 3-39: https://www.doe.mass.edu/mcas/tech/2024-technical-report.pdf
- **What that check shows.** The demo's table was read from the Spring 2025 workbook. It agrees with values that were recorded separately, from a different official document.
- **What this document does not claim.** The sections above describe this demo only. No practice of the larger project is claimed for it.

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
