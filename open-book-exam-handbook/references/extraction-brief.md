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

每个章节 writer 产出两份文件：

### `parts/chN.md`

```markdown
# 第N章 章名

## N.1 核心知识点精讲
（覆盖可考选择/填空/判断/简答；保留英文全称与缩写）

## N.2 高频概念对比与简答速抄表
（“特点/区别/分类/优缺点/工作流程”一律表格或分点，写成可直接照抄的得分句）

## N.3 完整公式、规则与例题精解
（每个变量写物理含义与单位；课件每个计算例题按
“已知条件 → 代入过程 → 最终结果”还原）

## N.4 寄存器位域详表与编程模板
（`寄存器名 | 地址 | 关键位域 | 位功能含义`；裸机配置步骤 + 精简 C/汇编模板）

## N.5 思考与练习全解
（先原样转录题目，再给标准答案；计算题写过程，编程题写完整代码）

## N.6 考场避坑清单
（3–5 条本章最易错细节）
```

### `parts/chN.quick.md`

```markdown
## 公式与常数
| 公式/常数 | 表达式 | 变量含义与单位 | 注意 |

## 寄存器速查
| 寄存器名 | 地址 | 关键位域 | 功能 |

## 高频答题句（≤8 条）
- 概念A vs 概念B：……（关键词：……）
```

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

确实因原图分辨率或遮挡无法确认的细节，在对应章文件末尾写：

```markdown
## 图像辨识存疑
- Ch6-P48：VIC0 向量地址表高位地址模糊，当前按 0xF2000000 判读，待人工核对。
```

不要留空白糊弄，也不要把猜测写成确定值。
