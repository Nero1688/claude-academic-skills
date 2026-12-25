#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
litmatrix.py — 文獻語料庫與文獻比較矩陣建置工具

把一堆 PDF 變成:(1) 有結構的文獻資料夾、(2) 一份 JSON 文獻庫、
(3) 一張可比較的 Excel 文獻矩陣(含 APA7 引用、DOI、摘要、跨文獻比較欄)。

【子指令】
  init    建立文獻資料夾結構與空的 library.json
  add     加入一篇文獻:抽 PDF metadata → 查 CrossRef → **撤稿查核** → 寫入 library.json
  lookup  只查 DOI 的 metadata、APA7 與撤稿／更正通知,不寫入(可一次查多個 DOI)
  build   從 library.json 產出 Excel 文獻矩陣(另附待補清單與樣本重疊兩張表;
          有資料擷取紀錄時再附第四張「資料擷取表」)
  list    列出目前文獻庫內容
  evidence-add      替會寫進稿件的數字記一筆出處(PDF 頁序、印刷頁碼、表圖位置)
  evidence-check    全部重查:欄位、頁碼範圍、數值還在不在該頁、PDF 有沒有換版
  evidence-second   匯出給第二位擷取者的空白表,或匯入第二次擷取並算一致率
  evidence-confirm  人工對過表格的列與欄之後,把狀態改成「人工已核」

【依賴】
  requests  必要(CrossRef 查詢)
  openpyxl  產 Excel 時必要
  pypdf     從 PDF 抽 metadata/文字時必要(可省略,改用 --doi 手動指定)

【資料來源與授權】
  CrossRef REST API — https://api.crossref.org/ — 免金鑰、免費。
  依 CrossRef 禮貌池(polite pool)慣例,建議在 User-Agent 帶聯絡信箱以取得較佳服務:
  設定環境變數 CROSSREF_MAILTO=<你的信箱> 即可,**本腳本不硬編碼任何信箱**。
  CrossRef metadata 依其條款多為開放,但**摘要(abstract)著作權通常仍屬出版社**——
  僅供個人研究閱讀,勿公開重製散布(見 SKILL.md 的著作權紀律)。

last_verified: 2026-11-09
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import quote as urlquote, unquote

CROSSREF_API = "https://api.crossref.org/works"
DEFAULT_UA = "literature-matrix-builder/1.0 (academic research use)"

# 文獻矩陣欄位:前段為書目,後段為「比較/綜整」欄——後者才是矩陣的學術價值所在
MATRIX_COLUMNS = [
    ("key", "引用代碼"),
    ("apa7", "APA7 參考文獻"),
    ("authors_short", "作者(簡)"),
    ("year", "年份"),
    ("title", "題名"),
    ("journal", "期刊"),
    ("doi", "DOI"),
    ("retracted", "撤稿狀態"),
    ("theory", "理論視角"),
    ("context", "研究情境/樣本"),
    ("sample_group", "樣本群組"),
    ("method", "研究方法"),
    ("iv", "自變數"),
    ("dv", "應變數"),
    ("mediator_moderator", "中介/調節"),
    ("key_findings", "主要發現"),
    ("gap_or_limitation", "限制/未解問題"),
    ("relevance", "與本研究的關聯"),
    ("quote", "可引用金句(附印刷頁碼)"),
    ("abstract", "摘要"),
    ("pdf_path", "PDF 路徑"),
    ("added_on", "加入日期"),
]

# 需要人工填寫的綜整欄(工具抓不到,必須研究者自己讀完填)
MANUAL_FIELDS = [
    "theory",
    "context",
    "sample_group",
    "method",
    "iv",
    "dv",
    "mediator_moderator",
    "key_findings",
    "gap_or_limitation",
    "relevance",
    "quote",
]

# 樣本群組寫「無」或「無（說明）」表示非實證文章(概念、回顧、純理論),不計入獨立樣本。
# 只認這兩種寫法:單看「無」開頭會把「無錫-問卷」這類地名誤判成非實證。
NON_EMPIRICAL_MARKS = ("無（", "無(")


def is_non_empirical(group: str) -> bool:
    return group == "無" or group.startswith(NON_EMPIRICAL_MARKS)


def sample_groups(es: list[dict]) -> tuple[dict[str, list[str]], list[str], list[str]]:
    """依樣本群組歸類文獻,回傳 (群組→引用代碼, 非實證, 尚未標群組)。

    多篇用同一份樣本時只算一個獨立證據來源;用篇數講「多數研究支持」
    會把同一份資料重複計算(台灣的公司層級實證研究大量共用同一批 TEJ 上市櫃資料)。
    """
    groups: dict[str, list[str]] = {}
    non_empirical: list[str] = []
    unlabeled: list[str] = []
    for e in es:
        g = str(e.get("sample_group") or "").strip()
        if not g:
            unlabeled.append(e["key"])
        elif is_non_empirical(g):
            non_empirical.append(e["key"])
        else:
            groups.setdefault(g, []).append(e["key"])
    return groups, non_empirical, unlabeled


def _session():
    try:
        import requests
    except ImportError:
        raise SystemExit("錯誤：需要 requests 套件。請執行：pip install requests")
    s = requests.Session()
    mailto = os.environ.get("CROSSREF_MAILTO", "").strip()
    ua = DEFAULT_UA + (f" mailto:{mailto}" if mailto else "")
    s.headers.update({"User-Agent": ua})
    return s


# ── CrossRef 查詢與 APA7 產生 ──────────────────────────────────────────
_DOI_PREFIX = re.compile(r"^(?:https?://)?(?:dx\.)?doi\.org/|^doi\s*:\s*", re.IGNORECASE)


def norm_doi(doi: str) -> str:
    """DOI 在入口統一寫法：去網址前綴與 `DOI:`、去前後空白、轉小寫（DOI 不分大小寫）。

    為什麼：撤稿比對、重複判斷都靠字串相等；同一篇用網址形式輸入時，
    比對不到就會被當成「沒有通知」。
    """
    s = str(doi or "").strip()
    while True:
        t = _DOI_PREFIX.sub("", s, count=1).strip()
        if t == s:
            break
        if "doi.org/" in s[:len(s) - len(t)].lower():
            t = unquote(t)  # 從瀏覽器複製的網址會把 ( ) < > 編碼，不還原就查不到
        s = t
    return s.lower()


def _scrub(v):
    """外來文字去掉控制字元與方向控制字元：題名裡的終端機控制碼不能原樣印到畫面或存進檔案。"""
    if isinstance(v, str):
        cats = [(c, unicodedata.category(c)) for c in v]
        return "".join(" " if k in ("Cc", "Cs") else c for c, k in cats if k != "Cf")
    if isinstance(v, list):
        return [_scrub(x) for x in v]
    if isinstance(v, dict):
        return {k: _scrub(x) for k, x in v.items()}
    return v


def fetch_crossref(doi: str, timeout: int = 30) -> dict[str, Any]:
    """以 DOI 取回 CrossRef metadata。查無、失敗、格式不對或回傳別篇時丟出 RuntimeError。"""
    doi = norm_doi(doi)
    # 網址編碼還原後可能冒出控制字元（%1B、%E2%80%AE），\S 擋不住，要另外比
    if not re.fullmatch(r"10\.\d[\d.]*/\S+", doi) or _scrub(doi) != doi:
        raise RuntimeError(f"這不是 DOI 的格式：{_scrub(doi)[:80]}（應為 10.數字/字串）")
    s = _session()
    try:
        # 整個 DOI 都編碼（含斜線），裡面的 ?、#、.. 才不會變成查詢字串或別的路徑
        r = s.get(f"{CROSSREF_API}/{urlquote(doi, safe='')}", timeout=timeout)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"連線 CrossRef 失敗：{type(e).__name__}: {e}")
    if r.status_code == 404:
        raise RuntimeError(f"CrossRef 查無此 DOI：{doi}（請確認 DOI 是否正確）")
    if r.status_code != 200:
        raise RuntimeError(f"CrossRef 回應 HTTP {r.status_code}")
    try:
        msg = _scrub(r.json()["message"])
        got = norm_doi(msg["DOI"])
        bib_from(msg)  # 先試組一次：欄位格式怪就在這裡擋下，不要等寫檔時才崩
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        raise RuntimeError(f"CrossRef 回應的書目格式不對（{type(e).__name__}），沒有採用")
    if got != doi:
        raise RuntimeError(f"CrossRef 回傳的是另一個 DOI（{got}），沒有採用；確定是同一篇就改用 --doi {got}")
    return msg


def bib_from(msg: dict) -> dict:
    """由 CrossRef 的 message 組出書目欄位。"""
    parts = (msg.get("issued") or {}).get("date-parts") or [[""]]
    return {
        "apa7": to_apa7(msg),
        "authors_short": authors_short(msg),
        "year": (parts[0] or [""])[0] or "",
        "title": (msg.get("title") or [""])[0] or "",
        "journal": (msg.get("container-title") or [""])[0] or "",
        "doi": msg.get("DOI", ""),
        "abstract": clean_abstract(msg),
    }


def _authors(msg: dict) -> list[tuple[str, str]]:
    out = []
    for a in msg.get("author", []) or []:
        fam = (a.get("family") or "").strip()
        giv = (a.get("given") or "").strip()
        if fam or giv:
            out.append((fam, giv))
    return out


