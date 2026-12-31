#!/usr/bin/env python3
"""Validate build/coverage.csv against the source page inventory.

One CSV row per source page:  file,page,status,covered_in,note

  status      covered | duplicate | administrative | blank
  covered_in  where the page's content landed (e.g. "ch3 §3.1", "exam Q12");
              for duplicate use "<file>:<page>" pointing at a covered row

Usage:
  validate_coverage.py --workdir <期末复习-YYYYMMDD> --init
  validate_coverage.py --workdir <期末复习-YYYYMMDD>

Exit code 0 = ledger complete and consistent, 1 = errors.
"""
import argparse
import csv
import json
import pathlib
import re
import subprocess
import sys
import zipfile

FIELDS = ["file", "page", "status", "covered_in", "note"]
STATUSES = {"covered", "duplicate", "administrative", "blank"}


def find_dir(workdir, name):
    for cand in (workdir / name, workdir / "中间文件" / name):
        if cand.is_dir():
            return cand
    return None


def pdf_pages(path):
    try:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import fitz  # PyMuPDF
        with fitz.open(path) as doc:
            return doc.page_count
    except Exception:
        pass
    try:
        out = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True, check=True).stdout
        m = re.search(r"^Pages:\s+(\d+)", out, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def pptx_pages(path):
    with zipfile.ZipFile(path) as z:
        return sum(1 for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n))


def inventory(sources, page_counts):
    """Return ({filename: page_count}, [unchecked files])."""
    counts, unchecked = {}, []
    for p in sorted(sources.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        if p.suffix.lower() == ".pdf":
            n = pdf_pages(p)
        elif p.suffix.lower() == ".pptx":
            try:
                n = pptx_pages(p)
            except Exception:
                n = None
        else:
            n = None
        if n is None and p.name in page_counts:
            n = int(page_counts[p.name])
        if n is None:
            unchecked.append(p.name)
        else:
            counts[p.name] = n
    return counts, unchecked


def write_skeleton(path, counts):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for name, n in counts.items():
            for page in range(1, n + 1):
                w.writerow({"file": name, "page": page, "status": "", "covered_in": "", "note": ""})
    print(f"wrote skeleton: {path} ({sum(counts.values())} rows) — fill status/covered_in then re-run without --init")


def validate(path, counts, unchecked):
    errors, rows = [], []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            print(f"ERROR: header must be exactly {','.join(FIELDS)}; got {reader.fieldnames}", file=sys.stderr)
            return 1
        rows = list(reader)

    seen, by_key = {}, {}
    for i, r in enumerate(rows, start=2):
        key = (r["file"], r["page"])
        if key in seen:
            errors.append(f"line {i}: duplicate row for {key}")
        seen[key] = r
        by_key[f"{r['file']}:{r['page']}"] = r

    for i, r in enumerate(rows, start=2):
        f, pg, st, ci = r["file"], r["page"], r["status"].strip(), r["covered_in"].strip()
        where = f"line {i} ({f}:{pg})"
        if f not in counts:
            errors.append(f"{where}: unknown file (not in sources inventory)")
        elif not pg.isdigit() or not (1 <= int(pg) <= counts[f]):
            errors.append(f"{where}: page out of range 1..{counts[f]}")
        if st not in STATUSES:
            errors.append(f"{where}: status '{st}' not in {sorted(STATUSES)}")
            continue
        if st in ("covered", "duplicate") and not ci:
            errors.append(f"{where}: status={st} needs covered_in")
        if st == "duplicate":
            m = re.fullmatch(r"(.+):(\d+)", ci)
            if not m:
                errors.append(f"{where}: duplicate covered_in must be '<file>:<page>', got '{ci}'")
            else:
                tgt = by_key.get(f"{m.group(1)}:{m.group(2)}")
                if tgt is None or tgt["status"].strip() != "covered":
                    errors.append(f"{where}: duplicate target {ci} is not a covered row")

    for name, n in counts.items():
        for pg in range(1, n + 1):
            if (name, str(pg)) not in seen:
                errors.append(f"missing row: {name}:{pg}")

    total = sum(counts.values())
    got = sum(1 for r in rows if r["status"].strip() in STATUSES)
    tally = {s: sum(1 for r in rows if r["status"].strip() == s) for s in sorted(STATUSES)}
    print(f"coverage: {got}/{total} pages classified; " + ", ".join(f"{k}={v}" for k, v in tally.items()))
    if unchecked:
        print("note: no page count for " + ", ".join(unchecked) + " (pass --page-counts file.json if they need rows)")
    for e in errors[:50]:
        print("ERROR: " + e, file=sys.stderr)
    if len(errors) > 50:
        print(f"... {len(errors) - 50} more errors", file=sys.stderr)
    print("OK" if not errors else f"FAILED: {len(errors)} error(s)")
    return 0 if not errors else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workdir", default=".", help="期末复习-YYYYMMDD directory")
    ap.add_argument("--sources", help="default: <workdir>/sources or <workdir>/中间文件/sources")
    ap.add_argument("--coverage", help="default: <workdir>/build/coverage.csv or <workdir>/中间文件/build/coverage.csv")
    ap.add_argument("--page-counts", help="JSON {filename: page_count} for files without a built-in count")
    ap.add_argument("--init", action="store_true", help="write a blank skeleton from the page inventory")
    a = ap.parse_args()

    workdir = pathlib.Path(a.workdir).resolve()
    sources = pathlib.Path(a.sources).resolve() if a.sources else find_dir(workdir, "sources")
    if sources is None:
        print("ERROR: sources directory not found (use --sources)", file=sys.stderr)
        return 1
    coverage = pathlib.Path(a.coverage) if a.coverage else (find_dir(workdir, "build") or workdir) / "coverage.csv"
    page_counts = json.loads(pathlib.Path(a.page_counts).read_text()) if a.page_counts else {}

    counts, unchecked = inventory(sources, page_counts)
    if a.init:
        write_skeleton(coverage, counts)
        return 0
    if not coverage.is_file():
        print(f"ERROR: {coverage} not found (run with --init first)", file=sys.stderr)
        return 1
    return validate(coverage, counts, unchecked)


if __name__ == "__main__":
    sys.exit(main())
