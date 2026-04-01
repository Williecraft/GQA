"""訓練管線 - TWIG 模型的完整訓練流程

包含:
  - 資料載入與查詢嵌入
  - Hard Negative 挖掘
  - InfoNCE + Margin Loss 訓練
  - 驗證集 Early Stopping
  - Checkpoint 儲存
"""

import copy
import csv
import json
import random
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
import torch
import torch.nn.functional as F
import torch.optim as optim
from torch.cuda.amp import GradScaler, autocast
from torch.optim.lr_scheduler import CosineAnnealingLR, LambdaLR, SequentialLR
from tqdm import tqdm

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings
from src.model.twig import TWIGModel, get_embedder


SEED = 42
random.seed(SEED)
torch.manual_seed(SEED)
torch.cuda.manual_seed_all(SEED)


def make_key(item: dict, key_fields: tuple) -> str:
    return "|".join(str(item.get(f, "")) for f in key_fields)


class Trainer:
    """TWIG 模型訓練器"""

    def __init__(self, settings: Settings = None):
        self.cfg = settings or get_settings()

    def train(self) -> Optional[str]:
        """執行完整訓練流程

        Returns:
            儲存的模型路徑，若訓練失敗則返回 None
        """
        cfg = self.cfg
        device = torch.device(cfg.device if torch.cuda.is_available() else "cpu")
        print(f"\n{'='*60}")
        print(f"訓練 DATASET: {cfg.dataset}, DEVICE: {device}")
        print(f"{'='*60}")

        # 載入訓練圖
        graph_path = cfg.graph_path("train")
        if not graph_path.exists():
            print(f"錯誤：找不到 {graph_path}，請先執行 build_graph")
            return None

        data_cpu = torch.load(graph_path, map_location="cpu", weights_only=False)
        embed_dim = data_cpu["table"].x.size(1)
        id_to_idx = data_cpu.metadata_maps["table_id_to_idx"]

        # 載入訓練查詢
        query_path = cfg.query_path("train")
        queries_text, pos_indices_lists, hard_neg_indices = self._load_training_data(
            str(query_path), id_to_idx, data_cpu
        )
        if not queries_text:
            print("錯誤：沒有有效的訓練樣本")
            return None

        # 嵌入查詢
        embedder = get_embedder(device=str(device))
        query_vectors = self._embed_queries(queries_text, embedder, device)

        # 載入驗證集
        val_data_cpu, val_query_vectors, val_pos_indices_lists = self._load_validation(embedder, device)

        del embedder
        torch.cuda.empty_cache()

        # 訓練
        hps = {**cfg.best_params, "USE_HARD_NEG": True}
        data = data_cpu.clone().to(device)
        model, optimizer, scheduler, scaler = self._setup_components(embed_dim, data.metadata(), hps, device)

        best_val_recall = -1.0
        best_epoch = 0
        patience_counter = 0
        best_model_state = None
        current_hard_neg_indices = hard_neg_indices.copy()

        for epoch in range(1, hps["NUM_EPOCHS"] + 1):
            # 重新挖掘困難負樣本
            if epoch > 1 and epoch % cfg.remining_interval == 0:
                current_hard_neg_indices = self._mine_hard_negatives(
                    model, data, query_vectors, pos_indices_lists, cfg.num_hard_negatives, device
                )

            avg_loss, _, _ = self._train_one_epoch(
                model, data, optimizer, scaler, scheduler,
                query_vectors, pos_indices_lists, current_hard_neg_indices,
                hps, epoch, device,
            )

            # 驗證
            if val_data_cpu is not None and val_query_vectors is not None:
                val_data = val_data_cpu.clone().to(device)
                val_metrics = self._evaluate(model, val_data, val_query_vectors, val_pos_indices_lists, hps, device)
                val_recall = val_metrics["recall@10"]

                print(f"  Epoch {epoch}/{hps['NUM_EPOCHS']} | Loss: {avg_loss:.4f} "
                      f"| Val R@10: {val_recall:.4f} | Val MRR: {val_metrics['mrr']:.4f}")

                if val_recall > best_val_recall:
                    best_val_recall = val_recall
                    best_epoch = epoch
                    patience_counter = 0
                    best_model_state = copy.deepcopy(model.state_dict())
                else:
                    patience_counter += 1

                del val_data
                torch.cuda.empty_cache()

                if patience_counter >= cfg.early_stopping_patience:
                    print(f"\n  [Early Stopping] Epoch {best_epoch} | Best R@10: {best_val_recall:.4f}")
                    break
            else:
                if epoch % 5 == 0 or epoch == hps["NUM_EPOCHS"]:
                    print(f"  Epoch {epoch}/{hps['NUM_EPOCHS']} | Loss: {avg_loss:.4f}")

        # 使用最佳模型
        if best_model_state is not None:
            model.load_state_dict(best_model_state)

        # 儲存
        save_path = cfg.model_path()
        save_path.parent.mkdir(parents=True, exist_ok=True)
        torch.save({
            "model_state_dict": model.state_dict(),
            "hps": hps,
            "best_recall": best_val_recall,
            "best_epoch": best_epoch,
        }, save_path)
        print(f"模型已儲存至 {save_path}")

        del model, optimizer, scheduler, scaler, data
        torch.cuda.empty_cache()
        return str(save_path)

    # ------------------------------------------------------------------
    # 內部方法
    # ------------------------------------------------------------------

    def _load_training_data(self, query_file: str, id_to_idx: dict, data=None):
        cfg = self.cfg

        if data is not None and hasattr(data, "metadata_maps") and "table_meta" in data.metadata_maps:
            table_meta = data.metadata_maps["table_meta"]
            id_to_idx = {}
            for idx, meta in enumerate(table_meta):
                key = make_key(meta, cfg.key_fields)
                if key not in id_to_idx:
                    id_to_idx[key] = idx

        # 建立鄰居索引
        table_neighbors = {}
        if data is not None:
            try:
                t2c = data["table", "has_column", "column"].edge_index.cpu()
                c2c = data["column", "similar_content", "column"].edge_index.cpu()
                c2t_map = {}
                for i in range(t2c.size(1)):
                    c2t_map[t2c[1, i].item()] = t2c[0, i].item()
                for i in range(c2c.size(1)):
                    c_src, c_dst = c2c[0, i].item(), c2c[1, i].item()
                    if c_src in c2t_map and c_dst in c2t_map:
                        t_src, t_dst = c2t_map[c_src], c2t_map[c_dst]
                        if t_src != t_dst:
                            table_neighbors.setdefault(t_src, set()).add(t_dst)
            except Exception:
                pass

        training_samples = []
        if not Path(query_file).exists():
            print(f"警告：找不到 {query_file}")
            return [], [], []

        with open(query_file, "r", encoding="utf-8") as f:
            for line in f:
                temp = json.loads(line)
                ground_truth_list = temp.get("ground_truth_list", []) or []
                pos_indices = []
                for gt in ground_truth_list:
                    if all(gt.get(f) is not None for f in cfg.key_fields):
                        key = make_key(gt, cfg.key_fields)
                        idx = id_to_idx.get(key, -1)
                        if idx != -1:
                            pos_indices.append(idx)

                if not pos_indices:
                    continue

                all_neighbors = set()
                for pos_idx in pos_indices:
                    all_neighbors.update(table_neighbors.get(pos_idx, set()))
                all_neighbors -= set(pos_indices)
                neighbors = list(all_neighbors)

                n_neg = cfg.num_hard_negatives
                hard_negs = (random.sample(neighbors, n_neg) if len(neighbors) >= n_neg
                             else neighbors + [-1] * (n_neg - len(neighbors)))

                questions = temp.get("questions", [])
                if not questions and "question" in temp:
                    questions = [temp["question"]]

                for question in questions:
                    if question and question.strip():
                        training_samples.append((question, pos_indices, hard_negs))

        if not training_samples:
            return [], [], []

        queries_text, pos_indices_lists, hard_neg_indices = [list(t) for t in zip(*training_samples)]
        print(f"載入 {len(queries_text)} 個訓練樣本")
        return queries_text, pos_indices_lists, hard_neg_indices

    def _embed_queries(self, queries_text, embedder, device):
        vecs = embedder.encode(queries_text, show_progress_bar=True)
        return torch.tensor(vecs, dtype=torch.float, device=device)

    def _load_validation(self, embedder, device):
        cfg = self.cfg
        val_graph_path = cfg.graph_path("dev")
        val_query_path = cfg.query_path("dev")

        if not val_graph_path.exists() or not val_query_path.exists():
            return None, None, None

        val_data_cpu = torch.load(val_graph_path, map_location="cpu", weights_only=False)
        val_id_to_idx = val_data_cpu.metadata_maps.get("table_id_to_idx", {})
        val_queries, val_pos, _ = self._load_training_data(str(val_query_path), val_id_to_idx, val_data_cpu)

        if not val_queries:
            return None, None, None

        val_vecs = self._embed_queries(val_queries, embedder, device)
        print(f"驗證集: {len(val_queries)} 個樣本")
        return val_data_cpu, val_vecs, val_pos

    def _setup_components(self, embed_dim, metadata, hps, device):
        model = TWIGModel(
            embed_dim=embed_dim,
            hidden_channels=hps["HIDDEN_CHANNELS"],
            metadata=metadata,
            dropout=hps["DROPOUT"],
            sage_aggr=hps.get("SAGE_AGGR", "mean"),
            hetero_aggr=hps.get("HETERO_AGGR", "max"),
        ).to(device)

        optimizer = optim.AdamW(model.parameters(), lr=hps["LEARNING_RATE"], weight_decay=hps["WEIGHT_DECAY"])
        warmup = LambdaLR(optimizer, lr_lambda=lambda e: min(1.0, (e + 1) / float(hps["WARMUP_EPOCHS"])))
        cosine = CosineAnnealingLR(optimizer, T_max=hps["NUM_EPOCHS"] - hps["WARMUP_EPOCHS"])
        scheduler = SequentialLR(optimizer, schedulers=[warmup, cosine], milestones=[hps["WARMUP_EPOCHS"]])
        scaler = GradScaler(enabled=(device.type == "cuda"))

        return model, optimizer, scheduler, scaler

    def _compute_scores_chunked(self, q_norm, table_emb, chunk_size=1024):
        parts = []
        for i in range(0, table_emb.size(0), chunk_size):
            parts.append(torch.matmul(q_norm, table_emb[i:i + chunk_size].T))
        return torch.cat(parts, dim=1)

    def _mine_hard_negatives(self, model, data, query_vectors, pos_indices_lists, num_hard, device):
        model.eval()
        with torch.no_grad():
            table_emb = F.normalize(model.forward(data.x_dict, data.edge_index_dict), p=2, dim=1)
            q_norm = F.normalize(query_vectors, p=2, dim=1)
            num_tables = table_emb.size(0)
            actual_k = min(num_hard, num_tables - 1)

            all_topk = []
            for start in range(0, len(query_vectors), 1024):
                end = min(start + 1024, len(query_vectors))
                q_chunk = q_norm[start:end]
                sim_chunk = torch.matmul(q_chunk, table_emb.T)
                for i in range(end - start):
                    for pos_idx in pos_indices_lists[start + i]:
                        if 0 <= pos_idx < num_tables:
                            sim_chunk[i, pos_idx] = -float("inf")
                _, topk_idx = torch.topk(sim_chunk, k=actual_k, dim=1)
                all_topk.extend(topk_idx.tolist())

            if actual_k < num_hard:
                padding = [-1] * (num_hard - actual_k)
                all_topk = [negs + padding for negs in all_topk]

        model.train()
        return all_topk

    def _train_one_epoch(self, model, data, optimizer, scaler, scheduler,
                         query_vectors, pos_indices_lists, hard_neg_indices, hps, epoch, device):
        model.train()
        total_loss = 0.0
        indices = list(range(len(query_vectors)))
        random.shuffle(indices)

        progress = epoch / float(hps["NUM_EPOCHS"])
        curr_temp = hps["TEMP_END"] if epoch > hps["NUM_EPOCHS"] * 0.7 else hps["TEMP_START"]
        curr_smooth = hps["SMOOTH_START"] + (hps["SMOOTH_END"] - hps["SMOOTH_START"]) * progress

        batch_iter = tqdm(range(0, len(indices), hps["BATCH_SIZE"]), desc=f"Epoch {epoch}/{hps['NUM_EPOCHS']}")

        for start in batch_iter:
            end = min(start + hps["BATCH_SIZE"], len(indices))
            batch_idx = indices[start:end]
            q_batch = query_vectors[batch_idx]
            labels = torch.tensor([pos_indices_lists[i][0] for i in batch_idx], dtype=torch.long, device=device)

            optimizer.zero_grad()

            with autocast(enabled=(device.type == "cuda")):
                table_emb = model.forward(data.x_dict, data.edge_index_dict)
                q_norm = F.normalize(q_batch, p=2, dim=1)
                logits = self._compute_scores_chunked(q_norm, table_emb, hps["CHUNK_SIZE"]) / curr_temp
                loss_ce = F.cross_entropy(logits, labels, label_smoothing=curr_smooth)

                loss_hard = 0.0
                if hps.get("USE_HARD_NEG", False):
                    batch_hard = [hard_neg_indices[i] for i in batch_idx]
                    hard_t = torch.tensor(batch_hard, device=device, dtype=torch.long)
                    mask = (hard_t != -1)
                    safe = hard_t.clone()
                    safe[~mask] = 0
                    pos_scores = logits[range(len(batch_idx)), labels]
                    neg_scores = torch.gather(logits, 1, safe)
                    margin = 0.2 / curr_temp
                    losses = F.relu(neg_scores - pos_scores.unsqueeze(1) + margin) * mask.float()
                    loss_hard = losses.sum() / (mask.sum() + 1e-9)

                loss = loss_ce + 0.5 * loss_hard

            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=hps["CLIP_GRAD_NORM"])
            scaler.step(optimizer)
            scaler.update()
            total_loss += loss.item()

        scheduler.step()
        return total_loss / max(1, len(batch_iter)), curr_temp, curr_smooth

    def _evaluate(self, model, data, query_vectors, pos_indices_lists, hps, device):
        model.eval()
        with torch.no_grad():
            table_emb = model.forward(data.x_dict, data.edge_index_dict)
            q_norm = F.normalize(query_vectors, p=2, dim=1)
            score_mat = self._compute_scores_chunked(q_norm, table_emb, hps["CHUNK_SIZE"]).cpu()

            hits = {k: 0 for k in [1, 5, 10]}
            mrr_sum = 0.0
            num_q = score_mat.size(0)

            for qi in range(num_q):
                rank_indices = torch.argsort(score_mat[qi], descending=True)
                pos_set = set(pos_indices_lists[qi])
                best_rank = float("inf")
                for pos_idx in pos_set:
                    rank_pos = (rank_indices == pos_idx).nonzero(as_tuple=True)[0]
                    if rank_pos.numel() > 0:
                        best_rank = min(best_rank, rank_pos.item() + 1)
                if best_rank < float("inf"):
                    mrr_sum += 1.0 / best_rank
                    for k in hits:
                        if best_rank <= k:
                            hits[k] += 1

        return {"mrr": mrr_sum / num_q, **{f"recall@{k}": hits[k] / num_q for k in hits}}