def _initials(given: str) -> str:
    parts = re.split(r"[\s\-]+", given.strip())
    return " ".join(f"{p[0]}." for p in parts if p)


def to_apa7(msg: dict) -> str:
    """依 APA 7 期刊論文格式組出參考文獻字串。

    格式：Author, A. A., & Author, B. B. (Year). Title. *Journal*, *Vol*(Issue), pages.
          https://doi.org/xxx
    ⚠️ 只處理期刊論文(journal-article)。書籍/章節/會議論文格式不同,
       本函式會在前面加註「[需人工確認格式]」,由使用者依 APA7 手冊調整。
    """
    auths = _authors(msg)
    n = len(auths)
    if n == 0:
        a_str = "(No author)"
    elif n == 1:
        a_str = f"{auths[0][0]}, {_initials(auths[0][1])}"
    elif n <= 20:
        parts = [f"{f}, {_initials(g)}" for f, g in auths]
        a_str = ", ".join(parts[:-1]) + ", & " + parts[-1]
    else:
        parts = [f"{f}, {_initials(g)}" for f, g in auths]
        a_str = ", ".join(parts[:19]) + ", ... " + parts[-1]

    year = "n.d."
    for k in ("issued", "published-print", "published-online"):
        dp = (msg.get(k) or {}).get("date-parts") or []
        if dp and dp[0] and dp[0][0]:
            year = str(dp[0][0])
            break

    title = (msg.get("title") or [""])[0].strip().rstrip(".")
    journal = (msg.get("container-title") or [""])[0].strip()
    vol = msg.get("volume", "")
    issue = msg.get("issue", "")
    pages = msg.get("page", "")
    doi = msg.get("DOI", "")

    bits = f"{a_str} ({year}). {title}."
    if journal:
        bits += f" {journal}"
        if vol:
            bits += f", {vol}"
            if issue:
                bits += f"({issue})"
        if pages:
            bits += f", {pages}"
        bits += "."
    if doi:
        bits += f" https://doi.org/{doi}"

    if msg.get("type") != "journal-article":
        bits = f"[需人工確認格式:{msg.get('type', '?')}] " + bits
    return bits


# Crossref 把「撤稿、撤回、移除、關切通知」都記成 update-type；四種缺一，就會漏掉
# 一部分通知（2026-12-19 實測：只查 retraction 82,789 則，四種並列去重後 90,853 則）。
NOTICE_TYPES = ("retraction", "withdrawal", "removal", "expression_of_concern")
NOTICE_LABEL = {
    "retraction": "撤稿",
    "withdrawal": "撤回",
    "removal": "移除",
    "expression_of_concern": "關切通知",
    "unknown": "類型不明",
}
# 關切通知不等於撤稿：只有這三種才算「已撤稿」，關切通知另外標示
RETRACTION_TYPES = ("retraction", "withdrawal", "removal")


def _describe_notices(kinds: dict) -> str:
    if not kinds:
        return "未發現撤稿、撤回、移除或關切通知"
    total = sum(kinds.values())
    parts = "、".join(f"{NOTICE_LABEL.get(k, k)} {n}" for k, n in kinds.items())
    return f"找到 {total} 則通知：{parts}"


def check_notices(doi: str, timeout: int = 30, retries: int = 2) -> tuple:
    """查這篇有沒有撤稿、撤回、移除或關切通知。回傳 (各類型則數的 dict, 說明)。

    機制：通知會用 `update-to` 指回被更新的論文，所以反查
    `filter=update-type:<四種>,updates:{DOI}`；同名篩選條件並列代表「或」。
    類型從每則通知的 `update-to[].type` 讀，且只算指向本 DOI 的那幾筆
    （同一則通知可能同時更新好幾篇，Retraction Watch 與出版社也常各登一筆，
    所以用「通知 DOI＋類型」去重）。

    ⚠️ 2026-12-19 用公開端點實測：已知被撤論文（10.1177/1758835919874651）→ retraction 1；
       已知關切通知（10.1016/j.lungcan.2003.10.006）→ expression_of_concern 1；
       兩種並存（10.1159/000494475）→ 兩種各 1；兩篇正常論文 → 0。
    ⚠️ Elsevier 慣例是把撤稿通知放在**同一個 DOI**，通知的 DOI 常等於被撤論文本身。
    ⚠️ 查詢失敗時回傳 (None, 原因)——**不可當成「沒有通知」**。
    """
    doi = norm_doi(doi)
    if not doi or _scrub(doi) != doi:
        return None, "DOI 是空的或含看不見的字元，沒有送查"
    s = _session()
    flt = ",".join(f"update-type:{t}" for t in NOTICE_TYPES)
    doi_q = urlquote(doi, safe="/:()-._;<>")
    url = f"{CROSSREF_API}?filter={flt},updates:{doi_q}&rows=20&select=DOI,update-to"
    for i in range(retries + 1):
        try:
            r = s.get(url, timeout=timeout)
            if r.status_code == 200:
                try:
                    msg = r.json()["message"]
                    total = int(msg["total-results"])
                except (ValueError, KeyError, TypeError):
                    if i < retries:
                        time.sleep(3)
                        continue
                    return None, "Crossref 回應格式不符（可能被限流）"
                if total == 0:
                    return {}, _describe_notices({})
                kinds: dict[str, int] = {}
                seen = set()
                for it in msg.get("items") or []:
                    for u in it.get("update-to") or []:
                        t = u.get("type")
                        if norm_doi(u.get("DOI") or "") != doi or t not in NOTICE_TYPES:
                            continue
                        if (it.get("DOI"), t) not in seen:
                            seen.add((it.get("DOI"), t))
                            kinds[t] = kinds.get(t, 0) + 1
                if not kinds:  # 有命中但讀不出類型：寧可標「類型不明」也不能當成沒有
                    kinds = {"unknown": total}
                return kinds, _describe_notices(kinds)
            if r.status_code in (429, 503):
                if i < retries:
                    time.sleep(5)
                    continue
                return None, f"Crossref 限流（HTTP {r.status_code}）"
            return None, f"Crossref 回應 HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            if i < retries:
                time.sleep(3)
                continue
            return None, f"連線失敗：{type(e).__name__}"
    return None, "重試耗盡"


def check_retracted(doi: str, timeout: int = 30, retries: int = 2) -> tuple:
    """舊介面：回傳 (有無通知, 說明)；查詢失敗為 (None, 原因)。

    「有通知」包含關切通知；要分辨撤稿與關切通知請用 check_notices。
    """
    kinds, why = check_notices(doi, timeout=timeout, retries=retries)
    if kinds is None:
        return None, why
    return bool(kinds), why


def retraction_status_text(kinds, why: str) -> str:
    """把 check_notices 的結果轉成寫進 library.json 的撤稿狀態文字。"""
    if kinds is None:
        return f"⚠️ 查核失敗：{why}"  # 查不到 ≠ 沒事,必須明確區分
    if not kinds:
        return f"未發現（查於 {date.today()}）"
    if any(k in RETRACTION_TYPES for k in kinds):
        return f"🚨 已撤稿（{why}）"
    if "expression_of_concern" in kinds:
        return f"⚠️ 關切通知（{why}）"
    return f"⚠️ 有通知但類型不明（{why}，請人工查看）"


def clean_abstract(msg: dict) -> str:
    """CrossRef 的 abstract 常含 JATS XML 標籤,清掉。"""
    ab = msg.get("abstract") or ""
    ab = re.sub(r"<[^>]+>", "", ab)
    return re.sub(r"\s+", " ", ab).strip()


def cite_key(msg: dict) -> str:
    auths = _authors(msg)
    fam = auths[0][0] if auths else "Unknown"
    year = "nd"
    dp = (msg.get("issued") or {}).get("date-parts") or []
    if dp and dp[0] and dp[0][0]:
        year = str(dp[0][0])
    return f"{re.sub(r'[^A-Za-z]', '', fam) or 'Unknown'}{year}"


def authors_short(msg: dict) -> str:
    auths = _authors(msg)
    if not auths:
        return ""
    if len(auths) == 1:
        return auths[0][0]
    if len(auths) == 2:
        return f"{auths[0][0]} & {auths[1][0]}"
    return f"{auths[0][0]} et al."


# ── PDF metadata 抽取 ─────────────────────────────────────────────────
DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b")


def doi_from_pdf(path: Path, max_pages: int = 3) -> str | None:
    """從 PDF 前幾頁的文字與內建 metadata 找 DOI。找不到回傳 None。"""
    try:
        from pypdf import PdfReader
    except ImportError:
        raise SystemExit(
            "錯誤：從 PDF 抽 DOI 需要 pypdf。請執行：pip install pypdf\n"
            "（或改用 --doi 直接指定 DOI，就不需要 pypdf）"
        )
    try:
        reader = PdfReader(str(path))
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"無法讀取 PDF：{type(e).__name__}: {e}")

    meta = reader.metadata or {}
    for v in meta.values():
        if isinstance(v, str):
            m = DOI_RE.search(v)
            if m:
                return m.group(0).rstrip(".,;")

    for pg in reader.pages[:max_pages]:
        try:
            txt = pg.extract_text() or ""
        except Exception:  # noqa: BLE001
            continue
        m = DOI_RE.search(txt)
        if m:
            return m.group(0).rstrip(".,;")
    return None


# ── 文獻庫存取 ────────────────────────────────────────────────────────
def lib_path(root: Path) -> Path:
    return root / "library.json"


