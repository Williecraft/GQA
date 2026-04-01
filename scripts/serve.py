#!/usr/bin/env python3
"""CLI: 互動式檢索服務

用法:
    python scripts/serve.py                   # 互動模式
    python scripts/serve.py --query "台北市人口"  # 單次查詢
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import Settings
from src.api.service import GQAService


def main():
    parser = argparse.ArgumentParser(description="GQA 互動式表格檢索")
    parser.add_argument("--query", type=str, help="單次查詢（不指定則進入互動模式）")
    parser.add_argument("--top-k", type=int, default=5, help="返回前 K 個結果")
    parser.add_argument("--device", default="cuda", help="運算裝置")
    parser.add_argument("--dataset", default="datagov", help="資料集名稱")
    parser.add_argument("--split", default="all", help="使用哪個 split 的圖 (預設 all = 全部資料)")
    args = parser.parse_args()

    cfg = Settings(device=args.device, dataset=args.dataset, top_k=args.top_k)
    service = GQAService(cfg)
    service.start(split=args.split)

    if args.query:
        results = service.query(args.query, top_k=args.top_k)
        _print_results(args.query, results)
    else:
        print("\n互動模式：輸入查詢（輸入 exit/quit 結束）")
        while True:
            try:
                q = input("\n查詢> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if q.lower() in ("exit", "quit", "q"):
                break
            if not q:
                continue
            results = service.query(q, top_k=args.top_k)
            _print_results(q, results)

    service.stop()


def _print_results(query: str, results):
    print(f"\n查詢: {query}")
    print(f"{'─'*60}")
    for r in results:
        print(f"  #{r['rank']} [score={r['score']:.4f}] {r['sheet_name']}")
        if r["header"]:
            print(f"       欄位: {r['header'][:3]}{'...' if len(r['header']) > 3 else ''}")
        if r["metadata"].get("category"):
            print(f"       分類: {r['metadata']['category']}")
        print()


if __name__ == "__main__":
    main()
