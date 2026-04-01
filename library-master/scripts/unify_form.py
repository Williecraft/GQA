#!/usr/bin/env python3
"""
統一表單資料格式轉換程式
將不同來源的表單資料整理成統一格式,供學生表單查詢系統使用

資料來源:
1. oaa_forms.json - 教務處表單
2. library_forms.json - 圖書館表單
3. uibp_downloads.json - 校學士表單

輸出: data/forms/unified_forms.json
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

# 將 project root 加入 path 以便 import utils
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import get_logger

logger = get_logger("unify_forms")


def get_project_root() -> Path:
    """取得專案根目錄"""
    return Path(__file__).parent.parent


def process_oaa_forms(file_path: Path) -> List[Dict[str, Any]]:
    """處理教務處表單"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    forms = []
    for item in data.get("data", []):
        # 標準化 file_links
        file_links = []
        for file_link in item.get("file_links", []):
            file_links.append({
                "url": file_link.get("url", ""),
                "type": file_link.get("type", "").upper(),
            })

        form = {
            "id": f"oaa_{hash(item.get('title', ''))}",
            "source": "oaa",
            "title": item.get("title", ""),
            "description": item.get("description", ""),
            "file_links": file_links,
            "contact": item.get("department", ""),
            "updated_at": data.get("metadata", {}).get("last_updated", "")
        }
        forms.append(form)

    logger.info(f"✓ 處理 oaa_forms: {len(forms)} 筆")
    return forms


def process_library_forms(file_path: Path) -> List[Dict[str, Any]]:
    """處理圖書館表單"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    forms = []
    for item in data.get("data", []):
        title = item.get("title", "")

        # 標準化 file_links
        file_links = []
        for file_link in item.get("file_links", []):
            file_links.append({
                "url": file_link.get("url", ""),
                "type": file_link.get("type", "").upper(),
            })

        # 將 source_key 放到 details
        details = {}
        if item.get("source_key"):
            details["source_key"] = item.get("source_key")

        form = {
            "id": f"library_{hash(title)}",
            "source": "library",
            "title": title,
            "description": "",
            "file_links": file_links,
            "contact": item.get("contact", ""),
            "details": details,
            "updated_at": data.get("metadata", {}).get("last_updated", "")
        }
        forms.append(form)

    logger.info(f"✓ 處理 library_forms: {len(forms)} 筆")
    return forms


def process_uibp_forms(file_path: Path) -> List[Dict[str, Any]]:
    """處理校學士表單"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    forms = []
    for item in data.get("data", []):
        title = item.get("title", "")

        # 標準化 file_links
        file_links = []
        for file_item in item.get("file_links", []):
            file_links.append({
                "url": file_item.get("url", ""),
                "type": file_item.get("type", "").upper(),
            })

        form = {
            "id": f"uibp_{hash(title)}",
            "source": "uibp",
            "title": title,
            "description": "",
            "file_links": file_links,
            "contact": "校學士辦公室",
            "updated_at": data.get("metadata", {}).get("last_updated", "")
        }
        forms.append(form)

    logger.info(f"✓ 處理 uibp_forms: {len(forms)} 筆")
    return forms


def unify_forms():
    """統一所有表單資料"""
    logger.info("=" * 60)
    logger.info("開始統一表單資料...")
    logger.info("=" * 60)

    project_root = get_project_root()
    data_dir = project_root / "data" / "forms"

    # 處理三個來源
    forms = []
    forms.extend(process_oaa_forms(data_dir / "oaa_forms.json"))
    forms.extend(process_library_forms(data_dir / "library_forms.json"))
    forms.extend(process_uibp_forms(data_dir / "uibp_downloads.json"))

    # 按標題排序
    forms.sort(key=lambda x: x.get("title", ""))
    logger.info(f"已排序 {len(forms)} 筆表單")

    # 統計各來源數量
    source_counts = {}
    for form in forms:
        source = form.get("source", "unknown")
        source_counts[source] = source_counts.get(source, 0) + 1

    # 建立統一資料結構（參考 unified_activities 格式）
    unified_data = {
        "metadata": {
            "last_updated": datetime.now().isoformat(),
            "total_count": len(forms),
            "sources": ["oaa", "library", "uibp"],  # 改為數組格式
            "description": "統一格式的中興大學表單資料,供學生表單查詢系統使用"
        },
        "data": forms
    }

    # 儲存統一資料並觸發熱重載
    from utils.unify_helpers import save_unified_data_with_hot_reload

    output_path = data_dir / "unified_forms.json"
    output_path = save_unified_data_with_hot_reload(output_path, unified_data)

    # 統計資訊
    source_names = {
        "oaa": "教務處",
        "library": "圖書館",
        "uibp": "校學士"
    }

    logger.info("=" * 60)
    logger.info(f"✅ 統一完成! 總共 {len(forms)} 筆表單資料")
    logger.info("各來源統計:")
    for source, count in source_counts.items():
        source_desc = source_names.get(source, source)
        logger.info(f"  - {source_desc} ({source}): {count} 筆")
    logger.info(f"📁 已儲存至: {output_path}")
    logger.info(f"🕒 更新時間: {unified_data['metadata']['last_updated']}")
    logger.info("=" * 60)

    return output_path


if __name__ == "__main__":
    unify_forms()
