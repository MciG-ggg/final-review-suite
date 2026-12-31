---
name: exam-paper-latex
description: Generate exam papers and answer keys from courseware, lecture notes, syllabi, exam requirements, question banks, rubrics, and LaTeX templates, then compile them to PDF. Use when the user asks to 出卷, 组卷, 命题, 根据课件/考试要求生成试卷, fill a LaTeX exam template, create Chinese or bilingual exam PDFs, produce answer sheets/marking schemes, or validate coverage and difficulty against course materials.
disable-model-invocation: true
---

# Exam Paper LaTeX

## Overview

Create assessment-ready exam artifacts from course materials: analyze scope, design a blueprint, draft questions and solutions, fill a LaTeX template, compile PDF, and verify both content coverage and typesetting.

## Workflow

1. **Collect inputs**
   - Course materials: PDFs, PPTX, DOCX, Markdown, notes, question banks, past exams, or folders.
   - Exam requirements: course name, exam duration, total marks, allowed materials, question types, difficulty mix, chapters covered, language, academic integrity constraints, and whether an answer key is needed.
   - LaTeX template: user-provided `.tex`/`.cls`/assets preferred; otherwise copy `assets/chinese-exam-template.tex` from this skill and fill it.
2. **Extract and index content**
   - Convert course materials into searchable text.
   - Preserve source references by filename and page/slide number whenever possible.
   - Identify examinable concepts, formulas, definitions, examples, algorithms, proofs, and common mistakes.
3. **Build an exam blueprint before writing questions**
   - Create a compact table with topic, source reference, learning objective, question type, marks, difficulty, and expected time.
   - Ensure marks sum to the requested total and time is plausible for the exam duration.
   - If requirements are missing, make conservative defaults and state them in the build notes rather than asking unless the missing item materially changes the exam.
   - For a multi-paper set, build a chapter coverage matrix before drafting. List every chapter in scope. Assign a different knowledge point from each chapter to each paper.
4. **Draft questions**
   - Prefer original questions derived from concepts and examples; do not copy large passages from courseware.
   - Match the required cognitive level: recall, comprehension, application, proof/derivation, design, critique, or calculation.
   - For quantitative questions, verify inputs produce clean, solvable results.
   - Avoid ambiguous wording; define all variables, units, assumptions, and deliverables.
5. **Draft solutions and marking scheme**
   - Provide final answers plus key reasoning steps.
   - For calculation questions, give a complete worked solution: list known quantities, formulas used, substitution steps, intermediate values, units, rounding rules, and the final result.
   - Allocate marks to observable steps.
   - For open-ended questions, include acceptable answer criteria and common partial-credit cases.
6. **Fill and compile the LaTeX**
   - Use the user template exactly when provided; preserve its macros, page geometry, fonts, headers, and class files.
   - Use XeLaTeX for Chinese content unless the template clearly requires another engine.
   - Compile at least twice when references, page numbers, or table of contents are involved.
7. **Verify**
   - Check: total marks, per-section marks, difficulty distribution, topic coverage, source traceability, answer-key consistency, no duplicated questions, no unresolved LaTeX references, no missing assets, and no overfull text that damages readability.
   - For a multi-paper set, check the coverage matrix. Each paper must cover every listed chapter. No two papers can test the same knowledge point in one chapter.
   - Open or render the produced PDF when possible and inspect first page plus representative pages.
   - Iterate until the PDF compiles cleanly and the exam matches the requirements.

## Output Structure

Create a dated working directory unless the user gives one:

```text
exam-paper-YYYYMMDD/
├── sources/              # copied or referenced input materials when appropriate
├── build/
│   ├── blueprint.md
│   ├── extraction-notes.md
│   └── compile.log
├── exam.tex
├── exam.pdf
├── answer-key.tex        # if requested
└── answer-key.pdf        # if requested
```

If the user provides an existing LaTeX project, work in a copy or a clearly named output folder unless they explicitly ask to overwrite it.

## Content Standards

