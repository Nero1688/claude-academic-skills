# 來源標示 (Attribution)

## 借用的程式碼

**無。** `scripts/reader.html` 與 `scripts/pdf_to_paper.py` 均為自行撰寫，
未複製任何外部專案的程式碼，也未內嵌任何第三方 JavaScript 函式庫。

### 關於 Rangy 與 mark.js（原本預計借用，實際未採用）

建置前盤點時，曾規劃採用：
- **Rangy**（Tim Down，MIT）的 Highlighter Module — 其 `serialize()`／`deserialize()`
  可將頁面高亮序列化保存，是「標記可持久化」的成熟方案。
- **mark.js**（MIT）— 文字高亮 API。

**實作時判斷不需要，因此未使用。** 理由：Rangy 的價值在於處理**任意、不受控的 DOM**
（例如瀏覽器擴充套件要標記別人的網頁）。本閱讀器的段落 DOM 完全由自己的 `render()`
產生、結構受控，因此高亮序列化只需記錄「段落索引 + 欄位 + 純文字字元起訖位移」
（`{i, side, s, e, cat}`），用瀏覽器原生 Selection / Range API 加一個
TreeWalker 計算位移即可完成，約 20 行程式碼。

引入 1,000+ 行的外部函式庫來解一個 20 行的問題，只會增加相依與供應鏈風險。
**因此本技能維持零第三方相依、完全離線可用。**

謹此說明：雖未採用，Rangy 對「DOM 高亮序列化」這個問題的解法
（以文字節點位移而非 DOM 路徑作為錨點）確實啟發了本實作的方向。
若日後需要支援任意 DOM 的標記，Rangy 仍是首選方案。

## 構想借鑑（未複製程式碼）

- 圖說辨識與版面分段的構想借鑑 [aaaddress1/vibe-reading](https://github.com/aaaddress1/vibe-reading)
  （MIT，https://github.com/aaaddress1/vibe-reading，2026-10-22）。**未複製其程式碼**，
  只採用圖說正規式的樣式（段落開頭為 Fig.／Figure／Table 等加編號與標點）。
  逐頁記錄頁碼、跨頁段落接回、頁首頁尾剔除與圖說的斷句規則，均為本技能自行以純文字規則實作，
  不使用任何版面分析模型。

## 相依套件

| 元件 | 授權 | 用途 |
|---|---|---|
| `reader.html` | — | **零依賴**，純原生 HTML/CSS/JS，離線可用 |
| `pypdf` | BSD-3-Clause | `pdf_to_paper.py` 抽取 PDF 文字，以 pip 正常安裝使用，未修改原始碼 |

## 測試素材

開發期間曾下載 arXiv 上的開放取用論文（arXiv:1706.03762）作為 PDF 抽取的測試素材。
該檔案僅用於本機測試，**未隨技能散布**，亦未複製其內容至任何交付物。

本技能供學術研究使用。