def _retry(fn, secs: float = 5):
    """Windows 上檔案剛好被別的程序（另一個 litmatrix、防毒掃描）開著時會短暫拒絕存取：稍等再試。"""
    end = time.monotonic() + secs
    while True:
        try:
            return fn()
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(0.05)


def load_lib(root: Path) -> dict:
    p = lib_path(root)
    if not p.exists():
        raise SystemExit(f"錯誤：找不到 {p}。請先執行：python litmatrix.py init -d {root}")
    try:
        lib = json.loads(_retry(lambda: p.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        raise RuntimeError(f"讀不了 {p}，檔案沒有被改動：{e}")
    if not isinstance(lib, dict) or not isinstance(lib.get("entries"), list):
        raise RuntimeError(f"{p} 不是文獻庫的格式（頂層要有 entries 清單），檔案沒有被改動")
    bad = [str(n) for n, e in enumerate(lib["entries"], 1) if not isinstance(e, dict) or not e.get("key")]
    if bad:
        raise RuntimeError(f"{p} 不是文獻庫的格式：第 {'、'.join(bad[:10])} 筆沒有 key，請補上引用代碼；檔案沒有被改動")
    return lib


def save_lib(root: Path, lib: dict) -> None:
    """先寫暫存檔再置換：寫到一半失敗時，原本的 library.json 完全不動。

    library.json 是唯一事實來源，裡面有使用者手填的綜整欄；直接覆寫的話，
    磁碟滿了或程序被中斷就會留下半份檔，筆記跟著沒了。
    """
    p = lib_path(root)
    data = json.dumps(lib, ensure_ascii=False, indent=2).encode("utf-8", "replace")  # 先序列化：失敗時還沒碰檔案
    tmp = p.with_name(p.name + ".tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        _retry(lambda: os.replace(tmp, p))
    except OSError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise RuntimeError(f"存檔失敗，原本的 library.json 沒有被改動：{e}")


# ── 寫檔鎖 ────────────────────────────────────────────────────────────
# 為什麼要鎖：兩個程序各自「讀、改、寫」library.json，後存的會蓋掉先存的那筆。
# 「先寫暫存檔再置換」只防寫到一半壞掉，不防這種遺失更新。
# 用作業系統的檔案鎖，不用「鎖檔存不存在」：程序結束或被強制關閉時系統會自動放掉，
# 不會留下擋住後面的人的殘留鎖。library.json.lock 這個空檔會一直留在資料夾，屬正常。
LOCK_WAIT = 10    # 秒：等不到鎖就報錯，不動原檔


def lock_path(root: Path) -> Path:
    return root / "library.json.lock"


def _os_lock(f, on: bool) -> None:
    """鎖住或放開檔案的第一個位元組；別人鎖著時立刻丟 OSError。"""
    if os.name == "nt":
        import msvcrt

        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(f, (fcntl.LOCK_EX | fcntl.LOCK_NB) if on else fcntl.LOCK_UN)


@contextlib.contextmanager
def lib_lock(root: Path):
    """整個「讀、改、寫」都要放在這個區塊裡；正常結束、例外、被強制關閉都會釋放。"""
    if not lib_path(root).exists():
        load_lib(root)  # 沿用「找不到 library.json」的錯誤說明
    try:
        f = open(lock_path(root), "a+b")
    except OSError as e:
        raise RuntimeError(f"這個文獻資料夾不能寫入，library.json 沒有被改動：{e}")
    with f:
        deadline = time.monotonic() + LOCK_WAIT
        while True:
            try:
                _os_lock(f, True)
                break
            except OSError as e:
                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        f"另一個 litmatrix 正在寫入這個文獻庫，等了 {LOCK_WAIT} 秒仍拿不到寫入權。"
                        f"library.json 沒有被改動；等它跑完再試。（{lock_path(root)}：{e}）")
                time.sleep(0.05)
        try:
            yield
        finally:
            _os_lock(f, False)


# ── 資料擷取紀錄（evidence）──────────────────────────────────────────
# 為什麼獨立成陣列：22 欄矩陣給人讀，數字的出處是另一件事；放在同一格會讓
# 「主要發現」變成沒人敢動的長文，也沒辦法逐筆查核。
EVIDENCE_FIELDS = ("sample_size", "effect", "mean_sd", "reliability", "finding", "other")
EVIDENCE_FIELD_LABEL = {
    "sample_size": "樣本數", "effect": "效果量／係數", "mean_sd": "平均數與標準差",
    "reliability": "信度", "finding": "發現", "other": "其他",
}
DERIVATIONS = ("direct", "derived", "estimated", "approximated", "digitized")
DERIVATION_LABEL = {
    "direct": "原文直接報告", "derived": "由 t 或 F 推導", "estimated": "由信賴區間推估",
    "approximated": "近似換算", "digitized": "從圖上量測",
}
STATUS_LABEL = {
    "pending": "待核", "page_match": "頁內相符", "dual_match": "兩次一致",
    "human_verified": "人工已核", "mismatch": "不一致",
}
# 數值類必填「統計量」；表格類必填「表圖位置」。程式分不出某個數字是不是來自表格，
# 所以用欄位類別代替：樣本數常寫在內文，不強制位置；效果量、平均數、信度幾乎都在表裡。
STAT_REQUIRED_FIELDS = ("sample_size", "effect", "mean_sd", "reliability")
LOCATOR_REQUIRED_FIELDS = ("effect", "mean_sd", "reliability")
EVIDENCE_CSV_COLUMNS = (
    "key", "sample_id", "field", "item", "value", "stat", "pdf_page", "printed_page",
    "locator", "derivation", "by", "note", "line",
)
_CSV_ALIASES = {"page": "pdf_page", "printed": "printed_page"}
SECOND_EXPORT_COLUMNS = (
    "key", "pdf_path", "eid", "sample_id", "field", "item", "stat",
    "value", "pdf_page", "printed_page", "locator", "derivation", "by", "on",
)

_MINUS_CHARS = "\u2212\u2012\u2013\u2014\u2010\u2011\ufe63\uff0d"
_SUPSUB_RE = re.compile("[\u00b2\u00b3\u00b9\u2070-\u209f]")  # 上標 ¹²³、⁰-⁹、下標 ₀-₉ 與其符號


def norm_value(s: str) -> str:
    """數值比對用的正規化：各種減號視為短橫線、去千分位與星號、`.031` 視為 `0.031`。

    為什麼要正規化：PDF 文字層常把減號輸出成 U+2212，表格又常省略前導 0 與附星號；
    不處理的話，同一個數字會因為排版差異被判成找不到。
    """
    # 上標、下標數字（腳註記號）要先拿掉：NFKC 會把 0.03¹ 變成 0.031，
    # 腳註變成小數位，就會比中另一個數字。換成空白而不是刪掉，兩邊不會黏成新數字。
    s = _SUPSUB_RE.sub(" ", str(s))
    s = unicodedata.normalize("NFKC", s)
    for ch in _MINUS_CHARS:
        s = s.replace(ch, "-")
    s = s.replace("*", "")
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    s = re.sub(r"-\s+(?=\.?\d)", "-", s)
    s = re.sub(r"(?<!\d)\.(?=\d)", "0.", s)
    return re.sub(r"\s+", " ", s).strip()


def value_in_text(value: str, text: str) -> bool:
    """正規化後，數值是否出現在文字裡。

    前後不能緊貼數字，所以 0.03 不會比中 0.031；前面也不能是「-」或「.」，
    所以 0.03 不會比中 -0.03（正負號不同是不同的數），也不會比中 10.03。
    代價是 0.01-0.03 這種區間裡的 0.03 比不中，會落到「待核」交給人看，不會誤判成相符。
    非數字的短句則比對去掉大小寫與多餘空白後的子字串。
    """
    v = norm_value(value)
    t = norm_value(text)
    if not v:
        return False
    if re.search(r"\d", v):
        pat = r"(?<![\d.\-])" + re.escape(v) + r"(?!\d)(?!\.\d)"
        return re.search(pat, t) is not None
    return v.casefold() in t.casefold()


def sha12(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


class PdfDoc:
    """只讀的 PDF 包裝：總頁數與逐頁文字（沿用 doi_from_pdf 已在用的 pypdf）。"""

    def __init__(self, path: Path):
        try:
            from pypdf import PdfReader
        except ImportError:
            raise SystemExit("錯誤：資料擷取需要 pypdf。請執行：pip install pypdf")
        try:
            self._r = PdfReader(str(path))
            self.n_pages = len(self._r.pages)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"無法讀取 PDF {path}：{type(e).__name__}: {e}")
        try:
            self.sha = sha12(path)
        except OSError as e:
            raise RuntimeError(f"無法讀取 PDF {path}：{e}")
        self._cache: dict[int, str] = {}

    def page_text(self, n: int) -> str:
        if n not in self._cache:
            try:
                self._cache[n] = self._r.pages[n - 1].extract_text() or ""
            except Exception:  # noqa: BLE001
                self._cache[n] = ""
        return self._cache[n]


def page_candidates(doc: PdfDoc, page: int, value: str) -> tuple[list[str], bool]:
    """回傳 (該頁含此數值的行, 該頁是否有文字層)。"""
    text = doc.page_text(page)
    if not text.strip():
        return [], False
    out = []
    for line in text.splitlines():
        if line.strip() and value_in_text(value, line):
            out.append(re.sub(r"\s+", " ", _scrub(line)).strip()[:300])
    return out, True


def _resolve_pdf(root: Path, entry: dict) -> Path | None:
    rel = entry.get("pdf_path") or ""
    if not rel:
        return None
    p = Path(rel)
    p = p if p.is_absolute() else root / p
    return p if p.exists() else None


def _open_pdf(cache: dict, p: Path) -> PdfDoc:
    k = str(p)
    if k not in cache:
        try:
            cache[k] = PdfDoc(p)
        except RuntimeError as e:
            cache[k] = e  # 壞檔只試一次；之後同一份檔直接重丟同樣的原因
    if isinstance(cache[k], RuntimeError):
        raise cache[k]
    return cache[k]


def _find_entry(lib: dict, key: str) -> dict | None:
    return next((e for e in lib["entries"] if e.get("key") == key), None)


def _next_eid(entry: dict) -> str:
    used = [int(m.group(1)) for r in entry.get("evidence") or []
            if (m := re.fullmatch(r"E(\d+)", str(r.get("eid", ""))))]
    n = max([int(entry.get("evidence_seq") or 0)] + used) + 1
    entry["evidence_seq"] = n  # 記住用到哪，刪除舊紀錄之後編號也不重用
    return f"E{n:02d}"


def _to_int(v) -> int | None:
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return None
    return n if n >= 1 else None


def make_evidence(root: Path, lib: dict, p: dict, cache: dict) -> dict:
    """驗證一筆擷取要求並向 PDF 取回引句。不寫檔。

    回傳 {"ok": bool, "error": str, "record": dict, "notes": [str], "candidates": [str],
          "duplicate": bool, "entry": dict}。
    引句只由這裡從 PDF 取回；呼叫端沒有任何參數可以手填。
    """
    def fail(msg, **kw):
        return {"ok": False, "error": msg, "notes": [], "candidates": kw.get("candidates", []),
                "need_line": kw.get("need_line", False), "duplicate": False}

    g = lambda k: str(p.get(k) if p.get(k) is not None else "").strip()  # noqa: E731
    field = g("field")
    required = ["key", "field", "item", "value", "pdf_page", "derivation", "by"]
    if field in STAT_REQUIRED_FIELDS:
        required.append("stat")
    if field in LOCATOR_REQUIRED_FIELDS:
        required.append("locator")
    missing = [k for k in required if not g(k)]
    if missing:
        return fail("缺必填欄：" + "、".join(missing))
    if field not in EVIDENCE_FIELDS:
        return fail(f"field 只能是 {'、'.join(EVIDENCE_FIELDS)}，收到「{field}」")
    if g("derivation") not in DERIVATIONS:
        return fail(f"derivation 只能是 {'、'.join(DERIVATIONS)}，收到「{g('derivation')}」")
    page = _to_int(g("pdf_page"))
    if page is None:
        return fail(f"pdf_page 要是從 1 起算的整數，收到「{g('pdf_page')}」")
    entry = _find_entry(lib, g("key"))
    if entry is None:
        return fail(f"文獻庫沒有引用代碼「{g('key')}」（先用 list 看代碼）")

    notes: list[str] = []
    quote, sha, status = "", "", "pending"
    pdf = _resolve_pdf(root, entry)
    if pdf is None:
        notes.append("這篇沒有可讀的 PDF（pdf_path 空白或檔案不存在），頁碼無法驗證，狀態為待核。")
    else:
        try:
            doc = _open_pdf(cache, pdf)
        except RuntimeError as e:
            return fail(f"PDF 讀不了，這一筆沒有寫入：{e}")
        sha = doc.sha
        if page > doc.n_pages:
            return fail(f"pdf_page={page} 超出總頁數（{doc.n_pages} 頁）；頁序從 1 起算")
        cands, has_text = page_candidates(doc, page, g("value"))
        if not has_text:
            notes.append("該頁沒有文字層（可能是掃描檔），程式無法核對，狀態為待核；請開 PDF 對照。")
        elif not cands:
            notes.append(f"第 {page} 頁找不到「{g('value')}」，狀態為待核；頁碼或數值可能寫錯。")
        else:
            line = _to_int(g("line"))
            if len(cands) > 1 and line is None:
                return fail(f"第 {page} 頁有 {len(cands)} 行含「{g('value')}」，請看候選行後加 --line N 再跑一次",
                            candidates=cands, need_line=True)
            if line is not None and line > len(cands):
                return fail(f"--line {line} 超出候選行數（{len(cands)}）", candidates=cands)
            quote = cands[(line or 1) - 1]
            status = "page_match"
    if not g("printed_page"):
        notes.append("沒有填印刷頁碼；寫進論文的引用要用印刷頁碼，之後請補。")

    sample = g("sample_id")
    dup_key = (sample, field, g("item"), g("stat"), page, norm_value(g("value")))
    for r in entry.get("evidence") or []:
        if (r.get("sample_id") or "", r.get("field"), r.get("item"), r.get("stat") or "",
                r.get("pdf_page"), norm_value(r.get("value", ""))) == dup_key:
            if status == "page_match" and r.get("status") == "pending" and not r.get("quote"):
                r.update(quote=quote, status=status, pdf_sha256=sha)  # 同一筆先前沒有引句：補上，不另開一筆
                kept = [f"{label}「{r.get(k) or '空白'}」（這次輸入「{g(k)}」）" for k, label in
                        (("printed_page", "印刷頁碼"), ("locator", "位置"), ("derivation", "取得方式"), ("by", "擷取者"), ("note", "備註"))
                        if g(k) and g(k) != (r.get(k) or "")]
                more = [f"以下沿用原紀錄，沒有改：{'；'.join(kept)}。"] if kept else []
                return {"ok": True, "duplicate": False, "error": "", "candidates": [], "entry": entry, "record": r,
                        "notes": [f"{r['eid']} 原本就在庫裡但沒有引句，這次補上，沒有另開一筆。"] + more}
            return {"ok": True, "duplicate": True, "error": "", "notes": [], "candidates": [],
                    "entry": entry, "record": r}

    record = {
        "eid": "", "sample_id": sample, "field": field, "item": g("item"), "value": g("value"),
        "stat": g("stat"), "quote": quote, "pdf_page": page, "printed_page": g("printed_page"),
        "locator": g("locator"), "derivation": g("derivation"), "pdf_sha256": sha, "status": status,
        "by": g("by"), "on": g("on") or str(date.today()), "second": None, "note": g("note"),
    }
    return {"ok": True, "duplicate": False, "error": "", "notes": notes, "candidates": [],
            "entry": entry, "record": record}


def _commit_record(entry: dict, record: dict) -> None:
    if record["eid"]:
        return  # 補引句的那筆本來就在庫裡
    record["eid"] = _next_eid(entry)
    entry.setdefault("evidence", []).append(record)


# ── 子指令 ────────────────────────────────────────────────────────────
def cmd_init(a) -> int:
    root = Path(a.dir)
    for sub in ["01_pdf", "02_notes", "03_output"]:
        (root / sub).mkdir(parents=True, exist_ok=True)
    p = lib_path(root)
    if p.exists():
        print(f"提示：{p} 已存在，未覆蓋。")
    else:
        save_lib(root, {"created": str(date.today()), "entries": []})
        print(f"已建立 {p}")
    print(f"""
文獻資料夾結構已就緒：{root}
  01_pdf/     放 PDF 原檔
  02_notes/   放每篇的閱讀筆記（Markdown）
  03_output/  產出的 Excel 矩陣
  library.json 文獻庫（單一事實來源）

下一步：
  python litmatrix.py add -d {root} --pdf 01_pdf/xxx.pdf
  python litmatrix.py add -d {root} --doi 10.1177/0149206311436079
""")
    return 0


def cmd_lookup(a) -> int:
    need_attention = False
    for n, doi in enumerate(norm_doi(x) for x in a.doi):
        if n:
            print()
        print(f"DOI　　　：{_scrub(doi)}")
        found = False
        try:
            msg = fetch_crossref(doi)
            found = True
        except RuntimeError as e:
            print(f"書目　　　：查詢失敗：{e}")
            need_attention = True
        else:
            print(f"引用代碼：{cite_key(msg)}")
            print(f"類型　　：{msg.get('type')}")
            print(f"APA7　　：{to_apa7(msg)}")
            ab = clean_abstract(msg)
            print(f"摘要　　：{(ab[:300] + '…') if len(ab) > 300 else (ab or '(CrossRef 無摘要)')}")
        kinds, why = check_notices(doi)
        if kinds is None:
            label = "⚠️ 未查成（不等於沒有通知）"
        elif not kinds and not found:
            label, why = "⚠️ 沒有結論", "書目這次沒有查到，通知也無從比對；請先確認 DOI 沒有打錯"
        elif not kinds:
            label = "查無"
        elif any(k in RETRACTION_TYPES for k in kinds):
            label = "🚨 有撤稿類通知"
        elif "expression_of_concern" in kinds:
            label = "⚠️ 關切通知（不等於撤稿，請讀通知內容）"
        else:
            label = "⚠️ 有通知但類型不明"
        print(f"更正通知：{label}（{why}）")
        need_attention = need_attention or kinds is None or bool(kinds)
    return 3 if need_attention else 0


def cmd_add(a) -> int:
    root = Path(a.dir)
    load_lib(root)  # 還沒建庫就先報錯；真正的讀寫在鎖內重做

    doi = norm_doi(a.doi) if a.doi else a.doi
    pdf_rel = ""
    if a.pdf:
        pdf = Path(a.pdf)
        if not pdf.is_absolute():
            pdf = root / a.pdf
        if not pdf.exists():
            print(f"錯誤：找不到 PDF {pdf}", file=sys.stderr)
            return 1
        try:
            pdf_rel = str(pdf.relative_to(root))
        except ValueError:
            pdf_rel = str(pdf)
        if not doi:
            doi = doi_from_pdf(pdf)
            if not doi:
                print(
                    f"錯誤：無法從 {pdf.name} 找到 DOI。\n"
                    "　　　可能是掃描版 PDF（無文字層，需先 OCR），或該文獻無 DOI。\n"
                    "　　　請改用 --doi 手動指定 DOI。",
                    file=sys.stderr,
                )
                return 1
            doi = norm_doi(doi)
            print(f"從 PDF 找到 DOI：{doi}")

    if not doi:
        print("錯誤：請提供 --doi 或 --pdf", file=sys.stderr)
        return 1

    # 網路查詢放在鎖外，鎖只護住「重新讀檔、套用、寫回」這一小段
    msg = fetch_crossref(doi)
    kinds, why = check_notices(doi)  # 撤稿查核：在建檔當下就攔截,而不是等寫進文獻回顧才發現
    new = bib_from(msg)
    new_apa = new["apa7"]
    notes: list[str] = []
    with lib_lock(root):
        lib = load_lib(root)  # 拿到鎖之後重讀，才看得到別的程序剛寫入的那筆
        key = cite_key(msg)
        doi_new = norm_doi(msg.get("DOI") or "")
        # 以 DOI 判斷是不是同一篇；只看引用代碼的話，同姓同年的第二篇會被擋下，加 --force 則蓋掉第一篇
        old = next((e for e in lib["entries"] if norm_doi(e.get("doi") or "") == doi_new), None) if doi_new else None
        if old and not a.force:
            print(f"提示：這篇已在文獻庫（{old['key']}），未重複加入（用 --force 可更新書目，已填內容會保留）。")
            return 0
        if old:
            key = old["key"]  # 沿用原代碼，稿件裡的引用代碼不會失效
        else:
            used = {e["key"] for e in lib["entries"]}
            base, n = key, 1
            while key in used:  # 同姓同年的另一篇：Chen2020b、Chen2020c
                n += 1
                key = f"{base}{chr(96 + n)}"
            if key != base:
                print(f"提示：{base} 已被另一篇使用，本篇代碼為 {key}（與 APA 的 a／b 無關，正文標示仍依題名排序）。")

        bib = {
            "key": key,
            **new,
            "apa7_auto": new_apa,  # 程式上次產生的字串；現值與它相同＝沒有人改過，可以放心更新
            "pdf_path": pdf_rel or (old or {}).get("pdf_path", ""),
            "added_on": (old or {}).get("added_on") or str(date.today()),
        }
        bib["retracted"] = retraction_status_text(kinds, why)
        if old:
            # 新查到的值是空白時不蓋掉舊值（Crossref 常不給摘要，使用者可能自己補過）
            for k in [k for k, v in bib.items() if v in ("", None) and old.get(k)]:
                bib.pop(k)
            # 現有內容和新查到的不同、又不能確定是程式自己產生的，就保留（可能是使用者寫的）
            cur = old.get("apa7") or ""
            if cur and cur not in (new_apa, old.get("apa7_auto")):
                bib["apa7"] = cur
                notes.append(f"　APA7 與程式產生的不同，保留原本的；程式產生的是：{new_apa}")
            cur = old.get("abstract") or ""
            if cur and bib.get("abstract") and cur != bib["abstract"]:
                bib["abstract"] = cur
                notes.append("　摘要與 CrossRef 的不同，保留原本的。")
            if notes:
                notes.append("　要換成新的：先把 library.json 裡這篇的該欄清空，再跑一次 add --force。")
            if kinds is None:
                # 查不到不能把舊的撤稿狀態洗掉（舊的是「已撤稿」時尤其危險）
                base_r = str(old.get("retracted") or "").split("｜本次未查成")[0]
                bib["retracted"] = (f"{base_r}｜本次未查成（{date.today()}）：{why}" if base_r
                                    else retraction_status_text(kinds, why))

        # --force 只更新書目與撤稿狀態；人工欄、擷取紀錄與其他自加的鍵原樣保留
        entry = dict(old) if old else {}
        entry.update(bib)
        for f in MANUAL_FIELDS:
            entry.setdefault(f, "")
        if old:
            lib["entries"][lib["entries"].index(old)] = entry
        else:
            lib["entries"].append(entry)
        save_lib(root, lib)

    for n_ in notes:
        print(n_)
    print(f"已加入：{key} — {entry['title'][:60]}" if not old else f"已更新書目：{key} — {entry['title'][:60]}（人工欄與擷取紀錄已保留）")
    r = entry["retracted"]
    if r.startswith("🚨"):
        print(f"　🚨🚨 警告：這篇已被撤稿（{r}）")
        print("　　　 引用撤稿論文是實質學術風險——除非你要討論撤稿本身,否則請移除。")
    elif r.startswith("⚠️") and kinds is not None:
        print(f"　⚠️ {r}")
        print("　　 關切通知不等於撤稿；請讀出版社的通知內容，再決定能不能引用。")
    if kinds is None:
        print(f"　⚠️ 撤稿查核未完成：{why}（退出碼 3）")
        print("　　 這不等於「沒被撤稿」,請稍後重查或人工至 Retraction Watch 確認。")
    if not entry["abstract"]:
        print("　注意：CrossRef 未提供摘要，需自行補（許多出版社不釋出摘要）。")
    print(f"　待人工填寫的綜整欄：{'、'.join(MANUAL_FIELDS)}")
    return 3 if kinds is None else 0


def cmd_list(a) -> int:
    lib = load_lib(Path(a.dir))
    es = lib["entries"]
    print(f"文獻庫共 {len(es)} 篇：")
    for e in sorted(es, key=lambda x: (str(x.get("year")), x["key"])):
        done = sum(1 for f in MANUAL_FIELDS if e.get(f))
        r = str(e.get("retracted", ""))
        flag = "🚨" if r.startswith("🚨") else ("⚠️" if r.startswith("⚠️") else "  ")
        print(f"{flag}{e['key']:22s} {str(e.get('year')):6s} 綜整欄 {done}/{len(MANUAL_FIELDS)}  {e['title'][:46]}")
    return 0


def _csv_rows(path: Path) -> list[dict]:
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise RuntimeError(f"讀不了 CSV {path}：{type(e).__name__}: {e}")


def _print_candidates(cands: list[str]) -> None:
    for i, c in enumerate(cands, 1):
        print(f"　　[{i}] {c}")


def _norm_by(s) -> str:
    return re.sub(r"\s+", "", str(s or "")).casefold()


def cmd_evidence_add(a) -> int:
    root = Path(a.dir)
    load_lib(root)
    with lib_lock(root):
        return _evidence_add(a, root)


def _evidence_add(a, root: Path) -> int:
    lib = load_lib(root)
    cache: dict = {}

    if a.csv:
        rows = _csv_rows(Path(a.csv))
        cols = set(rows[0].keys()) if rows else set()
        cols = {_CSV_ALIASES.get(c, c) for c in cols if c}
        if "quote" in cols:
            print("錯誤：CSV 含 quote 欄。引句只由程式從 PDF 取回，不接受手填；請刪掉該欄再匯入。",
                  file=sys.stderr)
            return 1
        unknown = sorted(cols - set(EVIDENCE_CSV_COLUMNS))
        if unknown:
            print(f"錯誤：CSV 有不認得的欄：{'、'.join(unknown)}。可用欄：{'、'.join(EVIDENCE_CSV_COLUMNS)}",
                  file=sys.stderr)
            return 1
        added, dup, rejected = 0, 0, []
        for n, raw in enumerate(rows, 2):  # 第 1 列是欄名
            row = {_CSV_ALIASES.get(k, k): v for k, v in raw.items()}
            try:
                res = make_evidence(root, lib, row, cache)
            except RuntimeError as e:  # 一列出事不能拖累其他列
                rejected.append((n, str(e)))
                continue
            if not res["ok"]:
                rejected.append((n, res["error"]))
            elif res["duplicate"]:
                dup += 1
                print(f"略過（已有相同紀錄）：第 {n} 列 {res['record']['eid']}")
            else:
                _commit_record(res["entry"], res["record"])
                added += 1
                for note in res["notes"]:
                    print(f"　第 {n} 列：{note}")
        if added:
            save_lib(root, lib)  # 好的先存，壞的不拖累好的
        print(f"CSV 匯入：成功 {added} 筆、略過（已存在）{dup} 筆、拒收 {len(rejected)} 筆。")
        for n, why in rejected:
            print(f"　拒收：第 {n} 列：{why}")
        if rejected:
            print("　拒收的列沒有寫入；修好後只留這幾列再匯入一次。")
        return 1 if rejected else 0

    params = {
        "key": a.key, "sample_id": a.sample_id, "field": a.field, "item": a.item, "value": a.value,
        "stat": a.stat, "pdf_page": a.page, "printed_page": a.printed, "locator": a.locator,
        "derivation": a.derivation, "by": a.by, "note": a.note, "line": a.line,
    }
    res = make_evidence(root, lib, params, cache)
    if not res["ok"]:
        print(f"錯誤：{res['error']}", file=sys.stderr)
        if res["candidates"]:
            _print_candidates(res["candidates"])
        return 2 if res.get("need_line") else 1
    if res["duplicate"]:
        print(f"提示：已有相同紀錄（{res['record']['eid']}），未重複加入。")
        return 0
    _commit_record(res["entry"], res["record"])
    save_lib(root, lib)
    rec = res["record"]
    print(f"已加入：{res['entry']['key']} {rec['eid']}｜{rec['item']}｜{rec['value']}｜第 {rec['pdf_page']} 頁｜{STATUS_LABEL[rec['status']]}")
    if rec["quote"]:
        print(f"　程式取回的引句：{rec['quote']}")
    for note in res["notes"]:
        print(f"　{note}")
    if rec["status"] == "page_match":
        print("　「頁內相符」只表示這個數字出現在那一頁，不表示列與欄都對；表格數字請對過一次再用 evidence-confirm。")
    return 0


def _evidence_rows(lib: dict):
    for e in lib["entries"]:
        for r in e.get("evidence") or []:
            yield e, r


def cmd_evidence_check(a) -> int:
    root = Path(a.dir)
    load_lib(root)
    with lib_lock(root):
        return _evidence_check(a, root)


def _evidence_check(a, root: Path) -> int:
    lib = load_lib(root)
    cache: dict = {}
    problems: list[str] = []
    before = json.dumps(lib, sort_keys=True)
    n_total = 0
    for e, r in _evidence_rows(lib):
        n_total += 1
        tag = f"{e['key']} {r.get('eid', '?')}"
        req = ["field", "item", "value", "pdf_page", "derivation", "by"]
        if r.get("field") in STAT_REQUIRED_FIELDS:
            req.append("stat")
        if r.get("field") in LOCATOR_REQUIRED_FIELDS:
            req.append("locator")
        miss = [k for k in req if not str(r.get(k) if r.get(k) is not None else "").strip()]
        if miss:
            problems.append(f"{tag}：欄位不齊（缺 {'、'.join(miss)}）")
        old_status = r.get("status", "pending")
        pdf = _resolve_pdf(root, e)
        page = _to_int(r.get("pdf_page"))
        if pdf is None or page is None:
            if pdf is None and old_status == "page_match":
                r["status"] = "pending"
            if pdf is None:
                problems.append(f"{tag}：找不到 PDF，無法核對")
            continue
        try:
            doc = _open_pdf(cache, pdf)
        except RuntimeError as err:  # 一份壞檔不能中止整批
            if old_status in ("page_match", "dual_match"):
                r["status"] = "pending"
            problems.append(f"{tag}：PDF 讀不了，無法核對（{err}）")
            continue
        if page > doc.n_pages:
            r["status"] = "mismatch"
            problems.append(f"{tag}：pdf_page={page} 超出總頁數（{doc.n_pages} 頁）")
            continue
        swapped = bool(r.get("pdf_sha256")) and r["pdf_sha256"] != doc.sha
        if swapped:
            problems.append(f"{tag}：PDF 內容已換過（雜湊 {r['pdf_sha256']} → {doc.sha}），頁碼可能位移，請重核")
            r["pdf_sha256"] = doc.sha
            if r["status"] in ("human_verified", "dual_match"):
                r["status"] = "pending"  # 人工或第二次擷取核的是舊檔；新檔沒人看過
        if r["status"] not in ("pending", "page_match"):
            continue
        cands, has_text = page_candidates(doc, page, str(r.get("value", "")))
        if not r.get("pdf_sha256"):
            r["pdf_sha256"] = doc.sha
        if not has_text:
            r["status"] = "pending"
        elif not cands:
            r["status"] = "mismatch" if old_status == "page_match" else "pending"
            if r["status"] == "mismatch":
                problems.append(f"{tag}：第 {page} 頁已找不到「{r.get('value')}」")
        else:
            r["status"] = "page_match"
            q = r.get("quote") or ""
            if q not in cands:
                # 舊引句不在新頁面上：只有新頁面剛好一行相符時才換；多行相符就清空退回待核，
                # 不能讓過期的引句頂著「頁內相符」。舊引句留在 quote_history。
                if q:
                    r.setdefault("quote_history", []).append({"quote": q, "until": str(date.today())})
                r["quote"] = cands[0] if len(cands) == 1 else ""
                if not r["quote"]:
                    r["status"] = "pending"
                    problems.append(f"{tag}：第 {page} 頁有 {len(cands)} 行含「{r.get('value')}」，"
                                    "舊引句已不在其中；已清空引句並退回待核，請用相同內容再跑一次 evidence-add 並加 --line")
    if json.dumps(lib, sort_keys=True) != before:  # 狀態、雜湊或引句有變才存檔
        save_lib(root, lib)
    counts = {k: 0 for k in STATUS_LABEL}
    for _, r in _evidence_rows(lib):
        counts[r.get("status", "pending")] = counts.get(r.get("status", "pending"), 0) + 1
    if n_total == 0:
        print("資料擷取紀錄 0 筆。寫進稿件的數字請先用 evidence-add 補出處。")
        return 0
    print(f"資料擷取紀錄 {n_total} 筆：" + "｜".join(f"{STATUS_LABEL[k]} {v}" for k, v in counts.items()))
    for p in problems:
        print(f"　{p}")
    needs = counts["pending"] + counts["mismatch"] + len(problems)
    if needs:
        print("有待核、不一致或欄位問題的紀錄，需要人工處理（退出碼 3）。")
        return 3
    return 0


def cmd_evidence_confirm(a) -> int:
    root = Path(a.dir)
    load_lib(root)
    with lib_lock(root):
        return _evidence_confirm(a, root)


def _evidence_confirm(a, root: Path) -> int:
    lib = load_lib(root)
    e = _find_entry(lib, a.key)
    if e is None:
        print(f"錯誤：文獻庫沒有引用代碼「{a.key}」", file=sys.stderr)
        return 1
    by = (a.by or "").strip()
    if not by:
        print("錯誤：缺必填欄：by（誰對過原文）", file=sys.stderr)
        return 1
    by_eid = {r.get("eid"): r for r in e.get("evidence") or []}
    bad = [x for x in a.eid if x not in by_eid]
    if bad:
        print(f"錯誤：{a.key} 沒有這些編號：{'、'.join(bad)}（沒有任何紀錄被改動）", file=sys.stderr)
        return 1
    for x in a.eid:
        r = by_eid[x]
        r["status"] = "human_verified"  # 「人工已核」只有這個命令會給
        r["confirmed_by"] = by
        r["confirmed_on"] = str(date.today())
        r["note"] = (r.get("note", "") + f"｜{date.today()} {by} 對過原文列與欄" + (f"：{a.note}" if a.note else "")).lstrip("｜")
    save_lib(root, lib)
    print(f"已標為人工已核：{a.key} {'、'.join(a.eid)}（{by}，{date.today()}）")
    return 0


def cmd_evidence_second(a) -> int:
    root = Path(a.dir)
    load_lib(root)
    if bool(a.export) == bool(a.imp):
        print("錯誤：--export 與 --import 要二選一", file=sys.stderr)
        return 1
    if a.export:
        return _second_export(a, root)
    with lib_lock(root):
        return _second_import(a, root)


def _second_export(a, root: Path) -> int:
    lib = load_lib(root)
    todo = [(e, r) for e, r in _evidence_rows(lib) if not r.get("second")]
    try:
        # 模式 x：檔案已存在就拒絕，不提供覆蓋（覆蓋掉第二位填到一半的檔就是遺失資料）
        f = open(a.export, "x", encoding="utf-8-sig", newline="")
    except FileExistsError:
        print(f"錯誤：{a.export} 已存在，不覆蓋；請換一個檔名。", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"錯誤：無法建立 {a.export}：{e}", file=sys.stderr)
        return 1
    with f:
        w = csv.writer(f)
        w.writerow(SECOND_EXPORT_COLUMNS)
        for e, r in todo:
            # 只給定位資訊：不含第一次的數值、頁碼、引句與位置，第二位才是獨立擷取
            w.writerow([e["key"], e.get("pdf_path", ""), r.get("eid", ""), r.get("sample_id", ""),
                        r.get("field", ""), r.get("item", ""), r.get("stat", ""),
                        "", "", "", "", "", "", ""])
    print(f"已匯出 {len(todo)} 筆空白表：{a.export}")
    print("　這份檔不含第一次的數值與頁碼；請第二位擷取者填 value、pdf_page、printed_page、locator、derivation、by 後匯回。")
    return 0


def _dual_check(root: Path, r: dict, e: dict, by2: str, cache: dict) -> str:
    """回傳不能升為「兩次一致」的原因；空字串表示可以。"""
    if r.get("status") != "page_match":
        return f"第一次的狀態是「{STATUS_LABEL.get(r.get('status'), r.get('status'))}」，不是頁內相符，維持原狀態"
    if _norm_by(by2) == _norm_by(r.get("by")):
        return "兩次填的是同一人，不算獨立擷取，維持原狀態"
    pdf = _resolve_pdf(root, e)
    if pdf is None:
        return "找不到 PDF，無法確認第二次的頁面，維持原狀態"
    try:
        doc = _open_pdf(cache, pdf)
    except RuntimeError as err:
        return f"PDF 讀不了（{err}），維持原狀態"
    cands, _ = page_candidates(doc, _to_int(r.get("pdf_page")) or 1, str(r["second"]["value"]))
    if not cands:
        return "第二次的數值在同一頁找不到，維持原狀態"
    return ""


def _second_import(a, root: Path) -> int:
    lib = load_lib(root)
    rows = _csv_rows(Path(a.imp))
    need = [(e, r) for e, r in _evidence_rows(lib) if not r.get("second")]
    cache: dict = {}
    errors: list[str] = []
    same, page_issue, diff, not_upgraded, upgraded = [], [], [], [], []
    done: set = set()
    today = str(date.today())
    for n, row in enumerate(rows, 2):
        e = _find_entry(lib, (row.get("key") or "").strip())
        r = next((x for x in (e or {}).get("evidence") or [] if x.get("eid") == (row.get("eid") or "").strip()), None)
        if r is None:
            errors.append(f"第 {n} 列：找不到 {row.get('key')} {row.get('eid')}")
            continue
        tag = f"{e['key']} {r['eid']}"
        val, by = (row.get("value") or "").strip(), (row.get("by") or "").strip()
        if not val or not by:
            errors.append(f"第 {n} 列：{tag} 缺 {'value' if not val else 'by'}（第二次擷取沒填完，未比對）")
            continue
        if r.get("second"):
            errors.append(f"第 {n} 列：{tag} 已有第二次擷取，未覆蓋")
            continue
        g = lambda k: (row.get(k) or "").strip()  # noqa: E731
        r["second"] = {"value": val, "by": by, "on": g("on") or today, "pdf_page": g("pdf_page"),
                       "printed_page": g("printed_page"), "locator": g("locator"), "derivation": g("derivation")}
        done.add((e["key"], r["eid"]))
        sp, fp = _to_int(g("pdf_page")), _to_int(r.get("pdf_page"))
        if norm_value(val) != norm_value(r.get("value", "")):
            r["status"] = "mismatch"
            diff.append((tag, r))
        elif sp is None or sp != fp:
            page_issue.append((tag, r, "未填 pdf_page" if sp is None else f"第一次第 {fp} 頁、第二次第 {sp} 頁"))
        else:
            same.append((tag, r))
            why = _dual_check(root, r, e, by, cache)
            if why:
                not_upgraded.append((tag, why))
            else:
                r["status"] = "dual_match"
                upgraded.append(tag)
    missing = [f"{e['key']} {r['eid']}" for e, r in need if (e["key"], r["eid"]) not in done]
    n_cmp = len(done)
    if n_cmp:
        save_lib(root, lib)
    print(f"第二次擷取：應比對 {len(need)} 筆，比對到 {n_cmp} 筆，缺 {len(missing)} 筆。")
    if n_cmp:
        print(f"　完全相同 {len(same)} 筆（{len(same) / n_cmp:.1%}）；分母＝比對到 {n_cmp} 筆；數值相同但頁碼不同或未填 {len(page_issue)} 筆；"
              f"數值不同 {len(diff)} 筆。")
        print(f"　升為「兩次一致」{len(upgraded)} 筆（條件：第一次是頁內相符、第二次同頁找得到、兩次填的人不同）。")
        print("　一致率只算數值與頁碼是否相同（正規化後）；類別欄的一致率要另用 Cohen's κ，不在這裡算。")
    else:
        print("　沒有比對到任何一筆：檔案只有欄名、沒填 value 與 by，或編號都對不上。")
    for tag, r, why in page_issue:
        print(f"　頁碼不同：{tag}｜{r['item']}｜{why}｜數值相同但不算完全一致，狀態維持原樣")
    for tag, r in diff:
        print(f"　不同：{tag}｜{r['item']}｜第一次 {r['value']}｜第二次 {r['second']['value']}｜請回原文判定")
    for tag, why in not_upgraded:
        print(f"　未升級：{tag}｜{why}")
    if missing:
        print(f"　缺：{'、'.join(missing)}")
    for er in errors:
        print(f"　{er}")
    bad = bool(missing or errors or diff or page_issue or not_upgraded) or n_cmp == 0
    return 3 if bad else 0


EVIDENCE_SHEET_COLS = [
    ("key", "文獻代碼"), ("eid", "編號"), ("sample_id", "樣本代號"), ("field", "對應欄位"),
    ("item", "項目"), ("value", "數值"), ("stat", "統計量"), ("quote", "逐字引句"),
    ("pdf_page", "PDF 頁序"), ("printed_page", "印刷頁碼"), ("locator", "表圖位置"),
    ("derivation", "取得方式"), ("pdf_sha256", "PDF 雜湊"), ("status", "查核狀態"),
    ("by", "擷取者"), ("on", "日期"), ("second", "第二次擷取"),
    ("confirmed", "人工確認（誰、哪天）"), ("quote_history", "舊引句歷程"), ("note", "備註"),
]
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def has_number_without_evidence(e: dict) -> bool:
    """主要發現有數字（不含四位數年份）卻沒有任何擷取紀錄。"""
    txt = _YEAR_RE.sub("", str(e.get("key_findings") or ""))
    return bool(re.search(r"\d", txt)) and not (e.get("evidence") or [])


def _clean(v):
    """寫進儲存格前的處理：openpyxl 不收控制字元（整個 build 會崩），清單與字典轉成 JSON 字串。

    控制字元換成可見的 U+FFFD 而不是靜默刪掉；其餘字元不動，所以 -0.031 之類照原樣顯示。
    """
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    if isinstance(v, (list, dict)):
        v = json.dumps(v, ensure_ascii=False)
    if isinstance(v, str):
        return ILLEGAL_CHARACTERS_RE.sub("\ufffd", v)
    return v


def _append(ws, row: list) -> None:
    ws.append([_clean(x) for x in row])


def _harden(ws) -> None:
    """所有字串儲存格一律標成文字型別：來自 PDF、CSV、Crossref 或使用者、以 = 開頭的字串不會變公式。"""
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str):
                c.data_type = "s"


def cmd_build(a) -> int:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise SystemExit("錯誤：產 Excel 需要 openpyxl。請執行：pip install openpyxl")

    root = Path(a.dir)
    lib = load_lib(root)
    es = sorted(lib["entries"], key=lambda x: (str(x.get("year")), x["key"]))
    if not es:
        print("錯誤：文獻庫是空的，先用 add 加入文獻。", file=sys.stderr)
        return 1

    out = Path(a.output) if a.output else root / "03_output" / "literature_matrix.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "文獻矩陣"

    hdr_fill = PatternFill("solid", fgColor="D9E2F3")
    man_fill = PatternFill("solid", fgColor="FFF2CC")  # 待人工填寫欄以黃底標示
    hdr_font = Font(name="Times New Roman", bold=True, size=11)

    for c, (fid, label) in enumerate(MATRIX_COLUMNS, 1):
        cell = ws.cell(row=1, column=c, value=label)
        cell.font = hdr_font
        cell.fill = man_fill if fid in MANUAL_FIELDS else hdr_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    widths = {
        "apa7": 60, "title": 45, "abstract": 70, "key_findings": 40,
        "gap_or_limitation": 35, "relevance": 35, "quote": 40, "journal": 28,
        "doi": 26, "theory": 22, "context": 22, "method": 20, "iv": 20,
        "dv": 20, "mediator_moderator": 20, "pdf_path": 24, "key": 18,
        "sample_group": 22,
    }
    for c, (fid, _) in enumerate(MATRIX_COLUMNS, 1):
        ws.column_dimensions[get_column_letter(c)].width = widths.get(fid, 12)

    body = Font(name="Times New Roman", size=10)
    for r, e in enumerate(es, 2):
        for c, (fid, _) in enumerate(MATRIX_COLUMNS, 1):
            cell = ws.cell(row=r, column=c, value=_clean(e.get(fid, "")))
            cell.font = body
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if fid in MANUAL_FIELDS and not e.get(fid):
                cell.fill = man_fill

    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(MATRIX_COLUMNS))}{len(es) + 1}"

    # 第二張表：待辦清單——哪幾篇的綜整欄還沒填、哪幾篇有數字卻沒出處
    ws2 = wb.create_sheet("待補清單")
    _append(ws2, ["引用代碼", "題名", "未填欄位數", "未填欄位", "提醒"])
    for c in range(1, 6):
        ws2.cell(row=1, column=c).font = hdr_font
        ws2.cell(row=1, column=c).fill = hdr_fill
    for e in es:
        miss = [lbl for fid, lbl in MATRIX_COLUMNS if fid in MANUAL_FIELDS and not e.get(fid)]
        remind = ("主要發現有數字但沒有資料擷取紀錄；寫進稿件的數字請用 evidence-add 補出處"
                  if has_number_without_evidence(e) else "")
        if miss or remind:
            _append(ws2, [e["key"], str(e.get("title") or "")[:60], len(miss), "、".join(miss), remind])
    for col, w in zip("ABCDE", (18, 55, 12, 60, 50)):
        ws2.column_dimensions[col].width = w

    # 第三張表：樣本重疊——篇數與獨立樣本數分開算
    groups, non_empirical, unlabeled = sample_groups(es)
    n_empirical = sum(len(k) for k in groups.values())
    ws3 = wb.create_sheet("樣本重疊")
    _append(ws3, ["樣本群組", "篇數", "引用代碼"])
    for c in range(1, 4):
        ws3.cell(row=1, column=c).font = hdr_font
        ws3.cell(row=1, column=c).fill = hdr_fill
    for g, keys in sorted(groups.items(), key=lambda x: (-len(x[1]), x[0])):
        _append(ws3, [g, len(keys), "、".join(keys)])
    _append(ws3, [])
    _append(ws3, ["實證文獻合計", n_empirical, f"獨立樣本 {len(groups)} 個"])
    if non_empirical:
        _append(ws3, ["非實證（概念／回顧）", len(non_empirical), "、".join(non_empirical)])
    if unlabeled:
        _append(ws3, ["尚未標樣本群組", len(unlabeled), "、".join(unlabeled)])
    for col, w in zip("ABC", (34, 10, 70)):
        ws3.column_dimensions[col].width = w

    # 第四張表：資料擷取表。有紀錄才產出，所以只用前三張表的舊流程不受影響。
    ev = [(e, r) for e, r in _evidence_rows({"entries": es})]
    if ev:
        ws4 = wb.create_sheet("資料擷取表")
        for c, (_, label) in enumerate(EVIDENCE_SHEET_COLS, 1):
            cell = ws4.cell(row=1, column=c, value=label)
            cell.font = hdr_font
            cell.fill = hdr_fill
        for rn, (e, r) in enumerate(ev, 2):
            for c, (fid, _) in enumerate(EVIDENCE_SHEET_COLS, 1):
                if fid == "key":
                    v = e["key"]
                elif fid == "status":
                    v = STATUS_LABEL.get(r.get("status"), r.get("status", ""))
                elif fid == "field":
                    v = EVIDENCE_FIELD_LABEL.get(r.get("field"), r.get("field", ""))
                elif fid == "derivation":
                    v = DERIVATION_LABEL.get(r.get("derivation"), r.get("derivation", ""))
                elif fid == "second":
                    s2 = r.get("second")
                    v = f"{s2['value']}（{s2['by']}，{s2['on']}）" if s2 else ""
                elif fid == "confirmed":
                    v = f"{r['confirmed_by']}，{r.get('confirmed_on', '')}" if r.get("confirmed_by") else ""
                elif fid == "quote_history":
                    v = "；".join(h.get("quote", "") for h in r.get("quote_history") or [])
                else:
                    v = r.get(fid, "")
                cell = ws4.cell(row=rn, column=c, value=_clean(v))
                cell.font = body
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                if r.get("status") in ("pending", "mismatch"):
                    cell.fill = man_fill
        for c, (fid, _) in enumerate(EVIDENCE_SHEET_COLS, 1):
            ws4.column_dimensions[get_column_letter(c)].width = {
                "quote": 45, "item": 28, "locator": 28, "note": 30, "second": 24}.get(fid, 12)
        ws4.freeze_panes = "C2"

    for sheet in wb.worksheets:
        _harden(sheet)
    wb.save(out)
    filled = sum(1 for e in es if all(e.get(f) for f in MANUAL_FIELDS))
    print(f"成功：已產出 {out}")
    print(f"　文獻 {len(es)} 篇，綜整欄全填完的有 {filled} 篇（其餘見「待補清單」工作表）。")
    print(f"　實證文獻 {n_empirical} 篇來自 {len(groups)} 個獨立樣本；"
          f"尚未標樣本群組 {len(unlabeled)} 篇（見「樣本重疊」工作表）。")
    print("　黃底欄位＝工具抓不到、需你讀完論文後自己填的綜整欄。")
    if ev:
        n_open = sum(1 for _, r in ev if r.get("status") in ("pending", "mismatch"))
        print(f"　資料擷取紀錄 {len(ev)} 筆（待核或不一致 {n_open} 筆，見「資料擷取表」工作表的黃底列）。")
    else:
        print("資料擷取紀錄 0 筆。寫進稿件的數字請先用 evidence-add 補出處。")
    n_remind = sum(1 for e in es if has_number_without_evidence(e))
    if n_remind:
        print(f"　{n_remind} 篇的「主要發現」有數字但沒有擷取紀錄（見「待補清單」的提醒欄）。")
    return 0


