# scripts — 文獻矩陣建置工具

## litmatrix.py

### 安裝

```bash
pip install requests openpyxl pypdf
```

| 套件 | 何時需要 |
|---|---|
| `requests` | **必要**——CrossRef 查詢 |
| `openpyxl` | 產 Excel 時必要 |
| `pypdf` | 從 PDF 自動找 DOI、做資料擷取（`evidence-*`）時必要（只用 `--doi` 加文獻就不需要） |

### 子指令

```bash
python litmatrix.py init   -d ./lit                       # 建資料夾結構
python litmatrix.py add    -d ./lit --pdf 01_pdf/x.pdf    # 自動找 DOI 後加入
python litmatrix.py add    -d ./lit --doi 10.1177/...     # 直接用 DOI 加入
python litmatrix.py lookup --doi 10.1177/... 10.5465/...  # 只查不寫入（驗證用），可多個 DOI，並印出更正通知
python litmatrix.py list   -d ./lit                       # 看填寫進度
python litmatrix.py build  -d ./lit                       # 產出 Excel

# 資料擷取：替會寫進稿件的數字記出處
python litmatrix.py evidence-add     -d ./lit --key Chen2020 --field effect --item 客戶集中度對研發密度 \
    --value=-0.031 --stat beta --page 14 --printed 612 --locator "Table 3, Model 2" --derivation direct --by Claude
python litmatrix.py evidence-add     -d ./lit --csv batch.csv   # 批次匯入
python litmatrix.py evidence-check   -d ./lit                   # 全部重查
python litmatrix.py evidence-second  -d ./lit --export second.csv   # 給第二位擷取者的空白表
python litmatrix.py evidence-second  -d ./lit --import second.csv   # 匯回並算一致率
python litmatrix.py evidence-confirm -d ./lit --key Chen2020 --eid E01 --by 你的名字   # 人工對過列與欄後標為人工已核
```

### 退出碼

| 碼 | 意思 |
|---|---|
| 0 | 完成 |
| 1 | 錯誤，或 CSV 匯入有被拒收的列（好的列已寫入，壞的列在輸出中逐列列出原因） |
| 2 | `evidence-add` 同頁有多行含該數值，列出候選行，加 `--line N` 再跑一次 |
| 3 | 跑完了但要人工處理：`lookup` 有通知或查詢失敗；`add` 的撤稿查詢失敗；`evidence-check` 有待核、不一致、欄位問題或讀不了的 PDF；`evidence-second --import` 有缺列、沒比對到、數值或頁碼不同、沒升級的列 |

### 資料擷取（evidence）

- 每篇文獻多一個選填的 `evidence` 陣列；欄位與查核狀態的定義見 `references/matrix-columns.md` 最後一節。舊的 `library.json` 沒有這個鍵也能照常讀寫，第一次加紀錄時才寫入。
- **引句只由程式從 PDF 該頁取回，沒有手填的參數**；CSV 若含 `quote` 欄會整份拒收。
- CSV 欄名：`key, sample_id, field, item, value, stat, pdf_page, printed_page, locator, derivation, by, note, line`（`pdf_page` 也可寫 `page`，`printed_page` 也可寫 `printed`）。
- 負數請寫 `--value=-0.031`（等號連寫），免得被當成選項。
- `evidence-check` 會把更新後的狀態與雜湊存回；PDF 換版時，原本「人工已核」與「兩次一致」會退回「待核」，因為核的是舊檔。
  新頁面有多行含同一個數值、舊引句不在其中時，引句清空、狀態退回待核，舊引句留在 `quote_history`；用相同內容再跑一次 `evidence-add` 並加 `--line N`，會把引句補回同一筆。
  一份 PDF 壞掉只記該筆問題並繼續，最後列出，退出碼 3。
- 「人工已核」只有 `evidence-confirm` 會給，並記 `confirmed_by`、`confirmed_on`。`evidence-second --import` 數值與頁碼都一致時只升成「兩次一致」：
  第一次須是頁內相符、第二次在同一頁找得到、兩次填的人不同（忽略大小寫與空白）。
