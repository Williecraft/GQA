# 教務處表單查詢 MCP Tools

提供教務處相關表單文件的查詢功能，包含完整的下載連結。

## 功能特色

- 支援關鍵字搜尋
- 支援單位篩選
- **自動回傳所有檔案格式的下載連結**（DOCX、ODT、PDF、DOC 等）
- 包含檔案大小資訊
- 165 個教務處表單（7 個單位）

## 可用工具

### 1. `oaa_search_forms` - 搜尋表單
使用關鍵字搜尋教務處表單，系統會在標題和說明中搜尋。

```python
# 範例
oaa_search_forms("論文考試", "註冊組")
oaa_search_forms("遠距教學", "課務組")
oaa_search_forms("自主學習", "通識中心")
```

**回傳內容包含：**
- 表單標題
- 單位名稱
- 說明文字
- **所有可用格式的下載連結**（含 URL 和檔案大小）

### 2. `oaa_list_forms` - 列出表單
列出特定單位或所有表單。

```python
# 範例
oaa_list_forms("註冊組")
oaa_list_forms("課務組", limit=10)
oaa_list_forms()  # 列出所有表單
```

### 3. `oaa_get_form_by_title` - 精確查找
根據完整或部分標題查找特定表單。

```python
# 範例
oaa_get_form_by_title("F2-55博士論文考試結果通知書")
oaa_get_form_by_title("遠距教學")
```

### 4. `oaa_forms_stats` - 統計資訊
顯示各單位表單數量統計。

## 涵蓋單位

- **教務長室**：教務會議、綜合業務
- **註冊組**：學籍、成績、休學、退學、雙主修、輔系、畢業、論文考試
- **課務組**：選課、開課、課程大綱、遠距教學、教室借用
- **招生組**：各類招生考試
- **教發中心**：教學助理、教學計畫、磨課師
- **通識中心**：通識課程、自主學習、實作專題
- **雙語中心**：EMI、雙語教學

## 常見使用情境

### 學生使用
- 找休學/復學表單：`oaa_search_forms("休學", "註冊組")`
- 找論文考試表單：`oaa_search_forms("論文考試", "註冊組")`
- 找自主學習表單：`oaa_search_forms("自主學習", "通識中心")`

### 教師使用
- 找開課表單：`oaa_search_forms("開課", "課務組")`
- 找遠距教學表單：`oaa_search_forms("遠距教學", "課務組")`
- 找教學計畫表單：`oaa_search_forms("教學計畫", "教發中心")`

## 下載連結格式

每個表單都會回傳所有可用格式的下載連結：

```
📎 下載連結（2 個檔案）：
  • DOCX (20.1 KB)
    https://oaa.nchu.edu.tw/_run.php?work=down&file=xxx.docx&name=xxx.docx
  • ODT (13.6 KB)
    https://oaa.nchu.edu.tw/_run.php?work=down&file=xxx.odt&name=xxx.odt
```

## 資料來源

- 來源：https://oaa.nchu.edu.tw/zh-tw/form
- 更新頻率：每日早上 8:30 自動更新
- 資料位置：`data/forms/oaa_forms.json`

## 使用方式

### 作為 MCP Server 運行

```bash
uv run mcp run form_tools/oaa_forms_api.py
```

### 直接執行

```bash
uv run python form_tools/oaa_forms_api.py
```

## 技術細節

- 使用 FastMCP 框架
- 支援 stdio transport
- JSON 資料格式
- 自動載入最新資料

---

# 表單自動填寫工具 (form_filling_api.py)

提供 PDF 表單自動填寫功能，Agent 可引導用戶逐步完成表單填寫並產生已填寫的 PDF 檔案。

## 功能特色

- **表單搜尋**：根據關鍵字搜尋可用表單模板
- **欄位分析**：取得表單所需填寫的所有欄位資訊
- **資料驗證**：驗證用戶提供的資料是否完整
- **自動填寫**：將資料填入 PDF 表單對應位置
- **互動式填寫**：引導用戶逐步完成表單填寫

