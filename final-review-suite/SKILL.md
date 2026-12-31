---
name: final-review-suite
description: "Orchestrator for open-book exam packages. Runs the printable A4 handbook leg (open-book-exam-handbook) and/or the exam paper + answer key leg (exam-paper-latex) from one set of course materials into one dated working directory. Use when the user asks for 期末复习套件, 开卷考场手册+试卷, 考场手册和试卷一起出, or wants a coherent dated review package. Blog 讲义 is not part of this suite; use review-notes-pdf separately when the user wants a published blog note."
---

# Final Review Suite (期末复习套件)

## Overview

Two exam-facing legs from one course-material folder:

1. **开卷考场手册** — self-contained printable A4 Markdown + PDF via
   `open-book-exam-handbook`, landing in `<workdir>/handbook/`
2. **试卷 PDF + 答案 PDF** — via `exam-paper-latex`, landing in `<workdir>/`

“全套” defaults to both legs. A user who asks for only the handbook or only the
exam gets that leg only; a request for a blog 讲义 goes to `review-notes-pdf`
directly (it is outside this suite).

**Internal legs are hidden from the agent's skill list.** Both
`open-book-exam-handbook` and `exam-paper-latex` have
`disable-model-invocation: true`; do not expect to find them via the skill
router. The agent must read their instructions directly by path:

- handbook leg: `~/.agents/skills/open-book-exam-handbook/SKILL.md`
  + `~/.agents/skills/open-book-exam-handbook/references/extraction-brief.md`
- exam leg: `~/.agents/skills/exam-paper-latex/SKILL.md`

They remain user-invocable by name, but the agent reaches them only through
this suite or explicit file reads.

## Pipeline

```text
course-materials/  (user input)
    │
    ▼
[1] open-book-index/scripts/extract_materials.py
    → <workdir>/build/extraction.json   (text + source labels)
    │
    ├──────────────────────────────┐
    ▼                              ▼
[2] open-book-exam-handbook      [3] exam-paper-latex
    → handbook/parts/chN.md          → build/blueprint.md
    → handbook/ppt_figs/             → exam.tex / exam.pdf
    → handbook/<课程名>.md           → answer-key.tex / answer-key.pdf
    → handbook/<课程名>_A4打印版.pdf
    │                              │
    └──────────────┬───────────────┘
                   ▼
          <workdir>/ verify & deliver
```

Figure handling:
- handbook leg exports original PPT/PDF pages into `handbook/ppt_figs/` so the
  Markdown + PDF pair is portable.
- exam leg uses `exam-paper-latex/scripts/extract_figure.py` and writes
  question figures into `build/figures/`.
- `review-notes-pdf` is not a leg of this suite; it remains the standalone blog
  handout generator.

See `references/pipeline.md` for exact CLI calls and timing.

## When to use

Trigger when the user asks for any of:

- 期末复习套件 / 期末复习全套 / 一站式复习资料
- “开卷考场手册 + 试卷一起出”
- “考场手册和试卷打包给我”
- “按开卷手册复习，再给我一套模拟卷”

Do **not** route through the suite when the user wants only one artifact:
- open-book exam handbook only → `open-book-exam-handbook`
- exam only → `exam-paper-latex`
- keyword index → `open-book-index`
- blog 讲义 / 课程笔记 → `review-notes-pdf`（独立 skill，不属于本套件）

## Required inputs

- A folder (or `.zip`) of `.pptx` / `.pdf` / `.docx` materials.
- Which legs to run (default for “全套”: handbook + exam).
- For the handbook leg: exam priorities / teacher hints (high-probability
  chapters or question types, skipped sections, whether experiments are
  included). If absent, infer from materials and record assumptions in
  `build/priorities.md`.
- For the exam leg: total marks, duration, question-type mix, language,
  whether answer key is needed. If absent, ask one short question; if user says
  “你定”, use `exam-paper-latex` defaults (100 marks, 120 min).

## Workflow

1. **Create working directory** `期末复习-YYYYMMDD/`. If the course materials
   come from `~/Documents/School/课程/<课程名>/`, create the dated package
   directly inside that course folder; otherwise under the user's cwd (or the
   materials parent). Create subdirs `sources/`, `build/`, `build/figures/`,
   `handbook/`.
2. **Copy source materials into `sources/`** (preserve original filenames so
   source citations stay readable). Or symlink if user wants to avoid
   duplication.
3. **Extract text once** via `open-book-index/scripts/extract_materials.py`.
   Both legs reuse it — do NOT extract separately per leg.
   Output goes to `build/extraction.json`.
