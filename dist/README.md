# dist/ 個別安裝包

這裡是每支技能各自打包好的 `.zip`，下載後可以直接上傳到 claude.ai。內容與 `skills/` 相同。

*One ready-to-upload `.zip` per skill. English install steps are in the [README](../README.md#install).*

## 安裝

1. 點你要的 `.zip`（例如 `thesis-consistency-audit.zip`），在檔案頁面按下載。
2. 在 claude.ai 上傳：側邊欄 **Plugins > Add > Upload plugin**。側邊欄若還是 **Customize**，走 **Customize > Skills > + > Create skill > Upload a skill**。
3. 要幾支就重複幾次。建議先裝眼前用得到的一兩支。

程式執行的開關、Claude Code 的裝法與疑難排解，見 [`docs/INSTALL.md`](../docs/INSTALL.md)。

## 為什麼不能直接上傳整個專案的 ZIP

GitHub 首頁的 **Code > Download ZIP** 會下載整個專案，裡面有 38 支技能。上傳單支技能時，壓縮檔裡要是那支技能的資料夾，資料夾名稱要和技能名稱相同。這裡的 `.zip` 都已經照這個格式打包，下載後不用解壓縮。
