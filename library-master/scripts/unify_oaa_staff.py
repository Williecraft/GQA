#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
統一教務處職員資料格式轉換程式
將七個不同單位的職員資料整理成統一格式,供職員查詢系統使用

資料來源:
1. oaa_staff_dean.json - 教務長室
2. oaa_staff_rs.json - 註冊組
3. oaa_staff_course.json - 課務組
4. oaa_staff_recruit.json - 招生組
5. oaa_staff_cdtl.json - 教發中心
6. oaa_staff_ge.json - 通識中心
7. oaa_staff_emi.json - 雙語中心

輸出: data/oaa/oaa_staff_all.json
"""

import json
import sys
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

# 將 project root 加入 path 以便 import utils
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import get_logger

# 配置 root logger 以確保所有模組的日誌都能輸出
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',  # 簡化格式，因為 hot_reload 已經有框框
    force=True  # 強制重新配置
)

logger = get_logger("unify_oaa_staff")


def get_project_root() -> Path:
    """取得專案根目錄"""
    return Path(__file__).parent.parent


# 教務處所有單位代碼及名稱
OAA_UNITS = [
    {"code": "dean", "name": "教務長室"},
    {"code": "rs", "name": "註冊組"},
    {"code": "course", "name": "課務組"},
    {"code": "recruit", "name": "招生組"},
    {"code": "cdtl", "name": "教發中心"},
    {"code": "ge", "name": "通識中心"},
    {"code": "emi", "name": "雙語中心"}
]


def process_unit_staff(file_path: Path, unit_code: str, unit_name: str):
    """處理單一單位的職員資料，回傳 (staff_list, location)"""
    if not file_path.exists():
        logger.warning(f"{file_path.name} not found, skipping...")
        return [], ""

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"讀取 {file_path.name} 失敗: {e}")
        return [], ""

    staff_list = data.get("data", [])
    location = data.get("metadata", {}).get("location", "")

    # 過濾掉沒有 name 的項目（例如分類標題）
    valid_staff = [s for s in staff_list if s.get('name')]

    # 將位置資訊加入各職員資料
    for s in valid_staff:
        if not s.get('location'):
            s['location'] = location

    logger.info(f"✓ 處理 {unit_name} ({unit_code}): {len(valid_staff)} 筆, 位置: {location}")
    return valid_staff, location


def unify_oaa_staff():
    """統一所有教務處單位的職員資料"""
    logger.info("=" * 60)
    logger.info("開始統一教務處職員資料...")
    logger.info("=" * 60)

    project_root = get_project_root()
    data_dir = project_root / "data" / "staff"
    oaa_dir = data_dir / "oaa"

    # 處理所有單位
    all_staff = []
    unit_summary = {}

    for unit_info in OAA_UNITS:
        code = unit_info['code']
        name = unit_info['name']
        file_path = oaa_dir / f"oaa_staff_{code}.json"

        staff_list, location = process_unit_staff(file_path, code, name)
        all_staff.extend(staff_list)

        unit_summary[code] = {
            'unit_name': name,
            'count': len(staff_list),
            'location': location,
        }

    logger.info(f"已合併 {len(all_staff)} 筆職員資料")

    # 建立統一資料結構
    unified_data = {
        "metadata": {
            "last_updated": datetime.now().isoformat(),
            "total_count": len(all_staff),
            "data_source": "https://oaa.nchu.edu.tw",
            "units": unit_summary,
            "description": "統一格式的中興大學教務處職員資料,供職員查詢系統使用"
        },
        "data": all_staff
    }

    # 儲存統一資料並觸發熱重載
    from utils.unify_helpers import save_unified_data_with_hot_reload

    output_path = data_dir / "oaa_staff_all.json"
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
    unify_oaa_staff()
