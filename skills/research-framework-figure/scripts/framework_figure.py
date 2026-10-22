#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
framework_figure.py — 研究架構圖（概念模型圖）產生器

從一份 JSON 規格產出學術投稿等級的研究架構圖。支援中介、調節、被調節的中介、
序列中介等版式，輸出可再編輯的向量圖。

【設計原則】
1. **零依賴出 SVG**：SVG 由字串直接組出，只用標準庫，任何環境都跑得動。
   PPTX 匯出才需要 python-pptx（可選）。
2. **中英混排字型**：font-family 一律寫成 "Times New Roman, DFKai-SB, serif"——
   西文字型排在前面，中文字缺字時自動 fallback 到標楷體。這正是
   本技能要求的「中文＝標楷體、英數＝Times New Roman」在 SVG 的正確作法。
   ⚠️ 若檢視端沒有標楷體，中文會 fallback 成其他字型；產出後請自行確認，
      不要假裝已套上標楷體（同 management-figure 的誠實紀律）。
3. **可再編輯**：SVG 可用 Illustrator/Inkscape 開啟編修；PPTX 為原生圖形，
   可在 PowerPoint 內直接改字改框（口試前微調用）。

【用法】
    python framework_figure.py spec.json -o fig.svg
    python framework_figure.py spec.json -o fig.pptx --format pptx
    python framework_figure.py --demo -o demo.svg      # 內建示範規格（mediation_dual_controls 版式）
    python framework_figure.py --list-templates
（版式由規格的 template 欄位決定，沒有 --template 選項。）

【完整性自檢（2026-10-20 起）】
輸出前一律先核對「規格應有的變數方框數」與「版面實際畫出的方框數」：不符就在 stderr
列出缺哪些變數（label），以 exit code 3 結束，不寫檔、不印「成功」。PPTX 另核對
箭頭數與假說標籤數是否等於 SVG 的 class="conn"／class="hypo" 數（--allow-partial
只豁免缺 svg2drawingml 時的這兩項，方框數檢查不可豁免）。
mediation_dual_controls 至多畫 2 組 controls（下排左右各一）；給 3 組以上同樣 exit 3。
exit code：0 成功；1 輸入錯誤；2 缺 svg2drawingml 且未加 --allow-partial；3 圖與規格不符。

【PPTX 投影片】
固定 16:9（13.333×7.5 吋）。圖比投影片大時（例如 PRISMA 版式），整張圖連同字級等比縮小
到放得進投影片；放得下的圖不縮放。規格有 title 時 PPTX 也畫標題文字框；PRISMA 左側
階段標籤旁的細直線畫成原生直線（無箭頭頭、不以 conn 命名，不計入箭頭）。
方框內文字照 SVG 排：不自動換行、單項置中、多項編號靠左，每行基線對齊 SVG（字級與幾何同用
1 SVG 單位＝0.62 pt；行距與段前距只用整數點，因為 PowerPoint 會捨入小數點）。

last_verified: 2026-10-20
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

# L1 修復(2026-09-20)：本檔原本完全沒有 Windows 主控台編碼保護，cp950 主控台印
# 「成功：已輸出…（版式…）」這類訊息時可能 UnicodeEncodeError；統一比照家族寫法。
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

# ── 版面常數（可由 spec 的 style 區塊覆寫）──────────────────────────────
DEFAULTS = {
    "font_family": "Times New Roman, DFKai-SB, BiauKai, serif",
    "font_size_header": 19,     # 方框標題列
    "font_size_item": 17,       # 方框內條列
    "font_size_hypo": 20,       # H1/H2/H3 假說標籤
    "stroke": "#000000",
    "stroke_width": 1.8,
    "fill": "#FFFFFF",
    "text_color": "#000000",
    "line_height": 27,
    "box_pad_x": 14,
    "box_pad_y": 12,
    "header_gap": 8,            # 標題列與內容的分隔線間距
    "margin": 40,
}

TEMPLATES = {
    "mediation_dual_controls": "中介模型＋雙控制變數框（每個依變數各一組控制變數，至多 2 組）",
    "mediation": "簡單中介模型 X→M→Y（不畫控制變數框；需要控制變數框請改用 mediation_dual_controls）",
    "moderation": "調節模型 W 調節 X→Y（調節箭頭指向路徑中點）",
    "moderated_mediation": "被調節的中介 X→M→Y，W 調節其中一條路徑",
    "serial_mediation": "序列中介 X→M1→M2→Y",
    "sample_flow": "樣本流程圖，mode=prisma（PRISMA 2020 文獻回顧流程圖）"
                   " 或 mode=attrition（樣本刪減圖）",
}


# ── 小工具 ─────────────────────────────────────────────────────────────
def esc(s: Any) -> str:
    """XML 逸出。"""
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def text_w(s: str, size: float) -> float:
    """估算字串寬度：CJK 全形約 1.0em，西文約 0.52em。用於自動決定框寬。"""
    w = 0.0
    for ch in str(s):
        w += size * (1.0 if ord(ch) > 0x2E80 else 0.52)
    return w


class Box:
    """一個帶標題列與條列內容的方框。"""

    def __init__(self, label: str, items: list[str], st: dict, min_w: float = 0):
        self.label = label
        self.items = items or []
        self.st = st
        self.numbered = len(self.items) > 1

        widest = text_w(label, st["font_size_header"])
        for i, it in enumerate(self.items, 1):
            prefix = f"{i}. " if self.numbered else ""
            widest = max(widest, text_w(prefix + it, st["font_size_item"]))
        self.w = max(min_w, widest + st["box_pad_x"] * 2)

        self.header_h = st["font_size_header"] + st["box_pad_y"] * 2
        body = len(self.items) * st["line_height"]
        self.body_h = (body + st["box_pad_y"] * 2) if self.items else 0
        self.h = self.header_h + self.body_h
        self.x = 0.0
        self.y = 0.0

    # 幾何輔助
    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    def anchor(self, side: str) -> tuple[float, float]:
        return {
            "top": (self.cx, self.y),
            "bottom": (self.cx, self.y + self.h),
            "left": (self.x, self.cy),
            "right": (self.x + self.w, self.cy),
        }[side]

    # 文字基線相對方框頂端的距離（SVG 單位），與 svg() 用的是同一套公式；PPTX 匯出靠它把
    # 框內每一行對到 SVG 的位置（測試逐框核對兩者一致，改 svg() 的排法時兩邊要一起改）。
    def header_baseline(self) -> float:
        return self.header_h / 2 + self.st["font_size_header"] * 0.36

    def item_baseline(self, i: int) -> float:
        """第 i 項（從 1 起）條列的基線。"""
        st = self.st
        return (self.header_h + st["box_pad_y"] + (i - 1) * st["line_height"]
                + st["font_size_item"] * 0.9)

    def svg(self) -> str:
        st = self.st
        out = [
            f'<rect x="{self.x:.1f}" y="{self.y:.1f}" width="{self.w:.1f}" '
            f'height="{self.h:.1f}" fill="{st["fill"]}" stroke="{st["stroke"]}" '
            f'stroke-width="{st["stroke_width"]}"/>'
        ]
        # 標題列（置中）
        ty = self.y + self.header_h / 2 + st["font_size_header"] * 0.36
        out.append(
            f'<text x="{self.cx:.1f}" y="{ty:.1f}" text-anchor="middle" '
            f'font-family="{esc(st["font_family"])}" font-size="{st["font_size_header"]}" '
            f'font-weight="bold" fill="{st["text_color"]}">{esc(self.label)}</text>'
        )
        if not self.items:
            return "\n".join(out)

        # 標題與內容的分隔線
        sep = self.y + self.header_h
        out.append(
            f'<line x1="{self.x:.1f}" y1="{sep:.1f}" x2="{self.x + self.w:.1f}" '
            f'y2="{sep:.1f}" stroke="{st["stroke"]}" stroke-width="{st["stroke_width"]}"/>'
        )
        # 條列內容：多項編號者靠左（易讀），單項者置中（符合學術架構圖慣例）
        centered = not self.numbered
        tx = self.cx if centered else self.x + st["box_pad_x"]
        anchor = ' text-anchor="middle"' if centered else ""
        for i, it in enumerate(self.items, 1):
            iy = (
                sep
                + st["box_pad_y"]
                + (i - 1) * st["line_height"]
                + st["font_size_item"] * 0.9
            )
            prefix = f"{i}. " if self.numbered else ""
            out.append(
                f'<text x="{tx:.1f}" y="{iy:.1f}"{anchor} font-family="{esc(st["font_family"])}" '
                f'font-size="{st["font_size_item"]}" font-weight="bold" '
                f'fill="{st["text_color"]}">{esc(prefix + it)}</text>'
            )
        return "\n".join(out)


