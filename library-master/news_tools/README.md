# Unified News API

中興大學統一快訊查詢工具，提供跨來源的最新消息搜尋與查詢功能。

## 📊 資料來源

本 API 整合以下三個來源的最新消息：

- **library** (圖書館) - 圖書館最新消息
- **school** (學校公告) - 學校最新消息
- **oaa** (教務處) - 教務處最新消息

## 🔧 功能列表

### 1. `unified_news_search`
搜尋最新消息

**參數：**
- `keyword` (str): 搜尋關鍵字（在標題和內容中搜尋）
- `date_range` (str): 日期範圍，格式為 "YYYY-MM-DD,YYYY-MM-DD"
- `source` (str): 來源篩選（可選：library, school, oaa）
- `limit` (int): 最多回傳幾筆結果（預設20）

**範例：**
```python
# 搜尋包含「研究」的新聞
unified_news_search(keyword="研究", limit=10)

# 搜尋圖書館的新聞
unified_news_search(source="library", limit=10)

# 搜尋特定日期範圍的新聞
unified_news_search(date_range="2026-02-01,2026-03-01", limit=20)
```

### 2. `unified_news_get_recent`
取得最近N天的新聞

**參數：**
- `days` (int): 往前查詢幾天（預設7天）
- `limit` (int): 最多回傳幾筆結果（預設20）

**範例：**
```python
# 取得最近7天的新聞
unified_news_get_recent(days=7, limit=20)

# 取得最近30天的新聞
unified_news_get_recent(days=30, limit=50)
```

### 3. `unified_news_get_by_source`
依來源篩選新聞

**參數：**
- `source` (str): 來源（library=圖書館, school=學校公告, oaa=教務處）
- `limit` (int): 最多回傳幾筆結果（預設20）

**範例：**
```python
# 取得教務處的所有新聞
unified_news_get_by_source(source="oaa", limit=20)

# 取得圖書館的所有新聞
unified_news_get_by_source(source="library", limit=20)
```

### 4. `unified_news_get_latest`
取得最新消息（跨所有來源）

**參數：**
- `limit` (int): 最多回傳幾筆結果（預設10）

**範例：**
```python
# 取得最新的10則消息
unified_news_get_latest(limit=10)
```

### 5. `unified_news_get_with_images`
取得包含圖片的新聞

**參數：**
- `limit` (int): 最多回傳幾筆結果（預設20）

**範例：**
```python
# 取得包含圖片的新聞
unified_news_get_with_images(limit=20)
```

### 6. `unified_news_stats`
取得新聞統計資訊

**回傳資訊：**
- 總新聞數
- 各來源統計
- 有圖片/無圖片統計
- 日期範圍

**範例：**
```python
# 取得統計資訊
unified_news_stats()
```

### 7. `unified_news_get_today`
取得今天發布的新聞

**範例：**
```python
# 取得今日新聞
unified_news_get_today()
```

## 📝 回傳資料格式

每則新聞包含以下欄位：

```json
{
  "id": "oaa_news_2048",
  "source": "oaa",
  "source_name": "教務處",
  "title": "114學年度「興人師獎」網路票選開跑!",
  "content": "一、 活動目的：為表彰優秀教師...",
  "link": "https://oaa.nchu.edu.tw/zh-tw/news-detail/content-p.2048",
  "publish_date": "2026-03-05",
  "images": [
    "https://oaa.nchu.edu.tw/upfile/editor/images/114學期興人師抽獎.jpg"
  ],
  "details": {
    "unit": "教發中心",
    "category": "教職員工生,教職員,教師"
  }
}
```

## 🚀 使用方式

### 作為 MCP 伺服器運行

```bash
cd /path/to/library
uv run python news_tools/unified_news_api.py
```

### 在 Python 程式中使用

```python
from news_tools.unified_news_api import UnifiedNews

# 初始化服務
news_service = UnifiedNews()

# 搜尋新聞
results = news_service.search_news(keyword="研究", limit=10)

# 取得最新消息
latest = news_service.get_latest_news(limit=5)

# 取得統計資訊
stats = news_service.get_news_statistics()
```

## 📊 當前資料統計

- **總新聞數**: 40 則
- **圖書館**: 10 則
- **學校公告**: 20 則
- **教務處**: 10 則
- **包含圖片**: 27 則
- **日期範圍**: 2025-01-22 到 2026-03-06

## 🔄 與 Activities API 的區別

- **unified_news_api** (本 API): 最新消息、公告
- **unified_activities_api**: 可報名的活動、工作坊

## 📅 自動更新

資料透過 crontab 每小時自動更新：
- 0分: 更新圖書館最新消息
- 1分: 更新學校最新消息
- 2分: 更新教務處最新消息
- 3分: 統一所有新聞資料

## 📖 相關檔案

- API 實作: `news_tools/unified_news_api.py`
- 資料檔案: `data/news/unified_news.json`
- 圖書館新聞爬蟲: `scrapers/news/library_news.py`
- 學校新聞爬蟲: `scrapers/news/school_news.py`
- 教務處新聞爬蟲: `scrapers/news/oaa_news.py`
- 統一腳本: `scripts/unify_news.py`
