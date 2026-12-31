# Exam Paper LaTeX Skill

Agent skill for generating exam papers and answer keys from courseware, exam requirements, question banks, rubrics, and LaTeX templates, then compiling them to PDF.

## Usage

Invoke the skill as `exam-paper-latex`, or let `final-review-suite` call it as the exam leg.

If no external template is provided, the skill uses `assets/chinese-exam-template.tex`, which includes sections for multiple choice, fill-in-the-blank, true/false, and long-form questions.

## Files

- `SKILL.md` — skill trigger metadata and workflow instructions
- `assets/chinese-exam-template.tex` — default Chinese XeLaTeX exam template
- `agents/openai.yaml` — Codex UI metadata
- `scripts/extract_figure.py` — figure extractor (`pdf-page`, `pptx-slide`, `pptx-media`, `local`, `url`)
- `scripts/contact_sheet.py` — contact sheet builder for reviewing candidate figures
- `references/figure-policy.md` — figure sourcing rules