# 假說標籤底框的尺寸常數（SVG 單位）。arrow() 用它們把底框沿線的法線方向推開（底框
# 完全避開線）；PPTX 匯出不再另算位置，而是「從 SVG 讀回那個底框 rect」放標籤文字框，
# 並用 HYPO_TEXT_DY（文字基線相對底框中心的下移量）確認 rect 與文字配得上對。
HYPO_HALF_W = 22
HYPO_HALF_H = 13
HYPO_GAP = 4
HYPO_TEXT_DY = 6


def arrow(p1, p2, st, label="", dashed=False, curve=0.0) -> str:
    """畫一條帶箭頭的線；curve≠0 時畫二次貝茲曲線（控制變數用虛線彎箭頭）。"""
    x1, y1 = p1
    x2, y2 = p2
    dash = ' stroke-dasharray="7,5"' if dashed else ""
    if curve:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = x2 - x1, y2 - y1
        n = (dx**2 + dy**2) ** 0.5 or 1.0
        cxp, cyp = mx - dy / n * curve, my + dx / n * curve
        d = f"M {x1:.1f},{y1:.1f} Q {cxp:.1f},{cyp:.1f} {x2:.1f},{y2:.1f}"
    else:
        d = f"M {x1:.1f},{y1:.1f} L {x2:.1f},{y2:.1f}"

    # class="conn" 是給 PPTX 匯出用的語意標記：svg2drawingml 會據此挑出
    # 連接線轉成原生 custGeom 形狀。改動請同步 build_pptx()。
    out = [
        f'<path class="conn" d="{d}" fill="none" stroke="{st["stroke"]}" '
        f'stroke-width="{st["stroke_width"]}"{dash} marker-end="url(#ah)"/>'
    ]
    if label:
        # 標籤沿線的法線方向往外推，讓底色方框完全避開線。
        # 舊版把方框疊在中點正上方：水平線沒事，斜線與直線會被方框蓋掉一段（看起來斷線）。
        if curve:
            mx, my = (x1 + 2 * cxp + x2) / 4, (y1 + 2 * cyp + y2) / 4  # 貝茲曲線 t=0.5
        else:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = x2 - x1, y2 - y1
        n = (dx**2 + dy**2) ** 0.5 or 1.0
        nx, ny = -dy / n, dx / n
        if ny > 0 or (ny == 0 and nx < 0):  # 一律放線的上方；垂直線放右側
            nx, ny = -nx, -ny
        half_w, half_h, gap = HYPO_HALF_W, HYPO_HALF_H, HYPO_GAP
        off = abs(nx) * half_w + abs(ny) * half_h + gap
        lx, ly = mx + nx * off, my + ny * off  # 方框中心
        out.append(
            f'<rect x="{lx - half_w:.1f}" y="{ly - half_h:.1f}" width="{2 * half_w}" '
            f'height="{2 * half_h}" fill="{st["fill"]}" stroke="none"/>'
        )
        out.append(
            f'<text class="hypo" x="{lx:.1f}" y="{ly + HYPO_TEXT_DY:.1f}" text-anchor="middle" '
            f'font-family="{esc(st["font_family"])}" font-size="{st["font_size_hypo"]}" '
            f'font-weight="bold" fill="{st["text_color"]}">{esc(label)}</text>'
        )
    return "\n".join(out)


# ── 版式：中介＋雙控制變數框（使用者附圖的標準版式）────────────────────
# 下排只有左右兩個位置；第 3 組以後的 controls 版面不畫，由 _require_boxes_match_spec()
# 攔下並說明上限（舊版第 3 組會疊在 x=0、程式照樣 exit 0）。
_DUAL_CONTROLS_MAX = 2


def layout_mediation_dual_controls(spec: dict, st: dict) -> tuple[str, float, float, list[Box]]:
    """回傳 (SVG 片段, W, H, 實際畫出的 Box 清單)；PPTX 匯出與完整性自檢都吃這份 Box。"""
    m = Box(spec["m"]["label"], spec["m"].get("items", []), st)
    x = Box(spec["x"]["label"], spec["x"].get("items", []), st, min_w=250)
    y = Box(spec["y"]["label"], spec["y"].get("items", []), st, min_w=330)
    ctrls = [Box(c["label"], c.get("items", []), st)
             for c in spec.get("controls", [])[:_DUAL_CONTROLS_MAX]]

    mg = st["margin"]
    gap_v = 90          # 上排與中排的垂直間距
    gap_h = 110         # X／Y 與中央的水平間距

    top_w = max(m.w, x.w + y.w + gap_h * 2)
    bot_w = sum(c.w for c in ctrls) + (100 if len(ctrls) > 1 else 0)
    W = max(top_w, bot_w) + mg * 2

    # 上排：M 置中
    m.x, m.y = (W - m.w) / 2, mg
    # 中排：X 左、Y 右
    mid_y = m.y + m.h + gap_v
    x.x, x.y = mg + 20, mid_y
    y.x, y.y = W - mg - 20 - y.w, mid_y - 10

    # 下排：控制變數框
    bot_y = max(x.y + x.h, y.y + y.h) + 95
    if ctrls:
        if len(ctrls) == 1:
            ctrls[0].x = (W - ctrls[0].w) / 2
        else:
            ctrls[0].x = mg + 20
            ctrls[1].x = W - mg - 20 - ctrls[1].w
        for c in ctrls:
            c.y = bot_y

    H = (max([c.y + c.h for c in ctrls]) if ctrls else mid_y + max(x.h, y.h)) + mg

    drawn = [m, x, y] + ctrls
    parts = [b.svg() for b in drawn]
    hyp = spec.get("hypotheses", {})

    # H1：X → M（左下往右上）
    parts.append(
        arrow(
            (x.x + x.w * 0.55, x.y),
            (m.x + m.w * 0.06, m.y + m.h),
            st,
            hyp.get("h1", "H1"),
        )
    )
    # H2：X → Y（水平主路徑）
    parts.append(arrow(x.anchor("right"), (y.x, y.cy), st, hyp.get("h2", "H2")))
    # H3：M → Y（右上往右下）
    parts.append(
        arrow(
            (m.x + m.w * 0.94, m.y + m.h),
            (y.x + y.w * 0.45, y.y),
            st,
            hyp.get("h3", "H3"),
        )
    )
    # 控制變數：虛線彎箭頭指向其對應的依變數
    tgt = {"m": m, "y": y}
    for i, c in enumerate(ctrls):
        t = tgt.get(spec["controls"][i].get("target", "y"), y)
        parts.append(
            arrow(
                (c.cx, c.y),
                (t.cx - t.w * 0.18, t.y + t.h) if t is m else (t.cx, t.y + t.h),
                st,
                dashed=True,
                curve=55 if i == 0 else -55,
            )
        )
    return "\n".join(parts), W, H, drawn


