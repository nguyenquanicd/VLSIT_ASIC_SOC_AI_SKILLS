#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_asic_ip_feature_research.py
# Function : register approved research sources, the research profile and the deliverables, and audit them
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Create and audit a source bundle for application-specific integrated circuit
(ASIC) intellectual-property and system-on-chip (SoC) feature research.

Actions:
  init         create a manifest, a source directory, a profile file and a deliverable register
  set-profile  change the research profile or source mode (the history is kept)
  download     download one user-approved, directly accessible document
  register     copy one user-approved local document (or repository snapshot) into the source bundle
  add-repo     record one user-approved register-transfer-level (RTL) repository at a pinned revision (no download)
  inventory    list the documents in a user folder (read-only) and whether they are registered
  deliverable  record a deliverable (final, superseded by a new version, not produced or not applicable)
  deliverables list the deliverable register; --all also lists superseded versions
  check        audit the profile thresholds, unique keys, file presence, hashes and the deliverable register
  report-check check the report's feature ranking table (sorted occurrence %, usefulness and area levels 1-5)
               and its abbreviation and feature glossary tables (R-032, R-033)
  summary      print what the study produced and where: status, final deliverables with absolute paths,
               deliverables not produced with the reason, superseded versions and bundle files (R-034)

Profiles (R-027): high = product and architecture study (10 datasheet families + 10 papers),
low = implementation study (5 RTL repositories), full = both. Source mode idea (R-029) gives EXPLORATORY.

Acquisition timestamps use Coordinated Universal Time (UTC).

Exit codes: 0 READY, 1 invalid input or integrity error, 4 INCOMPLETE (thresholds not met),
5 EXPLORATORY (idea-only mode, no evidence threshold applies). This script cannot judge source
quality or legal rights.

Standard library only. Text files are read and written as UTF-8. Network access is
used only by the explicit download action; no credentials or cookies are sent.
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

MANIFEST = "vlsit_source_manifest.csv"
SOURCE_DIR = "vlsit_sources"
PROFILE_FILE = "vlsit_research_profile.json"
DELIVERABLES = "vlsit_deliverables.csv"
LEGACY_FIELDS = [
    "category", "source_id", "work_key", "family_key", "title", "authors",
    "year", "publisher", "venue", "doi", "url", "access_basis",
    "license_notice", "peer_reviewed", "full_text", "local_file", "sha256",
    "acquired_utc", "notes",
]
FIELDS = LEGACY_FIELDS[:-1] + ["revision", "hdl", "testbench", "notes"]
DELIVERABLE_FIELDS = ["deliverable_id", "kind", "status", "version", "path", "sha256",
                      "supersedes", "reason", "updated_utc"]
CATEGORIES = ("datasheet", "paper", "rtl-repo")
PROFILES = ("high", "low", "full")
MODES = ("documents-first", "search", "documents-only", "idea")
KINDS = ("report", "brief", "manifest", "diagram", "figure", "data", "other")
STATUSES = ("final", "not-produced", "not-applicable")
MINIMUM = 10
REPO_MINIMUM = 5
THRESHOLDS = {
    "high": {"datasheet": MINIMUM, "paper": MINIMUM},
    "low": {"rtl-repo": REPO_MINIMUM},
    "full": {"datasheet": MINIMUM, "paper": MINIMUM, "rtl-repo": REPO_MINIMUM},
}
NO_LICENSE = ("", "none", "noassertion", "unknown", "not stated; review source notice")
MAX_BYTES_DEFAULT = 250 * 1024 * 1024


