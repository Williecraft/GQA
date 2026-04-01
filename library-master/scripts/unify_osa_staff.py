#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""統一學務處所有單位的職員資料到單一檔案"""

import json
import logging
import sys
import os
from pathlib import Path
from datetime import datetime

# 設定日誌
log_dir = Path(__file__).resolve().parent.parent / 'logs'
log_dir.mkdir(parents=True, exist_ok=True)
log_file_path = log_dir / f"{Path(__file__).stem}.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file_path, mode='a', encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)


def main():
    """主函式"""
    logger.info("開始統一學務處職員資料...")

    # 確定資料目錄
    project_root = Path(__file__).resolve().parent.parent
    staff_dir = project_root / 'data' / 'staff' / 'osa'

    if not staff_dir.exists():
        logger.error(f"資料目錄不存在: {staff_dir}")
        sys.exit(1)

    # 所有單位代碼
    unit_codes = ['dean', 'deputy', 'office', 'arm', 'laa', 'act', 'cdc', 'dorm', 'isrc']

    # 收集所有職員資料
    all_staff = []
    total_count = 0

    for unit_code in unit_codes:
        json_file = staff_dir / f"osa_staff_{unit_code}.json"

        if not json_file.exists():
            logger.warning(f"單位檔案不存在，跳過: {json_file.name}")
            continue

        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 提取職員資料
            staff_list = data.get('data', [])
            all_staff.extend(staff_list)
            total_count += len(staff_list)

            logger.info(f"載入 {json_file.name}: {len(staff_list)} 筆資料")

        except Exception as e:
            logger.error(f"讀取 {json_file.name} 失敗: {e}")
            continue

    # 建立統一的 JSON 結構
    unified_data = {
        'metadata': {
            'last_updated': datetime.now().isoformat(),
            'total_count': total_count,
            'data_source': 'https://www.osa.nchu.edu.tw',
            'units': unit_codes
        },
        'data': all_staff
    }

    # 儲存統一資料
    output_file = staff_dir / 'osa_staff_all.json'

    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(unified_data, f, ensure_ascii=False, indent=2)

        logger.info(f"統一資料已儲存至: {output_file}")
        logger.info(f"總共 {total_count} 筆職員資料")
        sys.exit(0)

    except Exception as e:
        logger.error(f"儲存統一資料失敗: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
