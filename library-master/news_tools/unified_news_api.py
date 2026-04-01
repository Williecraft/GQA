#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FastMCP tool for searching and retrieving unified school news and announcements.
Provides student-oriented query tools for NCHU news from various sources.
註：本 API 專注於「最新消息」，如需查詢可報名活動請使用 unified_activities_api.py
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from mcp.server.fastmcp import FastMCP

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class UnifiedNews:
    """
    Provides functionality to search and query the unified news data.
    """
    def __init__(self, data_file_path="data/news/unified_news.json"):
        self.parent_dir = Path(__file__).parent.parent
        self.data_file_path = self.parent_dir / data_file_path
        self.news_data: List[Dict] = []
        self.metadata: Dict = {}
        self.timezone = ZoneInfo("Asia/Taipei")
        self.load_data()

    def load_data(self) -> bool:
        """Loads the unified news data from the JSON file."""
        try:
            if self.data_file_path.exists():
                with open(self.data_file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.news_data = data.get("data", [])
                self.metadata = data.get("metadata", {})
                if self.news_data:
                    logger.info(f"✓ Loaded {len(self.news_data)} unified news items.")
                    return True
            logger.warning(f"⚠ Unified news file not found or empty: {self.data_file_path}")
            return False
        except Exception as e:
            logger.error(f"✗ Failed to load unified news: {e}", exc_info=True)
            return False

    def _parse_news_date(self, date_str: str) -> Optional[datetime]:
        """Parse news date string into timezone-aware datetime object."""
        if not date_str:
            return None
        try:
            date_formats = ["%Y-%m-%d", "%Y/%m/%d", "%m/%d", "%m-%d"]
            for fmt in date_formats:
                try:
                    parsed_date = datetime.strptime(date_str.strip(), fmt)
                    if fmt in ["%m/%d", "%m-%d"]:
                        current_year = datetime.now(self.timezone).year
                        parsed_date = parsed_date.replace(year=current_year)
                    parsed_date = parsed_date.replace(tzinfo=self.timezone)
                    return parsed_date
                except ValueError:
                    continue
            return None
        except Exception:
            return None

    def search_news(
        self,
        keyword: str = "",
        date_range: Optional[str] = None,
        source: str = "",
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Search unified news by keyword, date range, and source.

        Args:
            keyword: Search keyword for title and content
            date_range: Date range in format "YYYY-MM-DD,YYYY-MM-DD"
            source: Filter by source (library, school, oaa)
            limit: Maximum number of results
        """
        if not self.news_data:
            return {"results": [], "total": 0, "message": "沒有新聞資料可供查詢"}

        matching_news = []
        for news in self.news_data:
            # Keyword search in title and content
            if keyword:
                title = news.get("title", "")
                content = news.get("content", "") or ""
                if keyword.strip().lower() not in (title + content).lower():
                    continue

            # Source filtering
            if source:
                news_source = news.get("source", "")
                if source.strip().lower() != news_source.lower():
                    continue

            # Date range filtering
            if date_range and "," in date_range:
                try:
                    start_date_str, end_date_str = date_range.split(",")
                    start_date = datetime.strptime(start_date_str.strip(), "%Y-%m-%d")
                    end_date = datetime.strptime(end_date_str.strip(), "%Y-%m-%d")
                    news_date_str = news.get("publish_date", "")
                    news_date = self._parse_news_date(news_date_str)
                    if not (news_date and start_date <= news_date <= end_date):
                        continue
                except (ValueError, TypeError):
                    continue

            matching_news.append(news)

        # Sort results by publish date, most recent first
        matching_news.sort(
            key=lambda x: self._parse_news_date(x.get('publish_date')) or datetime.min,
            reverse=True
        )

        return {
            "metadata": self.metadata,
            "results": matching_news[:limit],
            "total": len(matching_news),
            "showing": len(matching_news[:limit]),
        }

    def get_recent_news(self, days: Optional[int] = 7, limit: int = 5) -> Dict[str, Any]:
        """
        Get recent news. If days is specified, get news within the last N days.
        If days is None, get the latest news across all time.

        Args:
            days: Number of days to look back (None = all time, get latest news)
            limit: Maximum number of results
        """
        if not self.news_data:
            return {"results": [], "total": 0, "message": "沒有新聞資料可供查詢"}

        # Get system current date with Taiwan timezone
        today = datetime.now(self.timezone)
        logger.info(f"系統當前日期 (台灣時區 UTC+8): {today.strftime('%Y-%m-%d %H:%M:%S %Z')}")

        if days is None:
            # Get latest news across all time (equivalent to old get_latest_news)
            sorted_news = sorted(
                self.news_data,
                key=lambda x: self._parse_news_date(x.get('publish_date')) or datetime.min,
                reverse=True
            )
            limited_results = sorted_news[:limit]

            return {
                "metadata": self.metadata,
                "system_date": today.strftime('%Y-%m-%d %H:%M:%S %Z (UTC+8)'),
                "timezone": "Asia/Taipei (台灣標準時間)",
                "results": limited_results,
                "total": len(self.news_data),
                "showing": len(limited_results),
                "mode": "latest"
            }
        else:
            # Get news within the last N days
            past_date = today - timedelta(days=days)

            recent_news = []
            for news in self.news_data:
                news_date = self._parse_news_date(news.get("publish_date", ""))
                if news_date and past_date <= news_date <= today:
                    recent_news.append(news)

            recent_news.sort(
                key=lambda x: self._parse_news_date(x.get("publish_date")) or datetime.min,
                reverse=True
            )
            limited_results = recent_news[:limit]

            return {
                "metadata": self.metadata,
                "system_date": today.strftime('%Y-%m-%d %H:%M:%S %Z (UTC+8)'),
                "timezone": "Asia/Taipei (台灣標準時間)",
                "results": limited_results,
                "total": len(recent_news),
                "showing": len(limited_results),
                "date_range": f"{past_date.strftime('%Y-%m-%d')} 到 {today.strftime('%Y-%m-%d')}",
                "mode": "recent"
            }

    def get_news_by_source(
        self,
        source: str,
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Get news filtered by source.

        Args:
            source: Source name (library, school, oaa)
            limit: Maximum number of results
        """
        if not self.news_data:
            return {"results": [], "total": 0, "message": "沒有新聞資料可供查詢"}

        matching_news = []
        for news in self.news_data:
            if news.get("source", "").lower() == source.strip().lower():
                matching_news.append(news)

        matching_news.sort(
            key=lambda x: self._parse_news_date(x.get('publish_date')) or datetime.min,
            reverse=True
        )

        source_name_map = {
            "library": "圖書館",
            "school": "學校公告",
            "oaa": "教務處"
        }

        return {
            "metadata": self.metadata,
            "results": matching_news[:limit],
            "total": len(matching_news),
            "showing": len(matching_news[:limit]),
            "source": source,
            "source_name": source_name_map.get(source.lower(), source)
        }


# Initialize the tool
unified_news_service = UnifiedNews()
mcp = FastMCP("nchu_unified_news")

@mcp.tool()
def unified_news_search(
    keyword: str = "",
    date_range: str = "",
    source: str = "",
    limit: int = 5
) -> str:
    """
    搜尋中興大學最新消息（圖書館、學校公告、教務處）

    Args:
        keyword: 搜尋關鍵字（在標題和內容中搜尋）
        date_range: 日期範圍，格式為 "YYYY-MM-DD,YYYY-MM-DD"
        source: 來源篩選（可選：library=圖書館, school=學校公告, oaa=教務處）
        limit: 最多回傳幾筆結果（預設5筆）

    Returns:
        JSON格式的新聞清單，每則新聞包含：id、source(來源)、source_name(來源名稱)、title(標題)、
        content(內容)、link(連結)、publish_date(發布日期)、images(圖片URL列表)、details(詳細資訊)等
    """
    try:
        results = unified_news_service.search_news(
            keyword=keyword,
            date_range=date_range,
            source=source,
            limit=limit
        )
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error in unified_news_search: {e}", exc_info=True)
        return json.dumps({"error": str(e), "results": [], "total": 0}, ensure_ascii=False, indent=2)

@mcp.tool()
def unified_news_get_recent(days: int = 7, limit: int = 5) -> str:
    """
    取得最近N天的新聞，或取得最新消息（跨所有時間）

    Args:
        days: 往前查詢幾天（預設7天）。設定為 0 可取得最新消息（跨所有時間）
        limit: 最多回傳幾筆結果（預設5筆）

    Returns:
        JSON格式的新聞清單，包含 mode 欄位表示查詢模式
    """
    try:
        # 當 days=0 時，視為查詢最新消息（跨所有時間）
        query_days = None if days == 0 else days
        results = unified_news_service.get_recent_news(days=query_days, limit=limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error in unified_news_get_recent: {e}", exc_info=True)
        return json.dumps({"error": str(e), "results": [], "total": 0}, ensure_ascii=False, indent=2)

@mcp.tool()
def unified_news_get_by_source(source: str, limit: int = 5) -> str:
    """
    依來源篩選新聞

    Args:
        source: 來源（library=圖書館, school=學校公告, oaa=教務處）
        limit: 最多回傳幾筆結果（預設5筆）

    Returns:
        JSON格式的新聞清單
    """
    try:
        results = unified_news_service.get_news_by_source(source=source, limit=limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error in unified_news_get_by_source: {e}", exc_info=True)
        return json.dumps({"error": str(e), "results": [], "total": 0}, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    mcp.run(transport="stdio")
