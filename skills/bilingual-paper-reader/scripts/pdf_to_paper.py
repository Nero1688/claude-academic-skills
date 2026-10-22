#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pdf_to_paper.py — 把論文 PDF（或純文字檔）轉成 reader.html 可讀的「論文資料檔」

設計重點:reader.html 是**可重複使用的閱讀器**,一篇論文只是一份資料檔(JSON)。
不是「一篇論文一個 HTML」——你把任何論文轉成 JSON,都用同一個閱讀器開。

【流程】
    PDF ──pdf_to_paper.py──> paper.json ──拖進 reader.html──> 雙欄閱讀
                                  ↑
                          Claude 在此填入譯文與預先標記

【產出的 JSON 結構】
{
  "id": "…",                       # 依內容雜湊,用於 localStorage 分辨不同論文
  "title": "…",
  "source_file": "…",
  "created": "2026-10-22",
  "page_count": 12,                # PDF 總頁數（純文字檔沒有分頁資訊時省略）
  "stripped_header_footer": ["Journal of Testing · Vol. 1"],   # 被剔除的重複頁首頁尾（供檢查）
  "glossary": {"agency theory": "代理理論"},   # 術語對照表,確保全文譯名一致
  "paragraphs": [
    {"i": 0, "page": 1, "orig": "原文段落…", "trans": "", "marks": []},
    {"i": 5, "page": 2, "orig": "Figure 1. …", "trans": "", "marks": [], "skip": "caption"}
  ]
}
`page`＝該段**起始頁**（PDF 的第幾頁，1 起算，不等於紙本印刷頁碼）；純文字檔沒有
分頁資訊時為 null。`skip`＝不需翻譯的段落：`caption`（圖說）或 `likely_table`（疑似表格）。
`trans` 由 Claude 填入譯文;`marks` 由 Claude 填入預先標記,格式見 reader.html 說明。

【版面處理（純文字啟發式，不用版面分析模型）】
1. 逐頁抽取，每段記錄起始頁；跨頁被切斷的段落（上一頁最後一段不以句末標點結尾、
   下一頁第一段以小寫或連接詞開頭）接回，page 記起始頁。
2. 段落開頭符合 Fig./Figure/Table/Algorithm/Listing/Scheme/Chart 加編號與標點
   （或中文「圖 1」「表 1」）者標 skip=caption；圖說即使短於 --min-chars 也保留。
3. 行經正規化（數字換成 #）後，出現在 ≥40% 頁面且至少 3 頁的行視為頁首頁尾，整行剔除。

【用法】
    python pdf_to_paper.py paper.pdf -o paper.json
    python pdf_to_paper.py paper.txt -o paper.json --format txt
    python pdf_to_paper.py paper.pdf -o paper.json --min-chars 120

【依賴】pypdf（讀 PDF 時必要）；純文字輸入不需要任何套件。
        純文字檔若用換頁字元（\\f）分頁，會依此分頁；否則視為沒有頁碼。

⚠️ 掃描版 PDF（無文字層）抽不到文字，本工具會明確報錯而不是產出空檔。
   請先用 OCR 工具處理（如 Adobe Acrobat、ocrmypdf）再轉。

last_verified: 2026-10-22
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

# 頁首頁尾雜訊的常見樣式（單獨成行的頁碼、期刊名縮寫行等）
NOISE_PATTERNS = [
    re.compile(r"^\s*\d{1,4}\s*$"),                     # 純頁碼
    re.compile(r"^\s*Downloaded from .*$", re.I),
    re.compile(r"^\s*This content downloaded .*$", re.I),
    re.compile(r"^\s*All use subject to .*$", re.I),
    re.compile(r"^\s*Electronic copy available at.*$", re.I),
]

# 圖說：段落開頭為「Figure 1.」「Table 2:」這類標號。
# 第一條是基本樣式；第二條補全大寫排版（FIGURE 1／TABLE 1，常不加標點）；
# 後兩條處理中文「圖 1」「表 1」（無標點的寬鬆型只在短段落成立，避免誤傷「表 1 顯示…」的內文）。
CAPTION_RE = re.compile(
    r"^(?:Fig\.|Figure|Table|Algorithm|Listing|Scheme|Chart)\s*[A-Z]?\d+(?:[.:：]|\s*[|–—])")
