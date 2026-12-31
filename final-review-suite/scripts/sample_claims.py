#!/usr/bin/env python3
"""Build the claim-verification worklist from build/claims.jsonl.

claims.jsonl — one JSON object per line, a single checkable assertion:

  {"id": "ch3-012", "chapter": "3", "class": "A",
   "claim": "[R1,#4]! 先改 R1 再访存", "file": "第3章 ARM的指令系统.pdf",
   "page": 24, "support": "supported",
   "quote": "“!”表示完成数据传输后要更新基址寄存器", "review": "pending"}

  class    A = 易错的硬事实（语法/公式/数值/寄存器地址/位域/图注/题解）
           B = 叙述性说明
  support  supported | unsupported | uncertain   （写作时的判定）
  review   pending | confirmed | wrong | unverifiable  （review 子代理回原页复读后的结论）

Selection: every class A row + a fixed-seed sample of class B per chapter
(ceil(fraction * n), at least 1 when the chapter has B rows). Deterministic:
same claims + same seed -> same worklist, independent of line order.

Usage:
  sample_claims.py --workdir <期末复习-YYYYMMDD> [--out build/claims-review.md]
  sample_claims.py --claims build/claims.jsonl --check
"""
import argparse
import hashlib
import json
import math
import random
import sys

REQUIRED = ("id", "chapter", "class", "claim", "file", "page", "support", "review")
CLASSES = {"A", "B"}
SUPPORTS = {"supported", "unsupported", "uncertain"}
REVIEWS = {"pending", "confirmed", "wrong", "unverifiable"}


def load(path):
    rows, errors = [], []
    for i, line in enumerate(open(path, encoding="utf-8"), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            errors.append(f"line {i}: invalid JSON ({e})")
            continue
        missing = [k for k in REQUIRED if k not in r]
        if missing:
            errors.append(f"line {i}: missing {missing}")
            continue
        if r["class"] not in CLASSES:
            errors.append(f"line {i} ({r['id']}): class must be A|B")
        if r["support"] not in SUPPORTS:
            errors.append(f"line {i} ({r['id']}): support must be {sorted(SUPPORTS)}")
        if r["review"] not in REVIEWS:
            errors.append(f"line {i} ({r['id']}): review must be {sorted(REVIEWS)}")
        if not isinstance(r["page"], int) or r["page"] < 1:
            errors.append(f"line {i} ({r['id']}): page must be a positive int (physical page in file)")
        rows.append(r)
    ids = [r["id"] for r in rows]
    dup = {x for x in ids if ids.count(x) > 1}
    if dup:
        errors.append(f"duplicate ids: {sorted(dup)}")
    return rows, errors


def sample(rows, fraction, seed):
    picked = [r for r in rows if r["class"] == "A"]
    by_ch = {}
    for r in rows:
        if r["class"] == "B":
            by_ch.setdefault(str(r["chapter"]), []).append(r)
    for ch, items in sorted(by_ch.items()):
        items.sort(key=lambda r: r["id"])
        n = len(items)
        k = max(1, math.ceil(fraction * n)) if n else 0
        h = int(hashlib.sha256(f"{seed}:{ch}".encode()).hexdigest()[:16], 16)
        picked.extend(random.Random(h).sample(items, min(k, n)))
    picked.sort(key=lambda r: (str(r["chapter"]), r["id"]))
    return picked


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workdir", default=".", help="期末复习-YYYYMMDD directory")
    ap.add_argument("--claims", help="default: <workdir>/build/claims.jsonl (or 中间文件/build/...)")
    ap.add_argument("--fraction", type=float, default=0.1, help="B-class sampling fraction per chapter")
    ap.add_argument("--seed", default="20261227", help="fixed sampling seed")
    ap.add_argument("--out", help="worklist markdown (default: stdout; <workdir>/build/claims-review.md with --workdir)")
    ap.add_argument("--check", action="store_true", help="validate schema only")
    a = ap.parse_args()

    import pathlib
    wd = pathlib.Path(a.workdir)
    claims = pathlib.Path(a.claims) if a.claims else next(
        (p for p in (wd / "build" / "claims.jsonl", wd / "中间文件" / "build" / "claims.jsonl") if p.is_file()),
        wd / "build" / "claims.jsonl")
    if not claims.is_file():
        print(f"ERROR: {claims} not found", file=sys.stderr)
        return 1
    rows, errors = load(claims)
    for e in errors:
        print("ERROR: " + e, file=sys.stderr)
    counts = {c: sum(1 for r in rows if r["class"] == c) for c in sorted(CLASSES)}
    if a.check:
        print(f"claims={len(rows)} A={counts['A']} B={counts['B']} errors={len(errors)}")
        return 1 if errors else 0

    picked = sample(rows, a.fraction, a.seed)
    out = ["# 断言级核验清单（claims.jsonl）", "",
           f"源：`{claims}`；共 {len(rows)} 条（A={counts['A']}，B={counts['B']}）；"
           f"本轮待核 {len(picked)} 条（全部 A + 每章 B 抽 {a.fraction:.0%}，seed={a.seed}）。", "",
           "规则：逐条回 `sources/` 原页复读，把 `review` 改为 `confirmed` / `wrong` / `unverifiable`；",
           "`wrong` 必须写明源页原文并回改手册/试卷，禁止只看文档自洽。", "",
           "| id | 章 | 类 | 断言 | 文件:页 | 写作判定 | 核验 | 源页摘录 | 备注 |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in picked:
        cells = [r["id"], str(r["chapter"]), r["class"], r["claim"], f"{r['file']}:{r['page']}",
                 r["support"], r["review"], r.get("quote", ""), r.get("note", "")]
        out.append("| " + " | ".join(str(x).replace("|", "\\|").replace("\n", " ") for x in cells) + " |")
    text = "\n".join(out) + "\n"

    if a.out:
        target = pathlib.Path(a.out)
    elif a.workdir != ".":
        target = next((p.parent for p in (wd / "build" / "claims.jsonl", wd / "中间文件" / "build" / "claims.jsonl")
                       if p.parent.is_dir()), wd / "build") / "claims-review.md"
    else:
        target = None
    if target:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"wrote {target}: {len(picked)} claims ({counts['A']} A + {len(picked) - counts['A']} B)")
    else:
        sys.stdout.write(text)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
