"""資料載入與管理工具"""

import json
from pathlib import Path
from typing import Dict, List, Optional

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings


class DataLoader:
    """表格與查詢資料載入器"""

    def __init__(self, settings: Settings = None):
        self.cfg = settings or get_settings()

    def load_tables(self, split: str) -> List[dict]:
        """載入指定 split 的表格資料"""
        path = self.cfg.table_path(split)
        return self._load_jsonl(path)

    def load_queries(self, split: str) -> List[dict]:
        """載入指定 split 的查詢資料"""
        path = self.cfg.query_path(split)
        return self._load_jsonl(path)

    def save_tables(self, tables: List[dict], split: str):
        """儲存表格資料至指定 split"""
        path = self.cfg.table_path(split)
        self._save_jsonl(tables, path)

    def save_queries(self, queries: List[dict], split: str):
        """儲存查詢資料至指定 split"""
        path = self.cfg.query_path(split)
        self._save_jsonl(queries, path)

    def get_table_count(self, split: str) -> int:
        """取得指定 split 的表格數量"""
        path = self.cfg.table_path(split)
        if not path.exists():
            return 0
        with open(path, "r", encoding="utf-8") as f:
            return sum(1 for _ in f)

    def get_query_count(self, split: str) -> int:
        """取得指定 split 的查詢數量"""
        path = self.cfg.query_path(split)
        if not path.exists():
            return 0
        with open(path, "r", encoding="utf-8") as f:
            return sum(1 for _ in f)

    def merge_all_splits(self):
        """將 train/dev/test 的表格與查詢合併為 'all' split

        合併後重新編號 id，確保不重複。
        每個 split 的 table id 加上偏移量，query 的 ground_truth_list 同步更新。
        """
        all_tables = []
        all_queries = []
        table_offset = 0

        for split in ("train", "dev", "test"):
            tables = self.load_tables(split)
            queries = self.load_queries(split)

            for t in tables:
                t["id"] = t["id"] + table_offset
                all_tables.append(t)

            for q in queries:
                for gt in q.get("ground_truth_list", []):
                    if "id" in gt:
                        gt["id"] = gt["id"] + table_offset
                all_queries.append(q)

            table_offset += len(tables)

        # 重新編號 query id
        for i, q in enumerate(all_queries):
            q["id"] = i

        self.save_tables(all_tables, "all")
        self.save_queries(all_queries, "all")

        print(f"\n合併完成: {len(all_tables)} 張表格, {len(all_queries)} 個查詢 → split='all'")
        return {"tables": len(all_tables), "queries": len(all_queries)}

    def summary(self) -> Dict[str, Dict[str, int]]:
        """回傳各 split 的資料統計"""
        result = {}
        for split in ("train", "dev", "test", "all"):
            result[split] = {
                "tables": self.get_table_count(split),
                "queries": self.get_query_count(split),
            }
        return result

    @staticmethod
    def _load_jsonl(path: Path) -> List[dict]:
        if not path.exists():
            return []
        items = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    items.append(json.loads(line))
        return items

    @staticmethod
    def _save_jsonl(items: List[dict], path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        print(f"已儲存 {len(items)} 筆至 {path}")
