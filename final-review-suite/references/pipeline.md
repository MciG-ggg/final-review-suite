# Pipeline Details

> 路径约定：`<SKILL_ROOT>` = 本 skill（`final-review-suite/`）目录；所有
> `../<skill>/...` 都相对它解析，不写死安装前缀。兄弟 skill 必须与本 skill
> 平级装在同一个 skills 根。
>
> 内部 legs 对模型不可见（`disable-model-invocation: true`），直接按路径读取：
> - handbook：`<SKILL_ROOT>/../open-book-exam-handbook/SKILL.md`
> - exam：`<SKILL_ROOT>/../exam-paper-latex/SKILL.md`

## 工作流编号

| # | 阶段 | 工具 / Skill | 输入 | 输出 |
|---|---|---|---|---|
| 1 | 建工作目录 | `bash mkdir` | 课程材料路径 | 对应课程文件夹下的 `期末复习-YYYYMMDD/{sources,build,handbook}`（材料来自 `~/Documents/School/课程/<课程>/` 时放课程文件夹内） |
| 2 | 拷贝材料 | `cp` 或 `ln -s` | 材料文件夹 | `sources/` |
| 3 | 抽取文本（共用一次） | `<SKILL_ROOT>/../open-book-index/scripts/extract_materials.py` | `sources/` | `build/extraction.json` |
| 3b | 初始化覆盖账本 | `<SKILL_ROOT>/scripts/validate_coverage.py --init` | `sources/` 页清单 | `build/coverage.csv`（空壳，写作时回填） |
| 4 | 记录考情与口径 | 用户输入 / 录音笔记 | 用户/老师提示 | `build/priorities.md` |
| 5 | 分章提取考纲 | `open-book-exam-handbook` | `sources/` + `build/extraction.json` + `build/priorities.md` | `handbook/parts/chN.md`、`chN.quick.md` |
| 6 | 抽手册原图 | `open-book-exam-handbook`（PyMuPDF 页面导出） | `sources/*.pdf` | `handbook/ppt_figs/chNN_pMM.png` |
| 7 | 装配手册 + 构建 PDF | `open-book-exam-handbook/scripts/build_pdf.sh` | `handbook/parts/*` | `handbook/<课程名>开卷考场实战手册.md` + `_A4打印版.pdf`（终态移到顶层） |
| 8 | 写试卷蓝图 | `exam-paper-latex` + blueprint 模板 | `build/extraction.json` + `build/priorities.md` | `build/blueprint.md` |
| 9 | 写题目 + 答案 | `exam-paper-latex` | 蓝图 | `exam.tex`, `answer-key.tex` |
| 10 | 抽题目图 | `review-notes-pdf/scripts/extract_figure.py` | PPT/PDF/URL | `build/figures/题目-*` |
| 11 | 编译试卷 | `latexmk -xelatex` 或 `xelatex` × 2 | `exam.tex` | `exam.pdf`（终态改名 `<课程名>开卷考场实战手册_试卷.pdf`） |
| 12 | 编译答案 | 同上 | `answer-key.tex` | `answer-key.pdf`（终态改名 `<课程名>开卷考场实战手册_试卷答案.pdf`） |
| 13 | 整理交付目录 | `bash mv/sed` | 全部产物 | 顶层 4 个交付文件 + `中间文件/` |
| 14 | 校验账本 + 断言核验 | `validate_coverage.py` / `sample_claims.py` / review 子代理 | `coverage.csv`、`claims.jsonl` | `claims-review.md` + 全部 `confirmed`/`wrong` 已闭环 |

**blog 讲义不在本套件内**：需要 blog 讲义时单独使用 `review-notes-pdf`。
`review-notes-pdf/scripts/extract_figure.py` 仍作为抽图工具被试卷腿复用。

**按需裁腿**：用户只要其中一件，直接走对应 skill，不走 suite；
用户说“全套”默认 handbook + exam 都跑；只点名其一则跳过另一腿。

## 阶段 3: 抽取（共享）

```bash
python3 <SKILL_ROOT>/../open-book-index/scripts/extract_materials.py \
    --input 期末复习-YYYYMMDD/sources \
    --output-workdir 期末复习-YYYYMMDD/build
```

**只跑一次**。handbook 与 exam 共用同一份 `extraction.json`。不要为每条腿单独抽取。
输出结构是 `materials.json` / `summary.json` / `extracted_text/` / `converted/`；
后续引用时按实际产出填写，不要硬写文件名。

## 阶段 3b: 覆盖账本（一页一行）

```bash
python3 <SKILL_ROOT>/scripts/validate_coverage.py --workdir 期末复习-YYYYMMDD --init
# 写作过程中回填 build/coverage.csv；交付前：
python3 <SKILL_ROOT>/scripts/validate_coverage.py --workdir 期末复习-YYYYMMDD   # 必须 exit 0
```

- 列：`file,page,status,covered_in,note`；`status` ∈ `covered|duplicate|administrative|blank`。
- `covered`/`duplicate` 必填 `covered_in`；`duplicate` 写 `<file>:<page>` 并指向一个 `covered` 行。
- 分章执行子代理汇报自己用掉的页（`file:page`），由主代理（或子代理直接改 CSV）标成
  `covered`/`duplicate`/`administrative`/`blank` 落盘；试卷引用到的页 `note` 记题号。
