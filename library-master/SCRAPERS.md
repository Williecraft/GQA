# 資料爬蟲與自動更新機制

本專案使用多個網頁爬蟲自動更新各類資料，確保資料的即時性與準確性。

## 爬蟲分類

本專案有兩種類型的爬蟲：

1. **BaseScraper 爬蟲**：繼承自 `BaseScraper` 架構，適用於公開網站資料
2. **課程爬蟲**：需要 CAS 認證的獨立爬蟲，用於抓取學校選課系統資料

## 目錄

- [BaseScraper 爬蟲架構](#basescraper-爬蟲架構)
- [已實作的 BaseScraper 爬蟲](#已實作的-basescraper-爬蟲) (28 個爬蟲)
- [課程爬蟲](#課程爬蟲) (3 個爬蟲)
- [Cron Jobs 設定](#cron-jobs-設定)
- [手動執行爬蟲](#手動執行爬蟲)
- [開發新爬蟲](#開發新爬蟲)

---

## BaseScraper 爬蟲架構

適用於公開網站的爬蟲，繼承自 `scrapers/base_scraper.py` 中的 `BaseScraper` 類別，提供統一的介面和錯誤處理機制。

### BaseScraper 核心功能

- **自動快取管理**: 檢查資料是否需要更新（基於 `cache_hours` 設定）
- **統一的 metadata**: 自動記錄最後更新時間、資料筆數、資料來源
- **錯誤處理**: 統一的日誌記錄和例外處理
- **強制更新模式**: 支援 `force_update()` 方法強制重新爬取

### 繼承結構

```python
class YourScraper(BaseScraper):
    def __init__(self):
        super().__init__(
            source_url="https://example.com",
            output_filename="output.json",
            data_dir="subdirectory",  # 相對於 data/
            cache_hours=1
        )

    def scrape(self) -> str:
        """爬取網頁，回傳 HTML 或 API 回應"""
        pass

    def parse(self, raw_data: str) -> List[Dict]:
        """解析資料，回傳結構化的 list"""
        pass
```

---

## 已實作的 BaseScraper 爬蟲

### 1. 學校活動新聞 (School Activities News)

**檔案**: `scrapers/school_activities_news.py`

**資料來源**: [https://www2.nchu.edu.tw/news/id/7](https://www2.nchu.edu.tw/news/id/7)

**輸出**: `data/activities/school_activities_news.json`

**更新頻率**: 每小時

**資料結構**:
```json
{
  "publication_date": "2025-12-05",
  "title": "【圖書館】活動標題",
  "link": "https://www2.nchu.edu.tw/news-detail/id/",
  "content": "完整活動內容文字...",
  "images": [
    "https://www.lib.nchu.edu.tw/upload/image/xxx.jpg",
    "https://www.lib.nchu.edu.tw/upload/image/yyy.jpg"
  ],
  "event_date": "2025-12-01",
  "event_time": "14:00 ~ 16:00",
  "location": "圖書館4樓梯廳主題書展區"
}
```

**注意**: 此爬蟲實際爬取的是 NCHU 新聞分類 7（主要為圖書館相關新聞），非全校活動。`event_time` 和 `location` 可能為 `null`。

**執行腳本**: `runners/run_school_activities.py`

---

### 2. 圖書館活動新聞 (Library Activities News)

**檔案**: `scrapers/library_activities_news.py`

**資料來源**: [https://www.lib.nchu.edu.tw/news.php?cID=4](https://www.lib.nchu.edu.tw/news.php?cID=4)

**輸出**: `data/activities/library_activities_news.json`

**更新頻率**: 每小時

**資料結構**:
```json
{
  "title": "活動標題",
  "content": "活動內容",
  "link": "https://www.lib.nchu.edu.tw/...",
  "author": "圖書館",
  "publish_date": "2025-12-05",
  "event_date": "2025-12-10",
  "event_time": "10:00-12:00",
  "location": "圖書館"
}
```

**執行腳本**: `runners/run_library_activities_news.py`

---

### 3. 圖書館館藏利用教育 (Library Instruction Service)

**檔案**: `scrapers/library_instruction_service.py`

**資料來源**: [https://cal.lib.nchu.edu.tw/](https://cal.lib.nchu.edu.tw/)

**輸出**: `data/activities/library_instruction_service.json`

**更新頻率**: 每小時

**資料結構**:
```json
{
  "coid": "課程ID",
  "title": "課程名稱",
  "content": "課程說明",
  "date": "2025-12-10",
  "time": "14:00-16:00",
  "location": "圖書館",
  "target_audience": "全校師生",
  "instructor": "講師姓名",
  "registration_info": "報名資訊"
}
```

**執行腳本**: `runners/run_library_instruction_service.py`

---

### 4. 圖書館開館時間 (Library Hours)

**檔案**: `scrapers/library_hours.py`

**資料來源**: [https://www.lib.nchu.edu.tw/service.php?cID=35](https://www.lib.nchu.edu.tw/service.php?cID=35)

**輸出**: `data/library/library_hours.json`

**更新頻率**: 每小時

**HTML 快取**: `data/library/library_hours_cache.html` (本地保存以供開發使用)

**資料結構**:
```json
{
  "metadata": {
    "last_updated": "2025-12-05T16:00:01.297360",
    "total_count": 3,
    "data_source": "https://www.lib.nchu.edu.tw/service.php?cID=35"
  },
  "main_library": {
    "學期中　(114/9/8 ~114/12/26)": {
      "headers": ["各區域服務時間", "週一～週五", "週六～週日", "國定假日"],
      "data": [
        {
          "space_name": "閱覽",
          "weekday": "8:00-22:00",
          "weekend": "9:00-17:00",
          "holiday": "不開放"
        },
        {
          "space_name": "*自習室",
          "weekday": "8:00-24:00",
          "weekend": "9:00-24:00",
          "holiday": "不開放"
        }
      ]
    },
    "寒假 (114/12/29 ~115/2/22)": {
      "headers": ["各區域服務時間", "週一～週五", "週六", "週日", "國定假日"],
      "data": [
        {
          "space_name": "閱覽",
          "weekday": "8:00-17:00",
          "saturday": "9:00-17:00",
          "sunday": "不開放",
          "holiday": "不開放"
        }
      ]
    },
    "暑假 (115/6/15 ~115/9/?)": {
      "headers": ["各區域服務時間", "週一～週五", "週六", "週日", "國定假日"],
      "data": [...]
    }
  },
  "department_library": [
    {
      "college": "理學院",
      "name": "應數系",
      "connected_to_main": "是",
      "phone": "22840421＃316",
      "location": "資訊科學大樓3樓",
      "hours_regular": "週一～週五0800～1700",
      "hours_vacation": "週一～週五0800～1700",
      "borrowing_method": "與總圖電腦連線，直接用本校學生證、職員證即可前往借書。"
    }
  ]
}
```

**注意**:
- `total_count: 3` 代表主圖書館的 3 個時段（學期中、寒假、暑假）
- 寒暑假時段的 headers 會區分週六和週日（有 4 個欄位），學期中則合併為週六～週日（3 個欄位）
- 實際包含 10 個系所圖書館資料

**執行腳本**: `runners/run_library_hours.py`

---

### 5. 教務處職員資料 (OAA Staff)

**檔案**: `scrapers/oaa_staff.py`

**資料來源**: [https://oaa.nchu.edu.tw](https://oaa.nchu.edu.tw) (各單位業務職掌頁面)

**輸出**:
- 個別單位: `data/staff/oaa_staff_{unit_code}.json` (7 個檔案)
- 統一資料: `data/staff/oaa_staff_all.json`

**更新頻率**: 每月 1 號凌晨 2:00（可手動執行立即更新）

**Crontab**: `crontab_oaa_staff` - 自動爬取所有單位並統一資料

**HTML 快取**: `data/staff/cache/oaa_staff_{unit_code}_cache.html` (已加入 .gitignore)

**涵蓋單位**:
- 教務長室 (dean)
- 註冊組 (rs)
- 課務組 (course)
- 招生組 (recruit)
- 教發中心 (cdtl)
- 通識中心 (ge)
- 雙語中心 (emi)

**資料結構**:
```json
{
  "name": "姓名 職稱",
  "department": "教務處單位名稱",
  "phone": "分機",
  "email": "電子郵件",
  "deputy": "職務代理人",
  "responsibilities": "- 業務職掌1\n- 業務職掌2"
}
```

**執行腳本**:
- 單一單位: `runners/run_oaa_staff.py`
- 所有單位: `runners/run_all_oaa_staff.py`
- 合併資料: `scripts/unify_oaa_staff.py`

---

### 6. 教務處相關文件表單 (OAA Forms)

**檔案**: `scrapers/oaa_forms.py`

**資料來源**: [https://oaa.nchu.edu.tw/zh-tw/form](https://oaa.nchu.edu.tw/zh-tw/form)

**輸出**: `data/forms/oaa_forms.json`

**更新頻率**: 每日早上 8:30

**Crontab**: `crontab_oaa_forms` - 每日定時更新教務處表單文件

**HTML 快取**: `data/forms/oaa_forms_cache/page_{n}.html` (已加入 .gitignore)

**涵蓋單位**: 教務長室、註冊組、課務組、招生組、教發中心、通識中心、雙語中心

**資料結構**:
```json
{
  "title": "F3-92開課單位遠距教學課程指標檢核表",
  "description": "(課程結束後)※由開課單位填寫...",
  "department": "課務組",
  "file_links": [
    {
      "url": "https://oaa.nchu.edu.tw/_run.php?work=down&file=...",
      "type": "DOCX",
      "size": "20.1 KB"
    },
    {
      "url": "https://oaa.nchu.edu.tw/_run.php?work=down&file=...",
      "type": "ODT",
      "size": "13.6 KB"
    }
  ]
}
```

**特色功能**:
- 自動處理分頁（共 17 頁，每頁 10 個文件）
- 支援多種檔案格式（DOCX, DOC, ODT, PDF）
- 包含檔案大小資訊
- HTML 快取機制加速開發

**執行腳本**: `runners/run_oaa_forms.py`

**總文件數**: 約 165 個教務相關表單文件

---

## 課程爬蟲

課程爬蟲用於抓取學校選課系統的課程資料，**所有課程爬蟲都不需要 CAS 認證**。這類爬蟲不繼承 `BaseScraper`，而是使用獨立的架構。

### 環境變數設定

```bash
# 選填設定
USER_AGENT=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36
REQUEST_DELAY=0.3      # 課程列表請求間隔 (秒)
SYLLABUS_DELAY=0.5     # 課程大綱請求間隔 (秒)
```

### 更新/重新抓取資料的 Workflow

```bash
cd library

# 抓取系所課程 (預設學年期 1142)
uv run python runners/run_courses.py

# 抓取特定學年期
uv run python runners/run_courses.py --year 1141

# 抓取通識課程
uv run python runners/run_gene_courses.py

# 抓取跨領域學程課程
uv run python runners/run_cross_program_courses.py
uv run python runners/run_cross_program_courses.py --career G  # 研究生學程
```

---

### 7. 系所課程 (Courses)

**檔案**: `scrapers/courses_scraper.py`

**資料來源**: [https://onepiece.nchu.edu.tw/cofsys/plsql/crseqry_home](https://onepiece.nchu.edu.tw/cofsys/plsql/crseqry_home)

**輸出**: `data/courses/all_courses_syllabi/courses_{year}.json`

**更新頻率**: 手動執行 (下學期課程出來後)

**需要認證**: 否（不需要 CAS 認證，學年期值從頁面動態取得）

**資料結構**:
```json
{
  "metadata": {
    "last_updated": "2025-01-21T10:00:00",
    "total_count": 5000,
    "year_code": "1142",
    "include_syllabus": true
  },
  "data": [
    {
      "必選別": "必修",
      "選課號碼": "1234",
      "科目名稱": "程式設計",
      "學分數": "3",
      "上課時間": "一5,6,7",
      "上課教室": "資訊大樓201",
      "上課教師": "王大明",
      "系所代碼": "U56",
      "系所名稱": "資訊工程學系學士班",
      "課程大綱URL": "https://...",
      "課程大綱": {
        "課程名稱_中": "程式設計",
        "課程名稱_英": "Programming",
        "課程目標": "培養學生程式設計能力",
        "每週授課內容": {...}
      }
    }
  ]
}
```

**執行腳本**: `runners/run_courses.py`

**命令列選項**:
```bash
# 基本用法
python runners/run_courses.py                    # 抓取預設學年期 (1142)
python runners/run_courses.py --year 1141       # 抓取指定學年期
python runners/run_courses.py --no-syllabus     # 不抓取課程大綱 (較快)
python runners/run_courses.py --list            # 列出所有可用學年期
```

---

### 8. 通識課程 (General Education Courses)

**檔案**: `scrapers/gene_courses_scraper.py`

**資料來源**: [https://onepiece.nchu.edu.tw/cofsys/plsql/crseqry_gene](https://onepiece.nchu.edu.tw/cofsys/plsql/crseqry_gene)

**輸出**: `data/courses/all_ge_courses_syllabi/ge_courses_{year}.json`

**更新頻率**: 手動執行 (下學期課程出來後)

**需要認證**: 否（不需要 CAS 認證）

**通識類別**:
- `EFGKM`: 所有通識領域
- `E`: 人文領域
- `F`: 社會領域
- `G`: 自然領域
- `K`: 統合領域
- `M`: 核心素養

**資料結構**:
```json
{
  "metadata": {
    "last_updated": "2025-01-21T10:00:00",
    "total_count": 200,
    "year": "1142",
    "subject": "EFGKM",
    "subject_name": "所有通識領域",
    "data_source": "https://onepiece.nchu.edu.tw/cofsys/plsql/crseqry_gene",
    "description": "中興大學通識課程資料，可至上方網址進行更詳細的查詢"
  },
  "data": [
    {
      "領域": "人文領域",
      "學群": "哲學與宗教",
      "選課號碼": "5678",
      "科目名稱": "哲學概論",
      "學分": "2",
      "上課時間": "三3,4",
      "授課教師": "李教授",
      "課程大綱": {...}
    }
  ]
}
```

**執行腳本**: `runners/run_gene_courses.py`

**命令列選項**:
```bash
python runners/run_gene_courses.py                    # 抓取所有通識
python runners/run_gene_courses.py --year 1141       # 指定學年期
python runners/run_gene_courses.py --subject E       # 只抓取人文領域
python runners/run_gene_courses.py --no-syllabus     # 不抓取課程大綱
python runners/run_gene_courses.py --list            # 列出所有選項
```

---

### 9. 跨領域學程課程 (Cross-Program Courses)

**檔案**: `scrapers/cross_program_courses_scraper.py`

**資料來源**: [https://onepiece.nchu.edu.tw/cofsys/plsql/crseqry_m25](https://onepiece.nchu.edu.tw/cofsys/plsql/crseqry_m25)

**輸出**:
- 大學部/研究生: `data/courses/all_cross_program_courses_syllabi/cross_{year}_{career}.json`
- 教育學程: `data/courses/all_education_courses_syllabi/cross_{year}.json`

**檔名範例**: `cross_1142_U.json`, `cross_1142_G.json`, `cross_1142.json` (教育學程)

**更新頻率**: 手動執行 (下學期課程出來後)

**需要認證**: 否（不需要 CAS 認證）

**學制**:
- `U`: 大學部跨領域學程 (40+ 學程) → 輸出至 `all_cross_program_courses_syllabi/`
- `G`: 研究生跨領域學程 (8 學程) → 輸出至 `all_cross_program_courses_syllabi/`
- `E`: 教育學程 → 輸出至 `all_education_courses_syllabi/`

**資料結構**:
```json
{
  "metadata": {
    "last_updated": "2025-01-21T10:00:00",
    "total_count": 100,
    "year": "1142",
    "career": "U",
    "career_name": "大學部跨領域學程",
    "include_syllabus": true
  },
  "data": [
    {
      "學程代碼": "27",
      "學程名稱": "資料科學學程",
      "選課號碼": "9012",
      "科目名稱": "機器學習",
      "學分數": "3",
      "課程大綱": {...}
    }
  ]
}
```

**執行腳本**: `runners/run_cross_program_courses.py`

**命令列選項**:
```bash
python runners/run_cross_program_courses.py                    # 抓取大學部所有學程
python runners/run_cross_program_courses.py --year 1141       # 指定學年期
python runners/run_cross_program_courses.py --career G        # 抓取研究生學程
python runners/run_cross_program_courses.py --career E        # 抓取教育學程
python runners/run_cross_program_courses.py --program 27      # 只抓取特定學程
python runners/run_cross_program_courses.py --no-syllabus     # 不抓取課程大綱
python runners/run_cross_program_courses.py --list            # 列出所有選項
```

---

### 10. 資訊工程學系行政人員 (CS Staff)

**檔案**: `scrapers/cs_staff.py`

**資料來源**: [https://www.cs.nchu.edu.tw/v4/#administration](https://www.cs.nchu.edu.tw/v4/#administration)
- 實際爬取頁面: https://www.cs.nchu.edu.tw/v4/views/administration.html

**輸出**: `data/staff/cs/cs_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/cs_staff_cache.html` (已加入 .gitignore)

**資料結構**:
```json
{
  "name": "李佳頴",
  "position": "技士",
  "department": "資訊工程學系",
  "phone": "(04)22840497 ext 801",
  "email": "jy1017@nchu.edu.tw",
  "responsibilities": "教師業務、系所經費管理、大學部招生業務..."
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「資訊工程學系」）
- `phone`: 連絡電話
- `email`: 電子信箱
- `responsibilities`: 業務職掌

**執行腳本**: `runners/run_cs_staff.py`

**總人數**: 4 位行政人員

**參考文件**: `staff_tools/CS_STAFF_README.md`

---

### 11. 研發處校務發展中心教職員 (RD Office Staff)

**檔案**: `scrapers/rdoffice_staff.py`

**資料來源**: [https://research.nchu.edu.tw/unit-sale/unit/6/mid/68](https://research.nchu.edu.tw/unit-sale/unit/6/mid/68)

**輸出**: `data/staff/rdoffice/rdoffice_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/rdoffice_staff_cache.html` (已加入 .gitignore)

**資料結構**:
```json
{
  "name": "鄭佳宜副教授",
  "position": "主任",
  "department": "研發處校務發展中心",
  "phone": "04-22840207轉200",
  "fax": "04-22850436",
  "email": "cyc1113@email.nchu.edu.tw",
  "website": "https://nchuae.nchu.edu.tw/member_info.php?no=42",
  "deputy": "",
  "photo_url": "https://research.nchu.edu.tw/upfile/web/...",
  "responsibilities": [
    "綜理校務發展中心各項業務",
    "校務發展項業務規劃、推動、督導及執行"
  ]
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「研發處校務發展中心」）
- `phone`: 連絡電話
- `fax`: 傳真
- `email`: 電子信箱
- `website`: 個人網頁（可能為空）
- `deputy`: 職務代理人（可能為空）
- `photo_url`: 照片 URL
- `responsibilities`: 業務職掌列表

**執行腳本**: `runners/run_rdoffice_staff.py`

**總人數**: 14 位教職員（包含主任、專員、組員、博士後研究員、專任助理、生活學習生）

**特殊處理**:
- 自動忽略 SSL 憑證驗證（因該網站憑證問題）
- 支援個人網頁連結提取
- 支援職務代理人資訊提取

**參考文件**: `staff_tools/RDOFFICE_STAFF_README.md`

---

### 12. 研發處學術發展組教職員 (Academic Development Staff)

**檔案**: `scrapers/academic_dev_staff.py`

**資料來源**: [https://research.nchu.edu.tw/unit-sale/unit/7/mid/39](https://research.nchu.edu.tw/unit-sale/unit/7/mid/39)

**輸出**: `data/staff/rdoffice/academic_dev_staff.json` (與校務發展中心放在同一目錄)

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/academic_dev_staff_cache.html` (已加入 .gitignore)

**資料結構**:
```json
{
  "name": "林淑萍 教授",
  "position": "組長",
  "department": "研發處學術發展組",
  "phone": "校內分機：550 - 300",
  "fax": "",
  "email": "splin@dragon.nchu.edu.tw",
  "website": "https://bioelecinterfacelab.wixsite.com/home",
  "deputy": "",
  "photo_url": "https://research.nchu.edu.tw/upfile/web/...",
  "responsibilities": [
    "綜理本組事務。",
    "本組各項業務之規劃、推動、督導及執行。"
  ]
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「研發處學術發展組」）
- `phone`: 連絡電話
- `fax`: 傳真
- `email`: 電子信箱
- `website`: 個人網頁（可能為空）
- `deputy`: 職務代理人（可能為空或包含多位代理人）
- `photo_url`: 照片 URL
- `responsibilities`: 業務職掌列表

**執行腳本**: `runners/run_academic_dev_staff.py`

**總人數**: 5 位教職員（包含組長、行政組員、行政辦事員）

**特殊處理**:
- 自動忽略 SSL 憑證驗證（因該網站憑證問題）
- 支援個人網頁連結提取
- 支援職務代理人資訊提取（可能包含多位代理人）

**參考文件**: `staff_tools/ACADEMIC_DEV_STAFF_README.md`

---

### 13. 研發處計畫業務組教職員 (Project Service Staff)

**檔案**: `scrapers/project_service_staff.py`

**資料來源**: [https://research.nchu.edu.tw/unit-sale/unit/8/mid/49](https://research.nchu.edu.tw/unit-sale/unit/8/mid/49)

**輸出**: `data/staff/rdoffice/project_service_staff.json` (與其他研發處單位放在同一目錄)

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/project_service_staff_cache.html` (已加入 .gitignore)

**資料結構**:
```json
{
  "name": "謝奇明教授",
  "position": "組長",
  "department": "研發處計畫業務組",
  "phone": "04-22840205#700",
  "fax": "04-22850436",
  "email": "hsiehch9@nchu.edu.tw",
  "website": "https://reurl.cc/e321Vj",
  "deputy": "",
  "photo_url": "https://research.nchu.edu.tw/upfile/web/...",
  "responsibilities": [
    "建教合作相關業務推動。",
    "建教合作相關辦法擬訂與執行。"
  ]
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「研發處計畫業務組」）
- `phone`: 連絡電話
- `fax`: 傳真
- `email`: 電子信箱
- `website`: 個人網頁（可能為空）
- `deputy`: 職務代理人（可能為空）
- `photo_url`: 照片 URL
- `responsibilities`: 業務職掌列表

**執行腳本**: `runners/run_project_service_staff.py`

**總人數**: 7 位教職員（包含組長、行政組員、行政辦事員、專任助理）

**特殊處理**:
- 自動忽略 SSL 憑證驗證（因該網站憑證問題）
- 支援個人網頁連結提取
- 支援職務代理人資訊提取

**參考文件**: 參考 `staff_tools/ACADEMIC_DEV_STAFF_README.md` (格式相同)

---

### 14. 研發處貴重儀器中心教職員 (Precision Instrument Center Staff)

**檔案**: `scrapers/precision_instrument_staff.py`

**資料來源**: [https://research.nchu.edu.tw/unit-sale/unit/9/mid/80](https://research.nchu.edu.tw/unit-sale/unit/9/mid/80)

**輸出**: `data/staff/rdoffice/precision_instrument_staff.json` (與其他研發處單位放在同一目錄)

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/precision_instrument_staff_cache.html` (已加入 .gitignore)

**資料結構**:
```json
{
  "name": "陳二強先生",
  "position": "博士後研究員",
  "department": "研發處貴重儀器中心",
  "phone": "04-22840234 ext.119, 117",
  "fax": "",
  "email": "erhchiang.chen@gmail.com",
  "website": "",
  "deputy": "",
  "photo_url": "https://research.nchu.edu.tw/upfile/web/...",
  "responsibilities": [
    "X光及X光電子能譜分析應用領域博士後研究員",
    "材料熱分析、X光繞射分析"
  ]
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「研發處貴重儀器中心」）
- `phone`: 連絡電話
- `fax`: 傳真
- `email`: 電子信箱
- `website`: 個人網頁（可能為空）
- `deputy`: 職務代理人（可能為空）
- `photo_url`: 照片 URL
- `responsibilities`: 業務職掌列表

**執行腳本**: `runners/run_precision_instrument_staff.py`

**總人數**: 18 位教職員（包含主任、博士後研究員、行政助理、專案經理、計畫助理等）

**特殊處理**:
- 自動忽略 SSL 憑證驗證（因該網站憑證問題）
- 支援個人網頁連結提取
- 支援職務代理人資訊提取

**參考文件**: 參考 `staff_tools/ACADEMIC_DEV_STAFF_README.md` (格式相同)

---

### 15. 高等教育深耕計畫教職員 (HESP Staff)

**檔案**: `scrapers/hesp_staff.py`

**資料來源**: [https://hesp.nchu.edu.tw/staff/](https://hesp.nchu.edu.tw/staff/)

**輸出**: `data/staff/rdoffice/hesp_staff.json` (與其他研發處單位放在同一目錄)

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/hesp_staff_cache.html` (已加入 .gitignore)

**資料結構**:
```json
{
  "name": "陳筱琦",
  "unit": "研發處",
  "position": "行政組員",
  "department": "研發處高等教育深耕計畫",
  "section": "高教深耕計畫辦公室",
  "phone": "351#802",
  "email": "chcpipi@nchu.edu.tw",
  "deputy": "廖寶綺行政辦事員",
  "responsibilities": [
    "高教深耕計畫第一部分主冊計畫聯絡窗口。..."
  ]
}
```

**資料欄位**:
- `name`: 姓名
- `unit`: 單位
- `position`: 職稱
- `department`: 所屬單位（固定為「研發處高等教育深耕計畫」）
- `section`: 所屬面向/單位（如「高教深耕計畫辦公室」、「面向一：教學創新精進」等）
- `phone`: 連絡方式（校內分機）
- `email`: 電子信箱
- `deputy`: 代理人
- `responsibilities`: 主辦業務列表

**執行腳本**: `runners/run_hesp_staff.py`

**總人數**: 62 位教職員

**涵蓋面向**:
- 高教深耕計畫辦公室
- 面向一：教學創新精進
- 面向一：教學創新精進-提升國際移動能力
- 面向二：善盡社會責任
- 面向三：產學合作連結
- 面向四：提升高教公共性
- 面向五：國際重點領域
- 主冊專章-國際化之行政支持系統
- 主冊專章-學校推動資安強化規劃

**特殊處理**:
- 使用 HTML table 格式解析（不同於其他研發處單位的 div 結構）
- 自動解析多個表格，每個表格對應不同面向
- 自動補全 email 後綴（如果缺少 @nchu.edu.tw）
- 保留完整的主辦業務內容

**參考文件**: 參考 `staff_tools/ACADEMIC_DEV_STAFF_README.md` (格式相同)

---

### 16. 國際事務處教職員 (OIA Staff)

**檔案**: `scrapers/oia_staff.py`

**資料來源**: [https://oia.nchu.edu.tw/index.php/zh/1-1-about-tw/1-1-2-members-tw](https://oia.nchu.edu.tw/index.php/zh/1-1-about-tw/1-1-2-members-tw)

**輸出**: `data/staff/oia/oia_staff.json` (國際處單獨目錄)

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/oia_staff_cache.html` (已加入 .gitignore)

**資料結構**:
```json
{
  "name": "張人文",
  "position": "秘書",
  "department": "國際事務處",
  "section": "國際事務處",
  "phone": "+886-4-22840206#33",
  "fax": "+886-4-22857313",
  "email": "",
  "website": "",
  "responsibilities": [
    "安排聯繫國際長行程。",
    "安排國際事務會議及處務會議。"
  ]
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「國際事務處」）
- `section`: 所屬組別（如「學術交流組」、「外籍與大陸學生事務組」等）
- `phone`: 連絡電話
- `fax`: 傳真
- `email`: 電子信箱（部分因 JavaScript 保護暫無法解析）
- `website`: 個人網頁
- `responsibilities`: 負責業務列表

**執行腳本**: `runners/run_oia_staff.py`

**總人數**: 30 位教職員（包含副校長兼國際長、副國際長、組長、專員、執行長等）

**涵蓋單位**:
- 國際事務處
- 學術交流組
- 外籍與大陸學生事務組
- 資訊與創新組
- 國際教育組
- 歐盟中心
- 國際化行政支持辦公室
- 國際產學教育合作聯盟海外基地專案辦公室

**特殊處理**:
- 解析 JavaScript 保護的 Email 地址
- 自動識別並提取各組別人員（包含高層人員和一般職員兩種 HTML 結構）
- 支援多種姓名標記方式：同時解析 `<strong>` 和 `<b>` 標籤
- 自動去重：避免同一人員重複出現
- 過濾錯誤標籤：排除「負責業務:」等非人名標籤
- 保留完整的負責業務內容

**參考文件**: 參考 `staff_tools/ACADEMIC_DEV_STAFF_README.md` (格式相同)

---

### 17. 總務處教職員 (OGA Staff)

**檔案**: `scrapers/oga_staff.py`

**資料來源**: [https://oga.nchu.edu.tw](https://oga.nchu.edu.tw) (各單位業務職掌頁面)

**輸出**:
- 個別單位: `data/staff/oga/oga_staff_{unit_code}.json` (7 個檔案)
- 統一資料: `data/staff/oga/oga_staff_all.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/oga_staff_{unit_code}_cache.html` (已加入 .gitignore)

**涵蓋單位**:
- 處本部 (office)
- 事務組 (affairs)
- 採購組 (procurement)
- 出納組 (cashier)
- 營繕組 (construction)
- 資產經營組 (asset)
- 駐警隊 (security)

**資料結構**:
```json
{
  "name": "姓名 職稱",
  "department": "總務處單位名稱",
  "phone": "分機",
  "email": "電子郵件",
  "deputy": "職務代理人",
  "responsibilities": "- 業務職掌1\n- 業務職掌2"
}
```

**執行腳本**:
- 單一單位: `runners/run_oga_staff.py`
- 所有單位: `runners/run_all_oga_staff.py`
- 合併資料: `scripts/unify_oga_staff.py`

**總人數**: 76 位教職員（包含處本部 6 位、事務組 11 位、採購組 9 位、出納組 12 位、營繕組 15 位、資產經營組 12 位、駐警隊 11 位）

**參考文件**:
- `staff_tools/OGA_STAFF_README.md`
- `staff_tools/OGA_STAFF_API_README.md`

---

### 18. 學務處教職員 (OSA Staff)

**檔案**: `scrapers/osa_staff.py`

**資料來源**: [https://www.osa.nchu.edu.tw](https://www.osa.nchu.edu.tw) (各單位業務職掌頁面)

**輸出**:
- 個別單位: `data/staff/osa/osa_staff_{unit_code}.json` (8 個檔案)
- 統一資料: `data/staff/osa/osa_staff_all.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/osa_staff_{unit_code}_cache.html` (已加入 .gitignore)

**涵蓋單位**:
- 學務長 (dean)
- 副學務長 (deputy)
- 學務長室 (office)
- 學安室 (arm)
- 生活輔導組 (laa)
- 課外活動組 (act)
- 生涯發展中心 (cdc)
- 住宿輔導組 (dorm)
- 原資中心 (isrc)

**資料結構**:
```json
{
  "name": "姓名 職稱",
  "department": "學務處單位名稱",
  "phone": "分機",
  "email": "電子郵件",
  "deputy": "職務代理人",
  "responsibilities": "- 業務職掌1\n- 業務職掌2"
}
```

**學務長/副學務長資料結構**:
```json
{
  "name": "吳政憲 學務長",
  "department": "學務處學務長",
  "phone": "04-22840222",
  "email": "nchuosa@nchu.edu.tw",
  "deputy": "",
  "responsibilities": "【學歷】\n- 國立臺灣師範大學歷史博士\n【經歷】\n- 國立中興大學文學院院長（113.2-迄今）\n- ..."
}
```

**執行腳本**:
- 單一單位: `runners/run_osa_staff.py`
- 所有單位: `runners/run_all_osa_staff.py`
- 合併資料: `scripts/unify_osa_staff.py`

**總人數**: 79 位教職員（包含學務長 1 位、副學務長 1 位、學務長室 6 位、學安室 19 位、生活輔導組 12 位、課外活動組 9 位、生涯發展中心 11 位、住宿輔導組 16 位、原資中心 4 位）

**特殊處理**:
- 支援多種資料來源類型（JSON 和 HTML）
- 學務長/副學務長頁面包含學經歷資訊
- 自動識別並提取職務代理人資訊
- HTML 快取機制加速開發

**參考文件**: `staff_tools/OSA_STAFF_README.md`

---

### 19. 人事室教職員 (Person Office Staff)

**檔案**: `scrapers/person_staff.py`

**資料來源**: [https://person.nchu.edu.tw/personal.php](https://person.nchu.edu.tw/personal.php)

**輸出**: `data/staff/person/person_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/person_staff_cache.html` (已加入 .gitignore)

**涵蓋組別**:
- 主管（主任、專門委員）
- 綜合企劃組
- 考試任免組
- 考核培訓組
- 待遇退撫組

**資料結構**:
```json
{
  "name": "鄭惠芳",
  "position": "主任",
  "department": "人事室",
  "section": "主管",
  "phone": "(04)22840673 轉 301",
  "email": "m4011@nchu.edu.tw",
  "deputy": "羅筱卿、羅建邦、陳肇淇、楊雅如、賴小娟",
  "responsibilities": "- 1.綜理人事業務\n- 2.其他臨時交辦事項"
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「人事室」）
- `section`: 所屬組別（主管、綜合企劃組、考試任免組、考核培訓組、待遇退撫組）
- `phone`: 完整電話號碼（含主線 (04)22840673 轉分機）
- `email`: 電子信箱
- `deputy`: 職務代理人（逗號分隔）
- `responsibilities`: 業務職掌（每行前綴 `- `，用 `\n` 分隔）

**執行腳本**: `runners/run_person_staff.py`

**總人數**: 26 位教職員（主管 2 位、綜合企劃組 5 位、考試任免組 7 位、考核培訓組 6 位、待遇退撫組 6 位）

**特殊處理**:
- 自動解析姓名和職稱（格式：`姓名(職稱)`）
- 支援 `<br />` 標籤的職責列表轉換
- 自動提取職務代理人資訊
- HTML 快取機制加速開發

---

### 20. 主計室教職員 (Account Staff)

**檔案**: `scrapers/account_staff.py`

**資料來源**: [https://account.nchu.edu.tw/zh-tw/about](https://account.nchu.edu.tw/zh-tw/about)

**輸出**: `data/staff/account/account_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/account_staff_cache.html` (已加入 .gitignore)

**涵蓋組別**:
- 室本部（主任、專門委員、收發）
- 一組（預算決算組）
- 二組（校務基金組）
- 三組（國科會計畫組）
- 四組（其他計畫組）

**資料結構**:
```json
{
  "name": "許秀鳳",
  "position": "主任",
  "department": "主計室",
  "section": "室本部",
  "phone": "04-22840296",
  "email": "shufeng@nchu.edu.tw",
  "deputy": "",
  "responsibilities": "- 綜理主計業務、其他臨時交辦事項。"
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱（室本部有此欄位，其他組別可能為空）
- `department`: 所屬單位（固定為「主計室」）
- `section`: 所屬組別
- `phone`: 連絡電話
- `email`: 電子信箱
- `deputy`: 職務代理人（室本部無此欄位）
- `responsibilities`: 業務職掌（每行前綴 `- `，用 `\n` 分隔）

**執行腳本**: `runners/run_account_staff.py`

**總人數**: 33 位教職員（室本部 4 位、一組 9 位、二組 6 位、三組 6 位、四組 8 位）

**特殊處理**:
- 動態解析表格標題，適應不同組別的欄位順序
- 室本部表格包含「職稱」欄位
- 其他組別表格包含「職務代理」欄位
- HTML 快取機制加速開發

**參考文件**:
- `staff_tools/ACCOUNT_STAFF_README.md`
- `staff_tools/account_staff_finder_api.py`

---

### 21. 體育室人員職務 (PE Staff)

**檔案**: `scrapers/pe_staff.py`

**資料來源**: [https://pe.nchu.edu.tw/member_ad.php](https://pe.nchu.edu.tw/member_ad.php)

**輸出**: `data/staff/pe/pe_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/pe_staff_cache.html` (已加入 .gitignore)

**涵蓋組別**:
- 體育室（主任、事務助理員）
- 教學研究組（組長、行政辦事員）
- 競賽活動組（組長、專案副教授、行政組員）
- 場地器材組（組長、行政組員、行政辦事員）

**資料結構**:
```json
{
  "name": "黃憲鐘",
  "position": "主任",
  "department": "體育室",
  "section": "體育室",
  "phone": "(04)2284-0230／分機201",
  "email": "hchwang@nchu.edu.tw",
  "deputy": "簡如君組長、簡英智組長、江信宏組長",
  "responsibilities": "（一）定期召開室務會議。（二）..."
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「體育室」）
- `section`: 所屬組別（體育室、教學研究組、競賽活動組、場地器材組）
- `phone`: 連絡電話（含分機）
- `email`: 電子信箱
- `deputy`: 職務代理人
- `responsibilities`: 業務職掌

**執行腳本**: `runners/run_pe_staff.py`

**總人數**: 11 位教職員

**特殊處理**:
- 每位職員以獨立表格呈現，以 `<h4>組別／姓名職稱</h4>` 為標頭
- 自動從已知職稱後綴清單拆分姓名與職稱
- HTML 快取機制加速開發

---

### 22. 計算機及資訊網路中心人員 (CC Staff)

**檔案**: `scrapers/cc_staff.py`

**資料來源**: [https://cc.nchu.edu.tw/p/426-1000-6.php?Lang=zh-tw](https://cc.nchu.edu.tw/p/426-1000-6.php?Lang=zh-tw)

**輸出**: `data/staff/cc/cc_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/cc_staff/cc_staff_{nbr}_cache.html` (已加入 .gitignore)

**涵蓋組別**:
- 主任室（主任、副主任及行政人員）
- 服務諮詢組
- 校務系統組
- 資訊網路組
- 研究發展組
- 資源管理組
- 資安驗證中心

**資料結構**:
```json
{
  "name": "詹永寬",
  "position": "主任",
  "department": "計算機及資訊網路中心",
  "section": "主任室",
  "phone": "04-22840306#701",
  "email": "ykchan@nchu.edu.tw",
  "deputy": "",
  "responsibilities": "綜理本中心業務、督導本中心各組之業務\n核閱各組之簽呈、函稿等各類公文\n...",
  "office_location": "資訊科學大樓 1F 102,103 室"
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱（組長、主任、副主任、副主任兼任組長 等；一般職員可能為空）
- `department`: 所屬單位（固定為「計算機及資訊網路中心」）
- `section`: 所屬組別
- `phone`: 連絡電話（含分機）
- `email`: 電子信箱
- `deputy`: 職務代理人
- `responsibilities`: 工作職掌（換行分隔）
- `office_location`: 辦公室位置（取自組別層級資訊）

**執行腳本**: `runners/run_cc_staff.py`

**總人數**: 41 位（主任室 4、服務諮詢組 3、校務系統組 12、資訊網路組 6、研究發展組 8、資源管理組 4、資安驗證中心 4）

**特殊處理**:
- 頁面內容透過 AJAX **POST** 請求動態載入（非靜態 HTML），需先取得 Session Cookie 後對各組 API 端點發送 POST 請求
- 各組 API 端點格式：`https://cc.nchu.edu.tw/app/index.php?Action=mobileloadmod&Type=mobile_um_mstr&Nbr={nbr}`
- 姓名職稱拆分：「職稱 姓名」（空格）、「職稱姓名」（無空格、後 3 字為姓名）、「姓名」（純姓名）三種格式
- 各組別 HTML 分別快取於 `data/staff/cache/cc_staff/` 目錄

---

### 23. 校友中心人員職務 (Alumni Center Staff)

**檔案**: `scrapers/alumni_staff.py`

**資料來源**: [https://alumni.nchu.edu.tw/team.php](https://alumni.nchu.edu.tw/team.php)

**輸出**: `data/staff/alumni/alumni_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/alumni_staff_cache.html` (已加入 .gitignore)

**涵蓋組別**:
- 服務組（組長、行政組員、行政書記）
- 聯絡組（行政辦事員）

**資料結構**:
```json
{
  "name": "陳奕君",
  "position": "組長",
  "department": "校友中心",
  "section": "服務組",
  "phone": "04- 22840249分機14",
  "email": "chenyc@nchu.edu.tw",
  "is_acting": false,
  "responsibilities": "綜理服務組業務"
}
```

**資料欄位**:
- `name`: 姓名（已去除「職務代理」括號標記）
- `position`: 職稱（若為職務代理則附加「（職務代理）」，如「行政書記（職務代理）」）
- `department`: 所屬單位（固定為「校友中心」）
- `section`: 所屬組別（服務組、聯絡組）
- `phone`: 連絡電話（含分機，格式如 `04-22840249分機14`）
- `email`: 電子信箱
- `is_acting`: 是否為職務代理（布林值）
- `responsibilities`: 負責業務（保留原始 ❶❷❸ 編號格式）

**執行腳本**: `runners/run_alumni_staff.py`

**總人數**: 6 位（服務組 3、聯絡組 3）

**特殊處理**:
- 以 `<h3>` 標籤作為組別分隔，各組下的 `div.row` 包含所有 `div.member-card`
- 自動偵測「（職務代理）」標記並設定 `is_acting` 旗標，同時從姓名中移除括號內容
- 保留職掌中的 ❶❷❸ 等 emoji 數字編號原始格式

---

### 24. 環境保護暨安全衛生中心人員 (Safety Staff)

**檔案**: `scrapers/safety_staff.py`

**資料來源**:
- 中心主任: [https://safety.nchu.edu.tw/web/about.php?action=people&searchwords=中心主任&bar=1&Site_ID=1&title_id=267](https://safety.nchu.edu.tw/web/about.php?action=people&searchwords=%E4%B8%AD%E5%BF%83%E4%B8%BB%E4%BB%BB&bar=1&Site_ID=1&title_id=267)
- 環境保護組: [https://safety.nchu.edu.tw/web/about.php?action=people&searchwords=環境保護組&bar=1&Site_ID=1&title_id=44](https://safety.nchu.edu.tw/web/about.php?action=people&searchwords=%E7%92%B0%E5%A2%83%E4%BF%9D%E8%AD%B7%E7%B5%84&bar=1&Site_ID=1&title_id=44)
- 安全衛生組: [https://safety.nchu.edu.tw/web/about.php?action=people&searchwords=安全衛生組&bar=1&Site_ID=1&title_id=45](https://safety.nchu.edu.tw/web/about.php?action=people&searchwords=%E5%AE%89%E5%85%A8%E8%A1%9B%E7%94%9F%E7%B5%84&bar=1&Site_ID=1&title_id=45)

**輸出**: `data/staff/safety/safety_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**:
- `data/staff/cache/safety_staff_中心主任_cache.html`
- `data/staff/cache/safety_staff_環境保護組_cache.html`
- `data/staff/cache/safety_staff_安全衛生組_cache.html`
(已加入 .gitignore)

**涵蓋組別**:
- 環境保護暨安全衛生中心（中心主任）
- 環境保護組（組長、技術師、技工、事務助理員、行政組員）
- 安全衛生組（組長、技術師、副技術師、專任助理）

**資料結構**:
```json
{
  "name": "林正坤",
  "position": "組長",
  "department": "環境保護暨安全衛生中心",
  "section": "安全衛生組",
  "phone": "(04)2284-0589#10",
  "email": "cklin93@nchu.edu.tw",
  "deputy": "蔡珮瑧",
  "responsibilities": "- 制訂職業災害防止計畫\n- 規劃職業安全衛生工作\n- ...",
  "certifications": "甲種職業安全衛生業務主管"
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱
- `department`: 所屬單位（固定為「環境保護暨安全衛生中心」）
- `section`: 所屬組別（從頁面 HTML 中自動解析：環境保護暨安全衛生中心 / 環境保護組 / 安全衛生組）
- `phone`: 連絡電話（含分機，格式如 `(04)2284-0589#10`）
- `email`: 電子信箱
- `deputy`: 職務代理人（逗號分隔）
- `responsibilities`: 職掌（每項前綴 `- `，換行分隔）
- `certifications`: 證照及資格（可能為空）

**執行腳本**: `runners/run_safety_staff.py`

**總人數**: 12 位（中心主任 1、環境保護組 5、安全衛生組 6）

**特殊處理**:
- 每組各對應一個獨立 URL，以 `title_id` 參數區分組別
- 每位人員對應一個 `<table class="meet02">` 元素；組別名稱從表頭 `<div>` 文字「組別 ： 姓名 職稱」中自動解析
- 職掌從 `<ul><li>` 清單轉為換行格式
- `certifications` 欄位依人員不同可能為空或包含多項國際認證

---

### 25. 產學研鏈結中心 (GCAIC Staff)

**檔案**: `scrapers/gcaic_staff.py`

**資料來源**: [https://www.gcaic.nchu.edu.tw/allmember-introduction.php?did=1&id=320](https://www.gcaic.nchu.edu.tw/allmember-introduction.php?did=1&id=320)

**輸出**: `data/staff/gcaic/gcaic_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/gcaic_staff_cache.html` (已加入 .gitignore)

**涵蓋組別**:
- 產學長、產學合作策略指導專家（無組別）
- 中心主任室（綜合業務）
- 創業育成組（校本部育成 / 中科育成 / 南投校區 / 興創基地）
- 專利技轉組（專利 / 技術移轉）
- 產學推動組
- 科研產業化平台

**資料結構**:
```json
{
  "name": "張麗月",
  "position": "",
  "department": "產學研鏈結中心",
  "section": "創業育成組(校本部育成)",
  "phone": "校本部04-22840872 分機：112",
  "fax": "04-22872038",
  "email": "li.yueh@nchu.edu.tw",
  "office": "校本部育成大樓一樓辦公室",
  "deputy": "",
  "responsibilities": "- 1.校本部育成招商、進駐資料審查業務...\n- 2.辦理育成推廣推動委員會會議。\n- ..."
}
```

**資料欄位**:
- `name`: 姓名
- `position`: 職稱（高層主管有此欄，一般行政人員可能為空）
- `department`: 所屬單位（固定為「產學研鏈結中心」）
- `section`: 所屬組別（含子組，如「創業育成組(中科育成)」）
- `phone`: 連絡電話（含分機及校區資訊）
- `fax`: 傳真號碼（可能為空）
- `email`: 電子信箱
- `office`: 辦公室位置（已去除 Google 地圖連結文字）
- `deputy`: 職務代理人（可能為空）
- `responsibilities`: 業務職掌（每項前綴 `- `，換行分隔）

**執行腳本**: `runners/run_gcaic_staff.py`

**總人數**: 26 位

**特殊處理**:
- h3 標題有三種格式：①職稱在外側文字、②組別在外側文字（span 含 姓名職稱）、③全部在 span 內（組別 姓名 職稱）
- 組別判斷：h3 外側文字含有「組」「室」「平台」「中心」「基地」等關鍵字時視為組別名稱，否則視為職稱
- 聯絡資訊分散於 `<p>`、`<li>`、`<li class="MsoListParagraph">` 等多種標籤
- 職掌可能為 `<ol><li>` 有序清單或 `<p>` 段落文字
- Google 地圖連結文字自動移除，只保留位置描述

---

### 26. 健康與諮商中心院系所專輔人員 (HAC Counselor Staff)

**檔案**: `scrapers/hac_counselor_staff.py`

**資料來源**: [https://www.osa.nchu.edu.tw/osa/hac/js/service.php?op=list_college](https://www.osa.nchu.edu.tw/osa/hac/js/service.php?op=list_college)

**輸出**: `data/staff/hac/hac_counselor_staff.json`

**更新頻率**: 可手動執行立即更新

**HTML 快取**: `data/staff/cache/hac_counselor_staff_cache.html` (已加入 .gitignore)

**涵蓋範圍**: 全校 12 個學院的所有科系所學程專輔人員

**資料結構**:
```json
{
  "metadata": {
    "last_updated": "2026-02-04T06:53:38.780610",
    "total_count": 103,
    "data_source": "https://www.osa.nchu.edu.tw/osa/hac/js/service.php?op=list_college",
    "counseling_duties": [
      {
        "title": "轉銜學生之追蹤輔導",
        "description": "針對有持續輔導需求學生於入學後提供追蹤關懷評估..."
      }
    ]
  },
  "data": [
    {
      "college": "文學院",
      "department": "中文系",
      "counselor_name": "湯必果",
      "phone": "04-22840241轉28",
      "extension": "校內分機241轉28",
      "office_location": "健康與諮商中心"
    }
  ]
}
```

**資料欄位**:
- `college`: 學院名稱
- `department`: 科系名稱
- `counselor_name`: 專輔人員姓名
- `phone`: 完整電話號碼（含主線和分機）
- `extension`: 校內分機（格式化）
- `office_location`: 辦公地點（固定為「健康與諮商中心」）

**執行腳本**: `runners/run_hac_counselor_staff.py`

**總資料數**: 103 筆（涵蓋全校所有科系所學程）

**專輔人員**: 8 位（7 位諮商心理師 + 1 位社工師）

**特殊處理**:
- 同時爬取聯絡人資料 API 和主頁面
- 解析院系專輔人員輔導工作項目（5 個項目）
- 使用正則表達式解析專輔人員姓名和分機
- 支援 rowspan 表格結構解析
- 自動組合完整電話號碼
- HTML 快取機制加速開發（聯絡人資料和主頁面分別快取）
- 輔導工作項目存放於 metadata 中，作為通用資訊

---

### 27. 領域模組課程 (Domain Module Courses)

**檔案**: `scrapers/domain_modules_scraper.py`

**資料來源**: [https://oaa.nchu.edu.tw/zh-tw/unit-page-p.342/page-list.2923](https://oaa.nchu.edu.tw/zh-tw/unit-page-p.342/page-list.2923)

**輸出**: `data/modules/domain_modules.json`

**更新頻率**: 手動執行（模組資料異動時）

**HTML 快取**: `data/modules/domain_modules_cache/`（已加入 .gitignore）

**涵蓋範圍**: 全校 9 個學院的所有領域模組課程（93 個模組）

**資料結構**:
```json
{
  "metadata": {
    "last_updated": "2026-03-19T04:42:12.748253",
    "total_count": 93,
    "data_source": "https://oaa.nchu.edu.tw/...",
    "規劃要點說明": { "1": "U-學士課程...", ... }
  },
  "rules": {
    "title": "L3-28國立中興大學領域模組實施要點",
    "articles": { "1": "條文內容...", ... },
    "full_text": "完整條文..."
  },
  "data": {
    "電機工程學系_U64-D01_半導體": {
      "基本資訊": {
        "中文": "半導體",
        "英文": "Semiconductor",
        "模組代碼": "U64-D01",
        "學院": "電機資訊學院",
        "主責教學單位": "電機工程學系",
        "召集人": { "召集人姓名": "電機工程學系" },
        "領域模組預計開始施行時間": "113學年度第1學期"
      },
      "架構計畫": {
        "學習目標與 預期學習效益": "...",
        "修課指引": "..."
      },
      "模組總表": {
        "課程規劃內容": [
          {
            "課程名稱_中文": "半導體元件",
            "課程名稱_英文": "Semiconductor Devices",
            "規劃要點": { "1": "U", "2": "A", "3": "E", "4": "S", "5": "3", "6": "2" },
            "開課單位": "電機工程學系",
            "備註": ""
          }
        ],
        "認證要求": {
          "取得認證需修習總課程數": "4",
          "取得認證需修習總學分數": "12"
        }
      },
      "超連結": "https://oaa.nchu.edu.tw/..."
    }
  }
}
```

**特殊處理**:
- 支援多頁分頁，自動爬取各學院下所有模組頁面
- 主責教學單位取自頁面 h2 標題（而非表格欄位），確保使用全名而非縮寫
- 模組代碼（如 `U64-D01`）從 h2 以正則表達式提取，作為唯一識別碼
- 支援 rowspan 備註欄的跨課程資料 carry-over
- 實施要點條文從獨立的 `data/rules/oaa_regulations.json` 合併寫入
- HTML 快取加速重複執行，需清除快取才會重新爬取

**執行腳本**: `runners/run_domain_modules.py`

---

### 28. 雙聯學位計畫 (Dual Degree Program)

**檔案**: `scrapers/dual_degree_scraper.py`

**資料來源**:
- 締約說明: [https://www.oia.nchu.edu.tw/.../7-3-1-agreement-signing-tw](https://www.oia.nchu.edu.tw/index.php/zh/7-partnership-with-nchu-tw/7-3-dual-degree-program-tw/7-3-1-agreement-signing-tw)
- 締約學校: [https://www.oia.nchu.edu.tw/.../7-3-2-list-of-partner-universities-tw](https://www.oia.nchu.edu.tw/index.php/zh/7-partnership-with-nchu-tw/7-3-dual-degree-program-tw/7-3-2-list-of-partner-universities-of-dual-degree-program-tw)

**輸出**: `data/oia/dual_degree.json`

**更新頻率**: 手動執行（締約資料異動時）

**HTML 快取**: `data/oia/dual_degree_cache/`（已加入 .gitignore）

**涵蓋範圍**: 雙聯學位締約學校（52 筆）與 3+X 學位合約學校（3 筆），共 55 筆，跨美洲、亞洲、歐洲、大洋洲

**資料結構**:
```json
{
  "metadata": {
    "last_updated": "2026-03-24T13:52:10",
    "total_count": 55,
    "data_source": "https://www.oia.nchu.edu.tw/..."
  },
  "info": {
    "sections": { "一、締約對象之評估": "...", "二、合約內容": "...", "三、注意事項": "..." },
    "regulations": [{ "title": "國立中興大學辦理跨國雙學位制實施辦法", "url": "..." }]
  },
  "data": [
    {
      "program_type": "dual_degree",
      "洲屬": "亞洲",
      "簽約日期": "2019.09",
      "到期日": "2024.09",
      "國家": "日本",
      "學校名稱": "佐賀大學",
      "學位": "碩士",
      "系所": "農藝系",
      "已過期": false
    }
  ]
}
```

**特殊處理**:
- 表格含 rowspan 合併欄位（洲屬、國家），以 grid 展開演算法正確還原每列完整資料
- 部分學校名稱因 rowspan 導致包含國家前綴，自動去除以確保欄位乾淨
- 「已過期」旗標從系所欄的括號標記解析，並從原始文字移除
- 兩個表格（雙聯學位 / 3+X 學位）以 `program_type` 欄位區分

**執行腳本**: `runners/run_dual_degree.py`

---

### 29. 姊妹校（締約學校）(Partner Universities)

**檔案**: `scrapers/partner_universities_scraper.py`

**資料來源**: [https://www.oia.nchu.edu.tw/.../7-2-5-partner-universities-search-tw](https://www.oia.nchu.edu.tw/index.php/zh/7-partnership-with-nchu-tw/7-2-list-of-partner-universities-tw/7-2-5-partner-universities-search-tw)

**輸出**: `data/oia/partner_universities.json`

**涵蓋範圍**: 全球 445 所獨立締約學校（共 1154 筆合作關係），跨亞洲（247 所）、歐洲（103 所）、美洲（82 所）、大洋洲（13 所）

**資料結構**:
```json
{
  "metadata": { "last_updated": "...", "total_count": 1154 },
  "data": [
    {
      "洲別": "亞洲",
      "continent": "Asia",
      "國家": "日本",
      "country": "Japan",
      "學校名稱": "日本千葉大學園藝學院",
      "institution": "Chiba University",
      "合作項目": "交換學生",
      "program": "Student Exchange",
      "本校合作範圍": "農資學院",
      "nchu_unit": "College of Agriculture",
      "簽約時間": "2005",
      "學校網址": "https://www.chiba-u.ac.jp/"
    }
  ]
}
```

**特色**: 資料來源為 CSV 直接下載（非 HTML 爬蟲），雙語欄位（中英文各一欄）

**執行腳本**: `runners/run_partner_universities.py`

---

### 30. 教學計畫申請 (CDTL Applications)

**檔案**: `scrapers/cdtl_applications_scraper.py`

**資料來源**: [https://cdtl.nchu.edu.tw/2019application/index.php](https://cdtl.nchu.edu.tw/2019application/index.php)

**輸出**: `data/cdtl/cdtl_applications.json`

**涵蓋範圍**: 15 個教學計畫申請項目，分教師計畫（9 個）與學生計畫（6 個）

**資料結構**:
```json
{
  "metadata": { "last_updated": "...", "total_count": 15 },
  "data": [
    {
      "category": "教師計畫",
      "name": "問題導向學習計畫",
      "english_name": "Problem-Based Learning",
      "info": {
        "申請期間": "自114年12月19日起至115年1月12日止",
        "執行期間": "計畫執行配合申請之當學期課程期間",
        "適用對象": "本校114-2學期開設之日間學士班課程",
        "注意事項": "詳閱計畫內容"
      },
      "files": [
        { "name": "徵件說明", "url": "https://cdtl.nchu.edu.tw/2019application/FileUpload/..." },
        { "name": "申請文件", "url": "https://cdtl.nchu.edu.tw/2019application/FileUpload/..." }
      ],
      "apply_url": "https://cdtl.nchu.edu.tw/2019application/PBL_application.php"
    }
  ]
}
```

**執行腳本**: `runners/run_cdtl_applications.py`

---

## Cron Jobs 設定

### 自動更新排程

所有定時任務的定義檔案位於 `scripts/` 目錄：

| Crontab 檔案 | 爬蟲任務 | 更新頻率 | 輸出日誌 |
|-------------|---------|---------|---------|
| `crontab_school_activities_news` | 學校活動新聞 | 每小時整點 | `logs/cron_scrapers.log` |
| `crontab_library_activities_news` | 圖書館活動新聞 | 每小時整點 | `logs/cron_scrapers.log` |
| `crontab_library_instruction_service` | 圖書館研習服務 | 每小時整點 | `logs/cron_scrapers.log` |
| `crontab_library_hours` | 圖書館開館時間 | 每日 8:00 和 16:00 | `logs/cron_scrapers.log` |
| `crontab_unified_activities` | 統一活動資料 | 每小時 5 分 | `logs/cron_unify_activities.log` |
| `crontab_oaa_staff` | 教務處職員資料 | 每月 1 號凌晨 2:00 | `logs/cron_oaa_staff.log` |
| `crontab_oaa_forms` | 教務處文件表單 | 每日早上 8:30 | `logs/cron_oaa_forms.log` |

**時間安排說明**:
- 學校活動、圖書館活動、研習服務都在每小時整點同時執行
- 圖書館開館時間每日更新兩次（早上 8:00 和下午 4:00），因為開館時間變動較少
- 統一活動資料在爬蟲執行後 5 分鐘執行，確保合併最新資料
- **教務處職員資料每月更新一次**（職員異動不頻繁，建議在學期初手動執行確保最新）
- **教務處文件表單每日早上 8:30 更新**（確保表單資訊即時更新）

### 安裝 Cron Jobs

使用提供的安裝腳本自動設定所有排程任務：

```bash
# 從專案根目錄執行
bash scripts/install_cronjobs.sh
```

**安裝流程**:
1. 腳本會提示輸入專案的絕對路徑
2. 自動驗證路徑是否有效
3. 替換 `__PROJECT_PATH__` 佔位符為實際路徑
4. 檢查現有 crontab，只新增缺少的任務
5. 安全執行，可重複運行

**驗證安裝**:
```bash
# 查看當前的 crontab 設定
crontab -l | grep library

# 檢查日誌輸出
tail -f logs/cron_school_activities_news.log
```

### 手動管理 Cron Jobs

```bash
# 編輯 crontab
crontab -e

# 移除所有 cron jobs
crontab -r

# 移除特定任務（先列出，再手動編輯刪除）
crontab -e
```

---

## 手動執行爬蟲

所有爬蟲都可以手動執行，用於測試或立即更新資料。

### 執行單一爬蟲

```bash
# 使用 uv (推薦)
uv run python runners/run_school_activities.py
uv run python runners/run_library_activities_news.py
uv run python runners/run_library_instruction_service.py
uv run python runners/run_library_hours.py

# 或使用虛擬環境的 Python
.venv/bin/python runners/run_school_activities.py
```

### 執行 OAA 職員資料爬蟲

```bash
# 爬取所有 7 個單位
uv run python runners/run_all_oaa_staff.py

# 爬取單一單位（預設為註冊組）
uv run python runners/run_oaa_staff.py

# 合併所有單位資料
uv run python scripts/unify_oaa_staff.py
```

### 執行 OAA 文件表單爬蟲

```bash
# 爬取所有教務處表單文件（共 17 頁，約 165 個文件）
uv run python runners/run_oaa_forms.py
```

### 統一活動資料

在所有活動相關爬蟲執行完畢後，需要執行統一腳本：

```bash
uv run python scripts/unify_activities.py
```

### 執行雙聯學位爬蟲

```bash
uv run python runners/run_dual_degree.py
```

### 執行姊妹校爬蟲

```bash
uv run python runners/run_partner_universities.py
```

### 執行教學計畫申請爬蟲

```bash
uv run python runners/run_cdtl_applications.py
```

---

## 開發新爬蟲

### 步驟 1: 創建爬蟲類別

繼承 `BaseScraper` 並實作必要方法：

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""爬取 XXX 資料"""

from typing import List, Dict
from bs4 import BeautifulSoup
from .base_scraper import BaseScraper

class YourScraper(BaseScraper):
    """XXX 資料爬蟲"""

    def __init__(self):
        super().__init__(
            source_url="https://example.com/data",
            output_filename="your_data.json",
            data_dir="subdirectory",  # 輸出到 data/subdirectory/
            cache_hours=1  # 快取 1 小時
        )

    def scrape(self) -> str:
        """
        爬取網頁內容
        回傳: HTML 字串或 API 回應
        """
        html = self.fetch_page(self.source_url)
        if not html:
            return ""
        return html

    def parse(self, raw_data: str) -> List[Dict]:
        """
        解析爬取的資料
        參數: raw_data - scrape() 回傳的內容
        回傳: 結構化資料列表
        """
        if not raw_data:
            return []

        soup = BeautifulSoup(raw_data, 'html.parser')
        results = []

        # 實作你的解析邏輯
        items = soup.find_all('div', class_='item')
        for item in items:
            data = {
                'title': item.find('h2').get_text(strip=True),
                'content': item.find('p').get_text(strip=True),
                # ... 其他欄位
            }
            results.append(data)

        return results
```

### 步驟 2: 創建執行腳本

在 `runners/` 目錄下創建執行腳本：

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""執行 XXX 爬蟲"""

import sys
import os
import logging

# 設定日誌
log_dir = os.path.join(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')), 'logs')
os.makedirs(log_dir, exist_ok=True)
log_file_path = os.path.join(log_dir, f"{os.path.basename(__file__).replace('.py', '.log')}")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file_path, mode='a', encoding='utf-8')
    ]
)

# 匯入爬蟲
try:
    from scrapers.your_scraper import YourScraper
except ImportError:
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from scrapers.your_scraper import YourScraper

def main():
    """主函式"""
    logging.info("開始更新 XXX 資料...")
    try:
        scraper = YourScraper()
        scraper.update()  # 使用自動快取檢查
        # 或 scraper.force_update()  # 強制更新
        logging.info("XXX 資料更新成功。")
        sys.exit(0)
    except Exception as e:
        logging.error(f"爬取過程中發生錯誤: {e}", exc_info=True)
        sys.exit(1)

if __name__ == '__main__':
    main()
```

### 步驟 3: 測試爬蟲

```bash
# 手動執行測試
uv run python runners/run_your_scraper.py

# 檢查輸出
cat data/subdirectory/your_data.json

# 檢查日誌
cat logs/run_your_scraper.log
```

### 步驟 4: 設定 Cron Job (選用)

創建 crontab 檔案 `scripts/crontab_your_scraper`:

```bash
# 每小時的第 X 分鐘執行
X * * * * cd __PROJECT_PATH__ && .venv/bin/python runners/run_your_scraper.py >> logs/cron_your_scraper.log 2>&1
```

重新執行 `bash scripts/install_cronjobs.sh` 安裝新任務。

---

## HTML 快取管理

某些爬蟲會保存 HTML 快取檔案以供開發和除錯使用：

- **圖書館開館時間**: `data/library/library_hours_cache.html`
- **OAA 職員資料**: `data/staff/cache/oaa_staff_*_cache.html`
- **OAA 文件表單**: `data/forms/oaa_forms_cache/page_*.html`

這些快取檔案已加入 `.gitignore`，不會被提交到版本控制。

### 使用 HTML 快取的優點

1. **避免被封鎖**: 開發時不需要重複請求伺服器
2. **加速開發**: 直接讀取本地檔案進行解析測試
3. **保留歷史**: 可比對不同時期的網頁結構變化

### 實作範例 (參考 `library_hours.py`)

```python
def scrape(self) -> str:
    # 檢查快取
    if self.html_cache_path.exists():
        logger.info(f"使用快取的 HTML: {self.html_cache_path}")
        with open(self.html_cache_path, 'r', encoding='utf-8') as f:
            return f.read()

    # 爬取新資料
    html = self.fetch_page(self.source_url)

    # 儲存快取
    if html:
        with open(self.html_cache_path, 'w', encoding='utf-8') as f:
            f.write(html)
        logger.info(f"HTML 已快取至: {self.html_cache_path}")

    return html
```

---

## 疑難排解

### 爬蟲執行失敗

**檢查日誌**:
```bash
tail -f logs/cron_*.log
tail -f logs/run_*.log
```

**常見問題**:
1. **網路連線問題**: 檢查伺服器網路狀態
2. **網頁結構改變**: 更新解析邏輯以符合新的 HTML 結構
3. **權限問題**: 確認 `data/` 和 `logs/` 目錄有寫入權限
4. **路徑錯誤**: 確認 crontab 中的 `__PROJECT_PATH__` 已正確替換

### Cron Job 未執行

```bash
# 檢查 cron 服務狀態
sudo systemctl status cron  # Linux
# 或
sudo launchctl list | grep cron  # macOS

# 檢查 crontab 設定
crontab -l

# 檢查系統日誌
grep CRON /var/log/syslog  # Linux
```

### 資料格式錯誤

1. 手動執行爬蟲並檢查輸出
2. 驗證 JSON 格式: `python -m json.tool data/path/to/file.json`
3. 檢查 `metadata` 是否正確記錄

---

## 總結

本專案的爬蟲系統提供：

- ✅ **統一架構**: 所有爬蟲繼承自 `BaseScraper`
- ✅ **自動更新**: 透過 cron jobs 定時執行
- ✅ **快取機制**: 避免不必要的重複爬取
- ✅ **錯誤處理**: 完整的日誌記錄和例外處理
- ✅ **易於擴展**: 清晰的開發流程和範例

如需更多資訊或遇到問題，請參考各爬蟲的原始碼和日誌檔案。
