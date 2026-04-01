#!/usr/bin/env python3
"""快速測試：輸入查詢，回傳最相關的政府表格"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.api.service import GQAService

service = GQAService()
service.start(split="test")

queries = [
    "台北市人口統計",
    "政府預算支出",
    "空氣品質監測",
    "各縣市犯罪率",
    "學校數量統計",
]

for q in queries:
    print(f"\n{'='*60}")
    print(f"查詢: {q}")
    print(f"{'='*60}")
    results = service.query(q, top_k=3)
    for r in results:
        print(f"  #{r['rank']} [score={r['score']:.4f}] {r['sheet_name']}")
        cat = r["metadata"].get("category", "")
        if cat:
            print(f"     分類: {cat}")
        if r["header"]:
            print(f"     欄位: {r['header'][0][:100]}")
        if r["preview_rows"]:
            print(f"     首列: {r['preview_rows'][0][:100]}")
        print()

service.stop()
