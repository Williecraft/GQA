#!/usr/bin/env python3
"""將 generated query_ollama.jsonl 轉換為標準 query.jsonl 格式

原始格式 (每表一行，含多個問題):
  {"table_id": 0, "sheet_name": "...", "headers": [...], "questions": ["Q1", "Q2", "Q3"]}

目標格式 (每問題一行，含 ground_truth_list):
  {"id": 0, "question": "Q1", "answer": "", "ground_truth_list": [{"id": 0}]}
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import Settings


def convert(input_path: Path, output_path: Path):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    query_id = 0
    total_questions = 0

    with open(input_path, "r", encoding="utf-8") as fin, \
         open(output_path, "w", encoding="utf-8") as fout:
        for line in fin:
            item = json.loads(line)
            table_id = item["table_id"]
            questions = item.get("questions", [])

            for q in questions:
                q = q.strip()
                if not q:
                    continue
                entry = {
                    "id": query_id,
                    "question": q,
                    "answer": "",
                    "ground_truth_list": [{"id": table_id}],
                    "metadata": {
                        "sheet_name": item.get("sheet_name", ""),
                        "headers": item.get("headers", []),
                    },
                }
                fout.write(json.dumps(entry, ensure_ascii=False) + "\n")
                query_id += 1
                total_questions += 1

    print(f"  {input_path.name} -> {output_path.name}: {total_questions} 個查詢")
    return total_questions


def main():
    cfg = Settings()
    generated_dir = Path("/user_data/TabGNN/data/generated")
    total = 0

    for split in ("train", "dev", "test"):
        src = generated_dir / split / "datagov" / "query_ollama.jsonl"
        dst = cfg.table_dir / split / cfg.dataset / "query.jsonl"
        if src.exists():
            total += convert(src, dst)
        else:
            print(f"  跳過 {split}: 找不到 {src}")

    print(f"\n轉換完成，共 {total} 個查詢")


if __name__ == "__main__":
    main()
