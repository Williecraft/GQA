#!/usr/bin/env python3
"""
統一快訊資料格式轉換程式
將三個不同來源的快訊資料整理成統一格式

資料來源:
1. library_news.json - 圖書館最新消息
2. school_news.json - 學校最新消息
3. oaa_news.json - 教務處最新消息

輸出: data/news/unified_news.json
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

# 將 project root 加入 path 以便 import utils
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import get_logger

logger = get_logger("unify_news")


def get_project_root() -> Path:
    """取得專案根目錄"""
    return Path(__file__).parent.parent


def normalize_date(date_str: Optional[str]) -> Optional[str]:
    """正規化日期格式為 YYYY-MM-DD"""
    if not date_str:
        return None
    try:
        for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"]:
            try:
                dt = datetime.strptime(date_str, fmt)
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                continue
        return date_str
    except Exception:
        return None


def extract_id_from_url(url: Optional[str], param_name: str = "Key") -> Optional[str]:
    """從URL中提取ID參數"""
    if not url:
        return None
    try:
        from urllib.parse import urlparse, parse_qs
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        return params.get(param_name, [None])[0]
    except:
        return None


def process_library_news(file_path: Path) -> List[Dict[str, Any]]:
    """處理圖書館最新消息"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    news_items = []
    for idx, item in enumerate(data.get("data", []), 1):
        # 從 link 中提取 Key 參數作為 ID
        link = item.get("link")
        key_id = extract_id_from_url(link, "Key")
        news_id = f"lib_news_{key_id}" if key_id else f"lib_news_{idx}"

        # 只保留該來源特有的欄位到 details
        details = {}
        if item.get("author"):
            details["author"] = item.get("author")
        if item.get("event_date"):
            details["event_date"] = normalize_date(item.get("event_date"))
        if item.get("event_time"):
            details["event_time"] = item.get("event_time")
        if item.get("location"):
            details["location"] = item.get("location")

        news_item = {
            "id": news_id,
            "source": "library",
            "source_name": "圖書館",
            "title": item.get("title"),
            "content": item.get("content", ""),
            "link": link,
            "publish_date": normalize_date(item.get("publish_date")),
            "images": item.get("images", []),
            "details": details
        }
        news_items.append(news_item)

    logger.info(f"✓ 處理 library_news: {len(news_items)} 筆")
    return news_items


def process_school_news(file_path: Path) -> List[Dict[str, Any]]:
    """處理學校最新消息"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    news_items = []
    for idx, item in enumerate(data.get("data", []), 1):
        # 從 link 中提取最後的 id 參數作為 ID
        link = item.get("link")
        url_id = None
        if link:
            try:
                url_id = link.rstrip('/').split('/')[-1]
            except:
                pass
        news_id = f"school_news_{url_id}" if url_id else f"school_news_{idx}"

        # 將學校新聞特有的欄位放到 details
        details = {}
        if item.get("event_date"):
            details["event_date"] = normalize_date(item.get("event_date"))
        if item.get("event_time"):
            details["event_time"] = item.get("event_time")
        if item.get("location"):
            details["location"] = item.get("location")

        news_item = {
            "id": news_id,
            "source": "school",
            "source_name": "學校公告",
            "title": item.get("title"),
            "content": item.get("content", ""),
            "link": link,
            "publish_date": normalize_date(item.get("publication_date")),
            "images": item.get("images", []),
            "details": details
        }
        news_items.append(news_item)

    logger.info(f"✓ 處理 school_news: {len(news_items)} 筆")
    return news_items


def process_oaa_news(file_path: Path) -> List[Dict[str, Any]]:
    """處理教務處最新消息"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    news_items = []
    for item in data.get("data", []):
        # 教務處新聞特有的欄位放到 details
        details = {}
        if item.get("unit"):
            details["unit"] = item.get("unit")
        if item.get("category"):
            details["category"] = item.get("category")

        news_item = {
            "id": item.get("id"),
            "source": "oaa",
            "source_name": "教務處",
            "title": item.get("title"),
            "content": item.get("content", ""),
            "link": item.get("link"),
            "publish_date": normalize_date(item.get("publish_date")),
            "images": item.get("images", []),
            "details": details
        }
        news_items.append(news_item)

    logger.info(f"✓ 處理 oaa_news: {len(news_items)} 筆")
    return news_items


def unify_news():
    """統一所有快訊資料"""
    logger.info("=" * 60)
    logger.info("開始統一快訊資料...")
    logger.info("=" * 60)

    project_root = get_project_root()
    data_dir = project_root / "data" / "news"

    # 處理三個來源
    news_items = []
    news_items.extend(process_library_news(
        data_dir / "library_news.json"
    ))
    news_items.extend(process_school_news(
        data_dir / "school_news.json"
    ))
    news_items.extend(process_oaa_news(
        data_dir / "oaa_news.json"
    ))

    # 按發布日期排序 (最新的在前)
    def get_sort_date(news):
        date = news.get("publish_date")
        if date:
            try:
                return datetime.strptime(date, "%Y-%m-%d")
            except:
                pass
        return datetime.min

    news_items.sort(key=get_sort_date, reverse=True)
    logger.info(f"已按日期排序 {len(news_items)} 筆快訊")

    # 建立統一資料結構
    unified_data = {
        "metadata": {
            "last_updated": datetime.now().isoformat(),
            "total_count": len(news_items),
            "sources": [
                "library",
                "school",
                "oaa"
            ],
            "description": "統一格式的中興大學快訊資料"
        },
        "data": news_items
    }

    # 儲存統一資料並觸發熱重載
    from utils.unify_helpers import save_unified_data_with_hot_reload

    output_path = data_dir / "unified_news.json"
    output_path = save_unified_data_with_hot_reload(output_path, unified_data)

    # 統計資訊
    source_counts = {}
    for news in news_items:
        source = news.get("source", "unknown")
        source_counts[source] = source_counts.get(source, 0) + 1

    logger.info("=" * 60)
    logger.info(f"✅ 統一完成! 總共 {len(news_items)} 筆快訊資料")
    logger.info("各來源統計:")
    for source, count in source_counts.items():
        source_name = {
            "library": "圖書館",
            "school": "學校公告",
            "oaa": "教務處"
        }.get(source, source)
        logger.info(f"  - {source_name}: {count} 筆")
    logger.info(f"📁 已儲存至: {output_path}")
    logger.info(f"🕒 更新時間: {unified_data['metadata']['last_updated']}")
    logger.info("=" * 60)

    return output_path


if __name__ == "__main__":
    unify_news()