def main(argv: list[str] | None = None) -> int:
    # Windows 主控台或管線預設 cp950：輸出含 U+2212、⚠️ 時會整個崩掉；輸出正確性優先於美觀
    # （同 screen_cascade.py）。測試用的 StringIO 沒有 reconfigure，直接略過。
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(
        description="文獻語料庫與文獻比較矩陣建置工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""範例：
  python litmatrix.py init   -d ./lit
  python litmatrix.py add    -d ./lit --doi 10.1177/0149206311436079
  python litmatrix.py add    -d ./lit --pdf 01_pdf/paper.pdf
  python litmatrix.py lookup --doi 10.5465/amj.2011.0862 10.1177/0149206311436079
  python litmatrix.py list   -d ./lit
  python litmatrix.py evidence-add -d ./lit --key Chen2020 --field effect --item 客戶集中度對研發密度 \\
      --value=-0.031 --stat beta --page 14 --printed 612 --locator "Table 3, Model 2" \\
      --derivation direct --by Claude
  python litmatrix.py evidence-check  -d ./lit
  python litmatrix.py evidence-second -d ./lit --export second.csv
  python litmatrix.py build  -d ./lit

退出碼：0 完成；1 錯誤或有拒收；2 evidence-add 要你選候選行；3 跑完了但要人工處理
（lookup 有通知或查詢失敗、evidence-check 有待核或不一致、evidence-second 有不同）。
CrossRef 禮貌池：設環境變數 CROSSREF_MAILTO=<你的信箱> 可取得較佳服務品質。
本腳本不硬編碼任何信箱。
""",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="建立文獻資料夾結構")
    p.add_argument("-d", "--dir", default="./lit", help="文獻庫根目錄（預設 ./lit）")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("add", help="加入一篇文獻")
    p.add_argument("-d", "--dir", default="./lit")
    p.add_argument("--doi", help="DOI（有 PDF 時可省略，會自動從 PDF 找）")
    p.add_argument("--pdf", help="PDF 路徑（相對於文獻庫根目錄）")
    p.add_argument("--force", action="store_true", help="同一個 DOI 已在庫內時更新書目；人工欄與擷取紀錄保留")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("lookup", help="只查 DOI（可多個），不寫入文獻庫；有通知或查詢失敗回傳 3")
    p.add_argument("--doi", required=True, nargs="+", help="一個或多個 DOI")
    p.set_defaults(func=cmd_lookup)

    p = sub.add_parser("list", help="列出文獻庫內容與填寫進度")
    p.add_argument("-d", "--dir", default="./lit")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("build", help="產出 Excel 文獻矩陣（有擷取紀錄時多一張資料擷取表）")
    p.add_argument("-d", "--dir", default="./lit")
    p.add_argument("-o", "--output", help="輸出 xlsx 路徑")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("evidence-add", help="替一個數字記出處；引句由程式從 PDF 該頁取回，不可手填")
    p.add_argument("-d", "--dir", default="./lit")
    p.add_argument("--csv", help="批次匯入的 CSV（欄名：" + "、".join(EVIDENCE_CSV_COLUMNS) + "）")
    p.add_argument("--key", help="引用代碼")
    p.add_argument("--sample-id", dest="sample_id", default="", help="樣本代號（一篇多個樣本時用 S1、S2）")
    p.add_argument("--field", help="、".join(EVIDENCE_FIELDS))
    p.add_argument("--item", help="項目，例：客戶集中度對研發密度")
    p.add_argument("--value", help="數值或短句，照原文寫（負數請寫 --value=-0.031）")
    p.add_argument("--stat", default="", help="統計量：beta、t、r、N、SE、p、mean、sd…（數值類必填）")
    p.add_argument("--page", help="PDF 頁序，從 1 起算")
    p.add_argument("--printed", default="", help="印刷頁碼（寫進論文的引用用這個）")
    p.add_argument("--locator", default="", help="表圖位置，例：Table 3, Model 2, Customer concentration 列")
    p.add_argument("--derivation", help="、".join(DERIVATIONS))
    p.add_argument("--by", help="擷取者：Claude 擷取就寫 Claude，不可以寫使用者的名字（第二次擷取與人工已核都靠這欄分辨是誰）")
    p.add_argument("--note", default="")
    p.add_argument("--line", help="同頁有多行符合時，選第 N 個候選行")
    p.set_defaults(func=cmd_evidence_add)

    p = sub.add_parser("evidence-check", help="全部重查；有待核或不一致時回傳 3")
    p.add_argument("-d", "--dir", default="./lit")
    p.set_defaults(func=cmd_evidence_check)

    p = sub.add_parser("evidence-second", help="匯出第二次擷取的空白表，或匯入並算一致率")
    p.add_argument("-d", "--dir", default="./lit")
    p.add_argument("--export", help="匯出空白表（不含第一次的數值與頁碼）")
    p.add_argument("--import", dest="imp", help="匯入第二位填好的表")
    p.set_defaults(func=cmd_evidence_second)

    p = sub.add_parser("evidence-confirm", help="人工對過表格的列與欄之後，標為人工已核")
    p.add_argument("-d", "--dir", default="./lit")
    p.add_argument("--key", required=True)
    p.add_argument("--eid", required=True, nargs="+", help="一個或多個編號，例：E01 E02")
    p.add_argument("--by", help="誰對過原文")
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_evidence_confirm)

    a = ap.parse_args(argv)
    try:
        return a.func(a)
    except RuntimeError as e:
        print(f"錯誤：{e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
