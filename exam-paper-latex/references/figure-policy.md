# 图源策略（笔记 + 试卷共享）

> **原则**：能不画就不画，能用源材料就用源材料。
> 视频场景由各视频 skill 抽帧；
> 文档场景用 `extract_figure.py` 抓页/抓图。

## 决策表（写每一节前先扫一遍）

| 内容类型 | 默认动作 | 退路（改用图片） | 工具调用 |
|---|---|---|---|
| 标题 / 段落要点 / 列表 | 转录为 Markdown 段落 | — | — |
| 数学公式 | 转录为 `$...$` / `$$...$$` | — | — |
| 表格（结构清晰） | 转录为 Markdown 表格 | 排版极复杂时嵌图 | `extract_figure.py --bbox` 裁剪 |
| 代码 | 转录为围栏代码块 | 截图代码也接受 | `extract_figure.py --bbox` |
| **示意图 / 流程图 / 架构图** | **嵌图** | — | `extract_figure.py --mode pptx-slide/pdf-page` |
| **统计图 / 图表（PPT 自带）** | **嵌图（整页）** | — | `extract_figure.py --mode pptx-slide` |
| **手写推导 / 扫描证明** | **嵌图（整页）** | — | `extract_figure.py --mode pdf-page` |
| **外部示意图（网络）** | **下载嵌图** | — | `extract_figure.py --mode url` |

## 五种 mode 详解

### 1. `pptx-slide` 模式（默认首选，笔记主力）

PPT 一个 slide 通常就是一个完整图表/概念卡片，直接渲整页最稳：

```bash
python3 ~/.agents/skills/exam-paper-latex/scripts/extract_figure.py \
    --source "第3章_回归分类.pptx" \
    --page 12 \
    --out build/figures/fig-03-p12.png
```

实现：`soffice --headless --convert-to pdf` → `pdftoppm -f 12 -l 12 -r 200`。
DPI 200 对 blog 显示够用；要印刷级质量改 `--dpi 300`。

**这台机器上没有可用的 LibreOffice。** `/opt/homebrew/bin/soffice` 是一个指向
`/Applications/LibreOffice.app` 的坏 symlink，`which` 找得到，跑起来就报
"No such file or directory"。脚本会检查 `soffice --version` 能不能跑通，跑不通就
直接报错并指向下面的 `pptx-media`。**不要再试 `pptx-slide`。**

### 2. `pptx-media` 模式（没有 LibreOffice 时的替代）

幻灯片里的示意图、照片、点云截图本身是 PPT 内嵌的图片。直接把这张图片取出来，
不依赖 LibreOffice：

```bash
python3 ~/.agents/skills/exam-paper-latex/scripts/extract_figure.py \
    --source "第3章_回归分类.pptx" \
    --mode pptx-media \
    --page 12 \
    --out build/figures/fig-03-p12.png
```

一张幻灯片里有多张图时，脚本把它们写成 `文件_p12_1.png`、`文件_p12_2.png` 这样的名字，
所以 `--out` 传目录。

取出来的是图本身，没有幻灯片的版式和文字。要幻灯片整页时只能用 `pptx-slide`，
前提是 LibreOffice 装好了。

### 3. `pdf-page` 模式(PDF 教材/笔记)

**默认走 `--bbox` 裁剪，不是整页**。PDF 一页通常图文混杂，整页截图浪费版面还把无关段落带进来。`pdf-page` 整页仅在「该页通篇就是一张图」（扫描书整页插图、封面、整页电路图）时允许。

```bash
# 裁剪区域（像素坐标，基于渲染后尺寸；200dpi 下 A4 ≈ 1654×2339 px）
python3 ~/.agents/skills/exam-paper-latex/scripts/extract_figure.py \
    --source "chapter5.pdf" --page 8 \
    --bbox 200,300,1200,800 \
    --out build/figures/fig-05-p08-crop.png

# 整页(仅当通篇是一张图时)
python3 ~/.agents/skills/exam-paper-latex/scripts/extract_figure.py \
    --source "chapter5.pdf" --page 8 \
    --out build/figures/fig-05-p08.png
```

bbox 怎么定？先不传 `--bbox` 跑一次得到完整页 PNG，在图片查看器里看坐标。
建议区域：文字留白裁掉、只保留核心图形 + 必要的轴标签 / 图例。

### 4. `local` 模式（图片已在本地）

```bash
python3 ~/.agents/skills/exam-paper-latex/scripts/extract_figure.py \
    --source /path/to/diagram.png \
    --out build/figures/diagram.png
```

直接 copy，不做任何处理。支持的扩展名：`.png .jpg .jpeg .gif .webp .bmp .tiff`。

### 5. `url` 模式（网络图源）

```bash
python3 ~/.agents/skills/exam-paper-latex/scripts/extract_figure.py \
    --source "https://upload.wikimedia.org/wikipedia/commons/x/y/diagram.png" \
    --out build/figures/wikipedia-diagram.png
```

只下载，不验证版权、不检查 mime。**调用前**：
- 用户已确认图片可商用 / 引用合理
- 或图片来源是 CC0 / CC-BY（标注来源即可）
- 或图片是公共领域教科书插图

下载完成后 agent 应在笔记里加一句图源说明。

## 落盘与引用

