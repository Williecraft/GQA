"""評估模組 - 計算表格檢索的各項指標

指標:
  - Recall@k (k=1,5,10): 找回比例
  - MRR: Mean Reciprocal Rank
  - nDCG@k (k=5,10): Normalized Discounted Cumulative Gain
  - Precision@5
  - Full Recall@5: 所有相關表格都在 Top-5 內
"""

import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import torch
import torch.nn.functional as F
from tqdm import tqdm

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings
from src.model.twig import TWIGModel, get_embedder


def make_key(item: dict, key_fields: tuple) -> str:
    return "|".join(str(item.get(f, "")) for f in key_fields)


class Evaluator:
    """表格檢索評估器"""

    def __init__(self, settings: Settings = None):
        self.cfg = settings or get_settings()

    def evaluate(
        self,
        split: str = "test",
        model_path: str = None,
        graph_path: str = None,
        query_path: str = None,
    ) -> Dict:
        """評估模型在指定分割上的檢索效能

        Args:
            split: 資料分割 ("test", "dev")
            model_path: 模型路徑 (預設使用 settings)
            graph_path: 圖路徑 (預設使用 settings)
            query_path: 查詢路徑 (預設使用 settings)

        Returns:
            包含所有指標的字典
        """
        cfg = self.cfg
        model_path = model_path or str(cfg.model_path())
        graph_path = graph_path or str(cfg.graph_path(split))
        query_path = query_path or str(cfg.query_path(split))

        if not Path(graph_path).exists():
            print(f"錯誤：找不到 {graph_path}")
            return {}
        if not Path(model_path).exists():
            print(f"錯誤：找不到 {model_path}")
            return {}

        print(f"\n{'='*60}")
        print(f"評估 split={split}, dataset={cfg.dataset}")
        print(f"{'='*60}")

        device, data, idx_to_id, model = self._load_graph_and_model(graph_path, model_path)
        mapping_keys = set(idx_to_id.values())
        embedder = get_embedder(device=str(device))

        queries = self._parse_queries(query_path, mapping_keys)
        questions = [q for q, _ in queries]
        relevants = [gt for _, gt in queries]

        eval_count = sum(1 for gt in relevants if len(gt) > 0)

        # 嵌入查詢
        query_vecs = embedder.encode(questions, show_progress_bar=True, convert_to_tensor=True).to(device)
        query_vecs = F.normalize(query_vecs, p=2, dim=1)

        # GNN 表格嵌入
        with torch.no_grad():
            table_emb = model.forward(data.to(device).x_dict, data.to(device).edge_index_dict)

        # 計算指標
        recall1 = recall5 = recall10 = 0.0
        exact_match5 = mrr = ndcg5 = ndcg10 = precision5 = 0.0

        with torch.no_grad():
            chunk_size = 256
            for start in tqdm(range(0, len(queries), chunk_size), desc="評估中"):
                end = min(start + chunk_size, len(queries))
                q_chunk = query_vecs[start:end]
                scores = torch.matmul(q_chunk, table_emb.T)

                for i in range(end - start):
                    relevant_ids = relevants[start + i]
                    if not relevant_ids:
                        continue

                    _, top_indices = torch.topk(scores[i], k=min(cfg.top_k, scores.size(1)))
                    retrieved = [idx_to_id.get(idx.item(), "") for idx in top_indices]

                    recall1 += self._full_recall_at_k(retrieved, relevant_ids, 1)
                    recall5 += self._full_recall_at_k(retrieved, relevant_ids, 5)
                    recall10 += self._full_recall_at_k(retrieved, relevant_ids, 10)

                    if set(relevant_ids).issubset(set(retrieved[:5])):
                        exact_match5 += 1.0

                    mrr += self._reciprocal_rank(retrieved, relevant_ids)
                    ndcg5 += self._ndcg_at_k(retrieved, relevant_ids, 5)
                    ndcg10 += self._ndcg_at_k(retrieved, relevant_ids, 10)
                    precision5 += self._precision_at_k(retrieved, relevant_ids, 5)

        if eval_count == 0:
            print("無可對齊的 ground truth")
            return {"eval_count": 0}

        results = {
            "eval_count": eval_count,
            "total": len(queries),
            "Recall@1": recall1 / eval_count,
            "Recall@5": recall5 / eval_count,
            "Recall@10": recall10 / eval_count,
            "MRR@k": mrr / eval_count,
            "nDCG@5": ndcg5 / eval_count,
            "nDCG@10": ndcg10 / eval_count,
            "Precision@5": precision5 / eval_count,
            "Full Recall@5": exact_match5 / eval_count,
        }

        print("\n===== 評估結果 =====")
        for k, v in results.items():
            if k not in ("eval_count", "total"):
                print(f"  {k}: {v:.4f}")
        print("====================")

        # 儲存結果
        result_path = cfg.result_path()
        result_path.parent.mkdir(parents=True, exist_ok=True)
        with open(result_path, "w", encoding="utf-8") as f:
            json.dump({"dataset": cfg.dataset, "split": split, "results": results}, f, ensure_ascii=False, indent=2)
        print(f"結果已儲存至 {result_path}")

        return results

    # ------------------------------------------------------------------
    # 內部方法
    # ------------------------------------------------------------------

    def _load_graph_and_model(self, graph_path, model_path):
        device = torch.device(self.cfg.device if torch.cuda.is_available() else "cpu")
        data = torch.load(graph_path, map_location=device, weights_only=False)

        if hasattr(data, "metadata_maps") and "table_meta" in data.metadata_maps:
            table_meta = data.metadata_maps["table_meta"]
            table_id_to_idx = {}
            for idx, meta in enumerate(table_meta):
                key = make_key(meta, self.cfg.key_fields)
                if key not in table_id_to_idx:
                    table_id_to_idx[key] = idx
        else:
            table_id_to_idx = data.metadata_maps.get("table_id_to_idx", {})

        model, _ = TWIGModel.from_checkpoint(model_path, data, str(device))
        idx_to_id = {v: str(k) for k, v in table_id_to_idx.items()}

        return device, data, idx_to_id, model

    def _parse_queries(self, query_file, mapping_keys) -> List[Tuple[str, Set[str]]]:
        queries = []
        with open(query_file, "r", encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                question = obj.get("question", "").strip()
                if not question:
                    questions = obj.get("questions", [])
                    question = questions[0].strip() if questions else ""
                if not question:
                    continue

                gt_list = obj.get("ground_truth_list", []) or []
                gt_keys: Set[str] = set()
                for gt in gt_list:
                    if all(gt.get(f) is not None for f in self.cfg.key_fields):
                        key = make_key(gt, self.cfg.key_fields)
                        if key in mapping_keys:
                            gt_keys.add(key)

                queries.append((question, gt_keys))
        return queries

    @staticmethod
    def _full_recall_at_k(retrieved, relevant_ids, k):
        if not relevant_ids:
            return 0.0
        retrieved_set = set(retrieved[:k])
        return len(retrieved_set & set(relevant_ids)) / len(relevant_ids)

    @staticmethod
    def _reciprocal_rank(retrieved, relevant_ids):
        for i, rid in enumerate(retrieved, 1):
            if rid in relevant_ids:
                return 1.0 / i
        return 0.0

    @staticmethod
    def _ndcg_at_k(retrieved, relevant_ids, k):
        dcg = sum(1.0 / math.log2(i + 1) for i, rid in enumerate(retrieved[:k], 1) if rid in relevant_ids)
        num_rel = min(len(relevant_ids), k)
        idcg = sum(1.0 / math.log2(i + 1) for i in range(1, num_rel + 1))
        return dcg / idcg if idcg > 0 else 0.0

    @staticmethod
    def _precision_at_k(retrieved, relevant_ids, k):
        if k == 0:
            return 0.0
        return len(set(retrieved[:k]) & set(relevant_ids)) / k