def layout_generic(spec: dict, st: dict) -> tuple[str, float, float, list[Box]]:
    """中介／調節／被調節的中介／序列中介的通用水平版式。

    回傳 (SVG 片段, W, H, 實際畫出的 Box 清單)。注意本版式「不畫」controls；
    非序列版式只畫第一個中介；序列版式不畫 moderator——規格含這些欄位時，
    由 _require_boxes_match_spec() 攔下，不會靜默丟掉。
    """
    tpl = spec.get("template", "mediation")
    mg = st["margin"]
    nodes: list[Box] = []

    xb = Box(spec["x"]["label"], spec["x"].get("items", []), st, min_w=230)
    yb = Box(spec["y"]["label"], spec["y"].get("items", []), st, min_w=230)
    mids = spec.get("mediators") or ([spec["m"]] if spec.get("m") else [])
    mbs = [Box(d["label"], d.get("items", []), st, min_w=230) for d in mids]

    gap = 130
    row_h = max([b.h for b in [xb, yb] + mbs] or [80])
    top_y = mg + 150

    if tpl == "serial_mediation" and len(mbs) >= 2:
        seq = [xb] + mbs + [yb]
        cx = mg
        for b in seq:
            b.x, b.y = cx, top_y
            cx += b.w + gap
        W = cx - gap + mg
        nodes = seq
        parts = [b.svg() for b in nodes]
        hyp = spec.get("hypotheses", {})
        for i in range(len(seq) - 1):
            parts.append(
                arrow(
                    seq[i].anchor("right"),
                    seq[i + 1].anchor("left"),
                    st,
                    hyp.get(f"h{i + 1}", ""),
                )
            )
        H = top_y + row_h + mg
        return "\n".join(parts), W, H, list(nodes)

    # 中介：X 左、M 上中、Y 右
    mb = mbs[0] if mbs else None
    xb.x, xb.y = mg, top_y
    if mb:
        mb.x = mg + xb.w + gap
        mb.y = mg
        yb.x = mb.x + mb.w + gap
    else:
        yb.x = mg + xb.w + gap * 2
    yb.y = top_y
    W = yb.x + yb.w + mg
    nodes = [b for b in [xb, mb, yb] if b]
    parts = [b.svg() for b in nodes]
    hyp = spec.get("hypotheses", {})

    if mb:
        parts.append(
            arrow((xb.cx, xb.y), (mb.x, mb.y + mb.h), st, hyp.get("h1", "H1"))
        )
        parts.append(
            arrow((mb.x + mb.w, mb.y + mb.h), (yb.cx, yb.y), st, hyp.get("h3", "H3"))
        )
    parts.append(arrow(xb.anchor("right"), yb.anchor("left"), st, hyp.get("h2", "H2")))

    H = top_y + row_h + mg
    # 調節變數：箭頭指向 X→Y 路徑中點（學術慣例，不是指向 Y）
    if spec.get("moderator"):
        wb = Box(
            spec["moderator"]["label"], spec["moderator"].get("items", []), st, min_w=230
        )
        wb.x, wb.y = (xb.cx + yb.cx) / 2 - wb.w / 2, top_y + row_h + 110
        parts.append(wb.svg())
        midp = ((xb.x + xb.w + yb.x) / 2, xb.cy)
        parts.append(arrow((wb.cx, wb.y), midp, st))
        nodes.append(wb)
        H = wb.y + wb.h + mg
    return "\n".join(parts), W, H, nodes


# ── 版式：樣本流程圖（sample_flow：PRISMA 2020／樣本刪減圖）──────────────
def _sample_flow_error(msg: str) -> None:
    """sample_flow 專用的錯誤出口：印清楚訊息＋非零 exit code，絕不靜默放行。

    呼應本技能家族的教訓——數字或規格對不上時，禁止「先畫出來再說」。
    """
    print(f"錯誤：{msg}", file=sys.stderr)
    raise SystemExit(1)


def _prisma_reconcile(spec: dict) -> dict:
    """驗證並算出 prisma mode 每個階段框要顯示的 n。

    設計取向：單一事實來源——使用者只填「原始的來源數／排除數」，每個階段框
    顯示的 n 一律由程式算出，不再另外要求使用者填一次算式結果。這樣就不會有
    「兩份數字都填、但剛好填成同一個錯值」而對帳通過的假象；任一步驟算出負數
    （代表排除數超過可排除的樣本），直接視為對帳失敗。
    """
    ident = spec.get("identification") or {}
    sources = ident.get("sources") or []
    if not sources:
        _sample_flow_error("sample_flow(prisma) 缺少 identification.sources（至少一筆來源）")
    for i, s in enumerate(sources):
        if "label" not in s or "n" not in s:
            _sample_flow_error(f"identification.sources[{i}] 需含 label 與 n 兩個欄位")

    dup = int(ident.get("duplicates_removed", 0))
    # PRISMA 2020 識別框的第二項：「自動化工具判定不合格之記錄」（records marked as
    # ineligible by automation tools）。對接 literature-matrix-builder 的 stage1 規則層
    # （年份／語言／關鍵字等確定性規則排除，rule != duplicate_doi）；沒有就填 0。
    automation_excluded = int(ident.get("automation_excluded", 0))
    if dup < 0 or automation_excluded < 0:
        _sample_flow_error("identification.duplicates_removed 與 automation_excluded 不可為負數")
    screening = spec.get("screening") or {}
    retrieval = spec.get("retrieval") or {}
    eligibility = spec.get("eligibility") or {}
    included_spec = spec.get("included") or {}

    reasons = eligibility.get("excluded_reasons") or []
    for i, r in enumerate(reasons):
        if "reason" not in r or "n" not in r:
            _sample_flow_error(f"eligibility.excluded_reasons[{i}] 需含 reason 與 n 兩個欄位")

    total_identified = sum(int(s["n"]) for s in sources)
    screened_n = total_identified - dup - automation_excluded
    scr_excluded = int(screening.get("excluded", 0))
    sought_n = screened_n - scr_excluded
    not_retrieved = int(retrieval.get("not_retrieved", 0))
    assessed_n = sought_n - not_retrieved
    elig_excluded_total = sum(int(r["n"]) for r in reasons)
    included_n = assessed_n - elig_excluded_total

    for label, val in (
        ("records screened（已識別扣除重複與自動化工具判定不合格後）", screened_n),
        ("reports sought（篩選後扣除篩選排除）", sought_n),
        ("reports assessed（檢索後扣除無法取得）", assessed_n),
        ("studies included（資格評估後扣除資格排除）", included_n),
    ):
        if val < 0:
            _sample_flow_error(
                f"PRISMA 對帳失敗：{label} 計算結果為 {val}（負數）。"
                f"排除或重複數超過了上一階段可排除的樣本數，請檢查輸入數字。"
            )

    return {
        "sources": sources, "dup": dup, "automation_excluded": automation_excluded,
        "ident": ident, "total_identified": total_identified,
        "screened_n": screened_n, "scr_excluded": scr_excluded,
        "sought_n": sought_n, "not_retrieved": not_retrieved,
        "assessed_n": assessed_n, "reasons": reasons,
        "elig_excluded_total": elig_excluded_total, "included_n": included_n,
        "screening": screening, "retrieval": retrieval,
        "eligibility": eligibility, "included_spec": included_spec,
    }


