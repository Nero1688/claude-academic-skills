# scripts — 雙欄論文閱讀器

## 檔案

| 檔案 | 說明 |
|---|---|
| `pdf_to_paper.py` | PDF／純文字 → 論文資料檔（JSON） |
| `reader.html` | **可重複使用**的雙欄閱讀器，零依賴、離線可用 |
| `sample_paper.json` | 範例資料檔，可直接拖進 reader.html 看效果（`page` 欄是示範用數字，檔內 `_note` 有註明） |

## 安裝

```bash
pip install pypdf
```
只有 `pdf_to_paper.py` 讀 PDF 時需要；`reader.html` 不需要任何東西。

## 用法

```bash
python pdf_to_paper.py paper.pdf -o paper.json --title "論文標題"
python pdf_to_paper.py ocr.txt   -o paper.json --format txt
python pdf_to_paper.py paper.pdf -o paper.json --min-chars 150
python pdf_to_paper.py paper.pdf -o paper.json --no-strip-repeated
```

| 參數 | 說明 |
|---|---|
| `--format` | `pdf`（預設依副檔名）或 `txt` |
| `--min-chars` | 段落最短字元數，低於此值視為雜訊丟棄（預設 100）；圖說不受此限 |
| `--title` | 手動指定標題（**建議加**，自動猜測常抓到版權聲明） |
| `--no-strip-repeated` | 不剔除跨頁重複的頁首頁尾（發現正文被誤刪時用） |

腳本跑完會列出：頁數、剔除了哪些頁首頁尾、接回幾處跨頁段落、幾段圖說與疑似表格、
丟棄了多少短片段。先看過這幾行再往下做。

## 輸出欄位

```json
{
  "id": "…", "title": "…", "source_file": "paper.pdf", "created": "2026-10-22",
  "page_count": 12,
  "stripped_header_footer": ["Journal of Testing · Vol. 1"],
  "glossary": {},
  "paragraphs": [
    {"i": 0, "page": 1, "orig": "…", "trans": "", "marks": []},
    {"i": 5, "page": 2, "orig": "Figure 1. …", "trans": "", "marks": [], "skip": "caption"}
  ]
}
```

| 欄位 | 說明 |
|---|---|
| `page` | 該段**起始頁**，1 起算，是 PDF 的頁序，**不等於紙本印刷頁碼**。跨頁段落記起始頁。純文字檔沒有換頁字元（`\f`）時為 `null` |
| `page_count` | PDF 總頁數（純文字檔沒有分頁資訊時省略） |
| `stripped_header_footer` | 被判定為頁首頁尾而整行剔除的行（各取一個範例，供檢查是否誤刪；沒有就省略） |
| `skip` | 不需翻譯的段落：`caption`（圖說）或 `likely_table`（疑似表格）；一般段落沒有此欄 |

舊版 JSON（沒有 `page`、`page_count` 等欄位）仍可直接用 `reader.html` 開啟，只是不顯示頁碼。

### 版面處理規則（純文字啟發式，不用版面分析模型）

1. **逐頁抽取**，每段記錄起始頁。上一頁最後一段不以句末標點結尾、下一頁第一段以小寫字母或
   連接詞（and／or／but／nor／which／whereas）開頭時，視為同一段接回。圖說與疑似表格不接。
2. **圖說**：段落開頭為 `Fig.`／`Figure`／`Table`／`Algorithm`／`Listing`／`Scheme`／`Chart`
   加編號與標點（`.` `:` `：` `|` `–` `—`），或全大寫的 `FIGURE 1`、`TABLE 1`，或中文「圖 1」「表 1」，
   標 `skip: "caption"`。圖說即使短於 `--min-chars` 也保留。圖說的結束依「句末標點＋下一行」、
   「下一行是章節標題（3. Results）」、「最後一行明顯偏短」判斷，避免把後面的內文一起吞掉。
3. **頁首頁尾**：每頁的行先正規化（數字換成 `#`、去頭尾空白），同一行出現在 ≥40% 的頁面
   且至少 3 頁者視為頁首頁尾，整行剔除；原有的頁碼、`Downloaded from` 等 5 條規則照舊。
   不足 3 頁的檔案不做這項判斷。

