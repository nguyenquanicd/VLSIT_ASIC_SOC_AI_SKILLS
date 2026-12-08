# Evidence-gate self-test cases

Use these cases when changing the manifest checker. The script checks record structure, the qualifying counts of the recorded profile, unique keys, file existence, SHA-256 integrity and the deliverable register. `tests/vlsit_test_feature_research.py` runs these cases offline. It does not judge a paper's scientific quality, legal access rights, source relevance or report truth.

| Case | Fixture | Expected result |
|---|---|---|
| Empty bundle | No source records | `INCOMPLETE`, exit 4 |
| Nine product families | Nine valid datasheet/databook records | `INCOMPLETE`, product shortfall shown |
| Nine peer-reviewed full texts | Nine valid paper records | `INCOMPLETE`, paper shortfall shown |
| Ten papers, one abstract only | One paper has no full text or local file | Excluded from qualifying count; `INCOMPLETE` if fewer than ten remain |
| Duplicate product family | Two product documents use the same family key | Count one product family; duplicate is reported |
| Duplicate paper | Same digital object identifier or normalized title | Count one paper; duplicate is reported |
| Identical source file | Two records in one category have the same file hash | Count the content once; duplicate is reported |
| Missing local file | Manifest points to a nonexistent source | Error, exit 1 |
| Changed local file | Recorded checksum differs from file bytes | Error, exit 1 |
| Restricted or unknown basis | Access basis is not one of the accepted values | Error, exit 1 |
| Ten plus ten valid records | All thresholds, unique keys, files and hashes valid | `READY`, exit 0 |
| Shortfall report | Seven families and four papers registered | `INCOMPLETE` with `missing_datasheets=3 missing_papers=6`, exit 4 |
| Low profile shortfall | Four licensed repositories, profile `low` | `INCOMPLETE` with `rtl_repos=4/5 missing_rtl_repos=1`, exit 4; five give `READY` |
| Repository without licence or duplicate URL | One `NOASSERTION` repository; same URL with `www.`, upper case and `.git` | Not counted; the duplicate is refused by `add-repo` |
| Repository without a pinned commit | `--revision main` | Error, exit 1 |
| Full profile | Ten families, ten papers, no repository | `INCOMPLETE` with `missing_rtl_repos=5` |
| Idea mode | Mode `idea`, a final brief, one not-produced diagram with a reason | `EXPLORATORY`, exit 5 |
| Deliverable revision | Final report edited in place; then `_v2` recorded under the same ID | In-place edit refused; v2 final and v1 superseded |
| Deliverable register gaps | No final report or brief; a not-applicable row without a reason; a final file changed after recording | Error, exit 1 |
| Legacy bundle | Manifest with the old columns, no profile file, no register | Checked as `high`; the next registration rewrites the new columns |
| Search budget | `vlsit_rtl_repo_search.py search --limit 40` | Error, exit 1 |
| Report tables pass | Ranking table with correct `n/N (p%)`, descending ranking, levels 1-5 and reasons; abbreviation and feature glossary complete | `report-check` prints `REPORT-CHECK: PASS`, exit 0 |
| Report table errors | Wrong percentage, unsorted rows, level 6 or 0, ranking by a population that is `n/a` in the profile | `report-check` lists each problem, exit 1 |
| Scoring guide gaps | A ranking column without a row in the column explanation table, a row without its scoring method, a scale missing a level, no explanation subsection | `report-check` lists each gap, exit 1 |
| Completion summary | Idea mode, brief v1 and v2, one not-produced diagram | `summary` prints the directory, `EXPLORATORY`, the v2 absolute path, the reason, one superseded version and the manifest path; exit 1 for a directory without a bundle |
| Glossary gaps | An abbreviation of the prose or a ranked feature without a glossary row; text in code spans and link targets is ignored | `report-check` lists each gap, exit 1 |
| Inventory of user documents | Folder with a PDF, a text file, an image and a registered duplicate | Lists the PDF and the text file, flags the registered one, skips the image, writes nothing |

An implementation change must preserve these outcomes. Temporary fixtures must be created in a fresh temporary directory and removed after the check. Never test against or modify a user's research bundle.