- PDF 用 PyMuPDF 或 `pdfinfo` 计页，pptx 按 slide 计页；docx 等用 `--page-counts counts.json` 补。

## 断言账本 `build/claims.jsonl`

写作时每条硬事实（语法/指令格式、寄存器地址、位域、公式、数值、图注、题解结论）记一行：

```json
{"id":"ch3-012","chapter":"3","class":"A","claim":"[R1,#4]! 先改 R1 再访存","file":"第3章 ARM的指令系统.pdf","page":24,"support":"supported","quote":"源页原文","review":"pending"}
```

```bash
python3 <SKILL_ROOT>/scripts/sample_claims.py --workdir 期末复习-YYYYMMDD --check     # schema
python3 <SKILL_ROOT>/scripts/sample_claims.py --workdir 期末复习-YYYYMMDD            # → build/claims-review.md
```

抽样规则：全部 A 类 + 每章 B 类按固定种子（默认 `20261227`）抽 10%（向上取整，至少 1 条）。
review 子代理逐条回 `sources/` 原页复读并改 `review` 字段；`wrong` 必须附源页原文并回改。
典型反例：手册里写出课件不存在的 ARM 语法 `[Rn,Rm,#off]!`——靠回原页就能拦住。

## 阶段 4: 考情

把用户口述、录音/ima 笔记、老师强调内容写入 `build/priorities.md`，例如：

```markdown
# 考情与口径
- 计算题：A/D、D/A
- 选择高频：CPSR、寻址、RISC/CISC、ARM 特点
- 必考大题：看门狗、异常与中断、RS-232
- 跳过：9.1 PWM 定时器
- 实验：不写
- 注意：ARM vs 8086 不要混用段寄存器/变长指令
```

handbook 与 exam 两条腿都读这个文件。若用户未提供，按课件章节与题型推断，
并在文件头注明“由 agent 推断，待确认”。

## 阶段 5 / 6 / 7: 开卷手册腿（open-book-exam-handbook）

先读 `<SKILL_ROOT>/../open-book-exam-handbook/SKILL.md` 和
`<SKILL_ROOT>/../open-book-exam-handbook/references/extraction-brief.md`。
核心约束：

- 手册完全自包含：寄存器地址、位域、公式、代码、例题都在正文；
- 关键图用源 PDF/PPT 原页导出，放 `handbook/ppt_figs/chNN_pMM.png`；
- 章节顺序跟 PPT 章序；被点名跳过的章节/纯科普新闻删除；
- 分章产物 `handbook/parts/chN.md` + `chN.quick.md`；
- 汇总时先生成 Part 0（公式/对比/核心卡/可能大题），再接第 1–N 章，
  最后附录 A（选择/判断易错 + 简答模板）。

构建：

```bash
cd 期末复习-YYYYMMDD
<SKILL_ROOT>/../open-book-exam-handbook/scripts/build_pdf.sh \
  "handbook/<课程名>开卷考场实战手册.md" \
  "handbook/<课程名>开卷考场实战手册_A4打印版.pdf" \
  "<课程名> · 开卷考场实战手册"
```

脚本会切到 Markdown 目录再调用 pandoc，因此 `ppt_figs/...` 相对路径可直接解析。

验证：

```bash
pdfinfo handbook/<课程名>开卷考场实战手册_A4打印版.pdf | grep -E 'Pages|Page size'
```

并渲染首页、目录页、含图页、最密表格页做视觉检查：A4、无缺字、表不溢出、
图在所属章、页眉/页脚/目录页码正确。

## 阶段 8 / 9 / 10 / 11 / 12: 试卷腿（exam-paper-latex）

按 `<SKILL_ROOT>/../exam-paper-latex/SKILL.md` 推荐命令：

```bash
cd 期末复习-YYYYMMDD
latexmk -xelatex -interaction=nonstopmode -halt-on-error exam.tex
latexmk -xelatex -interaction=nonstopmode -halt-on-error answer-key.tex
```

如果 `latexmk` 不可用，回退 `xelatex` 跑两遍。

## 阶段 13: 整理交付目录

构建与验证完成后，**必须**把交付目录整理成下面的最终形态，不能把中间文件留在顶层：

```text
期末复习-YYYYMMDD/
├── <课程名>开卷考场实战手册.md
├── <课程名>开卷考场实战手册_A4打印版.pdf
├── <课程名>开卷考场实战手册_试卷.pdf
├── <课程名>开卷考场实战手册_试卷答案.pdf
└── 中间文件/
    ├── exam.tex / answer-key.tex（+ .aux/.log/.xdv/.fls/.fdb_latexmk）
    ├── build/                    # extraction、blueprint、figures、验证记录
    ├── sources/
    └── handbook/                 # parts/、ppt_figs/（无顶层 md/pdf）
```

参考命令：

