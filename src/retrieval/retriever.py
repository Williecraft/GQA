"""檢索模組 - 提供即時查詢介面，適合網頁後端呼叫

使用方式:
    retriever = Retriever()
    retriever.load()  # 載入模型與圖 (僅需一次)
    results = retriever.query("台北市人口統計", top_k=5)
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import torch
import torch.nn.functional as F
from sentence_transformers import SentenceTransformer

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings
from src.model.twig import TWIGModel, get_embedder


def make_key(item: dict, key_fields: tuple) -> str:
    return "|".join(str(item.get(f, "")) for f in key_fields)


class Retriever:
    """表格檢索器 - 常駐記憶體的推論服務

    設計為 Web API 後端使用：
      1. 啟動時呼叫 load() 載入模型與圖
      2. 每次查詢呼叫 query() 即時回傳結果
      3. 不再使用時呼叫 release() 釋放資源
    """

    def __init__(self, settings: Settings = None):
        self.cfg = settings or get_settings()
        self._model: Optional[TWIGModel] = None
        self._embedder: Optional[SentenceTransformer] = None
        self._table_emb: Optional[torch.Tensor] = None
        self._idx_to_meta: Dict[int, dict] = {}
        self._idx_to_id: Dict[int, str] = {}
        self._device = None
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def load(
        self,
        model_path: str = None,
        graph_path: str = None,
        split: str = "test",
    ):
        """載入模型、圖、嵌入模型至記憶體

        Args:
            model_path: 模型 checkpoint 路徑
            graph_path: 圖結構路徑
            split: 使用哪個 split 的圖
        """
        cfg = self.cfg
        model_path = model_path or str(cfg.model_path())
        graph_path = graph_path or str(cfg.graph_path(split))

        self._device = torch.device(cfg.device if torch.cuda.is_available() else "cpu")
        print(f"載入模型至 {self._device}...")

        # 載入圖
        data = torch.load(graph_path, map_location=self._device, weights_only=False)

        # 建立映射
        if hasattr(data, "metadata_maps") and "table_meta" in data.metadata_maps:
            table_meta = data.metadata_maps["table_meta"]
            table_id_to_idx = {}
            for idx, meta in enumerate(table_meta):
                key = make_key(meta, cfg.key_fields)
                if key not in table_id_to_idx:
                    table_id_to_idx[key] = idx

            self._idx_to_id = {v: str(k) for k, v in table_id_to_idx.items()}
            self._idx_to_meta = {idx: meta for idx, meta in enumerate(table_meta)}
        else:
            table_id_to_idx = data.metadata_maps.get("table_id_to_idx", {})
            self._idx_to_id = {v: str(k) for k, v in table_id_to_idx.items()}

        # 載入模型並預計算表格嵌入
        self._model, _ = TWIGModel.from_checkpoint(model_path, data, str(self._device))

        with torch.no_grad():
            data = data.to(self._device)
            self._table_emb = self._model.forward(data.x_dict, data.edge_index_dict)

        # 載入嵌入模型
        self._embedder = get_embedder(device=str(self._device))

        # 載入原始表格資料 (供回傳完整資訊)
        self._table_data = self._load_table_data(split)

        self._loaded = True
        print(f"載入完成: {self._table_emb.size(0)} 張表格已索引")

    def query(self, question: str, top_k: int = None) -> List[Dict]:
        """查詢最相關的表格

        Args:
            question: 自然語言查詢
            top_k: 返回前 K 個結果

        Returns:
            List[Dict]，每個 dict 包含:
              - rank: 排名 (1-based)
              - score: 相似度分數
              - table_id: 表格 ID
              - sheet_name: 工作表名稱
              - file_name: 檔案名稱
              - header: 欄位名稱列表
              - preview_rows: 前幾列資料
              - metadata: 完整 metadata
        """
        if not self._loaded:
            raise RuntimeError("請先呼叫 load() 載入模型")

        top_k = top_k or self.cfg.top_k

        # 嵌入查詢
        query_vec = self._embedder.encode([question], convert_to_tensor=True).to(self._device)
        query_vec = F.normalize(query_vec, p=2, dim=1)

        # 計算相似度
        with torch.no_grad():
            scores = torch.matmul(query_vec, self._table_emb.T).squeeze(0)
            k_val = min(top_k, scores.numel())
            top_scores, top_indices = torch.topk(scores, k=k_val, largest=True)

        # 組裝結果
        results = []
        for rank, (idx, score) in enumerate(
            zip(top_indices.cpu().tolist(), top_scores.cpu().tolist()), 1
        ):
            table_id = self._idx_to_id.get(idx, f"UNKNOWN_{idx}")
            meta = self._idx_to_meta.get(idx, {})
            table_info = self._table_data.get(table_id, {})

            result = {
                "rank": rank,
                "score": round(score, 4),
                "table_id": table_id,
                "sheet_name": meta.get("sheet_name", ""),
                "file_name": meta.get("file_name", ""),
                "header": table_info.get("header", []),
                "preview_rows": table_info.get("instances", [])[:5],
                "metadata": table_info.get("metadata", {}),
            }
            results.append(result)

        return results

    def batch_query(self, questions: List[str], top_k: int = None) -> List[List[Dict]]:
        """批次查詢多個問題

        Args:
            questions: 查詢列表
            top_k: 每個查詢返回前 K 個結果

        Returns:
            List[List[Dict]]，外層對應每個查詢
        """
        if not self._loaded:
            raise RuntimeError("請先呼叫 load() 載入模型")

        top_k = top_k or self.cfg.top_k

        query_vecs = self._embedder.encode(questions, convert_to_tensor=True).to(self._device)
        query_vecs = F.normalize(query_vecs, p=2, dim=1)

        all_results = []
        with torch.no_grad():
            scores = torch.matmul(query_vecs, self._table_emb.T)

            for qi in range(len(questions)):
                k_val = min(top_k, scores.size(1))
                top_scores, top_indices = torch.topk(scores[qi], k=k_val, largest=True)

                results = []
                for rank, (idx, sc) in enumerate(
                    zip(top_indices.cpu().tolist(), top_scores.cpu().tolist()), 1
                ):
                    table_id = self._idx_to_id.get(idx, f"UNKNOWN_{idx}")
                    meta = self._idx_to_meta.get(idx, {})
                    table_info = self._table_data.get(table_id, {})

                    results.append({
                        "rank": rank,
                        "score": round(sc, 4),
                        "table_id": table_id,
                        "sheet_name": meta.get("sheet_name", ""),
                        "file_name": meta.get("file_name", ""),
                        "header": table_info.get("header", []),
                        "preview_rows": table_info.get("instances", [])[:5],
                        "metadata": table_info.get("metadata", {}),
                    })
                all_results.append(results)

        return all_results

    def release(self):
        """釋放所有資源"""
        del self._model, self._embedder, self._table_emb
        self._model = None
        self._embedder = None
        self._table_emb = None
        self._idx_to_meta = {}
        self._idx_to_id = {}
        self._table_data = {}
        self._loaded = False
        torch.cuda.empty_cache()
        print("資源已釋放")

    def _load_table_data(self, split: str) -> Dict[str, dict]:
        """載入原始表格 JSONL 資料，以 table_id 為 key"""
        path = self.cfg.table_path(split)
        data = {}
        if not path.exists():
            return data
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                item = json.loads(line)
                key = make_key(item, self.cfg.key_fields)
                data[key] = item
        return data
