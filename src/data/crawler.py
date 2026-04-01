"""政府開放資料爬蟲 - 從 data.gov.tw 爬取表格並轉換為 GQA JSONL 格式"""

import csv
import io
import json
import random
import time
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings

SEED = 42
random.seed(SEED)


class GovDataCrawler:
    """從 data.gov.tw 爬取開放資料表格

    使用方式:
        crawler = GovDataCrawler()
        crawler.crawl()  # 自動爬取、分割、儲存
    """

    def __init__(self, settings: Settings = None):
        self.cfg = settings or get_settings()
        self._cache_dir = self.cfg.data_dir / "downloads" / "datagov"

    def crawl(self) -> Dict[str, int]:
        """執行完整爬取流程

        Returns:
            各 split 的表格數量統計
        """
        cfg = self.cfg
        self._cache_dir.mkdir(parents=True, exist_ok=True)

        # 1. 下載目錄
        self._download_catalog()
        datasets_by_category = self._parse_catalog()

        categories = sorted(datasets_by_category.keys())
        total_datasets = sum(len(v) for v in datasets_by_category.values())
        print(f"找到 {len(categories)} 個分類，共 {total_datasets} 個含 CSV 的資料集")

        # 2. 爬取表格
        per_cat_target = max(cfg.crawl_target_total // len(categories), 50)
        all_tables = self._crawl_tables(datasets_by_category, categories, per_cat_target)

        print(f"\n共收集 {len(all_tables)} 個表格")

        # 3. 分割 & 儲存
        random.shuffle(all_tables)
        for i, t in enumerate(all_tables):
            t["id"] = i

        n = len(all_tables)
        n_train = int(n * cfg.train_ratio)
        n_dev = int(n * cfg.dev_ratio)

        splits = {
            "train": all_tables[:n_train],
            "dev": all_tables[n_train:n_train + n_dev],
            "test": all_tables[n_train + n_dev:],
        }

        for split_name, tables in splits.items():
            out_dir = cfg.table_dir / split_name / cfg.dataset
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / "table.jsonl"
            with open(out_file, "w", encoding="utf-8") as f:
                for t in tables:
                    f.write(json.dumps(t, ensure_ascii=False) + "\n")
            print(f"  {split_name}: {len(tables)} 筆 → {out_file}")

        return {k: len(v) for k, v in splits.items()}

    # ------------------------------------------------------------------
    # 內部方法
    # ------------------------------------------------------------------

    def _download_catalog(self):
        catalog_path = self._cache_dir / "catalog.csv"
        if catalog_path.exists():
            print(f"目錄快取已存在: {catalog_path}")
            return
        print("下載 data.gov.tw 資料集目錄...")
        url = "https://data.gov.tw/datasets/export/csv"
        resp = requests.get(url, timeout=120)
        resp.raise_for_status()
        catalog_path.write_bytes(resp.content)
        print(f"已儲存: {catalog_path} ({len(resp.content) / 1024 / 1024:.1f} MB)")

    def _parse_catalog(self) -> Dict[str, List[dict]]:
        catalog_path = self._cache_dir / "catalog.csv"
        datasets_by_cat = defaultdict(list)

        with open(catalog_path, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            next(reader)  # skip header
            for row in reader:
                if len(row) < 10:
                    continue
                dataset_id = row[0].strip()
                title = row[1].strip()
                category = row[3].strip()
                formats = row[5].strip()
                urls = row[6].strip()
                encoding = row[7].strip() if len(row) > 7 else ""

                if not dataset_id or not category:
                    continue

                format_list = [f.strip().upper() for f in formats.split(";")]
                url_list = [u.strip() for u in urls.split(";")]

                csv_urls = [u for fmt, u in zip(format_list, url_list) if fmt == "CSV" and u]
                if not csv_urls:
                    continue

                datasets_by_cat[category].append({
                    "id": dataset_id,
                    "title": title,
                    "category": category,
                    "csv_urls": csv_urls,
                    "encoding": encoding,
                })

        return datasets_by_cat

    def _crawl_tables(self, datasets_by_cat, categories, per_cat_target):
        cfg = self.cfg
        all_tables = []
        table_id = 0
        completed_ids = set()

        for cat in categories:
            datasets = datasets_by_cat[cat]
            random.shuffle(datasets)
            success = 0

            for ds in datasets:
                if success >= per_cat_target:
                    break
                if ds["id"] in completed_ids:
                    continue

                for url in ds["csv_urls"]:
                    if success >= per_cat_target:
                        break
                    header, rows = self._download_csv(url, ds.get("encoding", ""))
                    if header is None:
                        continue

                    entry = self._make_entry(table_id, ds, header, rows)
                    all_tables.append(entry)
                    table_id += 1
                    success += 1
                    time.sleep(cfg.crawl_delay)

                completed_ids.add(ds["id"])

            print(f"  [{cat}] {success} 個表格")

        return all_tables

    def _download_csv(self, url: str, encoding_hint: str = "") -> Tuple[Optional[list], Optional[list]]:
        cfg = self.cfg
        try:
            resp = requests.get(
                url, timeout=cfg.crawl_request_timeout, stream=True,
                headers={"User-Agent": "Mozilla/5.0 GQA-Research"},
            )
            resp.raise_for_status()
            content = resp.content
            if len(content) > cfg.crawl_max_csv_size:
                return None, None

            text = self._try_decode(content, encoding_hint)
            if text is None:
                return None, None

            reader = csv.reader(io.StringIO(text))
            rows = [r for r in reader if any(c.strip() for c in r)]
            if len(rows) < 2:
                return None, None

            header = rows[0]
            data_rows = rows[1:]
            if len(header) < cfg.crawl_min_cols or len(data_rows) < cfg.crawl_min_rows:
                return None, None
            return header, data_rows

        except Exception:
            return None, None

    def _make_entry(self, table_id: int, ds: dict, header: list, rows: list) -> dict:
        cfg = self.cfg
        header_str = ",".join(header)
        truncated = rows[:cfg.crawl_max_rows]
        instances = []
        for row in truncated:
            padded = row + [""] * max(0, len(header) - len(row))
            padded = padded[:len(header)]
            cells = []
            for cell in padded:
                cell = cell.strip()
                if "," in cell or '"' in cell:
                    cell = '"' + cell.replace('"', '""') + '"'
                cells.append(cell)
            instances.append(",".join(cells))

        return {
            "id": table_id,
            "file_name": f"datagov/{ds['id']}.csv",
            "sheet_name": ds["title"],
            "header": [header_str],
            "instances": instances,
            "metadata": {
                "table_page_title": ds["category"],
                "table_section_title": ds["title"],
                "page_url": f"https://data.gov.tw/dataset/{ds['id']}",
                "source": "data.gov.tw",
                "category": ds["category"],
            },
        }

    @staticmethod
    def _try_decode(content_bytes: bytes, hint: str = "") -> Optional[str]:
        encodings = []
        if hint:
            enc = hint.lower().replace("-", "").replace("_", "")
            if "big5" in enc:
                encodings.append("big5")
            elif "utf8" in enc or "utf" in enc:
                encodings.append("utf-8-sig")
        encodings.extend(["utf-8-sig", "utf-8", "big5", "cp950", "latin-1"])
        for enc in encodings:
            try:
                return content_bytes.decode(enc)
            except (UnicodeDecodeError, LookupError):
                continue
        return None
