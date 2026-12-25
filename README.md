# Academic Claude Skills · 學術研究 Claude 技能包

給商管、財金與社會科學研究者的 38 支 Claude 技能，從選題、讀文獻、找資料，到分析、寫作、投稿與口試。
38 Claude Skills for research in business, finance and the social sciences, from choosing a topic to submission and defense.

**[繁體中文](#繁體中文) · [English](#english) · [更新紀錄 Changelog](docs/CHANGELOG.md)**（最新 Latest：v0.18.0，2026-12-25）

<p align="left">
  <img alt="skills" src="https://img.shields.io/badge/skills-38-blue">
  <img alt="license" src="https://img.shields.io/badge/license-mixed%20(see%20NOTICE)-green">
  <img alt="use" src="https://img.shields.io/badge/use-non--commercial%20academic-orange">
  <img alt="platform" src="https://img.shields.io/badge/platform-claude.ai%20%7C%20Claude%20Code-lightgrey">
</p>

---

## 繁體中文

### 30 秒看懂

- **這是什麼**：一組裝在 Claude 上的「技能」。裝好之後照平常的方式說話，Claude 判斷任務相符就會載入對應的技能，照裡面的研究步驟與檢查清單做事，不必每次重打一長串提示詞。
- **適合誰**：寫論文的碩、博士生與研究人員。量化、質化、實驗、混合方法都有對應的技能。內容以台灣的學術慣例為主（繁體中文、APA 7、口試與審查回覆），多數技能在其他地方也能用。
- **怎麼裝**：到 [`dist/`](dist/) 下載一支技能的 `.zip`，在 claude.ai 上傳。一次裝一支，先裝一支試試看就好。步驟見[安裝](#安裝)。
- **先試哪一支**：
  - 手上有論文初稿：裝 [`thesis-consistency-audit`](dist/thesis-consistency-audit.zip)，附上 .docx，說「投稿前幫我抓前後矛盾的地方」。
  - 還沒決定題目或方法：裝 [`research-method-selector`](dist/research-method-selector.zip)，說「我不知道要研究什麼」。

<p align="center">
  <img alt="示範動畫：把 PDF 整理成文獻比較矩陣、檢查因果識別、投稿前稽核" src="docs/assets/demo.gif" width="720">
</p>

### 這個包在意什麼

- **數字要指得回出處，查不到就說查不到。** 技能會要求 Claude 標明來源、把沒把握的地方標出來，不拿看起來合理的內容補空白。
- **先談研究設計，再談跑哪個模型。** 分析類技能會先問識別假設成不成立，再產出 R、SPSS 或 Stata 語法。
- **能用程式做的就交給程式。** 部分技能附 Python 腳本，例如查 DOI 建文獻矩陣、核對 Word 檔裡的表格數字、畫研究架構圖。
- **不綁付費資料庫。** TEJ 是內建範例，另有台灣公開揭露資料與 World Bank、Eurostat、ILOSTAT、IMF、UN Data 的使用說明。你也可以[加入自己常用的資料庫](docs/ADD_A_DATABASE.md)。

這些技能幫你檢查與整理，不能保證結果正確。送出前請自己核對，學術判斷與責任在你。

### 最新更新（v0.18.0，2026-12）

這版沒有新增技能（一樣 38 支），是把既有技能補強：

- **文獻矩陣**：修好 `literature-matrix-builder` 的兩個問題，**建議先更新再使用**。`add --force` 以前會清掉自填欄位，現在會保留；同作者同年的第二篇以前加不進去，用 `--force` 會蓋掉第一篇，現在兩篇並存。另外，寫進論文的數字可以記頁碼與表格位置；標好樣本群組後，獨立樣本數會和篇數分開算；撤稿查核擴為四種通知。
- **樣本數與系統性回顧**：`thesis-consistency-audit` 新增樣本數橋接表，把 N 怎麼變少一步步交代清楚。`phd-researcher` 更正 PRISMA 2020 第 7 項的說明，並新增資料擷取表範本。
- **寫作與引用**：兩支潤飾技能新增「問題段的兩個檢查」；`research-orchestrator` 的引用查證規則加上撤稿這一項。
- **抓公開網頁資料**：`public-disclosure-scout` 新增多頁爬取的規矩，網站改版時會要求報錯停下。
- **說明文件**：安裝步驟依 Claude 目前的介面重寫，技能總覽補上先前漏列的 3 支。

每一版的完整內容見 [`docs/CHANGELOG.md`](docs/CHANGELOG.md) 與 [Releases](../../releases)。

### 技能總覽

| 研究階段 | 技能 | 做什麼 | 可以這樣說 | 授權 |
|---|---|---|---|---|
| **① 選題、文獻、資料** | `research-orchestrator` | 判斷你在哪個階段，建議用哪幾支、照什麼順序 | 不知道從何著手 | 原創 |
| | `research-method-selector` | 判斷題目適合量化、質化、實驗或混合方法；有新手引導 | 該用什麼方法 | 原創 |
| | `phd-researcher` | 拆解論文的研究方法、檢查研究缺口、系統性回顧與後設分析 | 文獻分析、系統性回顧 | 混合 🔒 |
| | `literature-matrix-builder` | 從 PDF 或 DOI 查書目與撤稿狀態，建 Excel 文獻比較表 | 文獻矩陣、整理文獻 | 原創 |
| | `bilingual-paper-reader` | 單篇英文論文中英對照精讀，五色標記重點，可離線閱讀 | 精讀論文、中英對照 | 原創 |
| | `tej-data-scout` | 判斷資料庫有沒有你要的變數，建議研究設計（以 TEJ 為例） | 這題做不做得起來 | 原創 |
| | `public-disclosure-scout` | 找公開資訊觀測站的重大訊息、年報、裁罰等免費資料 | 公開資訊觀測站、事件源 | 原創 |
| | `global-opendata-scout` | 找跨國公開統計，附撈取腳本與可比性提醒 | 跨國比較、World Bank | 原創 |
| | `multi-source-data-integrator` | 合併多個資料來源，交代合併時少了哪些樣本 | 多源結合、統編對接 | 原創 |
| | `tej-variable-mapper` | 把 Compustat、CRSP 的變數定義對應到 TEJ 欄位 | TEJ 欄位、變數對應 | 原創 |
| | `tej-data-wrangler` | 清理 TEJ 下載的 Excel 或 CSV，分析遺漏值 | 資料清理、遺漏值 | 原創 |
| **② 研究設計、分析、圖表** | `survey-research-architect` | 問卷研究：題項設計、樣本數規劃、發放回收、共同方法變異 | 問卷設計、樣本數 | 原創 |
| | `interview-method-designer` | 深度訪談：訪談大綱、抽樣與飽和、知情同意 | 訪談大綱、訪幾個人 | 原創 |
| | `experiment-design-architect` | 實驗：組間或組內、對抗平衡、情境實驗、操弄檢核 | 實驗設計、vignette | 原創 |
| | `r-spss-syntax-architect` | 把假說寫成 R、SPSS 或 Stata 語法，含 SEM 與 PLS | R 語法、PLS-SEM | 原創 |
| | `causal-inference-architect` | 因果識別：交錯 DiD、IV、RDD、合成控制、事件研究 | DiD、內生性 | 原創 |
| | `text-analytics-architect` | 把文字變成研究變數：主題模型、語調、LLM 標註的信效度 | 文字探勘、LDA | 原創 |
| | `spatial-data-architect` | 有地址或經緯度的資料：座標檢查、網格聚合、空間自相關 | 地理編碼、空間分析 | 原創 |
| | `ob-hrm-scale-adaptor` | 量表的跨文化改編與測量恆等性檢定 | 量表改編、lavaan | 原創 |
| | `qualitative-thematic-coder` | 用 Braun 與 Clarke 的主題分析法編碼訪談逐字稿 | 主題分析、逐字稿 | 原創 |
| | `management-figure` | 統計圖：倒 U 型轉折點、係數森林圖、交互作用、邊際效果 | 森林圖、交互作用圖 | 📎 MIT |
| | `research-framework-figure` | 研究架構圖：中介、調節、雙控制變數框，輸出 SVG 與 PPTX | 研究架構圖 | 原創 |
| **③ 寫作、潤飾、投稿** | `academic-journal-polisher` | 中文論文潤飾，去除 AI 慣用語 | 中文潤飾、去 AI 腔 | 原創 |
| | `q1-journal-polisher` | 英文論文潤飾與 APA 7 | 英文潤飾、投稿前 | 原創 |
| | `nstc-grant-writer` | 國科會計畫申請書，附審查人視角的自評 | 國科會計畫書 | 原創 |
| | `journal-submission-scout` | 找適合投稿的期刊，篩查掠奪性期刊 | 投哪一本期刊 | 原創 |
| | `response-letter-craftsman` | 投稿修訂時逐點回覆審查意見 | 審查回覆、R&R | 原創 |
| **④ 投稿前檢查** | `thesis-consistency-audit` | 核對假設與迴歸表、樣本數、內文與表格數字、引用 | 論文對帳、投稿前檢查 | 🔒 CC BY-NC-SA |
| | `citation-verifier` | 核對內文引用與參考文獻清單，標出可疑的文獻供你查證 | 引用查核、孤兒引用 | 原創 |
| | `q1-journal-reviewer` | 用匿名審查委員的角度審你的稿子 | 模擬審稿 | 原創 |
| | `reproducibility-architect` | 整理複製包：環境鎖定、授權資料、資料與程式碼聲明 | 複製包、可重現 | 原創 |
| **⑤ 口試、簡報** | `academic-pptx` | 學術簡報的內容與結構 | 口試簡報 | 📎 MIT |
| | `academic-slides` | Beamer 風格的單檔 HTML 簡報 | HTML 簡報 | 📎 MIT |
| | `academic-deck-animator` | 替簡報加動畫，HTML 或原生 PPTX | 簡報動畫 | 原創 |
| | `academic-poster` | 研討會海報，A0 或 A1 | 研討會海報 | 原創 |
| | `defense-qa-coach` | 預測口試提問，模擬答辯 | 模擬口試 | 原創 |
| **⑥ 博士修業（範本）** | `phd-milestone-tracker` | 追蹤修業期限，規則是範例，請換成你系所的 | 修業里程碑 | 原創 |
| | `qual-exam-coach` | 準備學科資格考，可依你的考科調整 | 資格考 | 原創 |

「原創」採根目錄的 [`LICENSE`](LICENSE)；`📎` 改作或收錄他人的開源作品；`🔒` 含非商業條款。詳見 [NOTICE.md](NOTICE.md)。

### 安裝

**claude.ai**

1. 到 [`dist/`](dist/) 點你要的 `.zip`，在檔案頁面按下載。不要用首頁的 **Code > Download ZIP**，那是整個專案（38 支），無法當成一支技能上傳。
2. 在 **Settings > Capabilities** 開啟 **Code execution and file creation**（新版介面叫 **Create and edit files**）。
3. 點側邊欄的 **Plugins**，選 **Add > Upload plugin**，上傳剛下載的 `.zip`。側邊欄若還是 **Customize**，走 **Customize > Skills**，按 **+**，選 **Create skill > Upload a skill**。

**Claude Code**

把 `skills/` 底下你要的資料夾複製到 `~/.claude/skills/`：

```bash
git clone https://github.com/Nero1688/claude-academic-skills.git
mkdir -p ~/.claude/skills
cp -r claude-academic-skills/skills/thesis-consistency-audit ~/.claude/skills/
```

套件需求、連線設定與疑難排解見 [`docs/INSTALL.md`](docs/INSTALL.md)。Codex 等其他工具見 [`docs/USE_WITH_OTHER_AGENTS.md`](docs/USE_WITH_OTHER_AGENTS.md)。

### 使用範例

以下是示意，實際回覆會依你的資料而不同。

**這題做不做得起來**
> **你**：我想做「董事會性別多元化對創新產出（專利數）的影響」，TEJ 做得起來嗎？
>
> **Claude**（`tej-data-scout`）：拆出需要的變數，列出哪些 TEJ 有、哪些要找外部來源（專利數建議查智慧財產局），指出這是公司與年度的追蹤資料，並說明專利數是計數資料，該考慮哪些模型。

**投稿前抓矛盾**
> **你**：這是我的論文（.docx），投稿前幫我抓內部矛盾。
>
> **Claude**（`thesis-consistency-audit`）：核對假設與迴歸表、樣本數、內文與表格數字、引用，逐項列出對不上的地方、位置與改法。

**模擬審稿**
> **你**：用審查委員的角度，嚴格一點審這篇的緒論與假說。
>
> **Claude**（`q1-journal-reviewer`）：指出理論貢獻、假說推導與識別策略的問題，並列出修改要求。

### 使用前要知道

1. **付費資料庫請自己下載。** 請用你或你學校的合法帳號取得資料。技能只教你去哪裡找、怎麼判斷與分析，不代抓付費資料，也不散布資料庫的專屬目錄。
2. **系所規則要換成自己的。** `phd-milestone-tracker` 與 `qual-exam-coach` 裡的規則是範例，請以你系所的公告為準。
3. **查文獻是否真的存在，需要連網的工具。** `citation-verifier` 不連網，只標出可疑的地方。連網查證可以搭配 [`PHY041/claude-skill-citation-checker`](https://github.com/PHY041/claude-skill-citation-checker)，它比對 CrossRef、Semantic Scholar 與 OpenAlex，本專案沒有收錄，請到原專案取用。
4. 本專案與 Anthropic 沒有官方關聯。

### 授權與致謝

本專案是合輯，每個技能資料夾各自標示授權，完整對照見 [NOTICE.md](NOTICE.md)。標 🔒 的技能只能用於非商業用途。

- **Zara Zhang**：`academic-slides`（MIT）
- **Yuan Yizhe（Yuan1z0825）**：`nature-skills`，`management-figure` 的繪圖基礎（MIT）
- **Gabberflast**：`academic-pptx-skill`，`academic-pptx` 的基礎（MIT）
- **Cheng-I Wu（Imbad0202）**：`academic-research-skills`，`phd-researcher` 的系統性回顧與後設分析模組（CC BY-NC 4.0）
- **qqfly1to19**：`awesome_proofreading_auto`，`thesis-consistency-audit` 的稽核框架（CC BY-NC-SA 4.0）
- `academic-pptx` 的內容準則參考 Barbara Minto《Pyramid Principle》與 Naegle (2021, *PLOS Comput Biol*)

其他借鑑的構想逐項列在 NOTICE.md。若你是上述作者，對收錄或標示有意見，請開 issue，我會配合調整。

### 參與

歡迎回報問題與送 PR，特別是新增資料庫說明。請先讀 [`CONTRIBUTING.md`](CONTRIBUTING.md)。如果哪支技能幫你省了時間，歡迎按顆星，讓其他研究者也找得到。

---

## English

### In 30 seconds

- **What it is:** a set of skills you add to Claude. Once a skill is installed, talk to Claude as usual. When your task matches, Claude loads the skill and follows its research steps and checklists, so you don't have to retype long prompts.
- **Who it's for:** master's and PhD students and researchers writing papers. Quantitative, qualitative, experimental and mixed methods are all covered. The material follows Taiwanese academic conventions (Traditional Chinese, APA 7, oral defenses, reviewer responses), and most skills work elsewhere too. The skill files are written mainly in Traditional Chinese.
- **How to install:** download one skill's `.zip` from [`dist/`](dist/) and upload it to claude.ai. You install one skill at a time, so start with one. See [Install](#install).
- **What to try first:**
  - If you have a draft: install [`thesis-consistency-audit`](dist/thesis-consistency-audit.zip), attach your .docx and say "find internal contradictions before I submit."
  - If you haven't settled on a topic or method: install [`research-method-selector`](dist/research-method-selector.zip) and say "I don't know what to study."

### What this bundle cares about

- **Numbers trace back to a source, and "not found" is an acceptable answer.** Skills ask Claude to cite sources and flag what it is unsure of, not to fill gaps with something plausible.
- **Research design before model choice.** Analysis skills ask whether the identifying assumptions hold, then produce R, SPSS or Stata syntax.
- **Scripts do what scripts can do.** Some skills include Python scripts, for example to look up DOIs and build a literature matrix, check table numbers in a Word file, or draw a research framework.
- **Not tied to a paid database.** TEJ is the built-in example. There is also guidance for Taiwanese public disclosures and for World Bank, Eurostat, ILOSTAT, IMF and UN Data. You can [add the database you use](docs/ADD_A_DATABASE.md).

These skills help you check and organize. They cannot guarantee correct results. Check the output before you submit: the academic judgment and responsibility are yours.

### What's new (v0.18.0, December 2026)

No new skills (still 38). Existing skills were improved:

- **Literature matrix:** two problems in `literature-matrix-builder` are fixed. **Please update before using it.** `add --force` used to wipe the columns you had filled in; it now keeps them. A second paper by the same author in the same year used to be refused, and `--force` replaced the first one; both are now kept. In addition, numbers you plan to cite can carry a page and table location, independent samples are counted separately from papers once you label the sample groups, and retraction checks now cover four notice types.
- **Sample sizes and systematic reviews:** `thesis-consistency-audit` adds a sample bridge table that accounts for each step from the raw export to the regression N. `phd-researcher` corrects its PRISMA 2020 item 7 guidance and adds a data-extraction template.
- **Writing and citations:** both polishing skills add two checks on how the research problem is framed. The citation-checking rules in `research-orchestrator` now include retractions.
- **Collecting public web data:** `public-disclosure-scout` adds rules for multi-page crawling, and for stopping with an error when a site's layout changes.
- **Documentation:** the install steps were rewritten for Claude's current interface, and the overview now lists 3 skills it had left out.

Full details are in [`docs/CHANGELOG.md`](docs/CHANGELOG.md) and [Releases](../../releases).

### Skills overview

| Stage | Skill | What it does | Try saying | License |
|---|---|---|---|---|
| **① Topic, literature, data** | `research-orchestrator` | Works out which stage you are in and suggests which skills to use, in what order | where do I start | Original |
| | `research-method-selector` | Judges whether a topic suits quantitative, qualitative, experimental or mixed methods; includes a beginner mode | which method should I use | Original |
| | `phd-researcher` | Breaks down a paper's methods, checks research gaps, supports systematic reviews and meta-analysis | systematic review | Mixed 🔒 |
| | `literature-matrix-builder` | Looks up references and retraction status from PDFs or DOIs and builds an Excel comparison table | literature matrix | Original |
| | `bilingual-paper-reader` | Side-by-side English and Chinese reading of one paper, with five-colour highlights and an offline reader | read this paper closely | Original |
| | `tej-data-scout` | Checks whether a database has your variables and suggests a research design (TEJ as the example) | is this topic feasible | Original |
| | `public-disclosure-scout` | Finds free Taiwanese disclosures: material announcements, annual reports, sanctions | MOPS, event source | Original |
| | `global-opendata-scout` | Finds cross-country public statistics, with fetch scripts and comparability warnings | cross-country, World Bank | Original |
| | `multi-source-data-integrator` | Merges several data sources and accounts for observations lost in the merge | merge data sources | Original |
| | `tej-variable-mapper` | Maps Compustat and CRSP variable definitions to TEJ fields | TEJ field for this variable | Original |
| | `tej-data-wrangler` | Cleans Excel or CSV files downloaded from TEJ and analyses missing values | clean this data | Original |
| **② Design, analysis, figures** | `survey-research-architect` | Survey research: items, sample-size planning, fielding, common method variance | questionnaire design | Original |
| | `interview-method-designer` | In-depth interviews: protocol, sampling and saturation, informed consent | interview guide | Original |
| | `experiment-design-architect` | Experiments: between or within subjects, counterbalancing, vignettes, manipulation checks | experimental design | Original |
| | `r-spss-syntax-architect` | Turns hypotheses into R, SPSS or Stata syntax, including SEM and PLS | write the R code | Original |
| | `causal-inference-architect` | Causal identification: staggered DiD, IV, RDD, synthetic control, event studies | DiD, endogeneity | Original |
| | `text-analytics-architect` | Turns text into variables: topic models, tone, reliability and validity of LLM annotation | text mining, LDA | Original |
| | `spatial-data-architect` | Data with addresses or coordinates: coordinate checks, grid aggregation, spatial autocorrelation | geocoding, spatial analysis | Original |
| | `ob-hrm-scale-adaptor` | Cross-cultural scale adaptation and measurement-invariance tests | adapt this scale | Original |
| | `qualitative-thematic-coder` | Codes interview transcripts with Braun and Clarke's thematic analysis | thematic analysis | Original |
| | `management-figure` | Statistical figures: inverted-U turning points, coefficient forest plots, interactions, marginal effects | forest plot | 📎 MIT |
| | `research-framework-figure` | Research framework diagrams: mediation, moderation, dual control boxes, as SVG and PPTX | draw my research model | Original |
| **③ Writing, polishing, submission** | `academic-journal-polisher` | Polishes Chinese academic writing and removes AI-style phrasing | polish my Chinese paper | Original |
| | `q1-journal-polisher` | Polishes English papers and checks APA 7 | polish my English paper | Original |
| | `nstc-grant-writer` | Taiwan NSTC grant proposals, with a self-review from the reviewer's side | NSTC proposal | Original |
| | `journal-submission-scout` | Finds journals that fit your paper and screens for predatory ones | where should I submit | Original |
| | `response-letter-craftsman` | Point-by-point replies to reviewers for a revision | response letter, R&R | Original |
| **④ Pre-submission checks** | `thesis-consistency-audit` | Checks hypotheses against regression tables, sample sizes, text against table numbers, and citations | consistency audit | 🔒 CC BY-NC-SA |
| | `citation-verifier` | Matches in-text citations to the reference list and flags suspicious references for you to verify | check my citations | Original |
| | `q1-journal-reviewer` | Reviews your manuscript from an anonymous reviewer's point of view | mock review | Original |
| | `reproducibility-architect` | Prepares a replication package: environment locking, licensed data, data and code statements | replication package | Original |
| **⑤ Defense, slides** | `academic-pptx` | Content and structure of academic slides | conference talk slides | 📎 MIT |
| | `academic-slides` | Beamer-style slides in a single HTML file | HTML slides | 📎 MIT |
| | `academic-deck-animator` | Adds animation to slides, in HTML or native PPTX | animate my slides | Original |
| | `academic-poster` | Conference posters, A0 or A1 | conference poster | Original |
| | `defense-qa-coach` | Predicts defense questions and runs mock sessions | mock defense | Original |
| **⑥ PhD milestones (templates)** | `phd-milestone-tracker` | Tracks program deadlines; the rules are examples, so replace them with your program's | PhD milestones | Original |
| | `qual-exam-coach` | Qualifying-exam preparation, adjustable to your subjects | qualifying exam | Original |

*Original* follows the root [`LICENSE`](LICENSE); `📎` adapts or includes someone else's open-source work; `🔒` includes a non-commercial clause. See [NOTICE.md](NOTICE.md).

### Install

**claude.ai**

1. In [`dist/`](dist/), click the `.zip` you want and download it from the file page. Don't use **Code > Download ZIP** on the front page: that is the whole project (38 skills) and can't be uploaded as one skill.
2. In **Settings > Capabilities**, turn on **Code execution and file creation** (called **Create and edit files** in the newer layout).
3. Click **Plugins** in the sidebar, choose **Add > Upload plugin**, and upload the `.zip`. If your sidebar still shows **Customize**, go to **Customize > Skills**, click **+**, then **Create skill > Upload a skill**.

**Claude Code**

Copy the folders you want from `skills/` to `~/.claude/skills/`:

```bash
git clone https://github.com/Nero1688/claude-academic-skills.git
mkdir -p ~/.claude/skills
cp -r claude-academic-skills/skills/thesis-consistency-audit ~/.claude/skills/
```

For packages, network settings and troubleshooting, see [`docs/INSTALL.md`](docs/INSTALL.md). For Codex and other tools, see [`docs/USE_WITH_OTHER_AGENTS.md`](docs/USE_WITH_OTHER_AGENTS.md).

### Examples

These are illustrations. Actual replies depend on your material.

**Is this topic feasible?**
> **You:** I want to study how board gender diversity affects innovation output (patent counts). Can TEJ support this?
>
> **Claude** (`tej-data-scout`): lists the variables you need, which ones TEJ has and which need an outside source (Taiwan's patent office for patent counts), notes that this is a firm-year panel, and explains which models to consider for count data.

**Find contradictions before submission**
> **You:** Here is my paper (.docx). Find internal contradictions before I submit.
>
> **Claude** (`thesis-consistency-audit`): checks hypotheses against regression tables, sample sizes, text against table numbers, and citations, then lists each mismatch with its location and a suggested fix.

**Mock review**
> **You:** Review this introduction and the hypotheses as a strict reviewer.
>
> **Claude** (`q1-journal-reviewer`): points out problems in the theoretical contribution, the hypothesis development and the identification strategy, and lists the revisions it would ask for.

### Before you use it

1. **Download paid data yourself.** Use your own or your institution's legitimate account. Skills explain where to look and how to judge and analyse the data. They don't fetch paid data for you or redistribute a database's proprietary catalog.
2. **Replace the program rules with your own.** The rules in `phd-milestone-tracker` and `qual-exam-coach` are examples. Follow your department's official rules.
3. **Checking that a reference really exists needs an online tool.** `citation-verifier` works offline and only flags suspicious references. For online checks you can pair it with [`PHY041/claude-skill-citation-checker`](https://github.com/PHY041/claude-skill-citation-checker), which compares references with CrossRef, Semantic Scholar and OpenAlex. It is not included here, so please get it from the original project.
4. This project is not affiliated with Anthropic.

### License and credits

This is a collection, and each skill folder states its own license. The full map is in [NOTICE.md](NOTICE.md). Skills marked 🔒 are for non-commercial use only.

- **Zara Zhang**: `academic-slides` (MIT)
- **Yuan Yizhe (Yuan1z0825)**: `nature-skills`, the plotting base of `management-figure` (MIT)
- **Gabberflast**: `academic-pptx-skill`, the base of `academic-pptx` (MIT)
- **Cheng-I Wu (Imbad0202)**: `academic-research-skills`, the systematic-review and meta-analysis module of `phd-researcher` (CC BY-NC 4.0)
- **qqfly1to19**: `awesome_proofreading_auto`, the audit framework behind `thesis-consistency-audit` (CC BY-NC-SA 4.0)
- The content guidelines in `academic-pptx` draw on Barbara Minto's *Pyramid Principle* and Naegle (2021, *PLOS Comput Biol*)

Other borrowed ideas are listed item by item in NOTICE.md. If you are one of these authors and have a concern about inclusion or attribution, please open an issue and I will adjust it.

### Contributing

Issues and pull requests are welcome, especially new database guides. Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) first. If a skill saved you time, a star helps other researchers find it.
