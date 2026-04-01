"""TWIG 模型定義 - 基於 GraphSAGE 的異構圖神經網路

架構:
  GraphSAGE (2 層) → to_hetero → GraphNorm → MLP 投影頭 → L2 正規化
"""

import torch
import torch.nn.functional as F
from torch import nn
from torch_geometric.data import HeteroData
from torch_geometric.nn import GraphSAGE, to_hetero, GraphNorm
from sentence_transformers import SentenceTransformer

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings


def get_embedder(model_name: str = None, device: str = "cuda") -> SentenceTransformer:
    """載入 SentenceTransformer 嵌入模型"""
    cfg = get_settings()
    model_name = model_name or cfg.embed_model
    return SentenceTransformer(model_name, device=device)


class TWIGModel(nn.Module):
    """異構圖 GNN 模型 (Table Web-Induced Graph)

    使用 GraphSAGE 聚合鄰居資訊，經 to_hetero 轉換為異構版本，
    最後通過投影頭輸出 L2 正規化的表格嵌入向量。
    """

    def __init__(
        self,
        embed_dim: int,
        hidden_channels: int,
        metadata,
        dropout: float = 0.2,
        sage_aggr: str = "mean",
        hetero_aggr: str = "sum",
    ):
        super().__init__()
        self.sage = GraphSAGE(
            in_channels=embed_dim,
            hidden_channels=hidden_channels,
            num_layers=2,
            out_channels=hidden_channels,
            aggr=sage_aggr,
        )
        self.hetero_sage = to_hetero(self.sage, metadata, aggr=hetero_aggr)
        self.norm = GraphNorm(hidden_channels)
        self.proj_head = nn.Sequential(
            nn.Linear(hidden_channels, hidden_channels),
            nn.ReLU(inplace=True),
            nn.Dropout(p=dropout),
            nn.Linear(hidden_channels, embed_dim),
        )

    def forward(self, x_dict: dict, edge_index_dict: dict) -> torch.Tensor:
        """前向傳播，返回 L2 正規化的表格嵌入"""
        x_dict_out = self.hetero_sage(x_dict, edge_index_dict)
        x_table = x_dict_out["table"]
        x_table = self.norm(x_table)
        table_features = self.proj_head(x_table)
        return F.normalize(table_features, p=2, dim=1)

    def score_tables(self, data: HeteroData, query_vec: torch.Tensor) -> torch.Tensor:
        """計算查詢向量與所有表格的相似度分數"""
        table_embeddings = self.forward(data.x_dict, data.edge_index_dict)
        query_vec_norm = F.normalize(query_vec.to(table_embeddings.device), p=2, dim=1)
        scores = torch.matmul(query_vec_norm, table_embeddings.T).squeeze(0)
        return scores

    @classmethod
    def from_checkpoint(cls, checkpoint_path: str, graph_data: HeteroData, device: str = "cuda"):
        """從 checkpoint 載入已訓練模型

        Args:
            checkpoint_path: 模型 .pt 檔案路徑
            graph_data: 用於取得 metadata 的圖結構
            device: 運算裝置

        Returns:
            (model, hps) 元組
        """
        device = torch.device(device if torch.cuda.is_available() else "cpu")
        checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
        hps = checkpoint.get("hps", {
            "HIDDEN_CHANNELS": 768,
            "DROPOUT": 0.10,
            "SAGE_AGGR": "min",
            "HETERO_AGGR": "max",
        })

        embed_dim = graph_data["table"].x.size(1)
        model = cls(
            embed_dim=embed_dim,
            hidden_channels=hps.get("HIDDEN_CHANNELS", 768),
            metadata=graph_data.metadata(),
            dropout=hps.get("DROPOUT", 0.2),
            sage_aggr=hps.get("SAGE_AGGR", "mean"),
            hetero_aggr=hps.get("HETERO_AGGR", "max"),
        ).to(device)

        model.load_state_dict(checkpoint["model_state_dict"], strict=False)
        model.eval()
        return model, hps