4. **Write exam priorities** to `build/priorities.md`: teacher/recording
   emphasis, likely big questions, skipped sections, whether experiments are
   included, and warnings such as “don't mix X with Y”. Both legs read this.
5. **Run the handbook leg** (if selected; internal skill hidden from the
   agent list):
   - Read `~/.agents/skills/open-book-exam-handbook/SKILL.md` and
     `~/.agents/skills/open-book-exam-handbook/references/extraction-brief.md`
     directly by path.
   - Per chapter, read source text and visually inspect image pages; write
     `handbook/parts/chN.md` + `chN.quick.md` with the six-part self-contained
     template.
   - Export key PPT/PDF original figures to `handbook/ppt_figs/chNN_pMM.png`
     (never redraw key diagrams); inspect each image visually.
   - Assemble `handbook/<课程名>开卷考场实战手册.md`: Part 0 quick tables and
     likely big questions, chapters in PPT order, Appendix A high-frequency
     selection/short-answer templates.
   - Build PDF:
     ```bash
     ~/.agents/skills/open-book-exam-handbook/scripts/build_pdf.sh \
       "handbook/<课程名>开卷考场实战手册.md" \
       "handbook/<课程名>开卷考场实战手册_A4打印版.pdf" \
       "<课程名> · 开卷考场实战手册"
     ```
   - Verify A4 page size, TOC page numbers, running header/footer, Chinese
     glyphs, no missing images, and page-count discipline.
6. **Run the exam leg** (if selected; internal skill hidden from the
   agent list):
   - Read `~/.agents/skills/exam-paper-latex/SKILL.md` directly by path.
   - Build blueprint in `build/blueprint.md`; reuse `build/priorities.md`.
   - Draft questions and mark answers.
   - Extract question figures into `build/figures/` with
     `exam-paper-latex/scripts/extract_figure.py`.
   - Fill `exam-paper-latex/assets/chinese-exam-template.tex` or user template
     and the answer-key template; compile with `latexmk -xelatex` or `xelatex`.
7. **Verify and deliver:**
   - Handbook: `pdfinfo` shows A4, TOC/headers/footers correct, no missing
     characters or broken images; Markdown and PDF in `handbook/`.
     PDF 必须由 Markdown 经 `build_pdf.sh` 构建。
   - Exam: `exam.pdf` and `answer-key.pdf` compile cleanly; totals match spec;
     PDFs newer than their `.tex` sources.
   - Spot-check the first page and one figure/table page of each PDF.
8. **整理交付目录（必须做，不能把中间产物留在顶层）**：
   - 顶层只留 4 个文件：
     - `<课程名>开卷考场实战手册.md`
     - `<课程名>开卷考场实战手册_A4打印版.pdf`
     - `<课程名>开卷考场实战手册_试卷.pdf`
     - `<课程名>开卷考场实战手册_试卷答案.pdf`
   - 其余全部移入 `<workdir>/中间文件/`：`exam.tex`、`answer-key.tex` 及
     `.aux/.log/.xdv/.fls/.fdb_latexmk`、`build/`、`sources/`、
     `handbook/`（即 `parts/` 与 `ppt_figs/`）。
   - 把顶层 Markdown 的图片引用从 `ppt_figs/...` 改写为
     `中间文件/handbook/ppt_figs/...`，并校验所有相对链接存在。
   - `exam.tex` 与 `build/` 一起留在 `中间文件/` 内，保证
     `build/figures/...` 相对路径仍可重编译。
   - 若只要其中一腿：只放该腿的顶层文件，命名规则不变（无试卷则无
     试卷/答案两份）。

## Output Structure

最终交付（`期末复习-YYYYMMDD/` 放在对应课程文件夹下，顶层只有 4 个交付文件）：

```text
期末复习-YYYYMMDD/
├── <课程名>开卷考场实战手册.md
├── <课程名>开卷考场实战手册_A4打印版.pdf
├── <课程名>开卷考场实战手册_试卷.pdf
├── <课程名>开卷考场实战手册_试卷答案.pdf
└── 中间文件/
    ├── exam.tex / answer-key.tex   # + .aux / .log / .xdv 等编译产物
    ├── build/
    │   ├── extraction.json         # from open-book-index
    │   ├── extraction-notes.md
    │   ├── priorities.md
    │   ├── blueprint.md
    │   ├── figures/                # exam figures
    │   ├── handbook-build-notes.md
    │   └── exam-verification.md
    ├── sources/                    # copied materials (filename preserved)
    └── handbook/
        ├── parts/                  # per-chapter drafts chN.md + quick
        └── ppt_figs/               # original PPT/PDF figures for handbook
```

