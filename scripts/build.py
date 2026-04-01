#!/usr/bin/env python3
"""CLI: 建構異構圖

用法:
    python scripts/build.py                          # 建構所有 split
    python scripts/build.py --splits train test      # 只建構指定 split
    python scripts/build.py --device cpu             # 使用 CPU
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import Settings
from src.graph.builder import GraphBuilder


def main():
    parser = argparse.ArgumentParser(description="建構表格異構圖 (HeteroData)")
    parser.add_argument("--splits", nargs="+", default=["train", "dev", "test", "all"], help="要建構的資料分割")
    parser.add_argument("--device", default="cuda", help="運算裝置 (cuda/cpu)")
    parser.add_argument("--dataset", default="datagov", help="資料集名稱")
    args = parser.parse_args()

    cfg = Settings(device=args.device, dataset=args.dataset)
    builder = GraphBuilder(cfg)

    for split in args.splits:
        table_path = cfg.table_path(split)
        if not table_path.exists():
            print(f"跳過 {split}: 找不到 {table_path}")
            continue
        builder.build(split)

    builder.release()
    print("\n所有圖建構完成！")


if __name__ == "__main__":
    main()