```bash
cd 期末复习-YYYYMMDD
base="<课程名>开卷考场实战手册"
mkdir -p 中间文件
mv "handbook/${base}.md" ./ && mv "handbook/${base}_A4打印版.pdf" ./
mv exam.pdf "${base}_试卷.pdf" && mv answer-key.pdf "${base}_试卷答案.pdf"
for x in handbook build sources exam.tex answer-key.tex *.aux *.log *.xdv *.fls *.fdb_latexmk; do
  [ -e "$x" ] && mv "$x" 中间文件/
done
sed -i '' 's#](ppt_figs/#](中间文件/handbook/ppt_figs/#g' "${base}.md"
```

整理后校验：顶层恰好 4 个文件；Markdown 中所有 `中间文件/handbook/ppt_figs/...`
链接都能解析；`exam.tex` 与 `build/figures/` 仍在同一级（`中间文件/`）以保持
可重编译。只出一腿时按同一规则保留该腿文件，命名不变。

## 时序约束

- 阶段 3、4 必须先于 5、8（下游都依赖 extraction + priorities）；主代理先做完
- 阶段 5 / 8 互相独立，可并行（注意磁盘 I/O）
- 阶段 5 完成后才能做 6 / 7
- 阶段 9 必须等 8
- 阶段 7 / 11 / 12 互相独立，最后并行收尾
- 阶段 13 必须在全部编译/修订完成、时间戳确认后执行

## 并行子代理与 review

- 多门课或两腿并行时，按「课程 × leg」派执行子代理；主代理先完成阶段 1–4，
  子代理任务写全 skill 绝对路径、workdir、输入输出路径、命名与交付结构。
- 交付后每门课派只读 review 子代理（内容正确性 + PDF 版式）。review 输出按
  BLOCKER / MAJOR / MINOR 分级，附文件+行号/页码、证据与修法。
- review 任务书必须包含：跑 `sample_claims.py` 生成 `build/claims-review.md`，
  对全部 A 类 + 抽中的 B 类逐条回 `sources/<file>:<page>` 复读并把 `review`
  改为 `confirmed|wrong|unverifiable`（`wrong` 附源页原文与需改位置）；
  同时跑 `validate_coverage.py` 并回报未覆盖页。
- 原执行子代理负责修复并重编，主代理做最终验收。`reviewer` 配额/失败时改用
  默认 `task` 子代理，不能跳过 review。

## 失败回退

| 失败点 | 回退策略 |
|---|---|
| 阶段 3 失败 | 用 `pdftotext -layout` / `python-pptx` 单文件手动抽取，继续 |
| 阶段 6 单图失败 | 该图占位后继续其他图；关键图缺失要报告 |
| 阶段 7 手册构建失败 | 看 xelatex 日志的 `Missing character`/`Overfull`/图片路径；缺字体换 CJK 字体，图路径相对于 md 目录 |
| 阶段 10 单图失败 | 该图占位 `\fbox{图源失败: ...}`，继续其他 |
| 阶段 11 编译失败 | 优先检查用户提供的模板兼容性 |
| 某章内容不足 | 手册按 priorities 决定是否保留并报告 |
| `validate_coverage.py` 报缺页 | 回 `sources/` 补读该页并分类；确为空白/附录用 `blank`/`administrative` |
| 无 PyMuPDF 且 `pdfinfo` 失败 | 用 `--page-counts counts.json` 手填每文件页数 |
| 某断言 `review=wrong` | 以源页原文为准回改手册/试卷/答案，重编 PDF，重跑两条校验 |

## 验证清单（交付前过一遍）

- [ ] 手册 PDF 是 A4；`pdfinfo` 页数合理，不是全文抄录
- [ ] 手册目录页码、页眉当前章、页脚“第 X 页 / 共 Y 页”正确
- [ ] 手册关键图均为源 PPT/PDF 原图，图注含章/页码，无漂移
- [ ] 手册无 `Missing character` / `Overfull`，英文/公式/中文渲染正常
- [ ] 交付目录顶层只有 4 个文件，命名符合
      `<课程名>开卷考场实战手册{,_A4打印版.pdf,_试卷.pdf,_试卷答案.pdf}`
- [ ] 其余文件都在 `中间文件/`，Markdown 图片链接指向
      `中间文件/handbook/ppt_figs/...` 且全部存在
- [ ] 试卷 PDF 总分 = 用户要求（或默认 100）
- [ ] 试卷 PDF 题号连续、每题有 source 可追溯
- [ ] 答案卷 PDF 每题有完整解答（不只是字母），题号与试卷 1:1
- [ ] PDF 时间戳晚于对应 `.tex`；构建日志无 `Missing character` / `Overfull`
- [ ] 各 PDF 首页和含图/表页都肉眼检查过
- [ ] `validate_coverage.py` 退出码 0；`coverage.csv` 每页一行、无未分类页
- [ ] `claims.jsonl` schema 校验通过；A 类全查 + B 类每章 10% 抽样已回原页复读，
      `claims-review.md` 中无 `pending`，`wrong` 已回改并重编
- [ ] 内容 review 与 PDF 版式 review 已完成，BLOCKER/MAJOR 全部修复并复验
- [ ] SKILL.md / 脚本 / 子代理任务书中没有写死本机技能绝对路径