def _prisma_boxes(spec: dict, st: dict) -> dict:
    """建出 prisma mode 的方框幾何（SVG 與 PPTX 共用同一份定位結果）。"""
    g = _prisma_reconcile(spec)
    mg = st["margin"]
    col_gap_v = 55       # 主欄方框上下間距
    side_gap_h = 90      # 主欄到右側排除框的水平間距
    stage_w = 46         # 左側直式階段標籤預留寬度

    src_items = [f"{s['label']}（n={s['n']}）" for s in g["sources"]]
    src_items.append(f"小計 n={g['total_identified']}")
    b_identified = Box("已識別之記錄", src_items, st, min_w=260)
    dup_items = [f"移除重複記錄（n={g['dup']}）"]
    if g["automation_excluded"] > 0 or "automation_excluded" in g["ident"]:
        auto_label = g["ident"].get("automation_excluded_label", "自動化工具判定不合格")
        dup_items.append(f"{auto_label}（n={g['automation_excluded']}）")
    b_dup = Box("移除重複與不合格記錄", dup_items, st, min_w=260)
    b_screened = Box("篩選之記錄", [f"n = {g['screened_n']}"], st, min_w=260)
    b_sought = Box("尋求檢索之報告", [f"n = {g['sought_n']}"], st, min_w=260)
    b_assessed = Box("評估資格之報告", [f"n = {g['assessed_n']}"], st, min_w=260)
    included_label = g["included_spec"].get("label", "納入之研究")
    b_included = Box(included_label, [f"n = {g['included_n']}"], st, min_w=260)
    main = [b_identified, b_dup, b_screened, b_sought, b_assessed, b_included]

    chain_w = max(b.w for b in main)
    x_main = mg + stage_w + 30
    y = mg
    for b in main:
        b.x = x_main + (chain_w - b.w) / 2
        b.y = y
        y += b.h + col_gap_v

    excl_label = g["screening"].get("excluded_label", "篩選排除")
    b_scr = Box(excl_label, [f"n = {g['scr_excluded']}"], st, min_w=200)
    nr_label = g["retrieval"].get("not_retrieved_label", "無法取得全文")
    b_nr = Box(nr_label, [f"n = {g['not_retrieved']}"], st, min_w=200)
    reasons_items = [f"{r['reason']}（n={r['n']}）" for r in g["reasons"]] or ["（未提供排除理由）"]
    elig_label = g["eligibility"].get("label", "資格排除（依理由）")
    b_elig = Box(elig_label, reasons_items, st, min_w=240)
    side = [b_scr, b_nr, b_elig]

    x_side = x_main + chain_w + side_gap_h
    b_scr.x, b_scr.y = x_side, b_screened.cy - b_scr.h / 2
    b_nr.x, b_nr.y = x_side, b_sought.cy - b_nr.h / 2
    b_elig.x, b_elig.y = x_side, b_assessed.cy - b_elig.h / 2

    arrows = [
        (main[i], "bottom", main[i + 1], "top", False) for i in range(len(main) - 1)
    ]
    arrows += [
        (b_screened, "right", b_scr, "left", False),
        (b_sought, "right", b_nr, "left", False),
        (b_assessed, "right", b_elig, "left", False),
    ]

    ident_y0, ident_y1 = b_identified.y, b_dup.y + b_dup.h
    scr_y0 = b_screened.y
    scr_y1 = max(b_assessed.y + b_assessed.h, b_elig.y + b_elig.h)
    inc_y0, inc_y1 = b_included.y, b_included.y + b_included.h
    lx = mg + stage_w / 2 + 10
    stage_labels = [
        {"text": "Identification", "lx": lx, "y0": ident_y0, "y1": ident_y1,
         "cx": lx, "cy": (ident_y0 + ident_y1) / 2},
        {"text": "Screening", "lx": lx, "y0": scr_y0, "y1": scr_y1,
         "cx": lx, "cy": (scr_y0 + scr_y1) / 2},
        {"text": "Included", "lx": lx, "y0": inc_y0, "y1": inc_y1,
         "cx": lx, "cy": (inc_y0 + inc_y1) / 2},
    ]

    all_boxes = main + side
    W = max(b.x + b.w for b in all_boxes) + mg
    H = max(b.y + b.h for b in all_boxes) + mg
    return {"main": main, "side": side, "arrows": arrows,
            "stage_labels": stage_labels, "W": W, "H": H}


def _attrition_boxes(spec: dict, st: dict) -> dict:
    """建出 attrition mode 的方框幾何（SVG 與 PPTX 共用同一份定位結果）。

    自動對帳（不可省略）：對每一步 i（i>=1）檢查
    「上一步 remaining − 這一步 excluded == 這一步 remaining」，
    只要有一步不成立就印出清楚錯誤（第幾步、期望值、實際值）並以非零
    exit code 結束，不畫出對不上的圖。
    """
    unit = spec.get("unit", "筆")
    steps = spec.get("steps") or []
    if len(steps) < 2:
        _sample_flow_error("sample_flow(attrition) 的 steps 至少需要 2 筆（起始樣本＋至少一次篩選）")
    for i, s in enumerate(steps):
        if "label" not in s or "remaining" not in s:
            _sample_flow_error(f"steps[{i}] 缺少必要欄位 label 或 remaining")

    for i in range(1, len(steps)):
        prev_remaining = int(steps[i - 1]["remaining"])
        excluded = int(steps[i].get("excluded", 0))
        remaining = int(steps[i]["remaining"])
        expected = prev_remaining - excluded
        if expected != remaining:
            _sample_flow_error(
                f"樣本刪減對帳失敗於第 {i + 1} 步（{steps[i].get('label', '')}）："
                f"上一步剩餘 {prev_remaining} − 本步排除 {excluded} = {expected}，"
                f"但規格填的 remaining 是 {remaining}，兩者不一致，請檢查數字。"
            )

    mg = st["margin"]
    col_gap_v = 55
    side_gap_h = 90

    main = []
    for i, s in enumerate(steps):
        header = s["label"]
        if i == len(steps) - 1:
            header = f"{header}（最終樣本）"
        items = [f"N = {int(s['remaining']):,} {unit}"]
        main.append(Box(header, items, st, min_w=280))

    chain_w = max(b.w for b in main)
    x_main = mg
    y = mg
    for b in main:
        b.x = x_main + (chain_w - b.w) / 2
        b.y = y
        y += b.h + col_gap_v

    side, targets = [], []
    for i in range(1, len(steps)):
        excluded = int(steps[i].get("excluded", 0))
        reason = steps[i].get("reason", "")
        items = [f"排除 n = {excluded}：{reason}"] if reason else [f"排除 n = {excluded}"]
        b = Box("排除說明", items, st, min_w=220)
        side.append(b)
        targets.append(main[i])

    x_side = x_main + chain_w + side_gap_h
    for b, target in zip(side, targets):
        b.x = x_side
        b.y = target.cy - b.h / 2

    arrows = [(main[i], "bottom", main[i + 1], "top", False) for i in range(len(main) - 1)]
    arrows += [(target, "right", b, "left", False) for b, target in zip(side, targets)]

    all_boxes = main + side
    W = max(b.x + b.w for b in all_boxes) + mg
    H = max(b.y + b.h for b in all_boxes) + mg
    return {"main": main, "side": side, "arrows": arrows, "stage_labels": [], "W": W, "H": H}


def _layout_sample_flow_boxes(spec: dict, st: dict) -> dict:
    """依 mode 分派到 prisma／attrition 的幾何建構；未知 mode 直接報錯（不設預設值）。"""
    mode = spec.get("mode")
    if mode == "prisma":
        return _prisma_boxes(spec, st)
    if mode == "attrition":
        return _attrition_boxes(spec, st)
    _sample_flow_error(
        f"template 'sample_flow' 需要 mode 欄位為 'prisma' 或 'attrition'（收到：{mode!r}）"
    )


# PRISMA 直式階段標籤旁細直線（裝飾線，沒有箭頭頭）的線寬；SVG 與 PPTX 共用。
_STAGE_LINE_W = 1


def layout_sample_flow(spec: dict, st: dict) -> tuple[str, float, float, list[Box]]:
    """樣本流程圖（PRISMA 2020 / 樣本刪減圖）。所有框、箭頭、標籤皆為具體 SVG
    元素（<rect>/<path>/<line>/<text>），供 count_elements.py 逐格式清點比對。
    回傳 (SVG 片段, W, H, 實際畫出的 Box 清單)。
    """
    geo = _layout_sample_flow_boxes(spec, st)
    drawn = geo["main"] + geo["side"]
    parts = [b.svg() for b in drawn]
    for fb, fs, tb, ts, dashed in geo["arrows"]:
        parts.append(arrow(fb.anchor(fs), tb.anchor(ts), st, dashed=dashed))
    for lab in geo.get("stage_labels", []):
        lx, y0, y1 = lab["lx"], lab["y0"], lab["y1"]
        parts.append(
            f'<line x1="{lx:.1f}" y1="{y0:.1f}" x2="{lx:.1f}" y2="{y1:.1f}" '
            f'stroke="{st["stroke"]}" stroke-width="{_STAGE_LINE_W}"/>'
        )
        parts.append(
            f'<text x="{lab["cx"]:.1f}" y="{lab["cy"]:.1f}" text-anchor="middle" '
            f'font-family="{esc(st["font_family"])}" font-size="{st["font_size_header"]}" '
            f'font-weight="bold" fill="{st["text_color"]}" '
            f'transform="rotate(-90 {lab["cx"]:.1f} {lab["cy"]:.1f})">{esc(lab["text"])}</text>'
        )
    return "\n".join(parts), geo["W"], geo["H"], drawn