命名规则：试卷与答案沿用讲义同名主干（`<课程名>开卷考场实战手册`），
末尾分别加 `_试卷`、`_试卷答案`。若只出其中一腿，则只保留对应文件。
顶层 Markdown 内的图片路径为 `中间文件/handbook/ppt_figs/...`。

## 并行执行与 review（默认做法）

多门课或多条腿时，主代理先完成共享前置（建目录、拷贝 `sources/`、
`extract_materials.py`、`priorities.md`）。这些必须先由主代理做完，不能交给
子代理各自跑，避免各腿用不同抽取快照或不同考情口径。

之后并行派执行子代理，每个子代理独占一个 workdir 或一条腿，互不改文件：

- 按「课程 × leg」分片：每门课一个 handbook 代理 + 一个 exam 代理。
- 子代理任务必须写全：要读取的 skill 绝对路径、workdir、输入/输出路径、
  命名规则、验证要求与交付结构；子代理没有当前对话上下文。
- 交付后派只读 review 子代理，每门课至少覆盖「内容正确性」与「PDF 版式」
  两个维度。review 输出按 BLOCKER / MAJOR / MINOR 分级，每条附文件+行号或
  页码、错误内容、源课件证据（文件+页码）与具体修法。
- 由原执行子代理逐项修复并重编，主代理做最后一轮验收：A4、无缺字/Overfull、
  分值合计正确、题号一一对应、PDF 时间戳晚于 `.tex`、顶层文件与命名符合
  上面的交付规则。
- 若 `reviewer` 子代理因模型配额/失败不可用，改用默认 `task` 子代理执行同样
  的只读复核；不要因 review 缺失而带病交付。
- review 指出的跨腿冲突必须修并统一：例如手册与答案卷的旋转矩阵约定、
  HBase 寻址链路、开卷/闭卷口径、公式符号版本。

## Sub-skill routing cheat-sheet

| When agent needs to… | Use skill / script |
|---|---|
| Extract text from PPT/PDF/DOCX | `open-book-index` |
| Build printable open-book handbook | read `~/.agents/skills/open-book-exam-handbook/SKILL.md` + `references/extraction-brief.md` |
| Build handbook A4 PDF | `open-book-exam-handbook/scripts/build_pdf.sh` |
| Extract / download an exam figure | `~/.agents/skills/exam-paper-latex/scripts/extract_figure.py` |
| Write exam questions + answer key | read `~/.agents/skills/exam-paper-latex/SKILL.md` |
| Choose exam template | `~/.agents/skills/exam-paper-latex/assets/chinese-exam-template.tex` |
| Compile exam | `latexmk -xelatex` (per `exam-paper-latex`) |
| Figure source policy | `~/.agents/skills/exam-paper-latex/references/figure-policy.md` |
| Blog 讲义（不在本套件内） | `review-notes-pdf` |

## What this skill is NOT

- Not a blog-note generator — blog 讲义 is a separate `review-notes-pdf` workflow.
- Not a single-doc generator — it **delegates** to open-book-exam-handbook and
  exam-paper-latex.
- Not a fast path — extract once and reuse; do not run separate extraction
  snapshots per leg.
- Not an arbiter — if legs disagree on a fact (definition, formula, address),
  reconcile before delivery; `build/priorities.md` and source pages are the
  shared truth.

## Anti-patterns

- ❌ Re-introducing a blog 讲义 leg into the suite; it serves a different
  consumer and delays the exam-facing artifacts.
- ❌ Running legs with different extraction snapshots or different teacher
  priorities.
- ❌ Putting handbook figures in `build/figures/` without keeping a portable
  copy under `handbook/ppt_figs/`.
- ❌ 把中间文件（`build/`、`sources/`、`.tex`、日志、`parts/`）留在交付目录顶层
  —— 顶层只允许 4 个交付文件，其余放 `中间文件/`。
- ❌ `exam.pdf` / `answer-key.pdf` 原名直接放顶层 —— 必须改成
  `<课程名>开卷考场实战手册_试卷.pdf` / `_试卷答案.pdf`。
- ❌ 归档后 Markdown 图片路径仍写 `ppt_figs/...` —— 必须同步改成
  `中间文件/handbook/ppt_figs/...`，否则 Markdown 与 PDF 不再同源可复现。
- ❌ Skipping `answer-key.tex` when the exam leg runs and the user didn't say
  “no answer key”.
- ❌ Redrawing handbook diagrams instead of exporting the original PPT/PDF
  figure.
