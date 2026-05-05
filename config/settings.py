"""GQA 集中式設定檔 - 所有路徑、超參數、資料集配置統一管理"""

from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, Tuple


# === 專案根目錄 ===
PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    """GQA 系統設定，所有模組共用此設定物件"""

    # --- 路徑設定 ---
    project_root: Path = PROJECT_ROOT
    data_dir: Path = PROJECT_ROOT / "data"
    table_dir: Path = PROJECT_ROOT / "data" / "table"
    processed_dir: Path = PROJECT_ROOT / "data" / "processed"
    checkpoint_dir: Path = PROJECT_ROOT / "checkpoints"
    results_dir: Path = PROJECT_ROOT / "results"
    config_dir: Path = PROJECT_ROOT / "config"

    # --- 資料集設定 ---
    dataset: str = "datagov"
    key_fields: Tuple[str, ...] = ("id",)

    # --- 嵌入模型 ---
    embed_model: str = "BAAI/bge-m3"
    embed_dim: int = 1024
    device: str = "cuda"

    # --- 圖構建參數 ---
    k_table: int = 5          # 表格相似度邊 Top-K
    k_column: int = 5         # 欄位相似度邊 Top-K
    k_same_page: int = 20     # 同頁鄰居最多取 K 個（防止 N² 邊爆炸）
    embed_batch_size: int = 128

    # --- 訓練超參數 ---
    hidden_channels: int = 768
    dropout: float = 0.10
    learning_rate: float = 5.5e-4
    weight_decay: float = 0.032
    sage_aggr: str = "min"
    hetero_aggr: str = "max"
    num_epochs: int = 30
    warmup_epochs: int = 2
    batch_size: int = 128
    chunk_size: int = 1024
    clip_grad_norm: float = 0.60
    temp_start: float = 0.05
    temp_end: float = 0.03
    smooth_start: float = 0.120
    smooth_end: float = 0.060
    num_hard_negatives: int = 3
    remining_interval: int = 1
    early_stopping_patience: int = 10

    # --- 評估參數 ---
    top_k: int = 10
    rag_retrieve_top_k: int = 10
    rag_max_rows_per_table: int = 5
    rag_max_columns_per_table: int = 8
    rag_prompt_char_limit: int = 12000
    generator_model: str = "llama3.1:8b-instruct-fp16"

    # --- 爬蟲設定 ---
    crawl_target_total: int = 5000
    crawl_max_rows: int = 50
    crawl_min_rows: int = 3
    crawl_min_cols: int = 2
    crawl_max_csv_size: int = 10 * 1024 * 1024
    crawl_request_timeout: int = 30
    crawl_delay: float = 0.3
    train_ratio: float = 0.8
    dev_ratio: float = 0.1
    test_ratio: float = 0.1

    # --- Query 生成設定 ---
    query_gen_model: str = "llama3.1:8b-instruct-fp16"
    query_gen_endpoint: str = "https://ollama.nlpnchu.org/api/generate"
    query_gen_tags_endpoint: str = "https://ollama.nlpnchu.org/api/tags"
    query_gen_min_per_table: int = 4
    query_gen_max_per_table: int = 8
    query_gen_max_retries: int = 5
    query_gen_preview_rows: int = 20
    query_gen_request_timeout: int = 180
    query_gen_temperature: float = 0.4
    query_gen_output_dataset: str = "datagov_new"  # 輸出到新資料夾，舊 datagov 不動
    query_gen_self_retrieval_top_k: int = 20
    query_gen_enable_self_retrieval: bool = True
    query_gen_sample_every: int = 100

    # --- 便捷路徑方法 ---
    def table_path(self, split: str) -> Path:
        return self.table_dir / split / self.dataset / "table.jsonl"

    def query_path(self, split: str) -> Path:
        return self.table_dir / split / self.dataset / "query.jsonl"

    def query_gen_output_path(self, split: str) -> Path:
        return self.table_dir / split / self.query_gen_output_dataset / "query.jsonl"

    def query_gen_stats_path(self, split: str) -> Path:
        return self.results_dir / "query_gen" / f"{split}_stats.json"

    def query_gen_failed_path(self, split: str) -> Path:
        return self.results_dir / "query_gen" / f"{split}_failed.jsonl"

    def query_gen_samples_path(self, split: str) -> Path:
        return self.results_dir / "query_gen" / f"{split}_samples.jsonl"

    def graph_path(self, split: str) -> Path:
        return self.processed_dir / split / self.dataset / "graph.pt"

    def model_path(self) -> Path:
        return self.checkpoint_dir / self.dataset / "model.pt"

    def api_key_path(self) -> Path:
        return self.config_dir / "api_keys.json"

    def result_path(self, name: str = None) -> Path:
        name = name or self.dataset
        return self.results_dir / "evaluate" / f"{name}.json"

    def ensure_dirs(self):
        """確保所有必要目錄存在"""
        for split in ("train", "dev", "test"):
            (self.table_dir / split / self.dataset).mkdir(parents=True, exist_ok=True)
            (self.processed_dir / split / self.dataset).mkdir(parents=True, exist_ok=True)
        (self.checkpoint_dir / self.dataset).mkdir(parents=True, exist_ok=True)
        (self.results_dir / "evaluate").mkdir(parents=True, exist_ok=True)

    @property
    def best_params(self) -> Dict:
        """返回訓練用的超參數字典"""
        return {
            "LEARNING_RATE": self.learning_rate,
            "HIDDEN_CHANNELS": self.hidden_channels,
            "DROPOUT": self.dropout,
            "WEIGHT_DECAY": self.weight_decay,
            "SAGE_AGGR": self.sage_aggr,
            "HETERO_AGGR": self.hetero_aggr,
            "CLIP_GRAD_NORM": self.clip_grad_norm,
            "TEMP_START": self.temp_start,
            "TEMP_END": self.temp_end,
            "SMOOTH_START": self.smooth_start,
            "SMOOTH_END": self.smooth_end,
            "NUM_EPOCHS": self.num_epochs,
            "WARMUP_EPOCHS": self.warmup_epochs,
            "BATCH_SIZE": self.batch_size,
            "CHUNK_SIZE": self.chunk_size,
        }


# 全域預設設定實例
_default_settings = None


def get_settings(**overrides) -> Settings:
    """取得設定實例，可傳入覆寫參數"""
    global _default_settings
    if overrides:
        return Settings(**overrides)
    if _default_settings is None:
        _default_settings = Settings()
    return _default_settings
