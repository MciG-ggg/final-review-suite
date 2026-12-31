# Final Review Suite

Agent Skills for building exam-facing study packages from course materials (PPT / PDF / DOCX):

- **final-review-suite** — orchestrator. Runs the open-book handbook leg and/or the exam + answer-key leg from one set of materials into one dated working directory.
- **open-book-exam-handbook** — printable A4 open-book exam handbook (Markdown → PDF via Pandoc + XeLaTeX).
- **exam-paper-latex** — exam paper + answer key generation with LaTeX templates.
- **open-book-index** — extract course materials to structured text with source labels; optional DOCX/PDF index builder.

Everything is self-contained: the LaTeX exam template, the handbook Pandoc/XeLaTeX header and Lua filter, and the figure-extraction scripts live in this repository.

## Contents

```text
final-review-suite/
├── final-review-suite/          # orchestrator skill
│   ├── SKILL.md
│   └── references/pipeline.md
├── open-book-exam-handbook/     # handbook leg
│   ├── SKILL.md
│   ├── references/extraction-brief.md
│   ├── scripts/build_pdf.sh
│   └── assets/{header.tex,marks.lua}
├── exam-paper-latex/            # exam leg
│   ├── SKILL.md
│   ├── assets/chinese-exam-template.tex
│   ├── agents/openai.yaml
│   ├── scripts/{extract_figure.py,contact_sheet.py}
│   └── references/figure-policy.md
└── open-book-index/             # shared extraction + optional index
    ├── SKILL.md
    ├── references/output-style.md
    └── scripts/{extract_materials.py,build_index_docx.py}
```

## Install

Copy or symlink the four skill directories into your agent's skills directory so they are siblings. The default layout assumed by the instructions is `~/.agents/skills/`:

```bash
git clone https://github.com/MciG-ggg/final-review-suite.git /tmp/final-review-suite
for s in final-review-suite open-book-exam-handbook exam-paper-latex open-book-index; do
  ln -sfn "/tmp/final-review-suite/$s" "$HOME/.agents/skills/$s"
done
```

If your harness reads skills from another directory (e.g. `~/.config/magpie/library/skills`), symlink there as well or adjust the absolute paths in the `SKILL.md` files.

`final-review-suite`'s two legs have `disable-model-invocation: true`; the orchestrator reads their `SKILL.md` by path. Invoke `final-review-suite` directly.

## Requirements

| Tool | Used by | Notes |
|---|---|---|
| `pandoc`, `xelatex` (TeX Live) | handbook PDF | `build_pdf.sh` uses XeLaTeX + xeCJK |
| CJK fonts | handbook / exam PDF | `header.tex` defaults to Noto Serif CJK SC, Heiti SC, STIX Two Text, Menlo; edit to your installed fonts |
| `latexmk` or `xelatex` | exam PDF | XeLaTeX recommended for Chinese (`ctex`) |
| `poppler` (`pdftotext`, `pdfinfo`, `pdftoppm`) | extraction / figures / verification | |
| Python 3 + `PyMuPDF` (`fitz`), `python-pptx`, `Pillow` | extraction / figures | |
| `python-docx`, `pypinyin` | optional index DOCX | |
| `soffice` (LibreOffice) | optional PPTX→PDF for `pptx-slide` mode | `pptx-media` mode works without it |

## Usage

Ask your agent for a full package, e.g.:

- “把 `课程/` 里的课件做成期末复习套件，开卷考场手册 + 模拟卷 + 答案”
- “只出开卷考场手册”
- “只出一套试卷和答案卷”

The suite extracts text once, writes shared `build/priorities.md`, then runs the selected legs in parallel and delivers top-level artifacts plus `中间文件/`.

## LaTeX templates

- Exam paper + answer key: `exam-paper-latex/assets/chinese-exam-template.tex` (XeLaTeX, `ctexart`, editable metadata macros and question/choice/subquestion environments).
- Handbook PDF preamble: `open-book-exam-handbook/assets/header.tex`, plus `marks.lua` for per-chapter running headers and page breaks, driven by `scripts/build_pdf.sh`.

## License

No license file yet. Contact the repository owner before redistributing.
