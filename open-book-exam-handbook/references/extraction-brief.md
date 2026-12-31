# 分章提取与图片核对

## 1. 全文提取

```bash
mkdir -p /tmp/<course>/text /tmp/<course>/parts /tmp/<course>/img
cd "/path/to/course-materials"
for f in *.pdf; do
  pdftotext -layout "$f" "/tmp/<course>/text/${f%.pdf}.txt"
done
pdfinfo "第1章 xxx.pdf" | awk '/^Pages/{print}'
```

DOCX 先判断是否要写进手册；用户说“实验不用”时直接跳过实验文档，不要花时间转写。

## 2. 找需要视觉核对的页

```python
import fitz, glob, os
for pdf in glob.glob('/path/to/course-materials/*.pdf'):
    d = fitz.open(pdf)
    sparse = []
    for i, page in enumerate(d):
        n = len(page.get_text().strip())
        if n < 80: sparse.append(i + 1)
    print(os.path.basename(pdf), len(d), 'sparse:', sparse)
```

除稀疏页外，正文提到“图 / 表 / 寄存器 / 时序 / 电路 / 例 / 代码 / 流程”的页也要看。

```python
import fitz
d = fitz.open('/path/to/source.pdf')
for page_no in targets:  # 1-based
    pix = d[page_no - 1].get_pixmap(matrix=fitz.Matrix(2.2, 2.2))
    pix.save(f'/tmp/<course>/img/chNN/p{page_no}.png')
```

密集寄存器表看不清就改 `3.5x`，或用 `clip=fitz.Rect(x0,y0,x1,y1)` 裁局部再读。**读图必须用视觉工具实际看图，OCR 文本不能替代位域表、位图、时序图的判读。**

## 3. 每章产物

每个章节 writer 产出一个 `parts/chN.md`，骨架见 [`chapter-template.md`](chapter-template.md)：

```markdown
# 第N章 章名

> 对应 PPT 第 N 章。**本章主线**：一句话

## N.1 本章导读
（要解决的问题 / 前置 / 逻辑主线 编号因果链 / 读完能做到）

## N.2 … N.(k) 讲解各节
（问题 → 原理 → 表或原图 → 一个最小数字例子；每节开头一句衔接）

## N.(k+1) 例题走查
（2–4 题，给完整步骤）

## N.(k+2) 本章速查卡（考场翻这里）
### 公式与常数   | 公式/常数 | 表达式 | 变量含义与单位 | 注意 |
### 寄存器速查   | 寄存器名 | 地址 | 关键位域 | 功能 |
### 高频答题句（≤8 条）
- 概念A vs 概念B：……（关键词：……）
### 易错清单（可选）
```

- 讲解负责“第一次学得会”，速查卡负责“考场能直接抄”。**速查卡固定为章内最后一节**，不再单独出 `chN.quick.md`。
- 讲解按逻辑顺序重排，不按 PPT 小节标题罗列；事实只能来自抽取文本与已核对的原图。
- 原章图片引用（`ppt_figs/...`、`width`）必须原样保留，放到语义对应的小节。
- 字节预算：整章 ≤ 原章 × 1.25（重点章 ≤1.4）；讲解 ≤ 原章 × 0.6；速查卡 ≤ 原速查卡 × 0.95 且事实不减。

## 4. 原图导出

```python
import fitz
d = fitz.open('/path/to/source.pdf')
page = d[page_no - 1]
pix = page.get_pixmap(matrix=fitz.Matrix(2.8, 2.8))
pix.save('/path/to/course/ppt_figs/ch02_p62.png')
```

或用 `clip` 只截图所在区域：

```python
clip = fitz.Rect(80, 150, 520, 520)  # 以 PDF 点为单位，先看全页再定
pix = page.get_pixmap(matrix=fitz.Matrix(3, 3), clip=clip)
```

命名 `chNN_pMM.png`，表示第 NN 章第 MM 页。图里若有相邻页内容、大片留白或看不清，重新裁/重渲；不要直接塞进手册。每张入选图必须用 `read` 目视确认。

## 5. 存疑记录

确实因原图分辨率或遮挡无法确认的细节，写到该章 `parts/chN.md` 末尾（拼接前由主代理归到附录或文末清单，避免打断正文章节结构）：

```markdown
<!-- 存疑 -->
- Ch6-P48：VIC0 向量地址表高位地址模糊，当前按 0xF2000000 判读，待人工核对。
```

不要留空白糊弄，也不要把猜测写成确定值。
