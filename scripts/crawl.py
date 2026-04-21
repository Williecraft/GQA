#!/usr/bin/env python3
"""CLI: 爬取政府開放資料

用法:
    python scripts/crawl.py
    python scripts/crawl.py --target 20000
    python scripts/crawl.py --target 20000 --dataset datagov_v2   # 寫到新目錄，不覆蓋舊資料
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import Settings
from src.data.crawler import GovDataCrawler


def main():
    parser = argparse.ArgumentParser(description="爬取 data.gov.tw 開放資料表格")
    parser.add_argument("--target", type=int, default=5000, help="目標表格數量")
    parser.add_argument("--delay", type=float, default=0.3, help="請求間隔秒數")
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="輸出資料夾名稱（預設 datagov）。指定不同名稱可避免覆蓋現有資料，例如 datagov_v2",
    )
    args = parser.parse_args()

    overrides = dict(crawl_target_total=args.target, crawl_delay=args.delay)
    if args.dataset:
        overrides["dataset"] = args.dataset
    cfg = Settings(**overrides)
    crawler = GovDataCrawler(cfg)
    stats = crawler.crawl()

    print(f"\n完成！ train={stats['train']}, dev={stats['dev']}, test={stats['test']}")


if __name__ == "__main__":
    main()
