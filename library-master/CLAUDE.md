# Claude CLI Coding Agent 使用環境與設定

## 專案概述

此專案是一個中興大學圖書館搜尋工具，提供多種 API 服務包括圖書搜尋、借閱規則查詢等功能。專案使用現代化的 Python 工具鏈進行開發和管理。

## 開發環境設定

### Python 版本要求
- **Python 3.11+** （必要）
- 建議使用最新穩定版本

### 套件管理工具

#### 主要工具：uv
本專案使用 [uv](https://github.com/astral-sh/uv) 作為主要的套件管理和專案管理工具：

```bash
# 安裝 uv (如果尚未安裝)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 或使用 pip 安裝
pip install uv
```

#### 專案初始化與套件安裝

```bash
# 使用 uv 同步專案依賴 (推薦方式)
uv sync

# 或手動安裝依賴
uv pip install httpx "mcp[cli]" requests google-generativeai bs4
```

### 核心依賴套件

根據 `pyproject.toml` 設定：

```toml
[project]
name = "library"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "httpx>=0.28.1",         # 現代化 HTTP 客戶端
    "mcp[cli]>=1.8.0",       # Model Context Protocol CLI 工具
    "requests>=2.32.3",      # HTTP 請求庫
    "google-generativeai>=0.5.0",  # Google Gemini AI 模型
    "bs4>=0.0.2",            # BeautifulSoup 用於網頁爬蟲
]
```

## 執行環境設定

### 使用 uv 執行專案

```bash
# 執行主程式 (可一次啟動所有工具)
uv run python main.py

# 啟動圖書館 API 服務
uv run python library_tools/library_api.py

# 啟動借閱規則 API 服務
uv run python library_tools/borrow_rules_api.py

# 執行課程搜尋 API
uv run python course_tools/course_search_api.py

# 執行校規搜尋 API
uv run python rule_tools/oaa_regulations_api.py

# 執行空間預約 API
uv run python library_tools/space_booking_api.py
```

### 環境變數設定

#### Google API 金鑰（用於 Gemini AI 功能）
```bash
# 方法一：設定環境變數
export GOOGLE_API_KEY="your_google_api_key_here"

# 方法二：建立金鑰檔案
echo "your_google_api_key_here" > .google_api_key
```

#### Alma Analytics API 金鑰（用於圖書館借閱記錄查詢）
```bash
# 方法一：設定環境變數
export ALMA_ANALYTICS_API_KEY="your_alma_api_key_here"

# 方法二：建立金鑰檔案
echo "your_alma_api_key_here" > .alma_analytics_api_key
```

#### Embedding API URL (用於校規向量搜尋)
```bash
# 方法一：設定環境變數
export EMBEDDING_API_URL="your_embedding_api_url_here"

# 方法二：在 .env 檔案中設定
echo "EMBEDDING_API_URL=your_embedding_api_url_here" > .env
```

#### 空間預約系統認證資訊（用於圖書館空間預約功能）
```bash
# APP 系統認證帳號密碼（必填）
export SPACE_BOOKING_ACCOUNT="NchuAiDevice"
export SPACE_BOOKING_PASSWORD="your_password_here"

# AES 加密金鑰（選填，已有預設值）
export SPACE_BOOKING_AES_KEY="NCHULIBAIBOOK123"
export SPACE_BOOKING_AES_IV="ELTLIBAIBOOK1234"
```

## 專案結構

```
library/
├───.gitignore
├───.python-version
├───CLAUDE.md
├───main.py
├───pyproject.toml
├───README.md
├───uv.lock
├───.git/...
├───.venv/...
├───course_tools/
│   └───course_search_api.py
├───data/
│   ├───activities/
│   │   └───.gitkeep
│   ├───courses/
│   │   ├───all-courses-syllabi-complete-old-plan-to-deleted.json
│   │   ├───all-courses-syllabi-complete.json
│   │   └───all-courses-syllabi-processed.json
│   ├───hospital/
│   │   └───hospital_rule.json
│   ├───modules/
│   │   └───modules_data.json
│   └───rules/
│       └───school_rules.json
├───hospital_tools/
│   └───hospital_rule_api.py
├───legal_tools/
│   ├───forgery_detection_api.py
│   └───fraud_detection_api.py
├───library_tools/
│   ├───borrow_rules_api.py
│   ├───library_activities_api.py
│   └───library_api.py
├───module_tools/
│   └───modules_search_api.py
├───rule_tools/
│   └───oaa_regulations_api.py
└───scripts/
    ├───crontab_library_activities
    └───update_library_activities.py
```

## Claude CLI Agent 使用流程

### 1. 環境準備
```bash
# 確保 uv 已安裝
uv --version

# 同步專案依賴
uv sync
```

### 2. 開發工作流程
```bash
# 新增套件
uv add package-name

# 移除套件
uv remove package-name

# 更新套件
uv sync --upgrade

# 執行腳本
uv run python <script_path>.py
```

### 3. 測試與除錯
```bash
# 執行測試 (如果有)
uv run pytest

# 檢查程式碼品質 (如果設定了)
uv run ruff check .
uv run black --check .
```

## 工具整合

### MCP (Model Context Protocol)
本專案整合了 MCP CLI 工具，用於與 AI 模型進行結構化通訊：

```bash
# 使用 MCP CLI 執行工具
uv run mcp run library_tools/library_api.py
```

### FastMCP 伺服器
各個 API 模組都可以作為 FastMCP 伺服器執行，提供 RESTful API 服務。

## 注意事項

1. **Python 版本**：務必使用 Python 3.11 或以上版本
2. **API 金鑰**：使用 AI 功能前請確保已正確設定 Google API 金鑰、Alma API 金鑰及 Embedding API URL
3. **網路連線**：部分功能需要網路連線存取外部 API
4. **快取管理**：`__pycache__` 目錄會自動產生，可安全忽略或刪除

## 疑難排解

### 常見問題
1. **套件安裝失敗**：檢查 Python 版本是否符合要求
2. **API 金鑰錯誤**：確認環境變數或金鑰檔案設定正確
3. **網路連線問題**：檢查防火牆設定和網路連線狀態

### 重新初始化環境
```bash
# 清除快取
find . -name "__pycache__" -type d -exec rm -r {} +
rm -rf .venv/

# 重新同步
uv sync
```

## 更新日期
最後更新：2025年10月16日