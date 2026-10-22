# 來源標示 (Attribution)

本技能的「階段四:系統性文獻回顧與後設分析」模組,其 `references/` 與 `templates/`
下的方法論檔案改作自下列開源專案:

Based on Academic Research Skills by Cheng-I Wu
https://github.com/Imbad0202/academic-research-skills
授權:CC BY-NC 4.0 (姓名標示-非商業性)
https://creativecommons.org/licenses/by-nc/4.0/

改作說明:
- 自原 `deep-research` skill 抽取系統性回顧 / 偏誤風險 / 後設分析相關之
  agents、references、templates。
- 已移除原檔針對 Claude Code 多代理流水線的編排語句(phase 邊界、hooks、
  交還控制權、版本旗標等),僅保留方法論內容,以適配 claude.ai 單一脈絡執行。
- meta_analysis_agent.md → references/meta_analysis.md
- risk_of_bias_agent.md → references/risk_of_bias.md
- 其餘 references / templates 為原樣複製。

本模組併入 phd-researcher 技能,僅供個人學術研究(非商業)使用,符合
CC BY-NC 4.0 之非商業性條件。技能原有的階段一至階段三為使用者自有內容,
不受本標示涵蓋。

## 補充概念來源(2026-10-22 新增)

- **WenyuChiou/ai-research-skills**
  借鑑 WenyuChiou/ai-research-skills(MIT,https://github.com/WenyuChiou/ai-research-skills,2026-10-22)
  的「三關卷宗」概念(開放、貢獻、可行三關各自裁定、硬性失敗不得抵銷、未評估視為未解決),
  據此新增 `references/gap-gates.md` 並在階段三加一行指向;第四關「資料可得」為本技能自行增設。
  未複製其程式碼或文字。
