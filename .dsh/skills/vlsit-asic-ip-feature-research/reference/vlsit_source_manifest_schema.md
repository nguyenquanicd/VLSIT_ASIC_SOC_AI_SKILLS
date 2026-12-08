# Source-bundle commands and manifest schema

<!-- VLSIT_TOC_START -->
**Contents**

- [Initialize](#initialize)
- [Download one direct document](#download-one-direct-document)
- [List the documents the user supplied](#list-the-documents-the-user-supplied)
- [Register a user-provided document](#register-a-user-provided-document)
- [Record an RTL repository (low and full profiles)](#record-an-rtl-repository-low-and-full-profiles)
- [Record the deliverables](#record-the-deliverables)
- [Check the bundle](#check-the-bundle)
- [Manifest columns](#manifest-columns)
- [Announce the outputs (last command of every run)](#announce-the-outputs-last-command-of-every-run)
- [Deliverable register columns](#deliverable-register-columns)
<!-- VLSIT_TOC_END -->

Run the script with Python 3.8 or later. Examples use `<python>` for the full path printed by the locator. All downloads require `--approved` after the user has approved the candidate batch. The script does not verify legal rights; the researcher must qualify access basis and retain notices.

## Initialize

The parent research directory may already exist, but these bundle paths must be new. The command refuses to overwrite the manifest, the source folder, `vlsit_research_profile.json` or `vlsit_deliverables.csv`. `--profile` is `high`, `low` or `full` (R-027) and `--mode` is `documents-first`, `search`, `documents-only` or `idea` (R-026, R-029).

```powershell
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" init "<research directory>" --profile low --mode documents-first
```

Change the profile or mode later; every change is appended to the history in `vlsit_research_profile.json`:

```powershell
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" set-profile "<research directory>" --mode search --note "user approved the search plan of the idea brief"
```

## Download one direct document

Example for a paper; use `--category datasheet` and `--family-key vendor_product_family` for a product document. The source must be accessible without credentials, and the user must have approved the proposed batch. A Uniform Resource Locator (URL) must use Hypertext Transfer Protocol (HTTP) or Hypertext Transfer Protocol Secure (HTTPS). The maximum-file-size option `--max-mb` defaults to 250.

```powershell
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" download "<research directory>" --category paper --title "Example paper title" --authors "Author A; Author B" --year 2025 --publisher "Publisher" --venue "Peer-reviewed conference" --doi "10.xxxx/example" --url "https://example.org/paper.pdf" --access-basis open-access --license-notice "CC BY 4.0" --peer-reviewed yes --full-text yes --approved
```

For a datasheet, provide `--family-key` and `--publisher`; peer-review status is not applicable (`na`). For a user-provided authorized document, use `--access-basis user-authorized` with `register` instead of attempting a credentialed download.

## List the documents the user supplied

Read-only: lists every `.pdf`, `.docx`, `.doc`, `.html`, `.htm`, `.md`, `.txt` and `.epub` file below the folder with its size and SHA-256, and with `--bundle` whether a file with the same hash is already registered. It copies nothing and writes nothing.

```powershell
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" inventory "<folder of user documents>" --bundle "<research directory>"
```

## Register a user-provided document

```powershell
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" register "<research directory>" --category datasheet --title "Example device datasheet" --publisher "Manufacturer" --year 2025 --family-key "manufacturer_device_family" --file "<authorized local file>" --access-basis user-authorized --peer-reviewed na --full-text yes --approved
```

The user-approved file is copied into `vlsit_sources/`; the input file is left untouched. Existing destination names are never replaced.

## Record an RTL repository (low and full profiles)

Use `scripts/vlsit_rtl_repo_search.py inspect <url>` to get the flags, then, after the user approved the batch:

```powershell
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" add-repo "<research directory>" --title "Simple vending machine FSM" --url "https://github.com/owner/repo" --revision 1b867e53af738e4a8bc7c839ca2f1c07f40382dc --hdl "Verilog" --testbench yes --license-notice "MIT" --access-basis open-access --approved
```

Nothing is downloaded; the repository is cited at its pinned commit. To keep a local snapshot, `register --category rtl-repo --file <archive>` with the same `--url`, `--revision` and `--hdl` flags. A repository counts only with a licence, a pinned commit of 7 to 40 hexadecimal digits and HDL languages; the URL is normalized (host, owner, name, without `.git` or `www.`) so one repository counts once.

## Record the deliverables

```powershell
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" deliverable "<research directory>" --id report --kind report --path vlsit_research_report.md
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" deliverable "<research directory>" --id block_diagram --kind diagram --status not-produced --reason "no source documents the block connections"
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" deliverables "<research directory>"
```

`--kind` is `report`, `brief`, `manifest`, `diagram`, `figure`, `data` or `other`; `--status` is `final` (default, needs `--path` inside the research directory), `not-produced` or `not-applicable` (both need `--reason`). Recording a new final file under an existing `--id` turns the previous row into `superseded`; recording a final file that was edited in place is refused.

## Check the bundle

```powershell
<python> "<skill folder>\scripts\vlsit_asic_ip_feature_research.py" check "<research directory>"
```

The thresholds come from the recorded profile (override for one run with `--profile`): `high` needs ten unique datasheet family keys and ten unique peer-reviewed paper keys with full-text local files whose hashes match, `low` needs five distinct licensed RTL repositories, `full` needs all three. The command exits `0` and prints `READY` when the thresholds are met, `4` and `INCOMPLETE` when they are short, and `5` and `EXPLORATORY` in the idea mode. It exits `1` for missing, invalid or changed source files and for a deliverable register with a missing or changed final file, a not-produced row without a reason, or no final report or idea brief. A bundle created before the profile file existed is checked as `high` without a deliverable register. The result does not validate source quality, legal access, relevance or report claims.

## Manifest columns

`vlsit_source_manifest.csv` is UTF-8 comma-separated text with these columns (a manifest written before `revision`, `hdl` and `testbench` existed is still read, and is rewritten with the new columns at the next registration):

| Column | Use |
|---|---|
| `category` | `datasheet`, `paper` or `rtl-repo` |
| `source_id` | Stable local record identifier |
| `work_key` | Work key used for paper deduplication; normalized repository key for an `rtl-repo` |
| `family_key` | Distinct product-family key used for datasheets |
| `title`, `authors`, `year` | Citation details |
| `publisher`, `venue`, `doi` | Publisher and digital object identifier (DOI) evidence |
| `url` | Canonical source URL or user-provided-file note |
| `access_basis` | `open-access` or `user-authorized`; this is a recorded assertion, not legal validation |
| `license_notice` | Exact reuse/access notice or `Not stated; review source notice` |
| `peer_reviewed`, `full_text` | Manually qualified `yes`, `no` or `na` status |
| `local_file` | Relative path inside the research directory |
| `sha256` | File-integrity digest |
| `acquired_utc` | Acquisition/registration time in Coordinated Universal Time (UTC) |
| `revision` | Document revision, or the pinned commit hash of an `rtl-repo` |
| `hdl` | Hardware description languages found in an `rtl-repo`, separated by `;` |
| `testbench` | `yes`, `no` or `na`: whether an `rtl-repo` ships a testbench |
| `notes` | Duplicate relation, cited pages or other qualification notes |

Keep a separate feature-evidence matrix in the report or in a user-requested companion file. The source manifest is not the feature-prevalence dataset by itself.

## Announce the outputs (last command of every run)

```powershell
<python> "<skill folder>/scripts/vlsit_asic_ip_feature_research.py" summary "<research directory>"
```

Prints the research directory, profile, mode, the check status, every final deliverable with its absolute path, every deliverable not produced with its reason, the superseded versions and the bundle files. Build the completion notice of R-034 from it. Exit 0, or 1 when the directory holds no bundle.

## Deliverable register columns

`vlsit_deliverables.csv`: `deliverable_id`, `kind`, `status` (`final`, `superseded`, `not-produced`, `not-applicable`), `version`, `path`, `sha256`, `supersedes`, `reason`, `updated_utc`. Exactly one current row (not `superseded`) exists per `deliverable_id`.