CAPTION_CAPS_RE = re.compile(
    r"^(?:FIG\.|FIGURE|TABLE|ALGORITHM|LISTING|SCHEME|CHART)\s*[A-Z]?\d+\b")
CAPTION_ZH_RE = re.compile(r"^[圖表]\s*\d+\s*[.:：、．|]")
CAPTION_ZH_LOOSE_RE = re.compile(r"^[圖表]\s*\d+[\s　]")
ZH_LOOSE_MAX_CHARS = 120

SENT_END = re.compile(r"[.!?。！？：:;；]$")                        # 行內接合用（沿用舊規則）
PARA_END = re.compile(r"[.!?。！？][\"'”’)\]）」』]*$")             # 跨頁判斷用：真正的句末
HEADING_RE = re.compile(r"^\d{1,2}(?:\.\d+)*\.?\s+[A-Z]")           # 「3. Results」「3.1 Data」
CONNECTIVE_RE = re.compile(r"^(?:and|or|but|nor|which|whereas)\b", re.I)
LABEL_ONLY_MAX = 14      # 圖說只有標號（如 "TABLE 1"）時，標題在下一行，不可在此切段
SHORT_LINE_RATIO = 0.8   # 圖說的最後一行短於版面常見行長的這個比例，視為圖說結束
LONG_CAPTION_WARN = 800  # 圖說段落超過這個字元數，提醒可能吞進了後面的內文

# 重複行偵測門檻：出現在 ≥40% 的頁面且至少 3 頁
REPEAT_MIN_PAGES = 3
REPEAT_MIN_RATIO = 0.4


def is_noise(line: str) -> bool:
    return any(p.match(line) for p in NOISE_PATTERNS)


def is_caption(p: str) -> bool:
    """段落（或行）開頭是否為圖說標號。"""
    if CAPTION_RE.match(p) or CAPTION_CAPS_RE.match(p) or CAPTION_ZH_RE.match(p):
        return True
    return bool(CAPTION_ZH_LOOSE_RE.match(p)) and len(p) <= ZH_LOOSE_MAX_CHARS


def norm_line(line: str) -> str:
    """行的正規化：數字換成 #、壓縮空白、去頭尾空白（用來比對跨頁重複的頁首頁尾）。"""
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", line.strip()))


def find_repeated_lines(page_lines: list[list[str]]) -> dict[str, str]:
    """找出頁首頁尾：正規化後相同的行，出現在 ≥40% 的頁面且至少 3 頁。

    回傳 {正規化後的行: 範例原文}。頁數不足 3 頁時不判斷。
    """
    n = len(page_lines)
    if n < REPEAT_MIN_PAGES:
        return {}
    counts: dict[str, int] = {}
    sample: dict[str, str] = {}
    for lines in page_lines:
        seen: set[str] = set()
        for ln in lines:
            key = norm_line(ln)
            if len(key.replace("#", "").strip()) < 2:    # 純數字或太短的行不判斷
                continue
            if key in seen:
                continue
            seen.add(key)
            counts[key] = counts.get(key, 0) + 1
            sample.setdefault(key, ln.strip())
    return {k: sample[k] for k, c in counts.items()
            if c >= REPEAT_MIN_PAGES and c / n >= REPEAT_MIN_RATIO}


def extract_pdf_pages(path: Path) -> list[str]:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise SystemExit("錯誤：讀 PDF 需要 pypdf。請執行：pip install pypdf")
    try:
        reader = PdfReader(str(path))
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"錯誤：無法開啟 PDF（{type(e).__name__}: {e}）")

    pages = []
    for pg in reader.pages:
        try:
            pages.append(pg.extract_text() or "")
        except Exception:  # noqa: BLE001
            pages.append("")
    text = "\n".join(pages)

    if len(text.strip()) < 200:
        raise SystemExit(
            f"錯誤：從 {path.name} 只抽到 {len(text.strip())} 個字元，幾乎沒有文字。\n"
            "　　　這通常表示它是**掃描版 PDF（影像，無文字層）**。\n"
            "　　　請先用 OCR 工具處理（ocrmypdf / Adobe Acrobat）後再轉，\n"
            "　　　或改用 --format txt 餵入已 OCR 好的純文字檔。"
        )
    return pages


def text_to_pages(text: str) -> tuple[list[str], bool]:
    """純文字 → (頁清單, 是否有分頁資訊)。以換頁字元 \\f 分頁；沒有就整份視為一頁且不給頁碼。"""
    if "\f" not in text:
        return [text], False
    pages = text.split("\f")
    while pages and not pages[-1].strip():
        pages.pop()
    return pages, True


