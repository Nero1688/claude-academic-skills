# 來源標示 (Attribution)

## 借用的程式碼

**無。** 本技能的 `scripts/litmatrix.py` 為自行撰寫，未複製任何外部專案的程式碼。

建置前曾盤點 GitHub 上的相關方案（如 `habanero` CrossRef client、GROBID、
`pybliometrics`、社群的 paper-writer-skill 等），最終判斷：
- `habanero` 雖為 MIT 且可直接使用，但本技能只需要「以 DOI 取單筆 metadata」
  這一個功能，直接用 `requests` 呼叫 CrossRef REST API 即可，
  多一層相依反而增加使用者的安裝負擔。
- GROBID 功能最強，但需獨立跑 Java/Docker 服務，不符「輕量自包含」的設計目標。

**因此本技能未借用他人程式碼，也不宣稱受其設計啟發**——未實際閱讀其原始碼。

## 使用的資料服務

**CrossRef REST API** — https://api.crossref.org/
- 免金鑰、免費，提供 DOI 對應的書目 metadata。
- 依其 polite pool 慣例，建議在 User-Agent 帶聯絡信箱；本技能以環境變數
  `CROSSREF_MAILTO` 提供，不硬編碼。
- ⚠️ CrossRef metadata 多為開放，但**摘要（abstract）著作權通常仍屬各出版社**，
  僅供個人研究閱讀，勿公開重製散布。

學術著作若大量仰賴 CrossRef 取得書目，慣例上可於方法或致謝節說明資料來源。

## 相依套件（以 pip 正常安裝使用，未修改其原始碼）

| 套件 | 授權 | 用途 |
|---|---|---|
| `requests` | Apache-2.0 | HTTP 呼叫 CrossRef |
| `openpyxl` | MIT | 產出 Excel 矩陣 |
| `pypdf` | BSD-3-Clause | 從 PDF 抽取 DOI |

## 概念啟發（非程式碼、非 API）

`scripts/screen_cascade.py` 的判斷串接（judgment cascade：便宜的判斷層先過濾，
昂貴的決策層只看存活者）概念，受 TypeSafe AI 的 Jev／System One 模型公開發表
啟發；**未使用其 API、未借用其程式碼**。設計上刻意不接 Jev（閉源、白名單制、
資料需出站至第三方伺服器），改以 Anthropic Message Batches API 為預設 judge
後端，理由與若未來要接 Jev 必須先過的檢查，見
`references/screening-cascade.md`「judge 可插拔設計」一節。

本技能供學術研究使用。

## 概念啟發:文獻來源分級(2026-10-08 新增)

SKILL.md「Step 0|文獻從哪來」的寫法——工具以類別描述(`~~文獻管理器`)、有接上就加值、
沒接上或接上但沒內容就走零連接器退路——借鑑 **anthropics/knowledge-work-plugins**
(https://github.com/anthropics/knowledge-work-plugins ,Apache-2.0,2026-10-08 實抓根目錄
LICENSE)各外掛的 `CONNECTORS.md` 佔位設計與 small-business 外掛的 connector-map
三欄表(必要/加值/退路)。僅借設計概念,以自己的話寫成本技能情境,**未複製其文字或程式碼**。

## 概念啟發:樣本重疊、主張與證據對照、更新紀錄(2026-11-09 新增)

「樣本群組」欄與「樣本重疊」工作表、`references/synthesis-claims.md` 的主張與證據對照表
及更新紀錄,借鑑 Threads 使用者 @iamkhanphd 於 2026-11 張貼的十六則文獻回顧提示詞串文
(https://www.threads.com/@iamkhanphd/post/DfezRaAkUKd ,2026-11-09 以瀏覽器實際讀取)
其中幾項設計:區分重複記錄與同一研究的多篇報告、分開計算篇數與獨立研究、主張列出支持與
衝突的文獻、衝突原因標明有據或推測、依研究品質校準主張的措辭、新文獻加入時留下變更紀錄。
僅借設計概念,以自己的話改寫成本技能情境(TEJ 樣本重疊、台灣上市櫃研究、中英文語氣對照),
**未複製其文字**;串文中「直接撰寫綜整段落」一項與本技能「不代填、不代寫」的原則衝突,未採用。