def _style(spec: dict) -> dict:
    st = dict(DEFAULTS)
    st.update(spec.get("style", {}))
    return st


def _layout(spec: dict, st: dict) -> tuple[str, float, float, list[Box]]:
    """版式分派的唯一入口：回傳 (SVG 片段, W, H, 實際畫出的 Box 清單)。

    幾何單一來源——build_svg 與 build_pptx 都從這裡拿 Box，PPTX 不再另外重算一份
    方框位置（舊版只重寫了 sample_flow 與 mediation_dual_controls，其他版式的
    PPTX 變數方框是空的，程式卻照樣 exit 0 並印「成功」）。
    """
    tpl = spec.get("template", "mediation")
    if tpl == "mediation_dual_controls":
        return layout_mediation_dual_controls(spec, st)
    if tpl == "sample_flow":
        return layout_sample_flow(spec, st)
    return layout_generic(spec, st)


# ── 完整性自檢：規格要求的變數方框，版面必須真的畫出來 ─────────────────────
_EXIT_INCOMPLETE = 3
# PRISMA 版式結構固定：主欄 6 框（已識別／移除重複／篩選／檢索／評估／納入）＋右側 3 框
# （篩選排除／無法取得／資格排除）。寫成常數而不是沿用版面函式的框數，這樣版面少畫
# 一框時才攔得到；日後版式真的改了框數，這裡會報錯逼你同步更新（並更新測試）。
_PRISMA_BOX_COUNT = 9


def _incomplete_exit(lines: list[str]) -> None:
    """完整性自檢不過的唯一出口：stderr 印明細、exit code 3，呼叫端不得再寫檔。"""
    print("\n".join(lines), file=sys.stderr)
    raise SystemExit(_EXIT_INCOMPLETE)


def _expected_boxes(spec: dict) -> list[tuple[str, str]]:
    """只看規格、不看版面程式：規格要求畫出的變數方框，回傳 [(角色, label)]。

    x、y、m（或 mediators 逐個）、moderator、controls 逐個，各算一框。
    sample_flow 不走這裡（見 _expected_sample_flow_count）。
    """
    out: list[tuple[str, str]] = []
    for key in ("x", "y"):
        d = spec.get(key)
        if d:
            out.append((key, str(d.get("label", ""))))
    if spec.get("mediators"):
        for i, d in enumerate(spec["mediators"], 1):
            out.append((f"mediators[{i}]", str(d.get("label", ""))))
    elif spec.get("m"):
        out.append(("m", str(spec["m"].get("label", ""))))
    if spec.get("moderator"):
        out.append(("moderator", str(spec["moderator"].get("label", ""))))
    for i, c in enumerate(spec.get("controls") or [], 1):
        out.append((f"controls[{i}]", str(c.get("label", ""))))
    return out


def _expected_sample_flow_count(spec: dict) -> int:
    """sample_flow 應有的方框數：attrition＝2×steps−1（主欄 N 框＋N−1 個排除說明框）；
    prisma＝固定結構。未知 mode 直接報錯，不猜。"""
    mode = spec.get("mode")
    if mode == "attrition":
        return 2 * len(spec.get("steps") or []) - 1
    if mode == "prisma":
        return _PRISMA_BOX_COUNT
    _sample_flow_error(
        f"template 'sample_flow' 需要 mode 欄位為 'prisma' 或 'attrition'（收到：{mode!r}）"
    )
    return 0  # 不可達（_sample_flow_error 一定 raise）


def _require_boxes_match_spec(spec: dict, boxes: list[Box]) -> None:
    """規格要求的變數方框 vs 版面實際交出的 Box：不符就印明細、exit 3，絕不放行。

    SVG 與 PPTX 兩條輸出路徑都先過這關，過了才寫檔。版式不畫的欄位
    （例如 mediation 的 controls、serial_mediation 的 moderator）也在這裡被攔下，
    而不是靜默從圖上消失。
    """
    tpl = spec.get("template", "mediation")
    drawn = [str(b.label) for b in boxes]

    if tpl == "sample_flow":
        n_exp = _expected_sample_flow_count(spec)
        if len(boxes) == n_exp:
            return
        _incomplete_exit([
            f"錯誤：版式 sample_flow（mode={spec.get('mode')}）的圖與規格不符，已中止，未寫出任何檔案。",
            f"  規格應有 {n_exp} 個方框，版面實際只畫出 {len(boxes)} 個。",
            "  此版式的框由 steps／sources 欄位決定，沒有逐變數 label 可比對；"
            "實際畫出的框標題：" + "、".join(drawn),
        ])
        return

    expected = _expected_boxes(spec)
    pool: dict[str, int] = {}
    for label in drawn:
        pool[label] = pool.get(label, 0) + 1
    missing: list[tuple[str, str]] = []
    for role, label in expected:
        if pool.get(label, 0) > 0:
            pool[label] -= 1
        else:
            missing.append((role, label))
    extra = [label for label, n in pool.items() for _ in range(n)]
    if not missing and not extra:
        return

    lines = [
        f"錯誤：版式 {tpl} 的圖與規格不符，已中止，未寫出任何檔案。",
        f"  規格應有 {len(expected)} 個變數方框，版面實際只畫出 {len(boxes)} 個。",
    ]
    if missing:
        lines.append("  缺少的變數：" + "；".join(f"{r}（label：{l}）" for r, l in missing))
    if extra:
        lines.append("  版面多畫了規格沒有的框：" + "；".join(extra))
    kinds = {r.split("[")[0] for r, _ in missing}
    hints = []
    if "controls" in kinds and tpl == "mediation_dual_controls":
        hints.append(
            f"版式 mediation_dual_controls 最多 {_DUAL_CONTROLS_MAX} 組 controls（下排左右各一，"
            f"各以虛線彎箭頭指向其 target）；規格給了 {len(spec.get('controls') or [])} 組，"
            f"第 {_DUAL_CONTROLS_MAX + 1} 組起不會畫。請把控制變數合併成至多 "
            f"{_DUAL_CONTROLS_MAX} 組（例如依應變數 M、Y 各一組）"
        )
    elif "controls" in kinds:
        hints.append(
            f"版式 {tpl} 不畫控制變數框：要控制變數框請改用 template "
            "\"mediation_dual_controls\"，或從規格移除 controls 欄位"
        )
    if "moderator" in kinds:
        hints.append(
            f"版式 {tpl} 不畫調節變數框：請改用 \"moderation\" 或 \"moderated_mediation\"，"
            "或從規格移除 moderator 欄位"
        )
    if "mediators" in kinds:
        hints.append(
            f"版式 {tpl} 只畫第一個中介框：多個中介請改用 \"serial_mediation\"，"
            "或只保留一個中介"
        )
    if not hints:
        hints.append("請檢查規格欄位是否為此版式所支援（見 references/framework-figure-spec.md）")
    lines.append("  建議：" + "；".join(hints))
    _incomplete_exit(lines)


def build_svg(spec: dict) -> str:
    st = _style(spec)
    body, W, H, boxes = _layout(spec, st)
    _require_boxes_match_spec(spec, boxes)
    return _compose_svg(spec, st, body, W, H)