def typical_line_len(lines: list[str]) -> int:
    """這一頁常見的行長（中位數）；行數太少時回傳 0，代表不使用「短行」判斷。"""
    lens = sorted(len(ln) for ln in lines if len(ln) >= 20)
    return lens[len(lens) // 2] if len(lens) >= 8 else 0


def breaks_before(merged: str, in_caption: bool, prev_len: int, ln: str, typical: int) -> bool:
    """下一行 ln 是否應該另起一段。

    內文沿用舊規則：上一行以句末標點結尾、這一行以大寫（或中文）開頭就切段。
    圖說另加三條，避免圖說把後面的內文整段吞進去（吞進去就會被一起略過）：
    1. 圖說若只有標號（如 "TABLE 1"），標題在下一行，不切；
    2. 圖說句末之後，下一行不論大寫、數字或括號開頭都切；下一行像章節標題（3. Results）也切；
    3. 圖說沒有句號時，最後一行明顯比版面常見行長短，且下一行大寫開頭，視為圖說結束。
    """
    starts_up = re.match(r"^[A-Z一-鿿]", ln) is not None
    ends = SENT_END.search(merged) is not None
    if not in_caption:
        return ends and starts_up
    if len(merged) <= LABEL_ONLY_MAX:
        return False
    if ends and re.match(r"^[A-Z一-鿿0-9(\[]", ln):
        return True
    if HEADING_RE.match(ln):
        return True
    return bool(typical) and prev_len < SHORT_LINE_RATIO * typical and starts_up


def join_text(a: str, b: str) -> str:
    """接合兩段文字；上一段以連字號結尾視為斷字（英文斷字連字號接合）。"""
    return a[:-1] + b if a.endswith("-") else a + " " + b


def page_paragraphs(page_text: str, drop_keys: set[str]) -> list[str]:
    """單頁文字 → 段落清單（尚未套用最短字元數；跨頁接合在後面做）。

    PDF 抽出的文字常有硬換行,策略:
    1. 先以空行切成塊
    2. 塊內把單純的斷行接回去(除非該行以句號結尾且下一行像新段落開頭)
    3. 先濾掉頁碼雜訊與重複的頁首頁尾行
    """
    blocks: list[list[str]] = []
    for block in re.split(r"\n\s*\n", page_text):
        lines = [ln.strip() for ln in block.split("\n")]
        lines = [ln for ln in lines
                 if ln and not is_noise(ln) and norm_line(ln) not in drop_keys]
        if lines:
            blocks.append(lines)

    typical = typical_line_len([ln for b in blocks for ln in b])
    paras: list[str] = []
    for lines in blocks:
        merged, in_cap, prev_len = "", False, 0
        for ln in lines:
            if not merged:
                merged, in_cap = ln, is_caption(ln)
            elif breaks_before(merged, in_cap, prev_len, ln, typical):
                paras.append(merged)
                merged, in_cap = ln, is_caption(ln)
            else:
                merged = join_text(merged, ln)
            prev_len = len(ln)
        if merged:
            paras.append(merged)
    return paras


def continues_across_pages(prev: str, nxt: str) -> bool:
    """上一頁最後一段與下一頁第一段是否同屬一段：
    上一段不以句末標點結尾，且下一段以小寫字母或連接詞開頭。圖說與疑似表格不接。"""
    if PARA_END.search(prev) or is_caption(prev) or looks_like_table(prev):
        return False
    if is_caption(nxt):
        return False
    return bool(re.match(r"^[a-z]", nxt) or CONNECTIVE_RE.match(nxt))


def build_paragraphs(pages: list[str], paged: bool, min_chars: int, strip_repeated: bool = True):
    """逐頁切段 → 剔除頁首頁尾 → 接回跨頁段落 → 套用最短字元數。

    回傳 (段落清單, 資訊)。段落為 {"text","page","caption"}；page 為段落起始頁（無分頁資訊時 None）。
    """
    page_lines = [[ln.strip() for ln in pg.split("\n") if ln.strip()] for pg in pages]
    repeated = find_repeated_lines(page_lines) if strip_repeated else {}
    drop_keys = set(repeated)

    items: list[dict] = []
    joins = 0
    for idx, pg in enumerate(pages):
        page_no = idx + 1 if paged else None
        for k, t in enumerate(page_paragraphs(pg, drop_keys)):
            tail = items[-1] if items else None
            if (k == 0 and paged and tail is not None and tail["end"] == page_no - 1
                    and continues_across_pages(tail["text"], t)):
                tail["text"] = join_text(tail["text"], t)
                tail["end"] = page_no
                joins += 1
            else:
                items.append({"text": t, "page": page_no, "end": page_no})

    out = []
    dropped: list[str] = []
    for it in items:
        t = re.sub(r"\s+", " ", it["text"]).strip()
        cap = is_caption(t)
        # 圖說即使很短也保留（標 skip），其他段落低於最短字元數視為雜訊丟棄（並記下來，回報給使用者）
        if cap or len(t) >= min_chars:
            out.append({"text": t, "page": it["page"], "caption": cap})
        elif t:
            dropped.append(t)
    info = {"repeated": list(repeated.values()), "joins": joins, "dropped": dropped}
    return out, info


# 版權/授權/預印本樣板句——常出現在第一頁，會被誤認為標題
BOILERPLATE = re.compile(
    r"(grants? permission|copyright|all rights reserved|licen[sc]e|arXiv:|preprint|"
    r"doi:|creative commons|provided proper attribution|reproduce)", re.I
)


def guess_title(paras: list[str], fallback: str) -> str:
    """從前幾段猜標題，跳過版權/授權樣板句。猜不到就用檔名。"""
    for p in paras[:6]:
        if 20 <= len(p) <= 250 and not BOILERPLATE.search(p):
            return p[:200]
    return fallback


def looks_like_table(p: str) -> bool:
    """判斷段落是否為被壓平的表格／數據列。

    表格經文字抽取後會變成大量數字與短 token 的字串,翻譯它沒有意義。
    判準:數字與符號占比高、且平均 token 長度短。
    """
    tokens = p.split()
    if len(tokens) < 8:
        return False
    digitish = sum(1 for t in tokens if re.search(r"\d", t))
    avg_len = sum(len(t) for t in tokens) / len(tokens)
    return digitish / len(tokens) > 0.35 and avg_len < 6.5


def main() -> int:
    for _s in (sys.stdout, sys.stderr):      # Windows 主控台（cp950）遇到罕見字元不要崩
        try:
            _s.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser(
        description="把論文 PDF／純文字轉成 reader.html 可讀的論文資料檔（JSON）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""範例：
  python pdf_to_paper.py paper.pdf -o paper.json
  python pdf_to_paper.py ocr_text.txt -o paper.json --format txt
  python pdf_to_paper.py paper.pdf -o paper.json --min-chars 150
  python pdf_to_paper.py paper.pdf -o paper.json --no-strip-repeated

每段記錄起始頁（page）；圖說標 skip=caption、疑似表格標 skip=likely_table。
產出的 JSON 中，`trans`（譯文）與 `marks`（預先標記）留空，由 Claude 填入。
填好後把 JSON 拖進 reader.html 即可雙欄閱讀。
""",
    )
    ap.add_argument("input", help="PDF 或純文字檔路徑")
    ap.add_argument("-o", "--output", help="輸出 JSON 路徑（預設同檔名 .json）")
    ap.add_argument("--format", choices=["pdf", "txt"], help="輸入格式（預設依副檔名）")
    ap.add_argument(
        "--min-chars", type=int, default=100,
        help="段落最短字元數，低於此值視為雜訊丟棄（預設 100；註腳多的論文可調高；圖說不受此限）",
    )
    ap.add_argument("--title", help="手動指定論文標題")
    ap.add_argument(
        "--no-strip-repeated", action="store_true",
        help="不剔除跨頁重複的頁首頁尾（發現正文被誤刪時使用）",
    )
    a = ap.parse_args()

    src = Path(a.input)
    if not src.exists():
        print(f"錯誤：找不到 {src}", file=sys.stderr)
        return 1

    fmt = a.format or ("pdf" if src.suffix.lower() == ".pdf" else "txt")
    if fmt == "pdf":
        pages, paged = extract_pdf_pages(src), True
    else:
        pages, paged = text_to_pages(src.read_text(encoding="utf-8", errors="replace"))

    built, info = build_paragraphs(pages, paged, a.min_chars, not a.no_strip_repeated)
    if not built:
        print("錯誤：切不出任何段落。試著調低 --min-chars。", file=sys.stderr)
        return 1
    paras = [b["text"] for b in built]

    paragraphs = []
    for i, b in enumerate(built):
        p = b["text"]
        if b["caption"]:
            skip = "caption"                 # 圖說：不翻譯、不標色
        elif looks_like_table(p):
            skip = "likely_table"            # 被壓平的表格：翻譯時可略過
        else:
            skip = ""
        paragraphs.append({
            "i": i,
            "page": b["page"],
            "orig": p,
            "trans": "",
            "marks": [],
            **({"skip": skip} if skip else {}),
        })

    title_pool = [b["text"] for b in built if not b["caption"]] or paras
    doc = {
        "id": hashlib.sha256(("".join(paras[:5])).encode("utf-8")).hexdigest()[:16],
        "title": a.title or guess_title(title_pool, src.stem),
        "source_file": src.name,
        "created": str(date.today()),
        **({"page_count": len(pages)} if paged else {}),
        **({"stripped_header_footer": info["repeated"]} if info["repeated"] else {}),
        "glossary": {},
        "paragraphs": paragraphs,
    }

    out = Path(a.output) if a.output else src.with_suffix(".json")
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

    chars = sum(len(p["orig"]) for p in paragraphs)
    n_cap = sum(1 for p in paragraphs if p.get("skip") == "caption")
    n_tbl = sum(1 for p in paragraphs if p.get("skip") == "likely_table")
    chars_read = sum(len(p["orig"]) for p in paragraphs if not p.get("skip"))
    print(f"成功：{out}")
    print(f"　段落 {len(paras)} 段，原文合計 {chars:,} 字元（其中需翻譯的 {chars_read:,} 字元）")
    if paged:
        print(f"　逐頁抽取，共 {len(pages)} 頁；每段記錄起始頁（page 欄，是 PDF 頁序，不是紙本印刷頁碼）")
    else:
        print("　注意：純文字檔沒有分頁資訊，page 欄為 null；若要頁碼，請用換頁字元（\\f）分頁的文字檔或直接轉 PDF。")
    if info["repeated"]:
        shown = "；".join(f"「{s[:40]}」" for s in info["repeated"][:5])
        more = f" 等 {len(info['repeated'])} 種" if len(info["repeated"]) > 5 else ""
        print(f"　已剔除跨頁重複的頁首頁尾：{shown}{more}（若誤刪正文，加 --no-strip-repeated 重轉）")
    if info["joins"]:
        print(f"　接回 {info['joins']} 處跨頁被切斷的段落（page 記起始頁）")
    if n_cap:
        print(f"　其中 {n_cap} 段為圖說，已標 skip=caption（翻譯時略過）")
    if n_tbl:
        print(f"　其中 {n_tbl} 段疑似為壓平的表格／數據列，已標 skip=likely_table（翻譯時可略過）")
    if info["dropped"]:
        n_drop = sum(len(t) for t in info["dropped"])
        eg = "；".join(f"「{t[:30]}」" for t in info["dropped"][:3])
        print(f"　丟棄 {len(info['dropped'])} 個短於 --min-chars 的片段，共 {n_drop:,} 字元"
              f"（可能是標題、頁碼，或被切斷的短句；例：{eg}）。怕漏字可調低 --min-chars。")
    long_caps = [p["i"] for p in paragraphs
                 if p.get("skip") == "caption" and len(p["orig"]) > LONG_CAPTION_WARN]
    if long_caps:
        print(f"　警告：段落 {long_caps} 標為圖說但長度超過 {LONG_CAPTION_WARN} 字元，"
              "可能把後面的內文一起吞進去了，請開 JSON 檢查，必要時拆段或移除 skip。")
    if doc["title"] == src.stem:
        print("　注意：猜不出標題（前幾段疑似版權樣板），已用檔名。建議用 --title 指定。")
    print(f"　論文 id：{doc['id']}（reader.html 用此 id 分辨不同論文的標記）")
    print("\n下一步：")
    print("　1. 請 Claude 逐段填入 trans（譯文）與 marks（預先標記）")
    print("　2. 把 JSON 拖進 reader.html 開始閱讀")
    if len(paras) > 120:
        print(f"\n提示：段落數 {len(paras)} 偏多，翻譯會消耗較多時間；")
        print("　　　可考慮只翻你要精讀的章節（請 Claude 指定段落範圍）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