- Keep the exam fair to the supplied materials; do not introduce unsupported external topics unless requested.
- Trace every major question to at least one source topic or requirement in `blueprint.md`.
- Balance question types and difficulty instead of producing only definition questions.
- Use clear, student-facing wording in the exam; keep generation notes out of the final exam PDF.
- For Chinese exams, use Chinese punctuation and terminology consistently; preserve official course terminology from the slides.
- For programming/math exams, include constraints, input/output format, assumptions, and expected precision.
- For calculation-heavy questions, the answer key must show the full process rather than only the final numeric answer.
- For proof questions, specify exactly what may be assumed and what must be shown.
- For multiple choice questions, include plausible distractors and exactly one correct answer unless explicitly multi-select.
- Balance multiple-choice answer keys so A/B/C/D are used in roughly equal counts across the paper. For example, in 20 single-choice questions, target about 5 answers per option; in 10 questions, target about 2-3 answers per option. Do not use an obvious repeating pattern such as ABCDABCD.

## Figure Sourcing for Questions

When a question needs a figure (电路图、函数图像、几何图、统计图、流程图等), do **not** hand-draw with TikZ unless nothing better is available. Use the shared figure extractor:

```bash
python3 ~/.agents/skills/exam-paper-latex/scripts/extract_figure.py \
    --source "第3章_回归分类.pptx" --page 12 \
    --out build/figures/q-func-plot.png
```

The script supports four modes (auto-detected or `--mode`):

| Mode | When | Example |
|---|---|---|
| `pdf-page` | Figure is a page or crop from a PDF textbook/slide | `--source ch5.pdf --page 8 [--bbox x,y,w,h]` |
| `pptx-slide` | Figure is a slide from the source PPT | `--source slide.pptx --page 12` |
| `pptx-media` | Extract embedded images from one slide without LibreOffice | `--mode pptx-media --source slide.pptx --page 12 --out dir/` |
| `local` | Figure already exists on disk as image | `--source /path/to/diagram.png` |
| `url` | Figure comes from the web (Wikipedia, paper PDF, vendor doc) | `--source https://...` |

For each exam figure, record in `build/blueprint.md`:

- source path or URL
- page / slide number (if PDF/PPTX)
- crop bbox (if cropped)
- question(s) that reference it

Default resolution: 200 DPI. Bump to 300 for figures that will be measured against (e.g., a graph where students need to read coordinates).

Do **not** ship questions that depend on figures the agent cannot obtain. Either find a source or rewrite the question as text-only.

See `~/.agents/skills/exam-paper-latex/references/figure-policy.md` for the figure sourcing rules.

## LaTeX Rules

- Prefer `xelatex` for CJK documents and templates using `ctex`.
- Escape LaTeX special characters in generated content: `& % $ # _ { } ~ ^ \`.
- Put long solutions in the answer key, not the exam body, unless the template has solution toggles.
- Keep question text semantic and template-native: use existing environments such as `questions`, `parts`, `solution`, `choice`, or course-specific macros when present.
- Do not replace a provided template with a new one unless it cannot compile and the user did not ask to preserve exact styling.
- If no template exists, use `assets/chinese-exam-template.tex`. It already contains editable exam metadata, choice questions, fill-in-the-blank questions, true/false questions, and long-form questions.

## Recommended Commands

Use local tooling first:

```bash
latexmk -xelatex -interaction=nonstopmode -halt-on-error exam.tex
```

Fallback when `latexmk` is unavailable:

```bash
xelatex -interaction=nonstopmode -halt-on-error exam.tex
xelatex -interaction=nonstopmode -halt-on-error exam.tex
```

For PDF/source extraction, use available command-line tools such as `pdftotext`, `python` libraries, `pandoc`, or bundled document/PDF helpers. Validate extraction quality with spot checks because slide and PDF text order can be lossy.

## When Requirements Are Sparse

Use these defaults and record them in `build/blueprint.md`:

- Total marks: 100
- Duration: 120 minutes
- Difficulty mix: 30% basic, 50% medium, 20% challenging
- Structure: fill-in/short answer for fundamentals, calculation/application questions for core methods, one synthesis question if course material supports it
- Deliverables: exam PDF plus answer-key PDF
- Language: match the user’s request or the dominant language of the course materials

Ask exactly one concise question only when a missing requirement would make the output likely wrong, such as not knowing which course/materials to use, whether solutions should be included, or which template is mandatory.
