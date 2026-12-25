# ATTRIBUTION — academic-journal-polisher

本技能為作者原創(根 LICENSE)。以下為**概念層**借鑑,均未借用程式碼或原文。

## Nanako0129/sepia — 三層潤飾協議與人類分布校準(概念)

- 來源:https://github.com/Nanako0129/sepia
- 授權:MIT(2026-09-20 實抓 https://github.com/Nanako0129/sepia/blob/main/LICENSE 核實,
  首行為「MIT License」)
- 借鑑概念:
  1. **三層協議(敘事架構→論述流→表面風格)**——本技能 SKILL.md 階段零已標明的
     「三層由巨到微:敘事架構(本階段)→論證力度(進階層)→詞彙層(階段二)」,
     對應到 sepia README 的 Pass 1(narrative architecture)→Pass 2(discourse flow)→
     Pass 3(surface style)三段式。實作落在 `references/narrative-architecture-check.md`
     (敘事架構層);論述流/結構層落在 `references/argument-force-check.md`。
  2. **「校準到人類分布,而非反轉 AI 分布」**——對應 `references/argument-force-check.md`
     第二點警語「本文件的目的不是規避 AI 偵測⋯就算完全不考慮 AI,也都是該修的寫作缺陷」,
     與 sepia README "calibrate to the human distribution, don't invert the AI one"
     為同一治理原則的轉譯。
  3. **中文以句長離散度(而非平均句長)作訊號**——本技能中文文體訊號共用
     `q1-journal-polisher/scripts/prose_metrics.py`(`--lang zh`,見本技能 SKILL.md
     階段零說明「兩支潤飾技能共用同一支腳本」),該腳本 `dist_stats()` 以變異係數
     `cv = stdev/mean` 衡量句長分散度;與 sepia README style-pass 所述「句長的 spread
     是唯一英文中文都成立的句法訊號」為同一訊號選擇邏輯,本技能未另外複製一份腳本。
- 引用查核:sepia README 引用的 StoryScope(arXiv:2604.03136)經 2026-09-20 實抓
  arxiv.org/abs/2604.03136 核實存在,標題與內容(人類/AI 小說敘事特徵比較)相符,
  與本技能 `references/argument-force-check.md` 既有的「2025 年 StoryScope」引用一致。
  README 另提到的 `SLOPSHAPE-2026`(其自述之 2026 年 StoryScope 於企業部落格文章上的
  複製研究,arXiv:2609.15369)為該 README 自身研究紀錄的自報用語,**本次未獨立核實其
  論文內容**,僅供讀者知悉來源性質。
- 未借用:sepia 的任何文字、規則檔、程式碼或私有語料;本技能既有的「潤飾目的是審查
  委員/口試委員可讀性、非規避 AI 偵測」立場為原創主張,非沿用自 sepia。
- 本技能加入的原創部分(舉例一句):`references/narrative-architecture-check.md`
  「中文稿常見的敘事落差→對策」一節指出中文 TSSCI 投稿常見「文獻回顧是清單不是論證」
  與「研究動機以實務重要性取代理論張力」兩項落差,為本技能作者針對台灣商管中文期刊
  (含 TSSCI)審查經驗的原創歸納,sepia 未涉及此議題。


## 概念來源：McEnerney 寫作演講（2026-11-09 新增）

`references/narrative-architecture-check.md`「問題段的兩個檢查」一節的概念來源：

- UChicago Social Sciences. (2014, June 26). *Leadership lab: The craft of writing effectively*
  [Video]. YouTube. https://www.youtube.com/watch?v=vtIzMaLkCaM 。講者 Larry McEnerney，
  影片說明寫明其為芝加哥大學寫作計畫主任。標題、頻道、上傳日期（2014-06-26）、
  長度（4,911 秒）與講者身分於 2026-11-09 以 YouTube oEmbed 與影片頁中繼資料實查。
- 借用的是三個概念：寫作的價值在改變讀者的想法、以不穩定的語言建立問題並說明代價、
  學會讀者社群的用語。概念依據為 Threads 使用者 @lulumif1sh 的介紹串文所摘錄的演講
  原句，以及影片畫面板書中的 Instability 與 Cost/Benefit；**未逐段核對 82 分鐘影片全文**。
- 未借用：演講與其講義的任何文字。「把代價那一句刪掉看有沒有損失」的檢查法、
  「沒拿到實際摘要就不做社群用語比對」的限制、客戶集中度與研發投資的示意句，
  皆為本技能以自己的話寫成。