def _compose_svg(spec: dict, st: dict, body: str, W: float, H: float) -> str:
    """把版面片段包成完整 SVG（標題、marker 定義、背景）。"""
    title = spec.get("title", "")
    title_svg = ""
    if title:
        # class="title"：給 PPTX 匯出讀回標題位置與字級用（同 conn／hypo 的語意標記）
        title_svg = (
            f'<text class="title" x="{W / 2:.1f}" y="{st["margin"] * 0.75:.1f}" text-anchor="middle" '
            f'font-family="{esc(st["font_family"])}" font-size="{st["font_size_header"] + 4}" '
            f'font-weight="bold" fill="{st["text_color"]}">{esc(title)}</text>'
        )
        H += 10

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}">
<defs>
<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="{st['stroke']}"/>
</marker>
</defs>
<rect width="100%" height="100%" fill="#FFFFFF"/>
{title_svg}
{body}
</svg>
"""


# ── PPTX 匯出（可選，需 python-pptx）────────────────────────────────────
# PPTX 內所有圖形與字級共用同一個換算：1 SVG 單位 = _PPTX_PT_PER_UNIT × fit 點（pt）。
# 方框、假說標籤文字框、連接線（custGeom）、標題、階段標籤與其細直線、所有字級都乘這同一個
# 係數。舊版有兩次不一致：方框乘 0.75 px、連接線 1.0 px（箭頭偏離方框，2026-10-20 第一輪已修）；
# 幾何 0.75 px＝0.5625 pt、字級卻是 0.62 pt（字比框大約 10%，長的一行在 PowerPoint 被折成
# 兩行，第三輪修）。現在字級維持 0.62 pt，幾何跟著放大到同一個 0.62 pt，字與框的比例＝SVG。
#
# fit（≤1，只縮不放）：投影片固定 16:9 13.333×7.5 吋（PowerPoint 預設），圖比投影片大時
# （PRISMA 版式高 1027 單位 × 0.62 ≈ 637 pt > 540 pt），整張圖連同字級依 W/H 等比縮小到
# 放得進投影片。
# 不採「依 W/H 改投影片尺寸」的理由：PPTX 的用途是貼進使用者自己的 16:9 口試簡報再微調，
# 形狀貼過去保留絕對尺寸——非標準尺寸投影片上的圖貼進 16:9 簡報照樣溢出；各版式的
# 投影片尺寸一致，也才能整張投影片直接重複使用。
_PPTX_PT_PER_UNIT = 0.62
_EMU_PER_PT = 12700
_SLIDE_W_EMU = int(13.333 * 914400)
_SLIDE_H_EMU = int(7.5 * 914400)
# 單行文字框垂直置中時，基線約在框中心下方 0.3em（= HYPO_TEXT_DY／font_size_hypo）；
# 標題與階段標籤文字框用它把 PPTX 基線對到 SVG 基線，框高 1.3em。
_BASELINE_EM = 0.3
_LINE_BOX_EM = 1.3
# PowerPoint 段落行距設「固定值」L 時，基線約在該行頂端往下 0.77L。2026-10-20 以 PowerPoint
# 實機匯出 PNG 與 Edge 渲染的 SVG 同比例逐像素比對量得（未校正前標題列與條列整體比 SVG 低約
# 5 單位）。方框內各行的行距與段前距由此反推，使每行基線落在 Box.header_baseline／item_baseline。
_PPT_EXACT_BASELINE = 0.77
_SVG_NS = "{http://www.w3.org/2000/svg}"


def _pptx_fit(fig_w: float, fig_h: float) -> float:
    """整張圖（SVG viewBox 寬 fig_w、高 fig_h）放進投影片所需的等比縮放倍率，≤1。"""
    unit = _EMU_PER_PT * _PPTX_PT_PER_UNIT
    return min(1.0, _SLIDE_W_EMU / (fig_w * unit), _SLIDE_H_EMU / (fig_h * unit))


def _scale_cmds(cmds: list, k: float) -> list:
    """把 svg2drawingml.parse_path 的指令串座標整體乘上 k（連接線與方框同一座標框）。"""
    return [(seg[0],) + tuple((p[0] * k, p[1] * k) for p in seg[1:]) for seg in cmds]


def _expected_box_count(spec: dict) -> int:
    """規格應有的變數方框數（只看規格，不看版面程式）。"""
    if spec.get("template", "mediation") == "sample_flow":
        return _expected_sample_flow_count(spec)
    return len(_expected_boxes(spec))


def build_pptx(spec: dict, out_path: str, allow_partial: bool = False) -> None:
    try:
        from pptx import Presentation
        from pptx.util import Emu, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
        from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
        from pptx.oxml import parse_xml
        from pptx.oxml.ns import qn
        from lxml import etree  # noqa: F401  (python-pptx 依賴，確認可用)
    except ImportError:
        raise SystemExit(
            "錯誤：PPTX 匯出需要 python-pptx。請執行：pip install python-pptx\n"
            "（SVG 輸出不需要任何套件，可改用 --format svg）"
        )

    st = _style(spec)
    tpl = spec.get("template", "mediation")

    # ── 1. 幾何單一來源：Box 直接取自版面函式實際畫出的那批，不另外重算 ──────
    body, W, H, boxes = _layout(spec, st)
    # 方框完整性檢查「永遠執行」，--allow-partial 不豁免（缺框＝內容不全，不是缺套件）
    _require_boxes_match_spec(spec, boxes)
    svg_text = _compose_svg(spec, st, body, W, H)
    # sample_flow 的直式階段標籤不是 Box 也不是 conn：照舊另取（同一個純函式、同樣輸入）
    stage_labels = (
        _layout_sample_flow_boxes(spec, st).get("stage_labels", [])
        if tpl == "sample_flow" else []
    )

    import xml.etree.ElementTree as _ET
    root = _ET.fromstring(svg_text)
    svg_conn = sum(1 for el in root.iter()
                   if el.tag == _SVG_NS + "path" and el.get("class") == "conn")
    svg_hypo = sum(1 for el in root.iter()
                   if el.tag == _SVG_NS + "text" and el.get("class") == "hypo")
    svg_titles = [el for el in root.iter()
                  if el.tag == _SVG_NS + "text" and el.get("class") == "title"]
    # 階段標籤細直線＝垂直、沒有 marker-end 的 <line>（方框分隔線一律水平，不會混進來）
    svg_stage_lines = sum(1 for el in root.iter()
                          if el.tag == _SVG_NS + "line" and not el.get("marker-end")
                          and el.get("x1") == el.get("x2"))

    # 圖的實際尺寸以 SVG viewBox 為準（含標題多留的高度），據以算出放進投影片的 fit
    fig_w, fig_h = float(root.get("width")), float(root.get("height"))
    fit = _pptx_fit(fig_w, fig_h)
    fpt = _PPTX_PT_PER_UNIT * fit   # 1 SVG 單位 = fpt 點：幾何與字級同一個換算
    scale = _EMU_PER_PT * fpt       # 1 SVG 單位的 EMU 數（所有圖形共用）
    k = scale / 9525                # 同上，以 px 計（svg2drawingml 的路徑座標單位）

    def set_font(run, size, bold=True):
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.name = "Times New Roman"
        run.font.color.rgb = RGBColor(0, 0, 0)
        # 東亞字型必須另外寫 a:ea，否則中文不會套標楷體
        rPr = run._r.get_or_add_rPr()
        ea = rPr.makeelement(qn("a:ea"), {"typeface": "標楷體"})
        rPr.append(ea)

    prs = Presentation()
    prs.slide_width = Emu(_SLIDE_W_EMU)
    prs.slide_height = Emu(_SLIDE_H_EMU)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    spTree = slide.shapes._spTree

    def next_shape_id() -> int:
        # 連接線是直接塞 XML 的，編號要自己避開 python-pptx 已發出去的 id，免得重號
        ids = [int(v) for v in spTree.xpath(".//p:cNvPr/@id")]
        return max(ids + [1]) + 1

    # ── 2. 箭頭與假說標籤：由 SVG 轉成原生 custGeom 形狀 ─────────────────────
    # python-pptx 畫不出曲線箭頭，因此以 SVG 為單一事實來源，
    # 用 svg2drawingml 做確定性轉換。缺這段會靜默丟失所有箭頭。
    # 假說標籤文字框：直接讀回 SVG 裡那個底框 rect（arrow() 已沿法線把它推到線外），
    # 中心與大小與底框一致，文字水平＋垂直置中、四邊內距 0。
    problems: list[str] = []
    conn_added = hypo_added = 0
    svg_ok = True
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        from svg2drawingml import parse_path, path_bbox, build_path_shape_xml, scan_svg
    except ImportError as e:
        if not allow_partial:
            print(
                f"已中止：缺 svg2drawingml，PPTX 會靜默丟箭頭（{e}）。\n"
                "         若確定要接受這個殘缺結果，請加 --allow-partial。"
                "（M9 修復：舊版只印警告仍 exit 0，容易被忽略）",
                file=sys.stderr,
            )
            raise SystemExit(2)
        print(f"警告：svg2drawingml 載入失敗（{e}），本次 PPTX 將不含箭頭與假說標籤"
              "（--allow-partial 已明確接受此殘缺結果；方框檢查不受影響）。")
        svg_ok = False

    if svg_ok:
        info = scan_svg(svg_text)
        if info["unsupported"]:
            print(f"注意：SVG 含本轉換器不支援的元素 {info['unsupported']}，"
                  f"該部分不會出現在 PPTX（不靜默略過，特此告知）。")
        pending_rect = None  # arrow() 先輸出底框 rect、緊接著才是 class="hypo" 的文字
        for el in root.iter():
            tag = el.tag.replace(_SVG_NS, "")
            cls = el.get("class", "")
            if tag == "rect" and el.get("stroke") == "none":
                pending_rect = el
            elif tag == "path" and cls == "conn":
                cmds = parse_path(el.get("d", ""))
                if not cmds:
                    continue
                cmds = _scale_cmds(cmds, k)
                bb = path_bbox(cmds)
                sid = next_shape_id()
                xml = build_path_shape_xml(
                    sid, f"conn{sid}", cmds, bb,
                    fill="none", stroke=el.get("stroke", "#000000"),
                    width_px=el.get("stroke-width", 1.8),
                    dashed=bool(el.get("stroke-dasharray")),
                    arrow_end=bool(el.get("marker-end")),
                )
                spTree.append(parse_xml(xml))
                conn_added += 1
            elif tag == "text" and cls == "hypo":
                rect, pending_rect = pending_rect, None
                tx, ty = float(el.get("x", 0)), float(el.get("y", 0))
                if rect is None:
                    problems.append(f"假說標籤「{el.text}」前找不到 SVG 底框 rect")
                    continue
                rx, ry = float(rect.get("x")), float(rect.get("y"))
                rw, rh = float(rect.get("width")), float(rect.get("height"))
                if (abs(rx + rw / 2 - tx) > 0.6
                        or abs(ry + rh / 2 + HYPO_TEXT_DY - ty) > 0.6):
                    problems.append(f"假說標籤「{el.text}」與前一個 SVG 底框 rect 對不上")
                    continue
                tb = slide.shapes.add_textbox(
                    Emu(int(round(rx * scale))), Emu(int(round(ry * scale))),
                    Emu(int(round(rw * scale))), Emu(int(round(rh * scale))))
                tf = tb.text_frame
                tf.word_wrap = False
                tf.auto_size = MSO_AUTO_SIZE.NONE
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                tf.margin_left = tf.margin_right = Emu(0)
                tf.margin_top = tf.margin_bottom = Emu(0)
                para = tf.paragraphs[0]
                para.alignment = PP_ALIGN.CENTER
                para.text = el.text or ""
                if para.runs:
                    set_font(para.runs[0], st["font_size_hypo"] * fpt)
                hypo_added += 1

    # ── 3. 變數方框（z 序在箭頭與標籤之上）────────────────────────────────────
    boxes_added = 0
    for b in boxes:
        shp = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Emu(int(b.x * scale)),
            Emu(int(b.y * scale)),
            Emu(int(b.w * scale)),
            Emu(int(b.h * scale)),
        )
        shp.fill.solid()
        shp.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shp.line.color.rgb = RGBColor(0, 0, 0)
        shp.line.width = Pt(1.5)

        # 框內文字照 Box.svg() 的排法：不換行（框寬本來就依最寬一行算出）、左右內距＝box_pad_x、
        # 單項置中、多項編號靠左；行距用固定值，標題列行距與第一項段前距由 SVG 基線反推
        # （_PPT_EXACT_BASELINE），條列行距＝line_height。舊版開自動換行、條列一律靠左
        # （只有第一段繼承了置中），在 PowerPoint 裡長的一行會被折成兩行。
        tf = shp.text_frame
        tf.word_wrap = False
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.vertical_anchor = MSO_ANCHOR.TOP
        tf.margin_left = tf.margin_right = Emu(int(round(st["box_pad_x"] * scale)))
        # PowerPoint 排版時行距與段前距都只認整數點（實測 16.74 pt 行距一律排成 17 pt，小數段前距
        # 時進時捨，十幾行就累積數 pt）。所以兩者一律給整數點：條列行距取整數，每段的段前距（第一項
        # 含標題列下方的留白，約 9 pt；之後多為 0 或 1 pt）依「累積到這一行，基線該在哪」逐段決定，
        # 誤差不累積、每行都在 ±0.5 pt 內；
        # 標題列的零頭放在上內距（內距以 EMU 計，不受影響）。以下單位皆為 pt。
        tf.margin_bottom = Emu(0)
        head_target = b.header_baseline() * fpt
        head_lh = int(head_target / _PPT_EXACT_BASELINE)
        top_inset = head_target - _PPT_EXACT_BASELINE * head_lh
        tf.margin_top = Emu(int(round(top_inset * _EMU_PER_PT)))
        head = tf.paragraphs[0]
        head.text = b.label
        head.alignment = PP_ALIGN.CENTER
        head.line_spacing = Pt(head_lh)
        set_font(head.runs[0], st["font_size_header"] * fpt)
        item_lh = max(1, int(st["line_height"] * fpt))
        line_top = top_inset + head_lh            # 下一行的行頂（不含段前距）
        for i, it in enumerate(b.items, 1):
            p = tf.add_paragraph()
            p.text = (f"{i}. " if b.numbered else "") + it
            p.alignment = PP_ALIGN.LEFT if b.numbered else PP_ALIGN.CENTER
            p.line_spacing = Pt(item_lh)
            before = max(0, round(b.item_baseline(i) * fpt - line_top - _PPT_EXACT_BASELINE * item_lh))
            p.space_before = Pt(before)
            line_top += before + item_lh
            set_font(p.runs[0], st["font_size_item"] * fpt)
        boxes_added += 1

    def single_line_textbox(cx, cy, w, h, text, size_pt, name, rotation=0.0):
        """中心 (cx, cy)、寬高 w×h（SVG 單位）的單行文字框：置中、內距 0、不換行。"""
        tb = slide.shapes.add_textbox(
            Emu(int(round((cx - w / 2) * scale))), Emu(int(round((cy - h / 2) * scale))),
            Emu(int(round(w * scale))), Emu(int(round(h * scale))))
        tb.name = name
        if rotation:
            tb.rotation = rotation
        tf = tb.text_frame
        tf.word_wrap = False
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Emu(0)
        tf.margin_top = tf.margin_bottom = Emu(0)
        para = tf.paragraphs[0]
        para.alignment = PP_ALIGN.CENTER
        para.text = text
        if para.runs:
            set_font(para.runs[0], size_pt)
        return tb

    # 標題（規格 title）：讀回 SVG 的 class="title" 文字（x＝圖寬中點、y＝基線）。
    # 文字框橫跨整張圖寬、文字置中，框中心放在基線上方 0.3em，使 PPTX 基線對上 SVG。
    title_added = 0
    for el in svg_titles:
        size = float(el.get("font-size"))
        tx, ty = float(el.get("x")), float(el.get("y"))
        half = min(tx, fig_w - tx)
        single_line_textbox(tx, ty - _BASELINE_EM * size, 2 * half, _LINE_BOX_EM * size,
                            el.text or "", size * fpt, "title")
        title_added += 1

    # sample_flow(prisma) 左側直式階段標籤（Identification／Screening／Included）與其細直線：
    # 兩者都不是 Box 也不是 conn 箭頭，走一般 SVG 掃描路徑會被略過，因此另外補上。
    #   細直線：SVG 的裝飾 <line>（沒有 marker-end）→ 原生直線 p:cxnSp。刻意不用 custGeom、
    #   不以 conn 命名、不加箭頭頭——count_elements.py 與測試以「conn 名稱／FREEFORM／
    #   a:tailEnd」判定箭頭，裝飾線不得被算成箭頭。
    #   文字：SVG 以 rotate(-90) 把字立起來、基線就在細直線上、字在線的左側；PPTX 文字框
    #   轉 -90° 後框內「下方」朝右，所以框中心放在線左方 0.3em，基線才會落在線上（舊版框
    #   中心直接放在線上，補上細直線後會像刪除線一樣穿過字）。
    lines_added = 0
    for lab in stage_labels:
        lx, y0, y1 = lab["lx"], lab["y0"], lab["y1"]
        ln = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Emu(int(round(lx * scale))), Emu(int(round(y0 * scale))),
            Emu(int(round(lx * scale))), Emu(int(round(y1 * scale))))
        ln.name = f"stage_line {lab['text']}"
        style = ln._element.find(qn("p:style"))  # 去掉佈景主題線條樣式（色彩／陰影），只留自訂黑線
        if style is not None:
            ln._element.remove(style)
        ln.line.color.rgb = RGBColor(0, 0, 0)
        ln.line.width = Emu(int(_STAGE_LINE_W * 9525))  # 與 svg2drawingml 同換算：1 px = 9525 EMU
        lines_added += 1

        size = st["font_size_header"]
        single_line_textbox(
            lab["cx"] - _BASELINE_EM * size, lab["cy"],
            max(120.0, text_w(lab["text"], size) + 8), _LINE_BOX_EM * size,
            lab["text"], size * fpt, f"stage_label {lab['text']}", rotation=-90)

    # ── 4. 自我檢查（prs.save 之前；任一不符就不寫檔、exit 非 0、不印「成功」）──
    n_exp = _expected_box_count(spec)
    if boxes_added != n_exp:
        problems.append(f"變數方框：規格應有 {n_exp} 個，實際加進 PPTX {boxes_added} 個")
    if title_added != (1 if spec.get("title") else 0):
        problems.append(f"標題：規格{'有' if spec.get('title') else '沒有'} title，PPTX 標題文字框 {title_added} 個")
    if lines_added != svg_stage_lines:
        problems.append(f"階段標籤細直線：SVG 有 {svg_stage_lines} 條，PPTX 有 {lines_added} 條")
    if svg_ok:  # --allow-partial 只豁免「缺 svg2drawingml 導致沒箭頭」這一種情況的下面兩項
        if conn_added != svg_conn:
            problems.append(f"箭頭：SVG 有 {svg_conn} 條（class=conn），PPTX 只有 {conn_added} 條")
        if hypo_added != svg_hypo:
            problems.append(f"假說標籤：SVG 有 {svg_hypo} 個（class=hypo），PPTX 只有 {hypo_added} 個")
    if problems:
        _incomplete_exit(
            [f"錯誤：版式 {tpl} 的 PPTX 內容不完整，已中止，未寫出任何檔案。"]
            + [f"  {p}" for p in problems]
        )

    prs.save(out_path)


# ── 內建示範規格 ───────────────────────────────────────────────────────
DEMO = {
    "template": "mediation_dual_controls",
    "x": {"label": "自變數(X)", "items": ["〔自變數名稱〕"]},
    "m": {
        "label": "作用機制變數(M)",
        "items": ["〔中介變數1〕", "〔中介變數2〕", "〔中介變數3〕"],
    },
    "y": {"label": "應變數(Y)", "items": ["〔應變數名稱〕"]},
    "hypotheses": {"h1": "H1", "h2": "H2", "h3": "H3"},
    "controls": [
        {
            "label": "當應變數為〔M〕時的控制變數(C)",
            "target": "m",
            "items": ["公司年齡", "公司規模", "董事會規模", "負債比率"],
        },
        {
            "label": "當應變數為〔Y〕時的控制變數(C)",
            "target": "y",
            "items": ["公司年齡", "公司規模", "獨立董事占比", "ROA"],
        },
    ],
}


def main() -> int:
    ap = argparse.ArgumentParser(
        description="研究架構圖（概念模型圖）產生器——輸入 JSON 規格，輸出 SVG／PPTX。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""範例：
  python framework_figure.py spec.json -o fig.svg
  python framework_figure.py spec.json -o fig.pptx --format pptx
  python framework_figure.py --demo -o demo.svg
  python framework_figure.py --list-templates

規格格式與版式說明見 ../references/framework-figure-spec.md
""",
    )
    ap.add_argument("spec", nargs="?", help="JSON 規格檔路徑")
    ap.add_argument("-o", "--output",
                     help="輸出檔路徑（.svg 或 .pptx；預設 ./output/framework.svg，M4 修復：不直接寫 cwd）")
    ap.add_argument("--format", choices=["svg", "pptx"], help="輸出格式（預設依副檔名）")
    ap.add_argument("--demo", action="store_true", help="用內建示範規格產圖")
    ap.add_argument("--list-templates", action="store_true", help="列出可用版式")
    ap.add_argument("--allow-partial", action="store_true",
                     help="缺 svg2drawingml 時仍輸出無箭頭的 PPTX(預設中止；M9 修復)")
    a = ap.parse_args()

    if a.list_templates:
        print("可用版式（template 欄位）：")
        for k, v in TEMPLATES.items():
            print(f"  {k:28s} {v}")
        return 0

    if a.demo:
        spec = DEMO
    elif a.spec:
        try:
            with open(a.spec, encoding="utf-8") as f:
                spec = json.load(f)
        except FileNotFoundError:
            print(f"錯誤：找不到規格檔 {a.spec}", file=sys.stderr)
            return 1
        except json.JSONDecodeError as e:
            print(f"錯誤：JSON 格式有誤（{e}）", file=sys.stderr)
            return 1
    else:
        ap.print_help()
        return 1

    if a.output:
        out = a.output
    else:
        os.makedirs("output", exist_ok=True)
        out = os.path.join("output", "framework.svg")
        print(f"[提醒] 未指定 -o/--output，輸出預設寫到 {out}", file=sys.stderr)
    fmt = a.format or ("pptx" if out.lower().endswith(".pptx") else "svg")

    # sample_flow 不是 X/M/Y 假說路徑圖，沒有 x/y 欄位，故排除在此檢查之外。
    if spec.get("template") != "sample_flow":
        for key in ("x", "y"):
            if key not in spec:
                print(f"錯誤：規格缺少必要欄位 '{key}'", file=sys.stderr)
                return 1

    if fmt == "pptx":
        build_pptx(spec, out, allow_partial=a.allow_partial)
    else:
        svg_text = build_svg(spec)  # 先建完（含完整性自檢）才開檔：自檢不過就不留半成品
        with open(out, "w", encoding="utf-8") as f:
            f.write(svg_text)

    print(f"成功：已輸出 {out}（版式 {spec.get('template', 'mediation')}，格式 {fmt}）")
    if fmt == "svg":
        print("提示：SVG 可用瀏覽器預覽、Illustrator/Inkscape 編修，或直接插入 Word。")
        print("　　　中文若未顯示為標楷體，代表檢視端缺該字型，請於有字型的機器重出。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