def say_error(message):
    print("ERROR: " + message)
    return 1


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(str(path), "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def slug(value, limit=48):
    value = re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_").lower()
    return (value[:limit].strip("_") or "source")


def normalized(value):
    return re.sub(r"[^a-z0-9]+", " ", (value or "").casefold()).strip()


def repo_key(url):
    """Normalized host/owner/name of a repository URL, so mirrors of one URL count once."""
    parsed = urllib.parse.urlparse((url or "").strip())
    parts = [p for p in parsed.path.split("/") if p][:2]
    if not parsed.netloc or len(parts) < 2:
        return ""
    name = re.sub(r"\.git$", "", parts[1])
    return "%s/%s/%s" % (parsed.netloc.casefold().replace("www.", ""), parts[0].casefold(), name.casefold())


def manifest_path(directory):
    root = Path(directory).expanduser()
    return root, root / MANIFEST


def write_csv(path, fields, rows):
    with open(str(path), "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_profile(root):
    path = Path(root) / PROFILE_FILE
    if not path.is_file():
        return {"profile": "high", "mode": "documents-first", "history": [], "legacy": True}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("profile") not in PROFILES or data.get("mode") not in MODES:
        raise ValueError("%s has an unknown profile or mode" % PROFILE_FILE)
    return data


def write_profile(root, profile, mode, history, note):
    history = list(history) + [{"profile": profile, "mode": mode, "utc": utc_now(), "note": note}]
    data = {"profile": profile, "mode": mode, "history": history}
    (Path(root) / PROFILE_FILE).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def action_init(args):
    root, manifest = manifest_path(args.directory)
    for path in (manifest, root / SOURCE_DIR, root / PROFILE_FILE, root / DELIVERABLES):
        if path.exists():
            return say_error("already exists, nothing replaced: %s" % path)
    try:
        root.mkdir(parents=True, exist_ok=True)
        (root / SOURCE_DIR).mkdir(parents=True, exist_ok=True)
        write_csv(manifest, FIELDS, [])
        write_csv(root / DELIVERABLES, DELIVERABLE_FIELDS, [])
        write_profile(root, args.profile, args.mode, [], "init")
    except OSError as exc:
        return say_error("cannot initialize evidence bundle: %s" % exc)
    print("OK: initialized %s (profile=%s mode=%s)" % (manifest, args.profile, args.mode))
    return 0


def action_set_profile(args):
    root = Path(args.directory).expanduser()
    if not (root / MANIFEST).is_file():
        return say_error("bundle is not initialized; run init first")
    try:
        current = read_profile(root)
        profile = args.profile or current["profile"]
        mode = args.mode or current["mode"]
        write_profile(root, profile, mode, current.get("history", []), args.note)
    except (OSError, ValueError) as exc:
        return say_error(str(exc))
    print("OK: profile=%s mode=%s (was profile=%s mode=%s)" % (profile, mode, current["profile"], current["mode"]))
    return 0


def read_manifest(path):
    """Read the manifest; a manifest written before the rtl-repo columns is upgraded in memory."""
    with open(str(path), "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames not in (FIELDS, LEGACY_FIELDS):
            raise ValueError("manifest columns do not match the required schema")
        return [{key: row.get(key) or "" for key in FIELDS} for row in reader]


def write_manifest(path, rows):
    write_csv(path, FIELDS, rows)


def validate_common(args):
    if not getattr(args, "approved", False):
        raise ValueError("batch approval is required; pass --approved only after user approval")
    if args.access_basis not in ("open-access", "user-authorized"):
        raise ValueError("access basis must be open-access or user-authorized")
    if args.category == "paper" and args.peer_reviewed != "yes":
        raise ValueError("a paper must be manually qualified as peer-reviewed before registration")
    if args.category == "datasheet" and not args.family_key.strip():
        raise ValueError("datasheets require a distinct product-family key")
    if args.category == "paper" and not (args.doi.strip() or args.work_key.strip()):
        raise ValueError("papers require a DOI or a stable work key for deduplication")
    if args.category == "rtl-repo":
        validate_repo(args)


def validate_repo(args):
    if not repo_key(args.url):
        raise ValueError("an rtl-repo needs --url of the repository (https://host/owner/name)")
    if not re.match(r"^[0-9a-fA-F]{7,40}$", (args.revision or "").strip()):
        raise ValueError("an rtl-repo needs --revision with the pinned commit hash (7 to 40 hex digits)")
    if not (args.hdl or "").strip():
        raise ValueError("an rtl-repo needs --hdl with the HDL languages found in its sources")


def make_row(args, local_file, digest, original_url):
    category = args.category
    if category == "rtl-repo":
        work_key = repo_key(args.url)
    else:
        work_key = (args.work_key or args.doi or args.title).strip()
    ident = digest[:10] if digest else (args.revision or "")[:10]
    return {
        "category": category,
        "source_id": "%s_%s_%s" % (category.replace("-", ""), slug(args.title, 28), ident),
        "work_key": work_key,
        "family_key": args.family_key.strip(),
        "title": args.title.strip(),
        "authors": args.authors.strip(),
        "year": str(args.year or ""),
        "publisher": args.publisher.strip(),
        "venue": args.venue.strip(),
        "doi": args.doi.strip(),
        "url": original_url.strip(),
        "access_basis": args.access_basis,
        "license_notice": args.license_notice.strip() or "Not stated; review source notice",
        "peer_reviewed": args.peer_reviewed,
        "full_text": args.full_text,
        "local_file": local_file,
        "sha256": digest,
        "acquired_utc": utc_now(),
        "revision": (args.revision or "").strip(),
        "hdl": (args.hdl or "").strip(),
        "testbench": args.testbench,
        "notes": args.notes.strip(),
    }


def append_row(manifest, row):
    if not manifest.is_file():
        raise ValueError("manifest not found; run init first: %s" % manifest)
    rows = read_manifest(manifest)
    if any(item.get("source_id") == row["source_id"] for item in rows):
        raise ValueError("source identifier already exists: %s" % row["source_id"])
    rows.append(row)
    write_manifest(manifest, rows)


def safe_source_name(source_id, title, original_name):
    suffix = Path(original_name).suffix.lower()
    if not re.match(r"^\.[a-z0-9]{1,8}$", suffix):
        suffix = ".bin"
    return "%s_%s%s" % (slug(source_id, 36), slug(title, 36), suffix)


def action_register(args):
    root, manifest = manifest_path(args.directory)
    try:
        validate_common(args)
        source_dir = root / SOURCE_DIR
        if not manifest.is_file() or not source_dir.is_dir():
            raise ValueError("bundle is not initialized; run init first")
        source = Path(args.file).expanduser().resolve(strict=True)
        if not source.is_file():
            raise ValueError("input is not a file")
        digest = sha256_file(source)
        row = make_row(args, "", digest, args.url or "user-provided file")
        filename = safe_source_name(row["source_id"], row["title"], source.name)
        target = source_dir / filename
        if target.exists():
            raise ValueError("destination already exists: %s" % target)
        shutil.copy2(str(source), str(target))
        row["local_file"] = "%s/%s" % (SOURCE_DIR, filename)
        try:
            append_row(manifest, row)
        except Exception:
            target.unlink()
            raise
    except (OSError, ValueError, csv.Error) as exc:
        return say_error(str(exc))
    print("OK: registered %s" % row["source_id"])
    print("FILE: %s" % target)
    return 0


def action_add_repo(args):
    """Record a repository at a pinned commit without downloading it (implementation references, R-028)."""
    root, manifest = manifest_path(args.directory)
    args.category = "rtl-repo"
    try:
        validate_common(args)
        if not manifest.is_file():
            raise ValueError("bundle is not initialized; run init first")
        row = make_row(args, "", "", args.url)
        key = row["work_key"]
        if any(r["category"] == "rtl-repo" and r["work_key"] == key for r in read_manifest(manifest)):
            raise ValueError("repository already recorded: %s" % key)
        append_row(manifest, row)
    except (OSError, ValueError, csv.Error) as exc:
        return say_error(str(exc))
    print("OK: recorded %s at %s" % (row["work_key"], row["revision"]))
    return 0


def action_download(args):
    root, manifest = manifest_path(args.directory)
    try:
        validate_common(args)
        parsed = urllib.parse.urlparse(args.url)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            raise ValueError("URL must be a direct HTTP or HTTPS document URL")
        source_dir = root / SOURCE_DIR
        if not manifest.is_file() or not source_dir.is_dir():
            raise ValueError("bundle is not initialized; run init first")
        limit = int(args.max_mb * 1024 * 1024)
        if limit <= 0:
            raise ValueError("--max-mb must be greater than zero")
        request = urllib.request.Request(
            args.url,
            headers={"User-Agent": "VLSIT-Research-Bundle/1.0 (direct approved document retrieval)"},
        )
        with urllib.request.urlopen(request, timeout=45) as response:
            final_url = response.geturl()
            final = urllib.parse.urlparse(final_url)
            if final.scheme not in ("https", "http") or not final.netloc:
                raise ValueError("redirected to an unsupported URL")
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > limit:
                raise ValueError("file exceeds --max-mb limit")
            original_name = Path(urllib.parse.unquote(final.path)).name or "document.bin"
            temp = source_dir / (".download_" + str(datetime.now().timestamp()).replace(".", "") + ".tmp")
            digest = hashlib.sha256()
            total = 0
            try:
                with open(str(temp), "wb") as output:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > limit:
                            raise ValueError("file exceeds --max-mb limit")
                        digest.update(chunk)
                        output.write(chunk)
                if total == 0:
                    raise ValueError("downloaded file is empty")
                hex_digest = digest.hexdigest()
                row = make_row(args, "", hex_digest, args.url)
                filename = safe_source_name(row["source_id"], row["title"], original_name)
                target = source_dir / filename
                if target.exists():
                    raise ValueError("destination already exists: %s" % target)
                temp.replace(target)
                row["local_file"] = "%s/%s" % (SOURCE_DIR, filename)
                try:
                    append_row(manifest, row)
                except Exception:
                    target.unlink()
                    raise
            finally:
                if temp.exists():
                    temp.unlink()
    except (OSError, ValueError, urllib.error.URLError, csv.Error) as exc:
        return say_error(str(exc))
    print("OK: downloaded and registered %s" % row["source_id"])
    print("FILE: %s" % target)
    return 0


# ---------------------------------------------------------------- deliverables (R-030)

def read_deliverables(root):
    path = Path(root) / DELIVERABLES
    with open(str(path), "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != DELIVERABLE_FIELDS:
            raise ValueError("%s columns do not match the required schema" % DELIVERABLES)
        return list(reader)


def inside(root, relative):
    path = (Path(root) / relative).resolve()
    path.relative_to(Path(root).resolve())
    return path


def action_deliverable(args):
    """Record a deliverable; a new final version of an ID turns the previous final row into superseded."""
    root = Path(args.directory).expanduser()
    register = root / DELIVERABLES
    try:
        rows = read_deliverables(root) if register.is_file() else []
        ident = slug(args.id, 40)
        digest, relative = "", ""
        if args.status == "final":
            if not args.path:
                raise ValueError("a final deliverable needs --path")
            try:
                path = inside(root, args.path)
            except ValueError:
                raise ValueError("deliverable path escapes the research directory: %s" % args.path)
            if not path.is_file():
                raise ValueError("deliverable file not found: %s" % args.path)
            digest = sha256_file(path)
            relative = path.relative_to(root.resolve()).as_posix()
        elif not args.reason.strip():
            raise ValueError("a %s deliverable needs --reason (for example: no reference available)" % args.status)
        previous = [r for r in rows if r["deliverable_id"] == ident and r["status"] in STATUSES]
        for row in previous:
            if args.status == "final" and row["status"] == "final" and row["path"] == relative and row["sha256"] == digest:
                print("OK: %s unchanged (version %s)" % (ident, row["version"]))
                return 0
            if args.status == "final" and row["status"] == "final" and row["path"] == relative:
                raise ValueError("%s was changed in place; save the revision under a new file name "
                                 "(for example _v2) so the previous version is kept (R-022)" % relative)
        version = 1 + max([int(r["version"] or 0) for r in rows if r["deliverable_id"] == ident] or [0])
        for row in previous:
            row["status"] = "superseded"
            row["updated_utc"] = utc_now()
        rows.append({"deliverable_id": ident, "kind": args.kind, "status": args.status,
                     "version": str(version), "path": relative, "sha256": digest,
                     "supersedes": ";".join(r["path"] or r["status"] for r in previous),
                     "reason": args.reason.strip(), "updated_utc": utc_now()})
        write_csv(register, DELIVERABLE_FIELDS, rows)
    except (OSError, ValueError, csv.Error) as exc:
        return say_error(str(exc))
    print("OK: %s version %d is %s%s" % (ident, version, args.status,
                                          (" (supersedes %s)" % rows[-1]["supersedes"]) if previous else ""))
    return 0


def action_deliverables(args):
    root = Path(args.directory).expanduser()
    if not (root / DELIVERABLES).is_file():
        return say_error("deliverable register not found: %s" % (root / DELIVERABLES))
    try:
        rows = read_deliverables(root)
    except (OSError, ValueError, csv.Error) as exc:
        return say_error(str(exc))
    print("deliverable_id | kind | status | version | path | reason")
    for row in rows:
        if args.all or row["status"] != "superseded":
            print("%s | %s | %s | v%s | %s | %s" % (row["deliverable_id"], row["kind"], row["status"],
                                                    row["version"], row["path"] or "-", row["reason"] or "-"))
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in STATUSES + ("superseded",)}
    print("DELIVERABLES: final=%d not_produced=%d not_applicable=%d superseded=%d" %
          (counts["final"], counts["not-produced"], counts["not-applicable"], counts["superseded"]))
    return 0


def check_deliverables(root):
    """Return (errors, summary) for the deliverable register."""
    if not (root / DELIVERABLES).is_file():
        return ["deliverable register %s is missing; record the outputs with the deliverable action" % DELIVERABLES], ""
    try:
        rows = read_deliverables(root)
    except (OSError, ValueError, csv.Error) as exc:
        return [str(exc)], ""
    errors, current = [], {}
    for index, row in enumerate(rows, 2):
        label = "%s row %d" % (DELIVERABLES, index)
        if row["status"] not in STATUSES + ("superseded",):
            errors.append("%s has unknown status %r" % (label, row["status"]))
            continue
        if row["status"] == "superseded":
            continue
        if row["deliverable_id"] in current:
            errors.append("%s: deliverable %s has two current rows" % (label, row["deliverable_id"]))
        current[row["deliverable_id"]] = row
        if row["status"] != "final":
            if not row["reason"].strip():
                errors.append("%s: %s deliverable %s states no reason" % (label, row["status"], row["deliverable_id"]))
            continue
        try:
            path = inside(root, row["path"])
        except ValueError:
            errors.append("%s: path escapes the research directory" % label)
            continue
        if not path.is_file():
            errors.append("%s: final deliverable %s is missing" % (label, row["path"]))
        elif sha256_file(path).lower() != row["sha256"].lower():
            errors.append("%s: final deliverable %s changed after it was recorded; save the revision as a new "
                          "version and record it" % (label, row["path"]))
    if not any(r["status"] == "final" and r["kind"] in ("report", "brief") for r in current.values()):
        errors.append("%s has no final report or idea brief" % DELIVERABLES)
    finals = sum(1 for r in current.values() if r["status"] == "final")
    missing = sum(1 for r in current.values() if r["status"] != "final")
    return errors, "deliverables_final=%d deliverables_not_produced=%d" % (finals, missing)


# ---------------------------------------------------------------- check

def qualify_row(root, row, label, errors, hashes):
    """Return the deduplication key that a row contributes, or None."""
    category = row["category"]
    if category not in CATEGORIES:
        errors.append("%s has unsupported category" % label)
        return None
    if row["access_basis"] not in ("open-access", "user-authorized"):
        errors.append("%s has unsupported access basis" % label)
        return None
    if category == "rtl-repo":
        key = repo_key(row["url"])
        if not key or not re.match(r"^[0-9a-fA-F]{7,40}$", row["revision"].strip()):
            errors.append("%s rtl-repo needs a repository URL and a pinned commit revision" % label)
            return None
    if row["local_file"].strip() or category != "rtl-repo":
        if not row["local_file"].strip() or not row["sha256"].strip():
            errors.append("%s missing local_file, sha256" % label)
            return None
        try:
            file_path = inside(root, row["local_file"])
        except ValueError:
            errors.append("%s file path escapes research directory" % label)
            return None
        if not file_path.is_file():
            errors.append("%s local file is missing" % label)
            return None
        actual = sha256_file(file_path)
        if actual.lower() != row["sha256"].lower():
            errors.append("%s SHA-256 mismatch" % label)
            return None
        if (category, actual) in hashes:
            return "duplicate"
        hashes.add((category, actual))
    if category == "rtl-repo":
        if row["license_notice"].strip().casefold() in NO_LICENSE or not row["hdl"].strip():
            return None
        return repo_key(row["url"])
    if row["full_text"].casefold() != "yes":
        return None
    if category == "datasheet":
        key = normalized(row.get("family_key", ""))
        if not key:
            errors.append("%s datasheet lacks family_key" % label)
        return key or None
    if row.get("peer_reviewed", "").casefold() != "yes":
        return None
    key = normalized(row.get("doi", "")) or normalized(row.get("work_key", "")) or normalized(row.get("title", ""))
    if not key:
        errors.append("%s peer-reviewed paper lacks DOI/work key" % label)
    return key or None


def action_check(args):
    root, manifest = manifest_path(args.directory)
    if not manifest.is_file():
        return say_error("manifest not found: %s" % manifest)
    try:
        rows = read_manifest(manifest)
        setting = read_profile(root)
    except (OSError, ValueError, csv.Error) as exc:
        return say_error(str(exc))
    profile = args.profile or setting["profile"]
    mode = setting["mode"]
    errors, hashes, duplicate_hashes = [], set(), 0
    keys = {category: set() for category in CATEGORIES}
    for index, row in enumerate(rows, 2):
        label = "row %d" % index
        missing = [k for k in ("category", "source_id", "title", "access_basis", "full_text") if not row.get(k, "").strip()]
        if missing:
            errors.append("%s missing %s" % (label, ", ".join(missing)))
            continue
        key = qualify_row(root, row, label, errors, hashes)
        if key == "duplicate":
            duplicate_hashes += 1
        elif key:
            keys[row["category"]].add(key)
    deliverable_errors, deliverable_summary = ([], "") if setting.get("legacy") and not (root / DELIVERABLES).is_file() \
        else check_deliverables(root)
    errors += deliverable_errors
    if errors:
        print("ERROR: evidence bundle has %d problem(s)" % len(errors))
        for number, error in enumerate(errors[:20], 1):
            print("%d. %s" % (number, error))
        if len(errors) > 20:
            print("... %d additional problem(s)" % (len(errors) - 20))
        return 1
    counts = {c: len(keys[c]) for c in CATEGORIES}
    names = {"datasheet": "datasheets", "paper": "papers", "rtl-repo": "rtl_repos"}
    need = THRESHOLDS[profile]
    tail = (" " + deliverable_summary) if deliverable_summary else ""
    if mode == "idea":
        print("EXPLORATORY: profile=%s mode=idea %s duplicate_file_hashes=%d%s" % (
            profile, " ".join("%s=%d" % (names[c], counts[c]) for c in CATEGORIES), duplicate_hashes, tail))
        print("LIMIT: idea-only study; claims are assumptions or general knowledge, no evidence threshold applies (R-029)")
        return 5
    shown = " ".join("%s=%d/%d" % (names[c], counts[c], need[c]) for c in need)
    if any(counts[c] < need[c] for c in need):
        gaps = " ".join("missing_%s=%d" % (names[c], max(0, need[c] - counts[c])) for c in need)
        print("INCOMPLETE: profile=%s %s duplicate_file_hashes=%d %s%s" % (profile, shown, duplicate_hashes, gaps, tail))
        return 4
    print("READY: profile=%s %s duplicate_file_hashes=%d%s" % (profile, shown, duplicate_hashes, tail))
    print("LIMIT: source quality, relevance, legal rights and report claims require manual review")
    return 0


# ---------------------------------------------------------------- report tables (R-032, R-033)

RATE = re.compile(r"^(\d+)\s*/\s*(\d+)\s*\(\s*(\d+(?:\.\d+)?)\s*%\s*\)$")
PRIMARY = {"high": "Products", "full": "Products", "low": "IP/RTL repos"}
ABBREVIATION = re.compile(r"(?<![\w/-])([A-Z][A-Z0-9]{1,9}?)(s?)(?![\w/-])")
NOT_ABBREVIATIONS = {"READY", "INCOMPLETE", "EXPLORATORY", "CONCEPT", "MUST", "NOT", "TODO", "TBD", "NOTE", "OK"}


def markdown_tables(text):
    """Return the tables of a Markdown text as lists of rows of stripped cells (separator rows removed)."""
    tables, current = [], []
    for raw in text.splitlines() + [""]:
        line = raw.strip()
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not all(re.match(r"^:?-{3,}:?$", c) for c in cells if c):
                current.append(cells)
        elif current:
            tables.append(current)
            current = []
    return tables


def find_table(tables, test):
    return next((t for t in tables if t and test(t[0])), None)


def column(header, name):
    return next((i for i, cell in enumerate(header) if cell.casefold().startswith(name.casefold())), None)


def prose_without_code(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    return re.sub(r"\]\([^)]*\)", "] ", text)


def check_ranking(table, profile, idea, errors):
    header, rows = table[0], table[1:]
    cols = {name: column(header, name) for name in ("Rank", "Feature/function", "Products", "IP/RTL repos", "Papers",
                                                    "Ranking %", "Usefulness", "Why useful", "Area/resource",
                                                    "Area basis", "Confidence")}
    missing = [name for name, index in cols.items() if index is None]
    if missing:
        errors.append("ranking table lacks column(s): %s" % ", ".join(missing))
        return []
    features, previous = [], None
    for number, row in enumerate(rows, 1):
        row = row + [""] * (len(header) - len(row))
        name = row[cols["Feature/function"]]
        label = "ranking row %d (%s)" % (number, name or "?")
        features.append(name)
        if row[cols["Rank"]] != str(number):
            errors.append("%s: rank is %r, expected %d" % (label, row[cols["Rank"]], number))
        rates = {}
        for population in ("Products", "IP/RTL repos", "Papers"):
            cell = row[cols[population]]
            if cell.casefold() == "n/a":
                continue
            match = RATE.match(cell)
            if not match:
                errors.append("%s: %s cell %r is not 'n/N (p%%)' or 'n/a'" % (label, population, cell))
                continue
            n, total, pct = int(match.group(1)), int(match.group(2)), float(match.group(3))
            if total == 0 or n > total:
                errors.append("%s: %s rate %s has an impossible count" % (label, population, cell))
            elif abs(pct - 100.0 * n / total) > 0.6:
                errors.append("%s: %s rate %s does not match %d/%d = %.0f%%" % (label, population, cell, n, total,
                                                                                100.0 * n / total))
            rates[population] = pct
        ranking = row[cols["Ranking %"]].replace("%", "").strip()
        if idea and ranking.startswith("~"):
            ranking = ranking[1:]
        try:
            value = float(ranking)
        except ValueError:
            errors.append("%s: ranking %% %r is not a number" % (label, row[cols["Ranking %"]]))
            value = None
        if value is not None:
            primary = PRIMARY[profile]
            if not idea and primary not in rates:
                errors.append("%s: the %s rate (primary population of the %s profile) is n/a" % (label, primary, profile))
            elif not idea and abs(rates[primary] - value) > 0.6:
                errors.append("%s: ranking %% %s differs from the %s rate %s%%" % (label, ranking, primary,
                                                                                  rates[primary]))
            if previous is not None and value > previous + 1e-9:
                errors.append("%s: ranking %% %s is higher than the row above (%s); sort from high to low" % (
                    label, ranking, previous))
            previous = value
        for scale, reason in (("Usefulness", "Why useful"), ("Area/resource", "Area basis")):
            if row[cols[scale]] not in ("1", "2", "3", "4", "5"):
                errors.append("%s: %s %r is not an integer from 1 to 5" % (label, scale, row[cols[scale]]))
            if not row[cols[reason]]:
                errors.append("%s: %s is empty" % (label, reason))
        if not row[cols["Confidence"]]:
            errors.append("%s: Confidence is empty" % label)
    if not rows:
        errors.append("ranking table has no feature row")
    return features


def check_scoring_guide(tables, ranking_header, errors):
    """R-032: the report explains every column of the ranking table and gives the two five-level scales."""
    guide = find_table(tables, lambda h: h[0].casefold() == "column" and column(h, "Meaning") is not None
                       and column(h, "How it is scored") is not None)
    if guide is None:
        errors.append("no column explanation table (header 'Column | Meaning | How it is scored', R-032)")
    else:
        meaning, scored = column(guide[0], "Meaning"), column(guide[0], "How it is scored")
        explained = {}
        for row in guide[1:]:
            row = row + [""] * (len(guide[0]) - len(row))
            explained[normalized(row[0])] = row
            if not row[meaning] or not row[scored]:
                errors.append("column explanation of %r lacks its meaning or how it is scored" % row[0])
        for name in ranking_header:
            if normalized(name) not in explained:
                errors.append("ranking column %r is not explained in the column explanation table" % name)
    scales = [t for t in tables if t and t[0][0].casefold() == "level"]
    if len(scales) < 2:
        errors.append("the usefulness and area/resource scales (tables with a 'Level' column) are missing; %d found"
                      % len(scales))
    for scale in scales:
        levels = sorted(row[0] for row in scale[1:] if row)
        if levels != ["1", "2", "3", "4", "5"] or any(len(row) < 2 or not row[1] for row in scale[1:]):
            errors.append("a scale table must define levels 1 to 5, each with its meaning; found %s" % ", ".join(levels))


def action_report_check(args):
    root = Path(args.directory).expanduser()
    try:
        report = inside(root, args.report)
        text = report.read_text(encoding="utf-8")
        setting = read_profile(root)
    except (OSError, ValueError) as exc:
        return say_error("cannot read report or profile: %s" % exc)
    profile, idea = setting["profile"], setting["mode"] == "idea"
    tables, errors = markdown_tables(text), []
    ranking = find_table(tables, lambda h: column(h, "Ranking %") is not None)
    abbreviations = find_table(tables, lambda h: h[0].casefold() == "abbreviation")
    glossary = find_table(tables, lambda h: h[0].casefold() == "feature/function" and column(h, "Definition") is not None)
    features = []
    if ranking:
        features = check_ranking(ranking, profile, idea, errors)
        check_scoring_guide(tables, ranking[0], errors)
    elif not idea:
        errors.append("no feature ranking table (header with 'Ranking %', R-032)")
    if glossary is None:
        errors.append("no feature/function glossary table (header 'Feature/function | Definition', R-033)")
    else:
        defined = {normalized(row[0]) for row in glossary[1:] if row and row[0]}
        for row in glossary[1:]:
            if len(row) < 3 or not all(row[:3]):
                errors.append("feature glossary row %r has an empty definition or explanation" % (row[0] if row else ""))
        for name in features:
            if normalized(name) not in defined:
                errors.append("feature %r of the ranking table is not explained in the feature glossary" % name)
    if abbreviations is None:
        errors.append("no abbreviation table (header 'Abbreviation | Full term | Meaning', R-033)")
    else:
        known = set()
        for row in abbreviations[1:]:
            if row and row[0]:
                known.update(part.strip() for part in re.split(r"[,;]", row[0]))
                if len(row) < 3 or not row[1] or not row[2]:
                    errors.append("abbreviation %r lacks its full term or meaning" % row[0])
        used = set()
        for match in ABBREVIATION.finditer(prose_without_code(text)):
            token = match.group(1)
            if token in NOT_ABBREVIATIONS or re.match(r"^[A-Z]\d+$", token):
                continue
            used.add(token)
        for token in sorted(used - known):
            errors.append("abbreviation %s is used but not explained in the abbreviation table" % token)
    if errors:
        print("ERROR: report has %d problem(s)" % len(errors))
        for number, error in enumerate(errors[:40], 1):
            print("%d. %s" % (number, error))
        if len(errors) > 40:
            print("... %d additional problem(s)" % (len(errors) - 40))
        return 1
    print("REPORT-CHECK: PASS profile=%s features_ranked=%d abbreviations=%d" % (
        profile, len(features), len(abbreviations) - 1))
    print("LIMIT: the rates, usefulness and area levels are checked for form and order, not for truth")
    return 0


# ---------------------------------------------------------------- final output summary (R-034)

def action_summary(args):
    """Print what the study produced and where: status, final deliverables, deliverables not produced, bundle files."""
    import io
    from contextlib import redirect_stdout
    root = Path(args.directory).expanduser().resolve()
    if not (root / MANIFEST).is_file():
        return say_error("no research bundle in %s; nothing was produced there" % root)
    captured = io.StringIO()
    with redirect_stdout(captured):
        code = action_check(argparse.Namespace(directory=str(root), profile=None))
    status_lines = [line for line in captured.getvalue().splitlines() if line.strip()]
    try:
        setting = read_profile(root)
        rows = read_manifest(root / MANIFEST)
        deliverables = read_deliverables(root) if (root / DELIVERABLES).is_file() else []
    except (OSError, ValueError, csv.Error) as exc:
        return say_error(str(exc))
    print("OUTPUT SUMMARY")
    print("Research directory: %s" % root)
    print("Profile: %s | source mode: %s" % (setting["profile"], setting["mode"]))
    print("Status (check exit %d): %s" % (code, status_lines[0] if status_lines else "unknown"))
    for line in status_lines[1:6]:
        print("  %s" % line)
    finals = [r for r in deliverables if r["status"] == "final"]
    print("Final deliverables (%d):" % len(finals))
    for row in finals:
        print("  - %s [%s] v%s: %s" % (row["deliverable_id"], row["kind"], row["version"], root / row["path"]))
    if not finals:
        print("  - none recorded")
    missing = [r for r in deliverables if r["status"] in ("not-produced", "not-applicable")]
    print("Not produced (%d):" % len(missing))
    for row in missing:
        print("  - %s [%s] %s: %s" % (row["deliverable_id"], row["kind"], row["status"], row["reason"]))
    if not missing:
        print("  - none")
    superseded = [r for r in deliverables if r["status"] == "superseded"]
    print("Superseded versions (%d), kept for history:" % len(superseded))
    for row in superseded:
        print("  - %s v%s: %s" % (row["deliverable_id"], row["version"], (root / row["path"]) if row["path"] else row["status"]))
    sources = [p for p in (root / SOURCE_DIR).rglob("*") if p.is_file()] if (root / SOURCE_DIR).is_dir() else []
    by_category = ", ".join("%s=%d" % (c, sum(1 for r in rows if r["category"] == c)) for c in CATEGORIES)
    print("Bundle files:")
    print("  - source manifest: %s (%d records: %s)" % (root / MANIFEST, len(rows), by_category))
    print("  - local source copies: %s (%d files)" % (root / SOURCE_DIR, len(sources)))
    print("  - research profile: %s" % (root / PROFILE_FILE if (root / PROFILE_FILE).is_file() else "not present (legacy bundle)"))
    print("  - deliverable register: %s" % (root / DELIVERABLES if (root / DELIVERABLES).is_file() else "not present"))
    return 0


DOCUMENT_SUFFIXES = {".pdf", ".docx", ".doc", ".html", ".htm", ".md", ".txt", ".epub"}
INVENTORY_LIMIT = 500


def action_inventory(args):
    """Read-only list of the candidate documents of a user folder; copies and writes nothing."""
    folder = Path(args.folder)
    if not folder.is_dir():
        return say_error("folder not found: %s" % folder)
    registered = set()
    if args.bundle:
        _root, manifest = manifest_path(args.bundle)
        if manifest.is_file():
            try:
                registered = {row.get("sha256", "").lower() for row in read_manifest(manifest)}
            except (OSError, ValueError, csv.Error) as exc:
                return say_error(str(exc))
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in DOCUMENT_SUFFIXES)
    print("path | size_bytes | sha256 | registered")
    for path in files[:INVENTORY_LIMIT]:
        digest = sha256_file(path)
        print("%s | %d | %s | %s" % (path.relative_to(folder).as_posix(), path.stat().st_size, digest,
                                     "yes" if digest.lower() in registered else "no"))
    if len(files) > INVENTORY_LIMIT:
        print("... %d more file(s) not listed" % (len(files) - INVENTORY_LIMIT))
    pending = sum(1 for p in files[:INVENTORY_LIMIT] if sha256_file(p).lower() not in registered)
    print("INVENTORY: files=%d not_registered=%d (read-only; nothing was copied or written)" % (len(files), pending))
    return 0


def add_source_fields(parser, category=True):
    parser.add_argument("directory", help="user-supplied research output directory")
    if category:
        parser.add_argument("--category", required=True, choices=CATEGORIES)
    parser.add_argument("--title", required=True)
    parser.add_argument("--access-basis", required=True, choices=("open-access", "user-authorized"))
    parser.add_argument("--approved", action="store_true", help="record that the user approved this batch")
    parser.add_argument("--authors", default="")
    parser.add_argument("--year", default="")
    parser.add_argument("--publisher", default="")
    parser.add_argument("--venue", default="")
    parser.add_argument("--doi", default="")
    parser.add_argument("--work-key", default="", help="stable deduplication key when no DOI exists")
    parser.add_argument("--family-key", default="", help="distinct product-family key for a datasheet")
    parser.add_argument("--url", default="")
    parser.add_argument("--license-notice", default="", help="licence notice; SPDX identifier for an rtl-repo")
    parser.add_argument("--peer-reviewed", default="na", choices=("yes", "no", "na"))
    parser.add_argument("--full-text", default="yes", choices=("yes", "no"))
    parser.add_argument("--revision", default="", help="document revision, or pinned commit hash of an rtl-repo")
    parser.add_argument("--hdl", default="", help="HDL languages of an rtl-repo, e.g. Verilog;SystemVerilog")
    parser.add_argument("--testbench", default="na", choices=("yes", "no", "na"),
                        help="whether the rtl-repo ships a testbench")
    parser.add_argument("--notes", default="")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init", help="create a new empty source bundle")
    init.add_argument("directory")
    init.add_argument("--profile", choices=PROFILES, default="high", help="research profile (R-027)")
    init.add_argument("--mode", choices=MODES, default="documents-first", help="source mode (R-026, R-029)")
    setp = sub.add_parser("set-profile", help="change the research profile or source mode")
    setp.add_argument("directory")
    setp.add_argument("--profile", choices=PROFILES)
    setp.add_argument("--mode", choices=MODES)
    setp.add_argument("--note", default="", help="why the profile or mode changed")
    download = sub.add_parser("download", help="download one approved direct document URL")
    add_source_fields(download)
    download.add_argument("--max-mb", type=int, default=250)
    register = sub.add_parser("register", help="copy one authorized local source file")
    add_source_fields(register)
    register.add_argument("--file", required=True)
    repo = sub.add_parser("add-repo", help="record one approved RTL repository at a pinned commit (no download)")
    add_source_fields(repo, category=False)
    inventory = sub.add_parser("inventory", help="list the documents of a user folder (read-only)")
    inventory.add_argument("folder", help="folder with the documents the user supplied")
    inventory.add_argument("--bundle", help="research directory whose manifest marks the registered files")
    deliv = sub.add_parser("deliverable", help="record one deliverable in the register")
    deliv.add_argument("directory")
    deliv.add_argument("--id", required=True, help="stable deliverable name, e.g. report or block_diagram")
    deliv.add_argument("--kind", required=True, choices=KINDS)
    deliv.add_argument("--status", default="final", choices=STATUSES)
    deliv.add_argument("--path", default="", help="file inside the research directory (final only)")
    deliv.add_argument("--reason", default="", help="why it was not produced or is not applicable")
    listing = sub.add_parser("deliverables", help="list the deliverable register")
    listing.add_argument("directory")
    listing.add_argument("--all", action="store_true", help="also list superseded versions")
    check = sub.add_parser("check", help="audit source thresholds, file integrity and deliverables")
    check.add_argument("directory")
    check.add_argument("--profile", choices=PROFILES, help="override the recorded profile for this check")
    summary = sub.add_parser("summary", help="print what the study produced and where (final step, R-034)")
    summary.add_argument("directory")
    rcheck = sub.add_parser("report-check", help="check the feature ranking, abbreviation and feature glossary tables")
    rcheck.add_argument("directory")
    rcheck.add_argument("--report", required=True, help="report file inside the research directory")
    return parser


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return {"init": action_init, "set-profile": action_set_profile, "download": action_download,
            "register": action_register, "add-repo": action_add_repo, "inventory": action_inventory,
            "deliverable": action_deliverable, "deliverables": action_deliverables,
            "check": action_check, "report-check": action_report_check,
            "summary": action_summary}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
