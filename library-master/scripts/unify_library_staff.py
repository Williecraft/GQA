#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
統一圖書館職員資料格式轉換程式
將九個不同單位的職員資料整理成統一格式,供職員查詢系統使用

資料來源:
1. library_staff_dean.json - 館長室
2. library_staff_admin.json - 行政庶務室
3. library_staff_catalog.json - 採編組
4. library_staff_circulation.json - 典閱組
5. library_staff_reference.json - 參考組
6. library_staff_digital.json - 數位資源組
7. library_staff_it.json - 資訊組
8. library_staff_history.json - 校史館組
9. library_staff_press.json - 出版中心

輸出: data/staff/library_staff_all.json
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

# 將 project root 加入 path 以便 import utils
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import get_logger

logger = get_logger("unify_library_staff")


def get_project_root() -> Path:
    """取得專案根目錄"""
    return Path(__file__).parent.parent


# 圖書館所有單位代碼及名稱
LIBRARY_UNITS = [
    {"code": "dean", "name": "館長室"},
    {"code": "admin", "name": "行政庶務室"},
    {"code": "catalog", "name": "採編組"},
    {"code": "circulation", "name": "典閱組"},
    {"code": "reference", "name": "參考組"},
    {"code": "digital", "name": "數位資源組"},
    {"code": "it", "name": "資訊組"},
    {"code": "history", "name": "校史館組"},
    {"code": "press", "name": "出版中心"}
]


def process_unit_staff(file_path: Path, unit_code: str, unit_name: str) -> List[Dict[str, Any]]:
    """處理單一單位的職員資料"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return []

    staff_list = data.get("data", [])

    # 過濾掉沒有 name 的項目
    valid_staff = [s for s in staff_list if s.get('name')]

    logger.info(f"✓ 處理 {unit_name} ({unit_code}): {len(valid_staff)} 筆")
    return valid_staff


def unify_library_staff():
    """統一所有圖書館單位的職員資料"""
    logger.info("=" * 60)
    logger.info("開始統一圖書館職員資料...")
    logger.info("=" * 60)

    project_root = get_project_root()
    data_dir = project_root / "data" / "staff"
    library_dir = data_dir / "library"

    # 處理所有單位
    all_staff = []
    unit_summary = {}

    for unit_info in LIBRARY_UNITS:
        code = unit_info['code']
        name = unit_info['name']
        file_path = library_dir / f"library_staff_{code}.json"

        staff_list = process_unit_staff(file_path, code, name)
        all_staff.extend(staff_list)

        unit_summary[code] = {
            'unit_name': name,
            'count': len(staff_list)
        }

    logger.info(f"已合併 {len(all_staff)} 筆職員資料")

    # 建立統一資料結構
    unified_data = {
        "metadata": {
            "last_updated": datetime.now().isoformat(),
            "total_count": len(all_staff),
            "data_source": "https://www.lib.nchu.edu.tw/about.php?cID=6",
            "units": unit_summary,
            "description": "統一格式的中興大學圖書館職員資料,供職員查詢系統使用"
        },
        "data": all_staff
    }

    # 儲存統一資料並觸發熱重載
    from utils.unify_helpers import save_unified_data_with_hot_reload

    output_path = data_dir / "library_staff_all.json"
    output_path = save_unified_data_with_hot_reload(output_path, unified_data)

    # 統計資訊
    logger.info("=" * 60)
    logger.info(f"✅ 統一完成! 總共 {len(all_staff)} 筆職員資料")
    logger.info("各單位統計:")
    for code, info in unit_summary.items():
        logger.info(f"  - {info['unit_name']}: {info['count']} 人")
    logger.info(f"📁 已儲存至: {output_path}")
    logger.info(f"🕒 更新時間: {unified_data['metadata']['last_updated']}")
    logger.info("=" * 60)

    return output_path


if __name__ == "__main__":
    unify_library_staff()