**文件名**：`fig-<章号>-p<页码>.png`。章号两位，页码补零到两位。
例：`fig-03-p12.png`、`fig-05-p08-crop.png`。

**落盘位置**：`build/figures/`（工作目录内）。集成时复制到 blog 的 `images/` 目录，与 `index.md` 同级。

**正文引用**：单独成段，alt 文本就是图注。

```markdown
![回归系数在最小二乘下的几何意义](images/fig-03-p12.png)
```

blog 的 `figure` 插件把单独成段的图片转成 `<figure>` + `<figcaption>`，alt 文本当图注。
**每张图必须有 alt 文本。没有 alt 文本的图不转 figure，也不通过 lint。**

**图片路径**必须是相对路径 `images/xxx.png`。不要写绝对路径，不要写 `../`。

**目视检查**：分两步。**OCR 不能替代目视检查。**

第一步，**contact sheet 一次性看完全部候选图**：

```bash
# 候选图已经抽到 build/figures/ 里
python3 ~/.agents/skills/exam-paper-latex/scripts/contact_sheet.py \
    --dir build/figures --out build/contact.png --cols 8

# 还没抽图，先看源材料长什么样
python3 ~/.agents/skills/exam-paper-latex/scripts/contact_sheet.py \
    --pdf "第3章.pdf" --pages 1-20 --out build/contact.pdf.png
python3 ~/.agents/skills/exam-paper-latex/scripts/contact_sheet.py \
    --pptx "第3章.pptx" --out build/contact.pptx.png
```

一张 contact sheet 一次 `view image` 就看完全部候选图，每格标着页码或幻灯片号。
在 contact sheet 上先做取舍：丢掉校徽、logo、产品照、纯文字截图、装饰图。

第二步，**对入选的图逐张 `view image`**。要确认：内容完整（不是 PPT 动画的中间态）、没有无关边缘（黑边、其他窗口）、分辨率够、图注和图对得上。

**读图次数写进 dispatch brief 的预算。** 候选图超过 30 张时，读图预算按「1 张 contact sheet + 每张入选图 1 次」算，不按候选图数量算。
逐张读 92 张图要 4000 次以上工具调用，会把 agent 的时间预算吃光。

## 自绘章节（inline SVG 豁免）

**适用场景**：任何「纯结构 + 源材料缺图」的概念 —— 系统框图、状态转移图、电路图、网络拓扑、数据流图、依赖图。不限于信号流图。

三条成立条件（全部为真才允许）：

1. 五种 mode(`pptx-slide` / `pptx-media` / `pdf-page` / `local` / `url`)全部不可用：源材料无图，网络上也没有可下载的合理图片。
2. 概念是**结构性的**（节点 + 连接），纯文字描述不清楚。
3. 读者需要这张图才能把后面的推导接上。

**怎么写**：inline SVG，写在正文里。

硬要求：

1. **线条和文字用 `currentColor`**，跟随 blog 的明暗主题。不写死颜色值。
2. **宽度用 `viewBox` + `width="100%"`**。
3. **箭头方向**按信号/数据流方向标，不许错向。
4. **节点对齐**：同一层节点同一基线，标签紧贴所指元素，不出现悬空标签。
5. **保持简洁**。示意图是给读者看结构的，不是插画。

**禁止**：

- 用 ASCII art 代替。
- 写了 SVG 又补一句「详见原 PPT 第 X 页」——SVG 本身就接管那块描述。

**自检清单**(写进该章的 `figure-requests.md`):

- [ ] 箭头方向与概念走向一致
- [ ] 所有节点/箭头都有标签，无悬空
- [ ] 颜色全是 `currentColor`
- [ ] 无箭头穿过节点或文字
- [ ] 同一层节点基线对齐
- [ ] 宽度是 `viewBox` + `width="100%"`

## 反模式

- ❌ **手画示意图（默认禁）**：即使简单，也比嵌图质量差。除非源材料确实没图。
- ❌ **PDF 整页截图当图用**：默认必须 `--bbox` 裁剪；通篇是一张图时才允许整页。
- ❌ **网络搜图不下载直接给 URL**：Markdown 图片必须本地文件。
- ❌ **bbox 坐标写错**：总是先渲一次整页看尺寸，再算 bbox（200dpi 下 A4 是 1654×2339）。
- ❌ **忘了目视检查**：入选的图都要 `view image` 看过。
- ❌ **逐张读全部候选图**：先拼 contact sheet 一次看完，再逐张看入选的图。逐张读 92 张图会花掉 4000 多次工具调用。
- ❌ **忘了 alt 文本**：没有 alt 的图不转 figure。
- ❌ **图放在段落中间**：必须单独成段，否则 figure 插件不生效。

## 共享约束

1. 本仓库的 `exam-paper-latex/scripts/extract_figure.py` 是抽图脚本的权威副本。
2. `final-review-suite` 的试卷腿在 SKILL.md 里**指向同一脚本**使用，不复制、不重写。
3. 改 `extract_figure.py` 的 CLI → 同时改 `final-review-suite/SKILL.md` 与 `exam-paper-latex/SKILL.md`。
4. 路径写作 `~/.agents/skills/exam-paper-latex/scripts/extract_figure.py`，与安装布局一致；如要换位置，先全局 grep。
