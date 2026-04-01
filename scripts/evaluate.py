#!/usr/bin/env python3
"""CLI: 評估模型檢索效能

用法:
    python scripts/evaluate.py
    python scripts/evaluate.py --split dev
    python scripts/evaluate.py --top-k 20
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import Settings
from src.retrieval.evaluator import Evaluator


def main():
    parser = argparse.ArgumentParser(description="評估 TWIG 模型的表格檢索效能")
    parser.add_argument("--split", default="test", help="評估用的資料分割")
    parser.add_argument("--device", default="cuda", help="運算裝置")
    parser.add_argument("--dataset", default="datagov", help="資料集名稱")
    parser.add_argument("--top-k", type=int, default=10, help="Top-K 檢索數量")
    args = parser.parse_args()

    cfg = Settings(device=args.device, dataset=args.dataset, top_k=args.top_k)
    evaluator = Evaluator(cfg)
    results = evaluator.evaluate(split=args.split)

    if results:
        print(f"\n評估完成！結果已儲存至 {cfg.result_path()}")


if __name__ == "__main__":
    main()
