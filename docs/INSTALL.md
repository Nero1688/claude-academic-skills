# 安裝說明 / Installation

最後核對：2026-12-25，依 [Claude 官方說明](https://support.claude.com/en/articles/12512180-using-skills-in-claude)與 [Claude Code 文件](https://code.claude.com/docs/en/skills)。介面名稱可能再改，以官方文件為準。

*Last checked on 2026-12-25 against the official Claude help page and Claude Code docs linked above. The English steps are in the [README](../README.md#install).*

## A. claude.ai（網頁、桌面版）

1. 到 [`dist/`](../dist/) 點你要的技能 `.zip`，在檔案頁面按下載。
   不要用首頁的 **Code > Download ZIP**：那是整個專案（38 支），無法當成一支技能上傳。
2. 開啟程式執行：
   - 個人方案：**Settings > Capabilities**，開啟 **Code execution and file creation**（新版介面叫 **Create and edit files**）。
   - Team、Enterprise：由管理者在 **Organization settings > Plugins & skills > Policy** 開啟。
3. 點側邊欄的 **Plugins**，選 **Add > Upload plugin**，上傳 `.zip`。
   側邊欄若還是 **Customize**，走 **Customize > Skills**，按 **+**，選 **Create skill > Upload a skill**。
4. 確認技能出現在清單上。要裝多支就重複上傳。

### 會連網的技能

`literature-matrix-builder`、`journal-submission-scout`、`global-opendata-scout`、`public-disclosure-scout` 的腳本要連到 CrossRef、OpenAlex、World Bank 等網站。claude.ai 預設只放行安裝套件用的網站，這些腳本可能連不出去。可以到 **Settings > Capabilities** 調整 **Allow network egress**（Team 方案由管理者設定），或改在自己電腦上用 Claude Code。放寬連線會增加資料外流的風險，開啟前請先看官方說明。

## B. Claude Code

技能放在 `~/.claude/skills/`，一支技能一個資料夾：

```bash
git clone https://github.com/Nero1688/claude-academic-skills.git
mkdir -p ~/.claude/skills
# 複製你要的技能，可以多支
cp -r claude-academic-skills/skills/thesis-consistency-audit ~/.claude/skills/
cp -r claude-academic-skills/skills/research-method-selector ~/.claude/skills/
```

不用重開，直接描述任務就會載入，也可以打 `/thesis-consistency-audit` 指定。沒出現時執行 `/reload-skills`。

有些技能的說明會提到呼叫時加 `anthropic-skills:` 前綴。照上面的方式複製安裝時不用加。

附腳本的技能需要 Python。用得到時再裝套件，常用的是：

```bash
pip install requests openpyxl pypdf python-docx python-pptx matplotlib
```

## 裝好之後先試一句

| 你手上有什麼 | 可以這樣說 | 會用到的技能 |
|---|---|---|
| 論文初稿（.docx） | 投稿前幫我抓前後矛盾的地方 | `thesis-consistency-audit` |
| 還沒有題目 | 我不知道要研究什麼 | `research-method-selector` |
| 迴歸結果 | 把這個交互作用畫成圖 | `management-figure` |

## 疑難排解

- **技能沒有載入**：直接點名，例如「用 thesis-consistency-audit 檢查這份初稿」。
- **上傳失敗**：確認上傳的是 `dist/` 裡的單支 `.zip`，不是整個專案。
- **腳本執行失敗**：確認已開啟程式執行，套件也裝了。
- **腳本連不到網站**：見上面「會連網的技能」。
- **TEJ 相關技能**：要自備 TEJ 訂閱資料，本專案不含 TEJ 的資料檔。