產出 JSON 後，由 Claude 填入 `glossary`（術語對照）、每段的 `trans`（譯文）
與 `marks`（預先標記），然後：

1. 用瀏覽器開啟 `reader.html`
2. 把 JSON 拖進去（或按「開啟論文 JSON」）

## 閱讀器操作

| 動作 | 方式 |
|---|---|
| 載入論文 | 拖放 JSON，或按「開啟論文 JSON」 |
| 畫螢光筆 | 選取文字 → 浮出工具列 → 選類別 |
| 清除某段標記 | 選取該範圍 → 按「清除」 |
| 匯出筆記 | 按「匯出筆記 (Markdown)」，依五類分組並含術語表；每筆帶段落編號與起始頁（如 `¶3・p.5`） |
| 清空本篇標記 | 按「清除本篇標記」（會再確認一次） |

五色分類：**核心論點**（黃）、**創新點／貢獻**（綠）、**方法／資料**（藍）、
**限制／缺口**（紅）、**可引用金句**（紫）。判準見 `../references/highlight-taxonomy.md`。

## 技術說明

**高亮持久化**用瀏覽器原生 Selection / Range API，以
`{段落索引, 欄位, 字元起訖, 類別}` 序列化存進 `localStorage`（鍵為 `bpr:<論文id>`）。
因為段落 DOM 由本程式自己產生、結構受控，不需要 Rangy 這類處理任意 DOM 的函式庫
（詳見 `../ATTRIBUTION.md`）。**零第三方相依，完全離線可用。**

論文 `id` 由前五段內容的 SHA-256 前 16 碼決定，因此同一篇論文重新轉檔仍會沿用既有標記。
（注意：升級到逐頁抽取之後，同一份 PDF 的切段結果與舊版不同，重新轉檔得到的 `id` 會改變，
舊 JSON 上畫的標記不會自動搬過去；舊 JSON 本身仍可用舊的 `id` 繼續開。）

## 已知限制

- ⚠️ **標記存在 localStorage**：清除瀏覽器資料、換瀏覽器、換電腦都會不見。
  重要筆記請用「匯出筆記」存成 Markdown 備份。
- **掃描版 PDF（無文字層）抽不到文字**，工具會明確報錯。請先用
  `ocrmypdf` 或 Adobe Acrobat 做 OCR，或改用 `--format txt` 餵已 OCR 的純文字。
- **表格會被壓平成亂序文字**——這是 PDF 文字抽取的先天限制。工具會用
  `skip: likely_table` 標出疑似表格的段落，翻譯時略過即可。表格緊接著內文時，兩者可能黏成
  同一段，這種段落不會被標 skip。
- **頁碼是 PDF 頁序**，不是紙本印刷頁碼（封面、版權頁會讓兩者差好幾頁）。
- **圖說與頁首頁尾都是文字規則的判斷，不是版面分析**，會漏判也會誤判：
  圖說沒有標點又緊接內文、頁首頁尾每頁文字不同（例如每頁印不同章名）、
  跨頁段落在句子剛好結束處換頁（沒有可判斷的線索），都可能判錯。
  被整行剔除的頁首頁尾會列在 JSON 的 `stripped_header_footer`，誤刪時加 `--no-strip-repeated` 重轉。
- **內文會在「行尾剛好是句號、下一行大寫開頭」處切段**，切出來短於 `--min-chars` 的片段會被丟棄；
  腳本結尾會告訴你丟了幾個片段、多少字元，怕漏字就調低 `--min-chars`。
- **行尾的連字號一律視為斷字接合**，真正的複合詞（如 `open-source`）剛好在連字號換行時，
  會被接成 `opensource`。
- **兩欄公式與多欄排版**可能造成切段錯亂，此時調整 `--min-chars` 或手動修 JSON。
- **翻譯需要 Claude 在場**：閱讀器是靜態 HTML，沒有 LLM，無法自己翻譯。
