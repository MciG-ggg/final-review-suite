#!/usr/bin/env python3
"""Extract course materials into structured text blocks with source labels."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import zipfile
from dataclasses import asdict, dataclass
from fnmatch import fnmatch
from pathlib import Path
from typing import Iterable


SUPPORTED = {".pdf", ".ppt", ".pptx", ".doc", ".docx", ".txt", ".md"}
ARCHIVES = {".zip", ".rar", ".7z"}


@dataclass
class TextBlock:
    source_file: str
    source_path: str
    kind: str
    position: int
    position_label: str
    text: str


@dataclass
class FileRecord:
    path: str
    status: str
    reason: str = ""
    output: str = ""
    blocks: int = 0


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def have(name: str) -> bool:
    return shutil.which(name) is not None


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    parent = path.parent
    idx = 2
    while True:
        candidate = parent / f"{stem}-{idx}{suffix}"
        if not candidate.exists():
            return candidate
        idx += 1


def excluded(path: Path, patterns: list[str]) -> bool:
    value = str(path)
    return any(fnmatch(path.name, pattern) or fnmatch(value, pattern) for pattern in patterns)


def discover_inputs(input_path: Path, workdir: Path, records: list[FileRecord], exclude_patterns: list[str]) -> list[Path]:
    staging = ensure_dir(workdir / "staging")
    candidates: list[Path] = []

    roots = [input_path]
    if input_path.is_file():
        roots = [input_path]

    for root in roots:
        if root.is_dir():
            files = [p for p in root.rglob("*") if p.is_file()]
        else:
            files = [root]

        for file_path in files:
            if excluded(file_path, exclude_patterns):
                records.append(FileRecord(str(file_path), "skipped", "excluded by pattern"))
                continue
            suffix = file_path.suffix.lower()
            if suffix in ARCHIVES:
                extracted = staging / f"archive_{file_path.stem}"
                extracted = unique_path(extracted)
                ensure_dir(extracted)
                if suffix == ".zip":
                    try:
                        with zipfile.ZipFile(file_path) as zf:
                            zf.extractall(extracted)
                        records.append(FileRecord(str(file_path), "extracted", output=str(extracted)))
                        candidates.extend([p for p in extracted.rglob("*") if p.is_file()])
                    except Exception as exc:  # noqa: BLE001
                        records.append(FileRecord(str(file_path), "skipped", f"zip extraction failed: {exc}"))
                elif suffix == ".7z" and have("7z"):
                    result = run(["7z", "x", f"-o{extracted}", str(file_path)])
                    if result.returncode == 0:
                        records.append(FileRecord(str(file_path), "extracted", output=str(extracted)))
                        candidates.extend([p for p in extracted.rglob("*") if p.is_file()])
                    else:
                        records.append(FileRecord(str(file_path), "skipped", result.stderr.strip() or "7z extraction failed"))
                elif suffix == ".rar" and have("unrar"):
                    result = run(["unrar", "x", "-o+", str(file_path), str(extracted)])
                    if result.returncode == 0:
                        records.append(FileRecord(str(file_path), "extracted", output=str(extracted)))
                        candidates.extend([p for p in extracted.rglob("*") if p.is_file()])
                    else:
                        records.append(FileRecord(str(file_path), "skipped", result.stderr.strip() or "rar extraction failed"))
                else:
                    records.append(FileRecord(str(file_path), "skipped", f"missing extractor for {suffix}"))
            else:
                candidates.append(file_path)

    return [p for p in candidates if p.suffix.lower() in SUPPORTED]


def convert_with_soffice(path: Path, outdir: Path, target: str) -> Path | None:
    if not have("soffice"):
        return None
    before = set(outdir.iterdir()) if outdir.exists() else set()
    ensure_dir(outdir)
    result = run(["soffice", "--headless", "--convert-to", target, "--outdir", str(outdir), str(path)])
    if result.returncode != 0:
        return None
    after = set(outdir.iterdir())
    created = sorted(after - before, key=lambda p: p.stat().st_mtime, reverse=True)
    if created:
        return created[0]
    expected = outdir / f"{path.stem}.{target.split(':')[0]}"
    return expected if expected.exists() else None


def split_text_pages(raw: str) -> list[str]:
    pages = raw.split("\f")
    if len(pages) == 1:
        return [raw.strip()] if raw.strip() else []
    return [p.strip() for p in pages if p.strip()]


def extract_pdf(path: Path, text_dir: Path) -> list[TextBlock]:
    blocks: list[TextBlock] = []
    raw = ""
    if have("pdftotext"):
        result = run(["pdftotext", "-layout", str(path), "-"])
        if result.returncode == 0:
            raw = result.stdout

    if not raw.strip():
        try:
            import fitz  # type: ignore

            doc = fitz.open(path)
            pages = []
            for page in doc:
                pages.append(page.get_text("text"))
            raw = "\f".join(pages)
        except Exception:
            raw = ""

    pages = split_text_pages(raw)
    for idx, text in enumerate(pages, start=1):
        clean = normalize_text(text)
        if clean:
            blocks.append(TextBlock(path.name, str(path), "pdf", idx, f"{path.name}: PDF第{idx}页", clean))

    (text_dir / f"{safe_name(path)}.txt").write_text(raw, encoding="utf-8", errors="ignore")
    return blocks


def extract_plain(path: Path, text_dir: Path) -> list[TextBlock]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    clean = normalize_text(text)
    (text_dir / f"{safe_name(path)}.txt").write_text(text, encoding="utf-8", errors="ignore")
    if not clean:
        return []
    return [TextBlock(path.name, str(path), "text", 1, f"{path.name}: text", clean)]


def extract_docx(path: Path, text_dir: Path, converted_dir: Path) -> list[TextBlock]:
    if path.suffix.lower() == ".doc":
        converted = convert_with_soffice(path, converted_dir, "docx")
        if converted is None:
            return []
        path = converted

    text = ""
    try:
        from docx import Document  # type: ignore

        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        text = "\n".join(parts)
    except Exception:
        text = ""

    clean = normalize_text(text)
    (text_dir / f"{safe_name(path)}.txt").write_text(text, encoding="utf-8", errors="ignore")
    if not clean:
        return []
    return [TextBlock(path.name, str(path), "docx", 1, f"{path.name}: DOCX", clean)]


def extract_presentation(path: Path, text_dir: Path, converted_dir: Path) -> list[TextBlock]:
    # Convert slides to PDF first because it preserves slide boundaries well through pdftotext form feeds.
    pdf = convert_with_soffice(path, converted_dir, "pdf")
    if pdf is None or not pdf.exists():
        return []
    raw = ""
    if have("pdftotext"):
        result = run(["pdftotext", "-layout", str(pdf), "-"])
        if result.returncode == 0:
            raw = result.stdout
    if not raw.strip():
        return []
    slides = split_text_pages(raw)
    blocks = []
    for idx, text in enumerate(slides, start=1):
        clean = normalize_text(text)
        if clean:
            blocks.append(TextBlock(path.name, str(path), "slide", idx, f"{path.name}: slide {idx}", clean))
    (text_dir / f"{safe_name(path)}.txt").write_text(raw, encoding="utf-8", errors="ignore")
    return blocks


def normalize_text(text: str) -> str:
    lines = [" ".join(line.split()) for line in text.replace("\x00", " ").splitlines()]
    lines = [line for line in lines if line]
    return "\n".join(lines).strip()


def safe_name(path: Path) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in path.name)


def summarize_missing_deps() -> list[str]:
    missing = []
    for tool, purpose in [
        ("soffice", "convert PPT/PPTX/DOC/DOCX and generate PDFs"),
        ("pdftotext", "extract page-preserving PDF text"),
        ("tesseract", "OCR scanned PDFs or image-only slides"),
        ("7z", "extract .7z archives"),
        ("unrar", "extract .rar archives"),
    ]:
        if not have(tool):
            missing.append(f"{tool}: needed to {purpose}")
    return missing


def low_text_warning(path: Path, blocks: Iterable[TextBlock]) -> str:
    total = sum(len(block.text) for block in blocks)
    if path.suffix.lower() == ".pdf" and total < 100:
        return "very little extractable text; OCR may be required"
    if path.suffix.lower() in {".ppt", ".pptx"} and total < 100:
        return "very little extractable slide text; visual inspection or OCR may be required"
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Course file, folder, or archive")
    parser.add_argument("--output-workdir", required=True, help="Directory for extracted artifacts")
    parser.add_argument(
        "--exclude-pattern",
        action="append",
        default=[],
        help="Glob pattern to exclude from processing. Can be repeated, e.g. '*索引.pdf'.",
    )
    args = parser.parse_args()

    input_path = Path(args.input).expanduser().resolve()
    workdir = Path(args.output_workdir).expanduser().resolve()
    text_dir = ensure_dir(workdir / "extracted_text")
    converted_dir = ensure_dir(workdir / "converted")
    ensure_dir(workdir)

    if not input_path.exists():
        print(f"Input not found: {input_path}", file=sys.stderr)
        return 2

    records: list[FileRecord] = []
    blocks: list[TextBlock] = []
    files = discover_inputs(input_path, workdir, records, args.exclude_pattern)

    for path in sorted(files, key=lambda p: str(p).lower()):
        suffix = path.suffix.lower()
        file_blocks: list[TextBlock] = []
        try:
            if suffix == ".pdf":
                file_blocks = extract_pdf(path, text_dir)
            elif suffix in {".ppt", ".pptx"}:
                file_blocks = extract_presentation(path, text_dir, converted_dir)
            elif suffix in {".doc", ".docx"}:
                file_blocks = extract_docx(path, text_dir, converted_dir)
            elif suffix in {".txt", ".md"}:
                file_blocks = extract_plain(path, text_dir)
            reason = low_text_warning(path, file_blocks)
            status = "processed" if file_blocks else "skipped"
            if not file_blocks and not reason:
                reason = "no extractable text or conversion failed"
            records.append(FileRecord(str(path), status, reason=reason, blocks=len(file_blocks)))
            blocks.extend(file_blocks)
        except Exception as exc:  # noqa: BLE001
            records.append(FileRecord(str(path), "skipped", reason=f"extraction error: {exc}"))

    materials = {
        "input": str(input_path),
        "workdir": str(workdir),
        "blocks": [asdict(block) for block in blocks],
    }
    summary = {
        "input": str(input_path),
        "processed_files": sum(1 for r in records if r.status == "processed"),
        "skipped_files": sum(1 for r in records if r.status == "skipped"),
        "extracted_archives": sum(1 for r in records if r.status == "extracted"),
        "block_count": len(blocks),
        "missing_dependencies": summarize_missing_deps(),
        "files": [asdict(r) for r in records],
    }

    (workdir / "materials.json").write_text(json.dumps(materials, ensure_ascii=False, indent=2), encoding="utf-8")
    (workdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"materials": str(workdir / "materials.json"), "summary": str(workdir / "summary.json"), "blocks": len(blocks)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