- `evidence-second --import` 會印「應比對幾筆、比對到幾筆、缺哪幾筆」與一致率的分母（「應比對」＝庫裡所有還沒做第二次擷取的紀錄，不是只算匯出檔裡的列）；有缺、檔案只有欄名、完全沒有比對到，都回傳 3。兩次頁碼不同會列出、不算完全一致。第二位填的 `printed_page`、`locator`、`derivation` 一併存進 `second`。
- `evidence-second --export` 目標檔已存在就拒絕（沒有覆蓋參數），請換檔名。
- `--by` 照實寫：Claude 擷取就寫 Claude，不可以寫使用者的名字。
- 所有會改 `library.json` 的命令都先取作業系統的檔案鎖（鎖在 `library.json.lock` 這個空檔上，等 10 秒拿不到就報錯）。程式結束或被強制關閉時系統會自動放掉；那個空檔會一直留著，不必刪。文獻庫放在雲端同步資料夾時，鎖只擋得住同一台電腦，不要兩台同時改。
- `evidence-second --export` 的檔案只有文獻、樣本代號、項目與欄位定義，不含第一次的數值、頁碼與引句。
- 刪除某筆紀錄要直接編輯 `library.json`；編號記在該篇的 `evidence_seq`，刪掉後不會重用。

### 資料夾結構

```
lit/
  01_pdf/        PDF 原檔
  02_notes/      每篇的閱讀筆記（Markdown，自行建立）
  03_output/     產出的 literature_matrix.xlsx
  library.json   文獻庫（單一事實來源，可直接編輯填綜整欄）
```

**填綜整欄有兩種方式**：直接編輯 `library.json`（11 個欄位在每筆條目裡），
或在產出的 Excel 黃底欄填完後自行回填 JSON。建議以 `library.json` 為準，
Excel 視為產出物而非編輯介面（避免兩邊不同步）。

### CrossRef 禮貌池

CrossRef 建議在 User-Agent 帶聯絡信箱以取得較穩定的服務品質（polite pool）。
設環境變數即可，**腳本不硬編碼任何信箱**：

```bash
export CROSSREF_MAILTO=<你的信箱>
```

不設也能用，只是走一般池。

### Excel 產出

三張工作表（有資料擷取紀錄時為四張）：

1. **文獻矩陣** — 22 欄。前 8 欄書目與撤稿狀態（自動）、中間 11 欄綜整（黃底＝待填）、
   末 3 欄摘要與檔案資訊。已設凍結窗格（C2）與自動篩選。
2. **待補清單** — 列出哪幾篇還缺哪些綜整欄，開會或趕進度時直接看這張。「提醒」欄標出「主要發現」有數字（不含四位數年份）卻沒有任何擷取紀錄的文獻。
3. **樣本重疊** — 依「樣本群組」欄歸類，列出每組幾篇、實證文獻來自幾個獨立樣本、
   哪幾篇還沒標群組。群組寫「無」或「無（說明）」視為非實證，不計入獨立樣本。
4. **資料擷取表**（只在有擷取紀錄時產出） — 一列一個數字，含引句、PDF 頁序、印刷頁碼、表圖位置、取得方式與查核狀態；狀態為待核或不一致的列標黃底。沒有紀錄時不產出，終端機印一行提醒。

撤稿狀態欄現在有五種：「🚨 已撤稿」、「⚠️ 關切通知」（不等於撤稿）、「⚠️ 有通知但類型不明」（有命中但讀不出類型，請人工查看）、「未發現（查於日期）」、「⚠️ 查核失敗」。`add --force` 時查詢失敗，會保留舊狀態並加註「本次未查成」。

### 已知限制

- **掃描版 PDF 抽不到 DOI**（無文字層），需先 OCR 或改用 `--doi`。
- **CrossRef 未必有摘要**——許多出版社不釋出，空白是常態而非錯誤。
- **APA7 只保證期刊論文格式正確**；書籍／章節／會議論文會標
  「[需人工確認格式]」，請依 APA7 手冊調整。
- CrossRef 查無 DOI 時**直接報錯不補資料**，這是刻意設計（防幻覺文獻）。
- 更正通知只查撤稿、撤回、移除、關切通知四種；更正（correction）與勘誤（erratum）數量大且多半不影響結論，不列入。
- 資料擷取的數值比對在單一行內做：跨行折斷的表格列、區間裡的數字（如 `0.01-0.03` 的 `0.03`）會比不中，標為待核。
- 2026-12 以前建檔的文獻只查過撤稿一種；建議對整庫重新 `lookup` 一次，或用 `add --force` 更新撤稿狀態（人工欄會保留）。