## 可用工具

### `form_search_templates(query)` - 搜尋表單模板
根據關鍵字搜尋可用表單模板。

```python
# 範例
form_search_templates("校學士")
form_search_templates("學位申請")
```

### `form_list_all_templates()` - 列出所有模板
列出所有可用表單模板。

### `form_get_template_details(form_id)` - 取得表單詳情
取得表單詳細資訊，包含表單說明、負責單位、聯絡資訊等。

```python
# 範例
form_get_template_details("nchu_uib_application")
```

### `form_get_required_fields(form_id, page_number)` - 取得欄位需求
取得表單所有需要填寫的欄位。

```python
# 範例：取得所有頁面的欄位
form_get_required_fields("nchu_uib_application")

# 範例：只取得第一頁的欄位
form_get_required_fields("nchu_uib_application", 1)
```

### `form_get_fill_instructions(form_id)` - 取得填寫指南
取得詳細的欄位填寫指南，包含欄位名稱、類型、預期格式及範例。

```python
# 範例
form_get_fill_instructions("nchu_uib_application")
```

**回傳內容包含：**
- 所有欄位的 name（用於 field_data）
- 欄位類型（text/checkbox/radio/multiselect）
- 預期值格式說明
- 完整的 field_data 範例

### `form_validate_data(form_id, field_data)` - 驗證資料
驗證用戶資料是否完整。

```python
# 範例
form_validate_data("nchu_uib_application", {
    "name": "張三",
    "studentId": "A12345678"
})
```

### `form_interactive_fill(form_id, known_data)` - 互動式填寫
開始互動式表單填寫，回傳缺少的欄位問題。

```python
# 範例
form_interactive_fill("nchu_uib_application", {
    "name": "張三",
    "email": "test@nchu.edu.tw"
})
```

### `form_fill_pdf(form_id, field_data)` - 填寫並產生 PDF
填寫 PDF 表單並產生下載連結。

```python
# 範例
form_fill_pdf("nchu_uib_application", {
    "name": "張三",
    "studentId": "A12345678",
    "department": "資訊科學與工程學系",
    "grade": "三年級",
    "email": "student@email.nchu.edu.tw",
    "phone": "0912345678",
    "applicationDateYear": "114",
    "applicationDateMonth": "5",
    "applicationDateDay": "20",
    "learningMotivation": "我希望透過跨領域學習..."
})
```

### `form_get_filled_forms()` - 列出已填寫表單
列出所有已填寫的表單。

### `form_delete_filled_form(filename)` - 刪除已填寫表單
刪除已填寫的表單檔案。

## 使用流程

1. **搜尋表單**：使用 `form_search_templates` 或 `form_list_all_templates` 找到目標表單
2. **了解欄位**：使用 `form_get_fill_instructions` 取得欄位填寫指南
3. **互動收集資料**：使用 `form_interactive_fill` 開始互動式填寫
4. **驗證資料**：使用 `form_validate_data` 確認資料完整性
5. **產生表單**：使用 `form_fill_pdf` 產生已填寫的 PDF

## 使用方式

### 作為 MCP Server 運行

```bash
uv run mcp run form_tools/form_filling_api.py
```

### 直接執行

```bash
uv run python form_tools/form_filling_api.py
```

## 依賴套件

```bash
uv add pymupdf
```

## 資料目錄結構

```
data/forms/
├── form_templates.json     # 表單目錄索引
├── templates/              # 表單模板檔案
│   └── {form_name}/
│       ├── original.pdf    # PDF 原檔
│       ├── OCR_text.md     # OCR 描述
│       └── template.json   # 欄位定義
└── filled/                 # 已填寫的表單
    └── *_filled_*.pdf
```

---

# 表單模板生成器 (form_template_generator.py)

