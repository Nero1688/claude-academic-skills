# 更新紀錄 / Changelog

這裡記錄每一版改了什麼，最新的在最上面。

---

## v0.18.1 — 2026-12-25

**這版只更正一支技能的授權標示，功能沒有變。**

- `academic-pptx`（學術簡報）：`SKILL.md` 開頭的授權欄原本寫 `Proprietary. LICENSE.txt has complete terms`，資料夾裡卻沒有這個檔，也和同資料夾 README 寫的 MIT 對不上。查證上游專案 [Gabberflast/academic-pptx-skill](https://github.com/Gabberflast/academic-pptx-skill)：上游的 `LICENSE` 與 README 都標 MIT，授權欄那一行是上游原本的寫法。這版把授權欄改成 MIT，補上上游的 `LICENSE` 原檔，並在 `ATTRIBUTION.md` 寫明上游、查證日期與依據。上游作者對那一行還沒有公開說明（上游 issue #6），日後若有不同說法會再更新。
- `NOTICE.md` 與 README 的致謝補上這支技能的上游作者。

## v0.18.0 — 2026-12-25

**這版沒有新增技能（一樣 38 支），是把既有技能補強。** 改動最多的是 `literature-matrix-builder`，另外新增兩份參考檔與一份範本。

### 一、文獻矩陣：每個數字有出處，也分得清幾份獨立樣本
- `literature-matrix-builder`（文獻矩陣）
  - 修好會弄丟資料的問題：`add --force` 以前會清掉你自己填的欄位，現在只更新書目與撤稿狀態；同一位作者同一年的第二篇以前會被擋下、加 `--force` 則蓋掉第一篇，現在兩篇並存；同一台電腦上有兩個 `litmatrix` 指令同時寫入時會排隊（最多等 10 秒），寫到一半失敗也不會動到原檔。**建議先更新再使用 `add --force`。**
  - 新增數字出處：打算寫進論文的數字，可以記下 PDF 頁序、印刷頁碼、表圖位置和取得方式。引句只能由程式從 PDF 該頁取回，不能手填；程式比對相符只叫「頁內相符」，要有人對過表格的列與欄，才能標成「人工已核」。也可以請第二個人獨立擷取一次，由程式算一致率。
  - 新增「樣本群組」欄與「樣本重疊」工作表：你替每篇標好樣本群組後，篇數和獨立樣本數會分開算，看得出哪幾篇用的是同一份資料。
  - 新增 `references/synthesis-claims.md`：動筆寫文獻探討前，先把每條主張的支持、反對、適用範圍與語氣排開來比；加入新文獻時留更新紀錄。
  - 撤稿查核由一種通知擴為四種：撤稿、撤回、移除、關切通知。查詢失敗會寫明沒查成，不會寫成沒有撤稿。
  - 測試案例由 6 個增為 9 個。

### 二、樣本數與系統性回顧
- `thesis-consistency-audit`（論文一致性稽核）：新增 `references/sample-bridge.md`，把樣本數從資料庫匯出到迴歸表的 N 一步一步交代清楚，對不上的餘額要單獨列一行，不能併進「其他」。兩個來源的同一個數字不同時，先用六欄比對定義。測試案例由 6 個增為 7 個。`multi-source-data-integrator` 也指到這份表。
- `phd-researcher`（博士研究）
  - 修正 PRISMA 2020 第 7 項的說明：**所有**資料庫、登錄庫與網站都要附完整檢索式，原本寫成至少一個資料庫。檢索紀錄改成一個資料庫一列，重查另起一列。
  - 新增 `templates/data_extraction_template.md`（資料擷取表範本），說明哪些數字要擷取兩次、一致率怎麼報。

### 三、寫作與引用
- `q1-journal-polisher`、`academic-journal-polisher`（英文、中文潤飾）：新增「問題段的兩個檢查」，看研究問題有沒有寫出哪裡不穩定、不處理會付出什麼代價，以及有沒有接上目標期刊正在進行的對話。只指出問題，不代寫。另刪掉一行寫錯的說明。
- `research-orchestrator`（研究流程總管）：引用查證由五件事改為六件事，加上撤稿查核；頁碼要分清楚印刷頁碼與 PDF 頁序。
- `bilingual-paper-reader`（論文雙欄閱讀）：提醒把頁碼貼進文獻矩陣前，先換成印刷頁碼或註明是 PDF 頁序。

### 四、抓公開網頁資料
- `public-disclosure-scout`：新增「頁數多、要爬的時候」與「網站改版要大聲失敗」兩節，寫明爬蟲該守的規矩（遵守 robots.txt、限速、被擋就停、可續爬）。`global-opendata-scout`、`text-analytics-architect` 補上對應的提醒。

### 五、說明文件
- `README.md` 重寫：開頭先講這是什麼、適合誰、怎麼裝、先試哪一支，中英文內容對齊。技能總覽補上先前漏列的 `spatial-data-architect`、`journal-submission-scout`、`research-framework-figure`。舊版的更新內容只留在這份更新紀錄。
- `docs/INSTALL.md`、`dist/README.md`：安裝步驟依 Claude 目前的介面重寫，說明哪些技能的腳本需要連網。更正一處錯誤：在 Claude Code 複製安裝時，呼叫技能不用加 `anthropic-skills:` 前綴。
- `docs/USE_WITH_OTHER_AGENTS.md`：更新 Codex 官方文件的連結，更正 Codex 觸發技能的方式（預設看技能名稱，預設載入的技能清單不含 `description`）。
- `CONTRIBUTING.md`：說明免金鑰的公開資料可以附撈取腳本，付費或需登入的資料不行。
- `NOTICE.md`：補上借鑑他人構想的致謝；更新推薦工具 `claude-skill-citation-checker` 的授權狀態，上游已改採 MIT，本專案仍未收錄。

---

## v0.17.0 — 2026-10-22

**這版沒有新增技能（一樣 38 支），是把幾支既有技能補強，並替 3 支技能附上測試案例。** 內容分三組。

### 一、這一批的新功能
- `bilingual-paper-reader`（論文雙欄閱讀）
  - 論文轉出來的每一段都帶頁碼，閱讀器和讀書筆記都會顯示「第幾頁」。這裡的頁碼是 PDF 的頁序，不等於紙本上印的頁碼。
  - 圖說（Fig.、Table 開頭那種文字）會被標出來，不再當成內文去翻譯或標色。
  - 每頁都重複出現的頁首、頁尾會被剔除，被換頁切斷的段落會接回；剔除了什麼，轉檔結束時會列給你看。
- `thesis-consistency-audit`（論文一致性稽核）：新增「主張帳本」。把摘要和討論裡的結果性句子一句一筆列出來，沒有證據的只能標「缺口」並寫明缺什麼，不會因為看起來合理就當成有證據。
- `phd-researcher`（博士研究）：要宣稱「研究缺口」之前，先過四關：這個問題還沒被回答過嗎、補上之後讀者會改變什麼看法、做不做得完、資料拿不拿得到。每一關各自判定，不互相抵銷。
- 測試案例：`literature-matrix-builder`、`thesis-consistency-audit`、`bilingual-paper-reader` 各附 6 個測試案例（`evals/evals.json`），包括正常流程、資料不全、該拒絕的要求、保密稿件、稿件裡夾帶指令句等情境。全部是示範資料，方便改技能之後回頭檢查有沒有退步。

### 二、引用文獻的查核規則擴及 9 支技能
- `academic-journal-polisher`、`citation-verifier`、`literature-matrix-builder`、`nstc-grant-writer`、`phd-researcher`、`q1-journal-polisher`、`research-orchestrator`、`response-letter-craftsman`、`thesis-consistency-audit` 都加了同一段「引用鐵律」，並在 `research-orchestrator` 新增 `references/citation-integrity.md` 說明細則。
- 五條規則：不憑記憶寫文獻；交付前逐筆查證（存在、DOI 指向同一篇、作者、年份、期刊都對得上）；查不到不等於可以放，中文與本土文獻要人工核實並留下證據；沒通過的只能刪掉或標【待核實】，不拿資料庫裡「最像的那一篇」充數；寫「某篇發現了什麼」要有原文頁碼可查。

### 三、研究架構圖的 PPTX 匯出修正
- `research-framework-figure`（研究架構圖）：每種版式的變數方框都會畫出來，少畫任何一個就中止並說明缺哪個，不會默默漏掉。
- PPTX 也會畫標題；比投影片大的圖會等比縮小放進去；方框裡的文字排法與 SVG 一致，PowerPoint 裡不再折行；雙控制變數框最多 2 組，超過會明確中止。

另外，`NOTICE.md` 補上三處借鑑他人構想的致謝。

---

## v0.16.1 — 2026-10-20

**這版沒有新增技能（一樣 38 支），是小幅修訂。**

- 示範情境改用較通用的題目：`management-figure`、`research-framework-figure`、`literature-matrix-builder`、`q1-journal-reviewer`、`bilingual-paper-reader`、`thesis-consistency-audit`、`phd-researcher`、`r-spss-syntax-architect`、`academic-deck-animator`、`tej-variable-mapper`、`response-letter-craftsman`、`qual-exam-coach`（連範例論文資料一起換）。
- 另有 8 支技能的少數說明文字改成更通用的說法，做法與內容不變：`academic-poster`、`academic-pptx`、`public-disclosure-scout`、`q1-journal-polisher`、`reproducibility-architect`、`research-orchestrator`、`survey-research-architect`、`tej-data-wrangler`。
- 打包與資安掃描腳本、CI 設定裡的註解也改成更通用的說法，功能不變。

---

## v0.16.0 — 2026-10-09

**這版沒有新增技能（一樣 38 支），而是把其中 20 支練得更扎實，另外多了 11 份參考資料。**
有些點子參考了其他開源專案的做法，名單都列在 `NOTICE.md`；我們只借想法，沒有搬他們的程式。

### 畫圖更不容易出錯
- `research-framework-figure`（研究架構圖）
  - 新增「先想清楚這張圖要說什麼，再決定怎麼畫」的選圖指南，連第一章常見的研究流程圖、2×2 分類表、時間軸都有範例。
  - 同一張圖要放期刊、口試簡報、海報時，教你怎麼重畫，而不是硬縮小。
  - 修好一個小毛病：H1、H2 這類標籤以前會把斜線遮掉一段，現在不會了。
- `management-figure`（統計圖）
  - 新增「每種圖的誠實規則」，例如哪些顏色印成黑白就分不出來。
  - 森林圖裡「不顯著」的點以前灰得太淡，現在改成空心點、顏色加深。
  - 交互作用圖和趨勢圖現在除了顏色，還會用不同線型和記號區分，黑白列印也看得懂。
  - 新增事件研究常用的平均累積異常報酬（CAAR）曲線。
- `academic-poster`（海報）：海報上的圖要照欄寬重新出圖，不要直接放大期刊圖。

### 有沒有接上外部工具都能用
- `research-orchestrator`（研究流程總管）：有接 Zotero 這類工具就多用一點，沒接也照樣能跑。也提醒「連得上」不代表「裡面有資料」或「還有額度」。
- `citation-verifier`：查不到一篇文獻，不等於這篇不存在，要分開說清楚。
- `thesis-consistency-audit`：現在會告訴你它檢查了幾張表，以前英文表頭的表格會被整張跳過。
- `phd-milestone-tracker`：可以把所有截止日匯出成行事曆檔（`--ics`），匯入手機就有提醒。
- `nstc-grant-writer`：「困難與因應」改成先列最大的風險，並安排在第一年前段先驗證。

### 找資料、用資料
- `global-opendata-scout`：新增一份清單，幫你判斷網路上的免費資料 API 能不能拿來寫論文——資料是誰產生的、授權允不允許、版本能不能追溯。也提醒：網站回應「成功」不代表真的拿到資料。
- `multi-source-data-integrator`、`public-disclosure-scout`：記下每筆資料實際是從哪個來源抓到的；抓到空白頁或驗證頁要算失敗，不能當成「沒有資料」。
- `spatial-data-architect`：拿到別人的座標資料，先檢查經緯度的正負號和格式對不對。
- `phd-researcher`：拆解別人論文的方法時，把「原文寫了的」「自己推論的」「查不到的」分開記；說「原文沒做某件事」之前，要先講清楚你查過哪些地方。

### 金融與事件研究
- `causal-inference-architect`：新增事件研究的估計步驟說明（事件窗口、市場模型、異常報酬、檢定方法，以及台灣盤後 13:30 與漲跌停的處理）。
- `r-spss-syntax-architect`：新增金融時間序列的語法指南。
- `text-analytics-architect`：新聞或公告的發布時間，要怎麼對到正確的交易日。
- `q1-journal-reviewer`：新增資產定價與預測類論文的審稿重點。
- `tej-data-wrangler`：整理股價與報酬資料時要注意的六個地雷。

### 其他
- `academic-journal-polisher`、`q1-journal-polisher`：新增「論證力道」檢查。
- `tej-variable-mapper`：補上常用變數的對照範例。
- `academic-deck-animator`：更新一個致謝連結。

---

## v0.15.0 — 2026-09-20

**主題：面向國際頂級期刊的全面深化。** 技能數不變（38），但 20 支獲得實質升級——新增 40+ 份參考、模板與可執行腳本，
並經兩位 fresh-context 審查者（頂刊編輯視角／資訊安全視角）審查後修正 38 項發現。

### 頂刊投稿線（本版核心）
- `q1-journal-reviewer`：`references/top-journal-standards.md`（管理／財務兩大期刊家族 × 識別／穩健性／經濟量級／理論貢獻四軸的「沒有就退」門檻）、`desk-reject-checklist.md`（編輯 10 分鐘殺稿訊號）、`contextualization-frameworks.md`（context-free／bounded／specific 三種情境化宣稱的證據決策表＋區辨假說 horse race 模板——解決「台灣資料被審為情境複製」）。
- `causal-inference-architect`：`references/robustness-battery.md`（各識別策略穩健性矩陣＋2026 前緣：Rambachan-Roth、Oster δ、Cinelli-Hazlett、synthdid、tF；新增衝擊品質六問、交錯採用對照組四情境、壞控制變數、核心構念定義敏感度）。
- `journal-submission-scout`：`templates/cover-letter.md`（中英）、`references/reviewer-suggestion-ethics.md`。
- `response-letter-craftsman`：`references/rr-conventions-top-journals.md`、`scripts/make_response_matrix.py`（decision letter → 意見分診 xlsx）。
- `management-figure`：新增 `event_study_plot()`（參考期、前期陰影、圖註自動印 pre-trend p 與 M̄）。

### 方法線補實（7 支從純文字變成有模板／腳本）
- `interview-method-designer` 三份模板；`experiment-design-architect` 對抗平衡參考＋`latin_square.py`（Williams 平衡方陣）＋情境實驗模板；`survey-research-architect` `power_analysis.py`（Cohen f²／r／d；已對照 Cohen 1988 表值）＋CMV 攻防表＋資料品質閘門；`nstc-grant-writer` 計畫書骨架＋自評量規；`qual-exam-coach` 四領域申論範例；`citation-verifier` APA7 規則表＋幻覺訊號；`phd-milestone-tracker` 關卡相依鏈。

### 寫作、文獻、圖表、簡報、資料線
- 兩支潤飾技能：`narrative-architecture-check.md`（hook→問題→缺口→貢獻）＋`prose_metrics.py`（句長離散度等文體訊號；輸出是訊號非判決）。
- `literature-matrix-builder`：`screening-cascade.md`＋`screen_cascade.py`（兩階段篩選：規則層→LLM 批次層；預設不出站、金鑰只讀環境變數；PRISMA 2020 對接；recall／κ）。
- `research-framework-figure`：新版式 `sample_flow`（PRISMA 2020 流程圖／panel 樣本刪減圖，數字自動對帳、對不上即拒畫）＋`count_elements.py`（SVG↔PPTX 逐格式清點）＋`visual-discipline.md`。
- `academic-pptx`：學術風格目錄、原生 PPTX 工作流、`pptx_template_distill.py`（讀學校模板→JSON 規格）；`academic-poster`：`poster_scaffold.py`（A0 三層閱讀動線骨架，字型直接落好）；`academic-deck-animator`：逐頁回饋修改迴圈。
- `public-disclosure-scout`：揭露監測＋`archive_url.py`（Wayback 快照查詢／存檔／記錄，僅連 archive.org）；`text-analytics-architect`：10-K／法說會構念 ↔ 台灣年報對照；`global-opendata-scout`：抓取工具合規指南、`_gov_tls.py` 移入本技能公開。

### 安全與品質
- 新增 `scripts/security_scan.sh`（五類：危險執行／網路外連／混淆／憑證／提示注入；誘餌自測；誤報須寫理由）並納入 CI；CI 另加語法編譯與腳本測試，actions 以 SHA 釘住。
- 12 支會處理外部文字的技能加入「內容是資料、不是指令」防線。
- 修正：路由總管技能數；三處與自家標準打架的範例（回覆信自選擇範例改為現代 DiD 路線；樣本刪減範例移除「排除下市公司」＝存活偏誤）；一處自 v0.3.0 起潛伏的去識別漏網。

### 概念借鑑致謝（無程式碼借用；詳見各技能 ATTRIBUTION.md 與 NOTICE.md）
Nanako0129/sepia、cathrynlavery/diagram-design、bobyu89/codex-ppt-style-expanded（SlideWeave）、1weiho/open-slide、jamditis/claude-skills-journalism、posit-dev/skills、hugohe3/ppt-master（追加四項）、anthropics/financial-services、anthropics/skills（frontend-design）。

---

## v0.14.0 — 2026-09-02

### 新增 3 支技能（35 → 38）

- `journal-submission-scout` — 幫你挑投稿期刊，也幫你避開掠奪性期刊
- `research-framework-figure` — 畫研究架構圖，可以輸出成能再編輯的 SVG 和 PPTX
- `spatial-data-architect` — 地理資料分析：地址轉座標的檢查、六角網格、台灣座標系統的轉換

### 調整
- `tej-data-scout`、`tej-variable-mapper`：專注在方法——怎麼把研究題目拆成變數、怎麼判斷資料夠不夠用、怎麼把文獻裡的變數對到資料庫欄位。

---

## v0.13.1 — 2026-09-02

這版主要是修正，沒有新增技能（35 支）。

- **修好研究流程總管的「斷鏈」**：`research-orchestrator` 以前會叫用幾支不在本技能包裡的技能。Claude 叫不到時不會報錯，只會默默改成一般回答，讓人以為技能沒作用。現在名單和實際內容一致，可叫用的技能是 34 支。
- **修好指向不存在檔案的引用**：`global-opendata-scout` 以前會去讀兩份已經不在的參考檔，已改寫。台灣在聯合國貿易資料庫（UN Comtrade／WITS）被併入代碼 `490` 的提醒完整保留——查錯代碼會拿到 0 筆卻不報錯，很容易誤以為「沒有台灣資料」。
- **內容更新**：多支技能的說明與參考檔更新，包括兩支潤飾技能、`phd-milestone-tracker`、`qualitative-thematic-coder`、`r-spss-syntax-architect`、`public-disclosure-scout`、`tej-data-scout`、`academic-slides`、`research-method-selector`。
- 新增 `tej-data-scout/references/tej-access-channels.md`：TEJ 資料的三種取得方式比較，並提醒「學校的 TEJ Pro 帳號不能直接拿來用 API」。

---

## 2026-08-20 — v0.13.0

兩道學術誠信防線：撤稿查核（併入 `literature-matrix-builder`）與雙盲投稿的
身分資訊清除（`thesis-consistency-audit/scripts/anonymize_office.py`）。

---

> 更早的紀錄見 git 歷史。
