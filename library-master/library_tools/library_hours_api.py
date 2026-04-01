"""FastMCP tool that provides information about NCHU library opening hours."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional
from datetime import datetime

from mcp.server.fastmcp import FastMCP

# 資料檔案路徑
DATA_DIR = Path(__file__).parent.parent / "data" / "library"
HOURS_FILE = DATA_DIR / "library_hours.json"


class LibraryHoursManager:
    """Manager for NCHU library hours data."""

    def __init__(self):
        """Initialize the library hours manager."""
        self.data: Optional[dict[str, Any]] = None
        self.load_data()

    def load_data(self) -> bool:
        """Load library hours data from JSON file.

        Returns:
            bool: True if data loaded successfully, False otherwise.
        """
        if not HOURS_FILE.exists():
            return False

        try:
            with open(HOURS_FILE, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            return True
        except Exception:
            return False

    def get_space_hours(self, space_name: str, period: Optional[str] = None) -> dict[str, Any]:
        """Get hours for a specific space.

        Args:
            space_name: Name of the space to search for
            period: Specific period to get hours for (optional)

        Returns:
            dict: Space hours information or error
        """
        if not self.data:
            return {"error": "資料檔案不存在"}

        # 搜尋總圖
        main_library = self.data.get('main_library', {})
        for period_name, period_content in main_library.items():
            if period and period not in period_name:
                continue

            for space_data in period_content.get('data', []):
                if space_name.lower() in space_data.get('space_name', '').lower():
                    return {
                        "space_name": space_data.get('space_name'),
                        "source": "總圖",
                        "period": period_name,
                        "hours": {
                            "weekday": space_data.get('weekday'),
                            "weekend": space_data.get('weekend'),
                            "saturday": space_data.get('saturday'),
                            "sunday": space_data.get('sunday'),
                            "holiday": space_data.get('holiday')
                        }
                    }

        # 搜尋系所圖
        dept_library = self.data.get('department_library', [])
        for dept in dept_library:
            if space_name.lower() in dept.get('name', '').lower():
                return {
                    "space_name": dept.get('name'),
                    "source": "系所圖",
                    "college": dept.get('college'),
                    "location": dept.get('location'),
                    "phone": dept.get('phone'),
                    "hours": {
                        "regular": dept.get('hours_regular'),
                        "vacation": dept.get('hours_vacation')
                    }
                }

        return {"error": f"找不到空間「{space_name}」"}

    def list_all_spaces(self) -> dict[str, Any]:
        """List all available library spaces.

        Returns:
            dict: Dictionary containing all spaces grouped by source
        """
        if not self.data:
            return {"error": "資料檔案不存在"}

        # 收集總圖空間
        main_spaces = set()
        main_library = self.data.get('main_library', {})
        for period_content in main_library.values():
            for space_data in period_content.get('data', []):
                main_spaces.add(space_data.get('space_name'))

        # 收集系所圖
        dept_spaces = []
        dept_library = self.data.get('department_library', [])
        for dept in dept_library:
            dept_spaces.append({
                "name": dept.get('name'),
                "college": dept.get('college'),
                "location": dept.get('location')
            })

        return {
            "total": len(main_spaces) + len(dept_spaces),
            "main_library": {
                "count": len(main_spaces),
                "spaces": sorted(list(main_spaces))
            },
            "department_library": {
                "count": len(dept_spaces),
                "spaces": dept_spaces
            }
        }

    def get_study_spaces(self) -> dict[str, Any]:
        """Get spaces suitable for studying (閱覽, 自習室).

        Returns:
            dict: Dictionary containing study spaces
        """
        if not self.data:
            return {"error": "資料檔案不存在"}

        study_keywords = ['閱覽', '自習']
        study_spaces = []

        main_library = self.data.get('main_library', {})
        first_period = next(iter(main_library.values()), None)

        if first_period:
            for space_data in first_period.get('data', []):
                space_name = space_data.get('space_name', '')
                if any(keyword in space_name for keyword in study_keywords):
                    study_spaces.append({
                        "space_name": space_name,
                        "weekday": space_data.get('weekday'),
                        "weekend": space_data.get('weekend', space_data.get('saturday'))
                    })

        return {
            "total": len(study_spaces),
            "spaces": study_spaces
        }

    def get_dept_library_by_college(self, college: str) -> dict[str, Any]:
        """Get department libraries by college name.

        Args:
            college: College name to search for

        Returns:
            dict: Department libraries in that college
        """
        if not self.data:
            return {"error": "資料檔案不存在"}

        dept_library = self.data.get('department_library', [])
        results = [
            {
                "name": dept.get('name'),
                "location": dept.get('location'),
                "phone": dept.get('phone'),
                "hours_regular": dept.get('hours_regular'),
                "connected_to_main": dept.get('connected_to_main')
            }
            for dept in dept_library
            if college in dept.get('college', '')
        ]

        return {
            "college": college,
            "total": len(results),
            "libraries": results
        }

    def _parse_period_dates(self, period_name: str) -> tuple[Optional[datetime], Optional[datetime]]:
        """Parse start and end dates from period name.

        Args:
            period_name: Period name like "學期中　(114/9/8 ~114/12/26)"

        Returns:
            tuple: (start_date, end_date) or (None, None) if parsing fails
        """
        # 匹配日期範圍格式
        pattern = r'(\d+)/(\d+)/(\d+)\s*[~～]\s*(\d+)/(\d+)/(\d+)'
        match = re.search(pattern, period_name)

        if not match:
            return None, None

        try:
            year1, month1, day1 = int(match.group(1)), int(match.group(2)), int(match.group(3))
            year2, month2, day2 = int(match.group(4)), int(match.group(5)), int(match.group(6))

            # 民國年轉西元年
            start_date = datetime(year1 + 1911, month1, day1)
            end_date = datetime(year2 + 1911, month2, day2)

            return start_date, end_date
        except (ValueError, IndexError):
            return None, None

    def get_current_period(self) -> Optional[str]:
        """Get the current period name based on today's date.

        Returns:
            str: Period name or None if not found
        """
        if not self.data:
            return None

        today = datetime.now()
        main_library = self.data.get('main_library', {})

        for period_name in main_library.keys():
            start_date, end_date = self._parse_period_dates(period_name)

            if start_date and end_date:
                if start_date <= today <= end_date:
                    return period_name

        # 如果找不到匹配的時段，返回第一個時段
        return next(iter(main_library.keys()), None)

    def get_today_hours(self, space_name: str) -> dict[str, Any]:
        """Get today's opening hours for a specific space.

        Args:
            space_name: Name of the space to search for

        Returns:
            dict: Today's hours information or error
        """
        if not self.data:
            return {"error": "資料檔案不存在"}

        # 取得今天的資訊
        now = datetime.now()
        weekday = now.weekday()  # 0=Monday, 6=Sunday
        today_str = now.strftime('%Y-%m-%d')
        day_name = ['週一', '週二', '週三', '週四', '週五', '週六', '週日'][weekday]

        # 判斷是平日、週六還是週日
        if weekday < 5:
            day_type = 'weekday'
            day_type_zh = '週一～週五'
        elif weekday == 5:
            day_type = 'saturday'
            day_type_zh = '週六'
        else:
            day_type = 'sunday'
            day_type_zh = '週日'

        # 取得當前時段
        current_period = self.get_current_period()
        if not current_period:
            return {"error": "無法判斷當前時段"}

        # 搜尋總圖
        main_library = self.data.get('main_library', {})
        period_content = main_library.get(current_period, {})

        for space_data in period_content.get('data', []):
            if space_name.lower() in space_data.get('space_name', '').lower():
                # 根據星期幾取得對應的開放時間
                hours = None
                if day_type == 'weekday':
                    hours = space_data.get('weekday')
                elif day_type == 'saturday':
                    hours = space_data.get('saturday') or space_data.get('weekend')
                else:  # sunday
                    hours = space_data.get('sunday') or space_data.get('weekend')

                return {
                    "space_name": space_data.get('space_name'),
                    "source": "總圖",
                    "date": today_str,
                    "day_of_week": day_name,
                    "period": current_period,
                    "hours": hours or "未提供",
                    "day_type": day_type_zh
                }

        # 搜尋系所圖（系所圖通常只區分學期中/寒暑假，不區分星期）
        dept_library = self.data.get('department_library', [])
        for dept in dept_library:
            if space_name.lower() in dept.get('name', '').lower():
                # 系所圖根據時段判斷
                if '寒' in current_period or '暑' in current_period:
                    hours = dept.get('hours_vacation', '未提供')
                else:
                    hours = dept.get('hours_regular', '未提供')

                return {
                    "space_name": dept.get('name'),
                    "source": "系所圖",
                    "college": dept.get('college'),
                    "date": today_str,
                    "day_of_week": day_name,
                    "period": current_period,
                    "hours": hours,
                    "location": dept.get('location')
                }

        return {"error": f"找不到空間「{space_name}」"}


manager = LibraryHoursManager()
mcp = FastMCP("nchu_library_hours")


@mcp.tool()
def library_hours_search(space_name: str) -> str:
    """
    搜尋圖書館空間的開放時間

    Args:
        space_name: 空間名稱（支援部分匹配，例如：閱覽、自習、多媒體）
    """
    try:
        result = manager.get_space_hours(space_name)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def library_hours_list_all() -> str:
    """列出所有可用的圖書館空間（總圖和系所圖）"""
    try:
        result = manager.list_all_spaces()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def library_hours_study_spaces() -> str:
    """取得適合自習的空間及其開放時間"""
    try:
        result = manager.get_study_spaces()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def library_hours_dept_by_college(college: str) -> str:
    """
    依學院查詢系所圖書館

    Args:
        college: 學院名稱（例如：理學院、農資院）
    """
    try:
        result = manager.get_dept_library_by_college(college)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


@mcp.tool()
def library_hours_today(space_name: str) -> str:
    """
    查詢今天特定空間的開放時間（自動判斷當前時段和星期幾）

    Args:
        space_name: 空間名稱（例如：自習室、閱覽、多媒體）

    此工具會自動：
    - 判斷今天是星期幾（週一到週日）
    - 判斷當前時段（學期中、寒假或暑假）
    - 返回今天該空間的開放時間
    """
    try:
        result = manager.get_today_hours(space_name)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
