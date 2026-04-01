#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FastMCP tool for searching and retrieving unified activity registrations.
Provides student-oriented query tools for NCHU registerable activities and workshops.
註：本 API 專注於「可報名的活動」，如需查詢最新消息請使用 unified_news_api.py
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


class UnifiedActivities:
    """
    Provides functionality to search and query the unified activities data.
    """
    def __init__(self, data_file_path="data/activities/unified_activities.json"):
        self.parent_dir = Path(__file__).parent.parent
        self.data_file_path = self.parent_dir / data_file_path
        self.activities_data: List[Dict] = []
        self.metadata: Dict = {}
        self.timezone = ZoneInfo("Asia/Taipei")
        self.load_data()

    def load_data(self) -> bool:
        """Loads the unified activities data from the JSON file."""
        try:
            if self.data_file_path.exists():
                with open(self.data_file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.activities_data = data.get("data", [])
                self.metadata = data.get("metadata", {})
                if self.activities_data:
                    logger.info(f"✓ Loaded {len(self.activities_data)} unified activities.")
                    return True
            logger.warning(f"⚠ Unified data file not found or empty: {self.data_file_path}")
            return False
        except Exception as e:
            logger.error(f"✗ Failed to load unified data: {e}", exc_info=True)
            return False

    def _parse_activity_date(self, date_str: str) -> Optional[datetime]:
        """Parse activity date string into timezone-aware datetime object."""
        if not date_str:
            return None
        try:
            date_formats = ["%Y-%m-%d", "%Y/%m/%d", "%m/%d", "%m-%d"]
            for fmt in date_formats:
                try:
                    parsed_date = datetime.strptime(date_str.strip(), fmt)
                    if fmt in ["%m/%d", "%m-%d"]:
                        # 使用時區感知的 datetime 來取得當前年份
                        current_year = datetime.now(self.timezone).year
                        parsed_date = parsed_date.replace(year=current_year)
                    # 將 naive datetime 轉換為 timezone-aware datetime (台灣時區)
                    parsed_date = parsed_date.replace(tzinfo=self.timezone)
                    return parsed_date
                except ValueError:
                    continue
            return None
        except Exception:
            return None

    def search_activities(
        self,
        keyword: str = "",
        date_range: Optional[str] = None,
        location: str = "",
        source_file: str = "",
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Search unified activity registrations by keyword, date range, location, and source.

        Args:
            keyword: Search keyword for title and content
            date_range: Date range in format "YYYY-MM-DD,YYYY-MM-DD"
            location: Filter by location
            source_file: Filter by source (library_instruction_service, emi_workshops)
            limit: Maximum number of results
        """
        if not self.activities_data:
            return {"results": [], "total": 0, "message": "沒有活動資料可供查詢"}

        matching_activities = []
        for activity in self.activities_data:
            # Keyword search in title and content
            if keyword:
                title = activity.get("title", "")
                content = activity.get("content", "") or ""
                if keyword.strip().lower() not in (title + content).lower():
                    continue

            # Location search
            if location:
                act_location = activity.get("location") or ""
                if location.strip().lower() not in act_location.lower():
                    continue

            # Source file filtering
            if source_file:
                act_source = activity.get("source_file", "")
                if source_file.strip().lower() != act_source.lower():
                    continue

            # Date range filtering
            if date_range and "," in date_range:
                try:
                    start_date_str, end_date_str = date_range.split(",")
                    start_date = datetime.strptime(start_date_str.strip(), "%Y-%m-%d")
                    end_date = datetime.strptime(end_date_str.strip(), "%Y-%m-%d")
                    activity_date_str = activity.get("event_date", "")
                    activity_date = self._parse_activity_date(activity_date_str)
                    if not (activity_date and start_date <= activity_date <= end_date):
                        continue
                except (ValueError, TypeError):
                    continue

            matching_activities.append(activity)

        # Sort results by event date, most recent first
        matching_activities.sort(
            key=lambda x: self._parse_activity_date(x.get('event_date')) or datetime.min,
            reverse=True
        )

        return {
            "metadata": self.metadata,
            "results": matching_activities[:limit],
            "total": len(matching_activities),
            "showing": len(matching_activities[:limit]),
        }

    def get_upcoming_activities(self, days: int = 30, limit: int = 5) -> Dict[str, Any]:
        """
        Get upcoming activities within the next specified days.

        Args:
            days: Number of days to look ahead
            limit: Maximum number of results
        """
        if not self.activities_data:
            return {"results": [], "total": 0, "message": "沒有活動資料可供查詢"}

        # Get system current date with Taiwan timezone
        today = datetime.now(self.timezone)
        logger.info(f"系統當前日期 (台灣時區 UTC+8): {today.strftime('%Y-%m-%d %H:%M:%S %Z')}")
        future_date = today + timedelta(days=days)

        upcoming_activities = []
        for act in self.activities_data:
            act_date = self._parse_activity_date(act.get("event_date", ""))
            if act_date and today <= act_date <= future_date:
                upcoming_activities.append(act)

        upcoming_activities.sort(
            key=lambda x: self._parse_activity_date(x.get("event_date")) or datetime.min
        )
        limited_results = upcoming_activities[:limit]

        return {
            "metadata": self.metadata,
            "system_date": today.strftime('%Y-%m-%d %H:%M:%S %Z (UTC+8)'),
            "timezone": "Asia/Taipei (台灣標準時間)",
            "results": limited_results,
            "total": len(upcoming_activities),
            "showing": len(limited_results),
            "date_range": f"{today.strftime('%Y-%m-%d')} 到 {future_date.strftime('%Y-%m-%d')}"
        }

    def get_activities_with_registration_available(
        self,
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Get activities that still have registration slots available.

        Args:
            limit: Maximum number of results
        """
        if not self.activities_data:
            return {"results": [], "total": 0, "message": "沒有活動資料可供查詢"}

        available_activities = []
        for activity in self.activities_data:
            details = activity.get("details", {})
            reg_info = details.get("registration_info", "")

            # Check if registration info indicates availability (contains "尚有" or a number)
            if reg_info and ("尚有" in reg_info or any(char.isdigit() for char in reg_info)):
                if "額滿" not in reg_info:
                    available_activities.append(activity)

        # Sort by event date
        available_activities.sort(
            key=lambda x: self._parse_activity_date(x.get('event_date')) or datetime.min
        )

        return {
            "metadata": self.metadata,
            "results": available_activities[:limit],
            "total": len(available_activities),
            "showing": len(available_activities[:limit]),
        }


# Initialize the tool
unified_activities_service = UnifiedActivities()
mcp = FastMCP("nchu_unified_activities")

@mcp.tool()
def unified_activities_search(
    keyword: str = "",
    date_range: str = "",
    location: str = "",
    source_file: str = "",
    limit: int = 5
) -> str:
    """
    搜尋中興大學可報名的活動（圖書館研習課程、EMI工作坊、演講活動）

    Args:
        keyword: 搜尋關鍵字（在標題和內容中搜尋）
        date_range: 日期範圍，格式為 "YYYY-MM-DD,YYYY-MM-DD"
        location: 地點篩選（例如："圖書館"、"線上"）
        source_file: 來源篩選（可選：library_instruction_service, emi_workshops）
        limit: 最多回傳幾筆結果（預設5筆）

    Returns:
        JSON格式的活動清單，每個活動包含：title(標題)、content(內容)、event_date(活動日期)、
        event_time(活動時間)、location(地點)、link(原始活動連結)、images(活動圖片URL列表)等資訊
    """
    try:
        results = unified_activities_service.search_activities(
            keyword=keyword,
            date_range=date_range,
            location=location,
            source_file=source_file,
            limit=limit
        )
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error in unified_activities_search: {e}", exc_info=True)
        return json.dumps({"error": str(e), "results": [], "total": 0}, ensure_ascii=False, indent=2)

@mcp.tool()
def unified_activities_get_upcoming(days: int = 30, limit: int = 5) -> str:
    """
    取得即將舉辦的可報名活動（未來N天內）

    Args:
        days: 往後查詢幾天（預設30天）
        limit: 最多回傳幾筆結果（預設5筆）

    Returns:
        JSON格式的即將舉辦活動清單，每個活動包含：title(標題)、content(內容)、event_date(活動日期)、
        event_time(活動時間)、location(地點)、link(原始活動連結)、images(活動圖片URL列表)等資訊
    """
    try:
        results = unified_activities_service.get_upcoming_activities(days=days, limit=limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error in unified_activities_get_upcoming: {e}", exc_info=True)
        return json.dumps({"error": str(e), "results": [], "total": 0}, ensure_ascii=False, indent=2)

@mcp.tool()
def unified_activities_get_available(limit: int = 5) -> str:
    """
    取得還有報名名額的活動

    Args:
        limit: 最多回傳幾筆結果（預設5筆）

    Returns:
        JSON格式的尚有名額活動清單，每個活動包含：title(標題)、content(內容)、event_date(活動日期)、
        event_time(活動時間)、location(地點)、link(原始活動連結)、images(活動圖片URL列表)、details.registration_info(報名資訊)等資訊
    """
    try:
        results = unified_activities_service.get_activities_with_registration_available(limit=limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error in unified_activities_get_available: {e}", exc_info=True)
        return json.dumps({"error": str(e), "results": [], "total": 0}, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    mcp.run(transport="stdio")