使用 PaddleOCR 和 Claude AI 從 PDF 表單自動生成填寫模板 JSON，用於 `form_filling_api.py` 的表單填寫功能。

## 功能特色

- **PDF 轉換**：將 PDF 轉換為圖片進行處理
- **OCR 表格識別**：使用 PaddleOCR (PPStructureV3) 識別表格結構與文字
- **AI 模板生成**：使用 Claude AI 分析 OCR 結果並生成欄位定義 JSON
- **視覺化驗證**：自動產生帶有欄位框的視覺化圖片
- **自動註冊**：自動將生成的模板註冊到 `form_templates.json`

## 使用方式

### 基本使用

```bash
uv run python form_tools/form_template_generator.py /path/to/form.pdf
```

### 跳過 OCR（使用現有結果）

```bash
uv run python form_tools/form_template_generator.py /path/to/form.pdf --skip-ocr
```

## 處理流程

1. **Step 1**：將 PDF 轉換為圖片（DPI=72）
2. **Step 2**：執行 PaddleOCR 表格識別
3. **Step 3**：處理 OCR 結果，提取表格座標與文字
4. **Step 4**：使用 Claude AI 生成表單欄位定義 JSON
5. **Step 5**：生成視覺化驗證圖片
6. **Step 6**：自動註冊模板到 `form_templates.json`

## 輸出結構

```
data/forms/templates/{pdf_name}/
├── original.pdf              # 原始 PDF 副本
├── template.json             # 生成的欄位定義
├── OCR_text.md              # OCR 提取的 Markdown 文字
├── pdf_imgs/                 # PDF 轉換的圖片
│   └── {pdf_name}_0.png
├── ocr_results/              # OCR 原始結果
│   └── *.json
└── output_debug_vis/         # 視覺化驗證圖片
    └── page_*_boxes.png
```

## 模板 JSON 格式

```json
[
  {
    "PageNumber": "0",
    "fields": [
      {
        "name": "fieldName",
        "label": "欄位標籤",
        "type": "text",
        "required": true,
        "question": "請輸入...",
        "options": []
      }
    ],
    "fieldPositions": [
      {
        "fieldName": {
          "x": 165,
          "y": 751,
          "width": 160,
          "height": 18,
          "special_text": "",
          "position": ""
        }
      }
    ]
  }
]
```

### 欄位位置說明

- **座標系統**：PDF 座標系（左下角為原點，x 向右為正，y 向上為正）
- **x, y**：欄位左下角座標
- **width, height**：欄位寬度與高度
- **special_text**：特殊字元處理
  - 空字串：一般文字欄位
  - `"■"`：勾選時填入實心方塊
  - `"□,■"`：未勾選顯示空心方塊，勾選顯示實心方塊
  - 其他符號：`☑`, `✓` 等
- **position**：文字起始位置（九宮格系統）
  - `""`（預設）：靠左置中 (left-center)
  - `"top-left"`, `"top-center"`, `"top-right"`：頂部對齊
  - `"center"`, `"right-center"`：中間對齊
  - `"left-bottom"`, `"bottom"`, `"right-bottom"`：底部對齊

## 環境變數

```bash
# 必要：Claude API 金鑰
export ANTHROPIC_API_KEY="your_api_key"

# 或使用 .env 檔案（放在 claude-mcp-project 目錄）
```

## 依賴套件

```bash
uv add pymupdf anthropic python-dotenv opencv-python numpy matplotlib
pip install paddleocr paddlepaddle
```

## 注意事項

1. **PaddleOCR**：需要另外使用 pip 安裝，不支援 uv
2. **Claude 模型**：預設使用 `claude-opus-4-5` 模型
3. **中文字體**：視覺化需要中文字體支援（預設路徑：`/user_data/SourceHanSansTC-Normal.otf`）
4. **Prompt 檔案**：需要 `form_tools/form_template_prompt.txt` 定義 Claude 的生成規則

---
