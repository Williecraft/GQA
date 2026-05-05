"""異構圖建構模組 - 將表格資料轉換為 PyG HeteroData 圖結構

節點類型: table, column, page
邊類型 (6 種 + 反向邊):
  Bit 5: similar_table   (table-table)  Top-K 嵌入相似度
  Bit 4: has_column       (table-column) 結構邊
  Bit 3: comes_from       (table-page)   結構邊
  Bit 2: same_page        (table-table)  同頁表格
  Bit 1: similar_content  (column-column) Top-K 嵌入相似度
  Bit 0: shared_column_name (table-table) 共享欄位名稱
"""

import csv
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from typing import List, Optional

import numpy as np
import torch
import torch.nn.functional as F
from sentence_transformers import SentenceTransformer
from torch_geometric.data import HeteroData
from tqdm import tqdm

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings


def make_key(item: dict, key_fields: tuple) -> str:
    return "|".join(str(item.get(f, "")) for f in key_fields)


class GraphBuilder:
    """異構圖建構器，將 JSONL 表格資料轉換為 HeteroData"""

    def __init__(self, settings: Settings = None):
        self.cfg = settings or get_settings()
        self._embedder: Optional[SentenceTransformer] = None

    @property
    def embedder(self) -> SentenceTransformer:
        if self._embedder is None:
            self._embedder = SentenceTransformer(self.cfg.embed_model, device=self.cfg.device)
        return self._embedder

    def build(self, split: str, tables: List[dict] = None) -> HeteroData:
        """建構異構圖

        Args:
            split: 資料分割 ("train", "dev", "test")
            tables: 若提供則直接使用，否則從 JSONL 檔案讀取

        Returns:
            HeteroData 圖結構
        """
        if tables is None:
            tables = self._load_tables(split)

        print(f"\n{'='*60}")
        print(f"建構圖: split={split}, dataset={self.cfg.dataset}")
        print(f"共 {len(tables)} 張表格")
        print(f"{'='*60}")

        data = HeteroData()

        # 解析表格，建立節點與結構邊
        (table_docs, column_docs, page_docs,
         table_id_to_idx, table_meta,
         col_global_id_to_idx, page_title_to_idx,
         meta_table_ids, meta_col_global_ids, meta_page_titles,
         edge_tc_src, edge_tc_dst,
         edge_tp_src, edge_tp_dst,
         page_to_table_idxs) = self._parse_tables(tables)

        print(f"節點數: {len(table_docs)} 表, {len(column_docs)} 欄, {len(page_docs)} 頁")

        # 計算嵌入向量
        self._compute_embeddings(data, table_docs, column_docs, page_docs)

        # 儲存節點 ID
        data["table"].id = meta_table_ids
        data["column"].global_id = meta_col_global_ids
        data["page"].title = meta_page_titles

        # 儲存映射表
        data.metadata_maps = {
            "table_id_to_idx": table_id_to_idx,
            "table_meta": table_meta,
            "key_fields": self.cfg.key_fields,
            "column_global_id_to_idx": col_global_id_to_idx,
            "page_title_to_idx": page_title_to_idx,
        }

        # 建立結構邊
        data["table", "has_column", "column"].edge_index = torch.tensor(
            [edge_tc_src, edge_tc_dst], dtype=torch.long
        )
        data["table", "comes_from", "page"].edge_index = torch.tensor(
            [edge_tp_src, edge_tp_dst], dtype=torch.long
        )

        # same_page 邊
        self._build_same_page_edges(data, page_to_table_idxs)

        # 嵌入相似度邊
        self._build_similar_table_edges(data)
        self._build_similar_content_edges(data)

        # 共享欄位名稱邊
        self._build_shared_column_edges(data, meta_col_global_ids, edge_tc_src, edge_tc_dst)

        # 反向邊
        self._build_reverse_edges(data)

        # 儲存
        output_path = self.cfg.graph_path(split)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(data, output_path)
        print(f"\n圖已儲存至 {output_path}")
        print(f"最終圖結構: {len(data.edge_types)} 種邊類型")

        return data

    # ------------------------------------------------------------------
    # 內部方法
    # ------------------------------------------------------------------

    def _load_tables(self, split: str) -> List[dict]:
        path = self.cfg.table_path(split)
        tables = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                tables.append(json.loads(line))
        return tables

    def _parse_tables(self, tables: List[dict]):
        table_docs, column_docs, page_docs = [], [], []
        table_id_to_idx, table_meta = {}, []
        col_global_id_to_idx, page_title_to_idx = {}, {}
        meta_table_ids, meta_col_global_ids, meta_page_titles = [], [], []
        edge_tc_src, edge_tc_dst = [], []
        edge_tp_src, edge_tp_dst = [], []
        page_to_table_idxs = {}

        for item in tqdm(tables, desc="解析表格"):
            try:
                header_list = item.get("header")
                if not header_list:
                    continue

                instance_rows = [
                    next(csv.reader([row_str.replace("\n", " ").replace("\r", " ")]))
                    for row_str in item.get("instances", [])
                ]

                table_id = make_key(item, self.cfg.key_fields)
                if table_id in table_id_to_idx:
                    continue

                current_table_idx = len(table_docs)
                table_id_to_idx[table_id] = current_table_idx
                meta_table_ids.append(table_id)
                table_meta.append({
                    "id": item.get("id", ""),
                    "file_name": item.get("file_name", ""),
                    "sheet_name": item.get("sheet_name", ""),
                })

                # 頁面節點
                metadata = item.get("metadata", {})
                page_title = (
                    metadata.get("table_page_title")
                    or metadata.get("title")
                    or metadata.get("table_section_title")
                    or item.get("file_name")
                    or f"__UNKNOWN_PAGE_{table_id}__"
                )
                if page_title not in page_title_to_idx:
                    current_page_idx = len(page_docs)
                    page_title_to_idx[page_title] = current_page_idx
                    page_docs.append(page_title)
                    meta_page_titles.append(page_title)
                else:
                    current_page_idx = page_title_to_idx[page_title]

                edge_tp_src.append(current_table_idx)
                edge_tp_dst.append(current_page_idx)

                page_to_table_idxs.setdefault(page_title, []).append(current_table_idx)

                # 表格文字描述
                table_doc = " ".join(filter(None, [
                    f"Page: {page_title}",
                    f"Sheet: {item.get('sheet_name', '')}",
                    f"Section: {metadata.get('table_section_title', '')}",
                    f"Columns: {', '.join(header_list)}",
                    f"Data: {'; '.join([', '.join(row) for row in instance_rows[:5]])}",
                ]))
                table_docs.append(table_doc)

                # 欄位節點
                for col_idx, col_name in enumerate(header_list):
                    col_global_id = f"{table_id}::{col_name}::{col_idx}"
                    if col_global_id in col_global_id_to_idx:
                        continue

                    current_col_idx = len(column_docs)
                    col_global_id_to_idx[col_global_id] = current_col_idx
                    meta_col_global_ids.append(col_global_id)

                    edge_tc_src.append(current_table_idx)
                    edge_tc_dst.append(current_col_idx)

                    sample_values = [
                        row[col_idx]
                        for row in instance_rows[:10]
                        if len(row) > col_idx and row[col_idx].strip()
                    ]
                    col_doc = " ".join(filter(None, [
                        f"Column: {col_name}",
                        f"Belongs to table: {page_title} - {item.get('sheet_name', '')}",
                        f"Values: {', '.join(sample_values)}",
                    ]))
                    column_docs.append(col_doc)

            except Exception as e:
                print(f"處理表格 {item.get('id')} 時發生錯誤: {e}")
                continue

        return (
            table_docs, column_docs, page_docs,
            table_id_to_idx, table_meta,
            col_global_id_to_idx, page_title_to_idx,
            meta_table_ids, meta_col_global_ids, meta_page_titles,
            edge_tc_src, edge_tc_dst,
            edge_tp_src, edge_tp_dst,
            page_to_table_idxs,
        )

    def _compute_embeddings(self, data: HeteroData, table_docs, column_docs, page_docs):
        bs = min(self.cfg.embed_batch_size, 16)  # 限制 batch size 避免 OOM

        def _encode_batched(docs, label):
            print(f"計算 {label} embeddings ({len(docs)} 筆)...")
            all_embeds = []
            for i in range(0, len(docs), bs):
                batch = [d[:512] for d in docs[i:i + bs]]  # 限制文字長度
                embeds = self.embedder.encode(batch, show_progress_bar=False,
                                              convert_to_numpy=True)
                all_embeds.append(embeds)
                if (i // bs) % 10 == 0:
                    torch.cuda.empty_cache()
            result = torch.tensor(np.vstack(all_embeds), dtype=torch.float)
            del all_embeds
            torch.cuda.empty_cache()
            return result

        data["table"].x = _encode_batched(table_docs, "Table")
        data["column"].x = _encode_batched(column_docs, "Column")
        data["page"].x = _encode_batched(page_docs, "Page")
        print("所有 embeddings 完成。")

    def _build_same_page_edges(self, data: HeteroData, page_to_table_idxs: dict):
        """每張表在同頁中最多連 k_same_page 個鄰居，避免大頁產生 N² 邊爆 GPU。"""
        import random as _rand
        rng = _rand.Random(42)
        k_cap = self.cfg.k_same_page

        src, dst = [], []
        for t_idxs in page_to_table_idxs.values():
            n = len(t_idxs)
            if n <= 1:
                continue
            if n - 1 <= k_cap:
                # 小頁直接全連
                for i in range(n):
                    for j in range(i + 1, n):
                        src.extend([t_idxs[i], t_idxs[j]])
                        dst.extend([t_idxs[j], t_idxs[i]])
            else:
                # 大頁：每張表隨機取 k_cap 個同頁鄰居
                for i, src_idx in enumerate(t_idxs):
                    others = t_idxs[:i] + t_idxs[i + 1:]
                    sampled = rng.sample(others, k_cap)
                    for dst_idx in sampled:
                        src.append(src_idx)
                        dst.append(dst_idx)
        if src:
            data["table", "same_page", "table"].edge_index = torch.tensor([src, dst], dtype=torch.long)
            print(f"same_page 邊: {len(src)} 條 (cap={k_cap})")

    def _build_similar_table_edges(self, data: HeteroData):
        xt = F.normalize(data["table"].x, p=2, dim=1)
        sim = torch.matmul(xt, xt.T)
        sim.fill_diagonal_(float("-inf"))
        k = min(self.cfg.k_table, xt.size(0) - 1)
        _, top_k = torch.topk(sim, k=k, dim=1)

        src, dst = [], []
        for i in range(xt.size(0)):
            for j in top_k[i]:
                src.append(i)
                dst.append(j.item())
        if src:
            data["table", "similar_table", "table"].edge_index = torch.tensor([src, dst], dtype=torch.long)
            print(f"similar_table 邊: {len(src)} 條")

    def _build_similar_content_edges(self, data: HeteroData):
        xc = F.normalize(data["column"].x, p=2, dim=1)
        sim = torch.matmul(xc, xc.T)
        sim.fill_diagonal_(float("-inf"))
        k = min(self.cfg.k_column, xc.size(0) - 1)
        _, top_k = torch.topk(sim, k=k, dim=1)

        src, dst = [], []
        for i in range(xc.size(0)):
            for j in top_k[i]:
                src.append(i)
                dst.append(j.item())
        if src:
            data["column", "similar_content", "column"].edge_index = torch.tensor([src, dst], dtype=torch.long)
            print(f"similar_content 邊: {len(src)} 條")

    def _build_shared_column_edges(self, data, meta_col_global_ids, edge_tc_src, edge_tc_dst):
        col_idx_to_table_idx = {}
        for t_idx, c_idx in zip(edge_tc_src, edge_tc_dst):
            col_idx_to_table_idx[c_idx] = t_idx

        col_name_to_tables = defaultdict(set)
        for idx, gid in enumerate(meta_col_global_ids):
            parts = gid.split("::")
            if len(parts) >= 2:
                col_name = parts[1].strip()
                if col_name and idx in col_idx_to_table_idx:
                    col_name_to_tables[col_name].add(col_idx_to_table_idx[idx])

        edge_set = set()
        for table_indices in col_name_to_tables.values():
            indices_list = list(table_indices)
            if len(indices_list) > 1:
                for i, j in combinations(indices_list, 2):
                    edge_set.add((i, j))
                    edge_set.add((j, i))

        if edge_set:
            src, dst = zip(*edge_set)
            data["table", "shared_column_name", "table"].edge_index = torch.tensor(
                [list(src), list(dst)], dtype=torch.long
            )
            print(f"shared_column_name 邊: {len(edge_set)} 條")

    def _build_reverse_edges(self, data: HeteroData):
        for src_type, edge_type, dst_type in list(data.edge_types):
            if src_type != dst_type:
                rev_name = f"rev_{edge_type}"
                edge_index = data[src_type, edge_type, dst_type].edge_index
                data[dst_type, rev_name, src_type].edge_index = edge_index.flip(0)
        print(f"反向邊建立完成，共 {len(data.edge_types)} 種邊類型")

    def release(self):
        """釋放嵌入模型記憶體"""
        del self._embedder
        self._embedder = None
        torch.cuda.empty_cache()
