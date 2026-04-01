#!/usr/bin/env python3
"""
統一活動資料格式轉換程式
將不同來源的活動報名資料整理成統一格式,供學生活動推薦系統使用

資料來源:
1. library_instruction_service.json - 圖書館研習服務
2. emi_workshops.json - EMI 教學資源中心工作坊
3. psfcost_activities.json - PSFCOST 研習暨演講活動

輸出: data/activities/unified_activities.json
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

# 將 project root 加入 path 以便 import utils
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import get_logger

logger = get_logger("unify_activities")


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


def process_library_instruction_service(file_path: Path) -> List[Dict[str, Any]]:
    """處理圖書館研習服務"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    activities = []
    for item in data.get("data", []):
        # 將該來源特有的欄位放到 details
        details = {}
        if item.get("coid"):
            details["coid"] = item.get("coid")
        if item.get("target_audience"):
            details["target_audience"] = item.get("target_audience")
        if item.get("instructor"):
            details["instructor"] = item.get("instructor")
        if item.get("registration_info"):
            details["registration_info"] = item.get("registration_info")

        # 生成活動連結
        coid = item.get("coid")
        link = f"https://cal.lib.nchu.edu.tw/?defcoid={coid}" if coid else None

        activity = {
            "id": f"lib_instr_{coid}" if coid else f"lib_instr_unknown",
            "source_file": "library_instruction_service",
            "title": item.get("title"),
            "content": item.get("content"),
            "link": link,
            "publish_date": None,
            "event_date": normalize_date(item.get("date")),
            "event_time": item.get("time"),
            "location": item.get("location"),
            "images": item.get("images", []),
            "details": details
        }
        activities.append(activity)

    logger.info(f"✓ 處理 library_instruction_service: {len(activities)} 筆")
    return activities


def process_emi_workshops(file_path: Path) -> List[Dict[str, Any]]:
    """處理 EMI 工作坊資料"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    activities = []
    for idx, item in enumerate(data.get("data", []), 1):
        # 從 link 中提取最後的 id 參數作為 ID
        # 例如: https://emitlc.nchu.edu.tw/workshop/78 -> 78
        link = item.get("link")
        url_id = None
        if link:
            try:
                url_id = link.rstrip('/').split('/')[-1]
            except:
                pass
        activity_id = f"emi_workshop_{url_id}" if url_id else f"emi_workshop_{idx}"

        # 將 EMI 工作坊特有的欄位放到 details
        details = item.get("details", {})
        if item.get("workshop_type"):
            details["workshop_type"] = item.get("workshop_type")
        if item.get("workshop_type_name"):
            details["workshop_type_name"] = item.get("workshop_type_name")

        activity = {
            "id": activity_id,
            "source_file": "emi_workshops",
            "title": item.get("title"),
            "content": item.get("content"),
            "link": link,
            "publish_date": None,
            "event_date": normalize_date(item.get("event_date")),
            "event_time": item.get("event_time"),
            "location": item.get("location"),
            "images": item.get("images", []),
            "details": details
        }
        activities.append(activity)

    logger.info(f"✓ 處理 emi_workshops: {len(activities)} 筆")
    return activities


def process_psfcost_activities(file_path: Path) -> List[Dict[str, Any]]:
    """處理 PSFCOST 研習暨演講活動資料"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    activities = []
    for item in data.get("data", []):
        # 從 ISO 格式的 event_start 提取日期
        event_start = item.get("event_start")
        event_date = None
        if event_start:
            try:
                # event_start 格式為 "2026-03-10T09:00:00"
                event_date = event_start.split('T')[0]  # 取 "2026-03-10"
            except:
                pass

        # 提取時間範圍
        event_time = None
        if event_start and item.get("event_end"):
            try:
                start_time = event_start.split('T')[1].rsplit(':', 1)[0]  # "09:00"
                end_time = item.get("event_end").split('T')[1].rsplit(':', 1)[0]  # "12:00"
                event_time = f"{start_time} - {end_time}"
            except:
                pass

        # 將 PSFCOST 特有的欄位放到 details
        details = item.get("details", {})
        if item.get("registration_start"):
            details["registration_start"] = item.get("registration_start")
        if item.get("registration_end"):
            details["registration_end"] = item.get("registration_end")
        if item.get("capacity"):
            details["capacity"] = item.get("capacity")

        activity = {
            "id": item.get("id", f"psfcost_unknown"),
            "source_file": "psfcost_activities",
            "title": item.get("title"),
            "content": None,  # PSFCOST 沒有詳細內容
            "link": item.get("registration_link"),
            "publish_date": None,
            "event_date": event_date,
            "event_time": event_time,
            "location": None,  # PSFCOST 沒有提供地點資訊
            "images": [],
            "details": details
        }
        activities.append(activity)

    logger.info(f"✓ 處理 psfcost_activities: {len(activities)} 筆")
    return activities


def unify_activities():
    """統一所有活動資料"""
    logger.info("=" * 60)
    logger.info("開始統一活動資料...")
    logger.info("=" * 60)

    project_root = get_project_root()
    data_dir = project_root / "data" / "activities"

    # 處理三個來源
    activities = []
    activities.extend(process_library_instruction_service(
        data_dir / "library_instruction_service.json"
    ))
    activities.extend(process_emi_workshops(
        data_dir / "emi_workshops.json"
    ))
    activities.extend(process_psfcost_activities(
        data_dir / "psfcost_activities.json"
    ))

    # 按日期排序 (最新的在前) - 修正: 使用 event_date 而非 date
    def get_sort_date(activity):
        date = activity.get("event_date") or activity.get("publish_date")
        if date:
            try:
                return datetime.strptime(date, "%Y-%m-%d")
            except:
                pass
        return datetime.min

    activities.sort(key=get_sort_date, reverse=True)
    logger.info(f"已按日期排序 {len(activities)} 筆活動")

    # 建立統一資料結構
    unified_data = {
        "metadata": {
            "last_updated": datetime.now().isoformat(),
            "total_count": len(activities),
            "sources": [
                "library_instruction_service",
                "emi_workshops",
                "psfcost_activities"
            ],
            "description": "統一格式的中興大學活動報名資料,供學生活動推薦系統使用"
        },
        "data": activities
    }

    # 儲存統一資料並觸發熱重載
    from utils.unify_helpers import save_unified_data_with_hot_reload

    output_path = data_dir / "unified_activities.json"
    output_path = save_unified_data_with_hot_reload(output_path, unified_data)

    # 統計資訊
    source_counts = {}
    for activity in activities:
        source = activity.get("source_file", "unknown")
        source_counts[source] = source_counts.get(source, 0) + 1

    logger.info("=" * 60)
    logger.info(f"✅ 統一完成! 總共 {len(activities)} 筆活動資料")
    logger.info("各來源統計:")
    for source, count in source_counts.items():
        logger.info(f"  - {source}: {count} 筆")
    logger.info(f"📁 已儲存至: {output_path}")
    logger.info(f"🕒 更新時間: {unified_data['metadata']['last_updated']}")
    logger.info("=" * 60)

    return output_path


if __name__ == "__main__":
    unify_activities()
