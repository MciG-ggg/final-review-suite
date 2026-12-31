#!/usr/bin/env python3
"""Build a DOCX/PDF open-book index from a reviewed concepts JSON file."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from datetime import date
from pathlib import Path


def sort_key(value: str) -> str:
    try:
        from pypinyin import lazy_pinyin  # type: ignore

        return " ".join(lazy_pinyin(value)).casefold()
    except Exception:
        return value.casefold()


def load_json(path: str | None) -> dict:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def convert_to_pdf(docx_path: Path, output_dir: Path) -> Path | None:
    soffice = shutil.which("soffice")
    if not soffice:
        return None
    result = subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(output_dir), str(docx_path)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        return None
    pdf_path = output_dir / f"{docx_path.stem}.pdf"
    return pdf_path if pdf_path.exists() else None


def add_sources(paragraph, sources: list[str]) -> None:
    if not sources:
        return
    run = paragraph.add_run("来源：")
    run.bold = True
    paragraph.add_run("; ".join(sources))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concepts", required=True, help="Concept JSON created after model/course understanding")
    parser.add_argument("--summary", help="summary.json from extract_materials.py")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--basename", default="open_book_index")
    args = parser.parse_args()

    from docx import Document  # type: ignore
    from docx.enum.text import WD_BREAK
    from docx.shared import Pt

    concepts_data = load_json(args.concepts)
    summary = load_json(args.summary)
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    concepts = concepts_data.get("concepts", [])
    chapters = concepts_data.get("chapters", [])
    title = concepts_data.get("course_title") or "Open Book Course Index"

    doc = Document()
    styles = doc.styles
    styles["Normal"].font.name = "Arial"
    styles["Normal"].font.size = Pt(10.5)

    doc.add_heading(title, 0)
    doc.add_paragraph(f"Open-book index generated on {date.today().isoformat()}.")
    doc.add_paragraph("Structure: dictionary index followed by chapter / section index.")

    doc.add_heading("Processing Summary", level=1)
    if summary:
        doc.add_paragraph(
            f"Processed files: {summary.get('processed_files', 0)}; "
            f"Skipped files: {summary.get('skipped_files', 0)}; "
            f"Text blocks: {summary.get('block_count', 0)}."
        )
        missing = summary.get("missing_dependencies") or []
        if missing:
            doc.add_paragraph("Missing optional dependencies: " + "; ".join(missing))
        skipped = [f for f in summary.get("files", []) if f.get("status") == "skipped"]
        if skipped:
            doc.add_paragraph("Skipped or limited files:")
            for item in skipped[:20]:
                doc.add_paragraph(f"{Path(item.get('path', '')).name}: {item.get('reason', '')}", style="List Bullet")
    else:
        doc.add_paragraph("No extraction summary was provided.")

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    doc.add_heading("Dictionary Index", level=1)
    for concept in sorted(concepts, key=lambda c: sort_key(c.get("canonical", ""))):
        name = concept.get("canonical", "Untitled concept")
        aliases = concept.get("aliases") or []
        heading = name if not aliases else f"{name}（{', '.join(aliases)}）"
        doc.add_heading(heading, level=2)
        if concept.get("summary"):
            doc.add_paragraph(concept["summary"])
        p = doc.add_paragraph()
        add_sources(p, concept.get("sources") or [])

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    doc.add_heading("Chapter / Section Index", level=1)
    by_name = {c.get("canonical"): c for c in concepts}
    if chapters:
        for chapter in chapters:
            doc.add_heading(chapter.get("title", "Untitled section"), level=2)
            for concept_name in chapter.get("concepts", []):
                concept = by_name.get(concept_name)
                if not concept:
                    continue
                p = doc.add_paragraph(style="List Bullet")
                p.add_run(concept.get("canonical", concept_name)).bold = True
                if concept.get("summary"):
                    p.add_run(": " + concept["summary"])
                if concept.get("sources"):
                    doc.add_paragraph("来源：" + "; ".join(concept["sources"]))
    else:
        grouped: dict[str, list[dict]] = {}
        for concept in concepts:
            grouped.setdefault(concept.get("chapter") or "Unassigned", []).append(concept)
        for chapter_title, items in grouped.items():
            doc.add_heading(chapter_title, level=2)
            for concept in sorted(items, key=lambda c: sort_key(c.get("canonical", ""))):
                p = doc.add_paragraph(style="List Bullet")
                p.add_run(concept.get("canonical", "Untitled concept")).bold = True
                if concept.get("summary"):
                    p.add_run(": " + concept["summary"])

    docx_path = output_dir / f"{args.basename}.docx"
    doc.save(docx_path)
    pdf_path = convert_to_pdf(docx_path, output_dir)
    print(json.dumps({"docx": str(docx_path), "pdf": str(pdf_path) if pdf_path else None}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
