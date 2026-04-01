#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""統一總務處所有單位的職員資料"""

import sys
import os
import json
import logging
from pathlib import Path
from datetime import datetime

# 設定日誌
log_dir = Path(__file__).parent.parent / 'logs'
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


# 定義所有單位的代碼
UNIT_CODES = ['home', 'business', 'procurement', 'cashier', 'construction', 'property', 'security']


def main():
    """主函式"""
    logging.info("=" * 60)
    logging.info("開始統一總務處職員資料")
    logging.info("=" * 60)

    # 設定路徑
    project_root = Path(__file__).parent.parent
    staff_dir = project_root / "data" / "staff" / "oga"
    output_file = staff_dir / "oga_staff_all.json"

    all_staff = []
    metadata = {}

    # 讀取各單位的資料
    for unit_code in UNIT_CODES:
        file_path = staff_dir / f"oga_staff_{unit_code}.json"

        if not file_path.exists():
            logging.warning(f"找不到檔案: {file_path}")
            continue

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 收集職員資料
            unit_staff = data.get('data', [])
            all_staff.extend(unit_staff)

            # 收集 metadata
            unit_meta = data.get('metadata', {})
            metadata[unit_code] = {
                'total_count': unit_meta.get('total_count', 0),
                'last_updated': unit_meta.get('last_updated', ''),
                'data_source': unit_meta.get('data_source', '')
            }

            logging.info(f"已讀取 {unit_code}: {len(unit_staff)} 位職員")

        except Exception as e:
            logging.error(f"讀取 {unit_code} 時發生錯誤: {e}")

    # 建立統一的 JSON 結構
    unified_data = {
        "metadata": {
            "last_updated": datetime.now().isoformat(),
            "total_count": len(all_staff),
            "data_source": "https://oga.nchu.edu.tw",
            "units": metadata
        },
        "data": all_staff
    }

    # 儲存統一資料
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(unified_data, f, ensure_ascii=False, indent=2)

        logging.info("=" * 60)
        logging.info(f"統一資料已儲存至: {output_file}")
        logging.info(f"總共 {len(all_staff)} 位職員")
        logging.info("=" * 60)

    except Exception as e:
        logging.error(f"儲存統一資料時發生錯誤: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
