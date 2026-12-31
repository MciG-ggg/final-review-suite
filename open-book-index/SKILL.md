---
name: open-book-index
description: "Use this skill whenever the user gives course materials, lecture slides, PDFs, Word files, or compressed course folders and wants an open-book exam index, searchable concept dictionary, glossary with page references, study-material index, knowledge-point index, or PPT/PDF-to-index document. This skill should trigger for requests like making an index for courseware, extracting key concepts from lecture materials, producing a docx/pdf open-book reference, sorting terms alphabetically, or mapping concepts to slide/PDF pages, even if the user does not explicitly say 'skill'."
---

# Open Book Index

Create a polished open-book exam index from course materials. The expected final deliverables are a Word document (`.docx`) and a matching PDF converted from that Word document.

This skill is for understanding course content and producing a useful reference document. Do not treat it as a keyword-frequency task. Use extraction tools to preserve source locations, then use course-level understanding to decide which concepts matter, merge aliases, and write concise exam-useful explanations.

## Default Output

Unless the user explicitly asks for a different structure, produce a single deliverable:

- **Chapter or section index**: the course knowledge organized by the course's chapter/module structure, with each chapter's key terms introduced under the chapter that owns them.

Each entry should use an exam quick-reference style:

- Concept or term name.
- Aliases, abbreviations, and English/Chinese equivalents when useful.
- 1-3 sentence knowledge point summary covering definition, purpose, key formula/condition, common distinction, or application.
- Source positions using file-first references such as `第2章_回归分类.pptx: slide 12` or `chapter3.pdf: PDF第8页`.

Prefer `.docx` as the primary artifact. Convert it to `.pdf` with LibreOffice/`soffice` after creating it. Include a short processing summary listing processed files, skipped files, OCR issues, and missing dependencies.

## Workflow

### 1. Clarify only when needed

Proceed with the defaults when the user simply asks for an open-book index. Ask a short question only when the user explicitly wants to choose among materially different outputs, such as:

- Extremely short index vs full review notes.
- Adding an extra dictionary/keyword index on top of the chapter index.
- A specific course scope when the folder contains multiple unrelated courses.

Default choices:

- Structure: chapter/section index only (per-chapter term introductions).
- Detail: exam quick-reference, 1-3 sentences per entry.
- Source label: file-first page/slide references.
- OCR: attempt to configure/use available OCR; if unavailable, document the limitation.

### 2. Prepare source text with the bundled script

Use the bundled extraction script first. It standardizes file discovery, archive handling, conversions, text blocks, and source labels.

```bash
python3 scripts/extract_materials.py \
  --input "/path/to/course-materials" \
  --output-workdir "/path/to/workdir"
```

If the folder contains a user-provided reference index or answer sample that should guide style but should not be treated as course source material, exclude it:

```bash
python3 scripts/extract_materials.py \
  --input "/path/to/course-materials" \
  --output-workdir "/path/to/workdir" \
  --exclude-pattern "*索引.pdf"
```

Expected output:

- `materials.json`: structured text blocks with file names, page/slide numbers, and text.
- `summary.json`: processed/skipped file summary and missing dependency notes.
- `extracted_text/`: plain-text views for quick inspection.
- `converted/`: generated PDFs/docx files used during extraction.

If the script reports scanned/low-text files and OCR tools are missing, install/configure OCR if the environment allows it. On macOS, typical options are:

```bash
brew install tesseract tesseract-lang
```

If installation is not possible, continue with extractable files and clearly report which files need OCR.

### 3. Understand the course before listing terms

Read `materials.json` and inspect representative text files. Build a course map first:

- Course title or domain.
- Chapter/module titles in order.
- Main algorithms, theories, formulas, methods, evaluation metrics, assumptions, and comparisons.
- Repeated terms and alias groups.

Then extract the knowledge list using course understanding:

- Include concepts a student would look up during an open-book exam.
- Include core formulas, model assumptions, algorithm steps, pros/cons, common failure modes, and evaluation criteria.
- Merge aliases such as `Support Vector Machine`, `SVM`, and `支持向量机`.
- Keep page/slide references from the extracted source blocks.
- Filter generic headings such as introduction, background, summary, example, application, advantage, disadvantage, unless they are attached to a specific concept.

Do not simply use headings or keyword frequency as the final index. Headings are useful cues, not the result.

### 4. Organize by chapter

- Follow the chapter/module order implied by file names and slide titles.
- If the course has no clear chapters, group by topical clusters inferred from the material.
- Place every key term under the chapter that owns it; do not float terms outside their chapter.
- Keep aliases under the canonical concept name within the same chapter; do not create duplicate rows for the same concept unless the aliases are genuinely different exam lookup targets.
- If the user later asks for a separate dictionary/keyword index, add a `pypinyin`-based sort layer at that point and document the fallback in the processing summary.

### 5. Generate the DOCX and PDF

Create a professional `.docx` with:

- Title page: course/material name and generation date.
- Processing summary: files processed, skipped, OCR limitations, output structure.
- Table of contents if practical.
- Chapter/section index, with each chapter's terms introduced under that chapter.

Use tables sparingly. Long concept explanations are often more readable as heading + paragraph + source line. Keep the document dense enough for open-book use.

After drafting the concept list, save it as `concepts.json` using the recommended intermediate data shape, then use the bundled builder:

```bash
python3 scripts/build_index_docx.py \
  --concepts "/path/to/concepts.json" \
  --summary "/path/to/summary.json" \
  --output-dir "/path/to/output" \
  --basename "open_book_index"
```

After creating the Word document, convert it to PDF:

```bash
soffice --headless --convert-to pdf --outdir "/path/to/output" "/path/to/open_book_index.docx"
```

Validate final artifacts:

- `.docx` opens or can be parsed by `python-docx`.
- `.pdf` exists and has nonzero pages.
- A sample of entries includes correct file/page or file/slide references.
- The chapter section follows course order.
- Every term appears under the chapter that owns it, with no orphaned term.

## Recommended Intermediate Data Shape

Use a structured concept list before writing the DOCX:

```json
{
  "course_title": "Machine Learning",
  "concepts": [
    {
      "canonical": "支持向量机",
      "aliases": ["SVM", "Support Vector Machine"],
      "category": "algorithm",
      "summary": "最大化分类间隔的监督学习方法，可通过核函数处理非线性分类。",
      "sources": ["第6章_支持向量机_终.ppt: slide 3", "第6章_支持向量机_终.ppt: slide 18"],
      "chapter": "第6章：支持向量机"
    }
  ],
  "chapters": [
    {"title": "第6章：支持向量机", "concepts": ["支持向量机"]}
  ]
}
```

## Edge Cases

- **Compressed input**: Extract archives into the workdir and process the extracted folder. Preserve original archive names in the summary.
- **Legacy `.ppt` files**: Convert with `soffice` before extracting text. If conversion fails, report the file and continue.
- **PDF page labels**: Use physical PDF page numbers (`PDF第N页`) unless the user provides a different page-label policy.
- **Slides with little text but important diagrams**: Convert slides to PDF/images if needed, inspect visually, and describe important diagram concepts with source slide references.
- **Multiple courses in one folder**: If the split is obvious, create separate sections; if not obvious, ask whether to split or combine.
- **Reference index supplied by user**: Treat it as a style/coverage sample unless the user explicitly says it is the answer key.

## Final Response

When finished, give the user:

- Absolute paths to the `.docx` and `.pdf`.
- A short summary of processed/skipped files.
- Any OCR or dependency limitations.
- A note about whether the output used the default chapter-only structure or a user-specified structure (e.g. an additional dictionary index).
