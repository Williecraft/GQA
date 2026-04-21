#!/usr/bin/env python3
"""CLI: 使用 Ollama 本地模型為 data.gov.tw 表格生成 pseudo query

產出會寫入 data/table/{split}/<query_gen_output_dataset>/ （預設 datagov_new/），
原本的 datagov/ 資料夾完全不動，方便 demo 期間保持穩定。Demo 後可直接：

    mv data/table/train/datagov data/table/train/datagov_old
    mv data/table/train/datagov_new data/table/train/datagov
    # dev, test 同理

用法：
    python scripts/generate_queries.py --split dev
    python scripts/generate_queries.py --split all --model qwen2.5:72b-instruct
    python scripts/generate_queries.py --split dev --limit 50 --no-self-retrieval   # 乾跑
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import Settings
from src.data.query_generator import QueryGenerator


def main():
    parser = argparse.ArgumentParser(description="生成 pseudo query（寫入 datagov_new/）")
    parser.add_argument(
        "--split",
        choices=["train", "dev", "test", "all"],
        required=True,
        help="要處理的 split。'all' 表示 train+dev+test 依序處理",
    )
    parser.add_argument("--model", type=str, default=None, help="覆寫 Ollama 模型名稱")
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="讀取來源資料夾名稱（預設 datagov）。例：datagov_v2",
    )
    parser.add_argument(
        "--output-dataset",
        type=str,
        default=None,
        help="覆寫輸出資料夾名稱（預設 datagov_new）",
    )
    parser.add_argument("--limit", type=int, default=None, help="每個 split 只處理前 N 張表（debug 用）")
    parser.add_argument(
        "--no-self-retrieval",
        action="store_true",
        help="停用 bge-m3 self-retrieval 過濾（省記憶體/時間）",
    )
    args = parser.parse_args()

    overrides = {}
    if args.model:
        overrides["query_gen_model"] = args.model
    if args.dataset:
        overrides["dataset"] = args.dataset
    if args.output_dataset:
        overrides["query_gen_output_dataset"] = args.output_dataset
    if args.no_self_retrieval:
        overrides["query_gen_enable_self_retrieval"] = False

    cfg = Settings(**overrides) if overrides else Settings()
    generator = QueryGenerator(settings=cfg)

    splits = ["train", "dev", "test"] if args.split == "all" else [args.split]

    for s in splits:
        print(f"\n{'=' * 60}\n生成 split={s}, model={generator.model}\n{'=' * 60}")
        generator.generate_for_split(s, limit=args.limit)


if __name__ == "__main__":
    main()
