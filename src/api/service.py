"""GQA 高階服務 API - 統一封裝所有功能，供網頁後端直接呼叫

使用方式:
    from src.api.service import GQAService

    # 初始化
    service = GQAService()

    # 完整流程
    service.crawl_data()          # 1. 爬取政府資料
    service.build_graphs()        # 2. 建構圖
    service.train_model()         # 3. 訓練模型
    service.evaluate()            # 4. 評估模型

    # Web 查詢 (常駐服務)
    service.start()               # 載入模型到記憶體
    results = service.query("台北市人口統計")
    service.stop()                # 釋放資源
"""

from pathlib import Path
from typing import Dict, List, Optional

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings
from src.data.crawler import GovDataCrawler
from src.data.loader import DataLoader
from src.graph.builder import GraphBuilder
from src.model.trainer import Trainer
from src.retrieval.evaluator import Evaluator
from src.retrieval.retriever import Retriever
from src.rag.pipeline import RAGPipeline


class GQAService:
    """GQA 統一服務介面

    整合爬蟲、圖建構、訓練、評估、檢索等所有功能，
    提供簡潔的 API 供網頁後端或 CLI 呼叫。
    """

    def __init__(self, settings: Settings = None):
        self.cfg = settings or get_settings()
        self.cfg.ensure_dirs()
        self._retriever: Optional[Retriever] = None
        self._rag_pipeline: Optional[RAGPipeline] = None

    # ==================================================================
    # 資料管理
    # ==================================================================

    def crawl_data(self) -> Dict[str, int]:
        """爬取政府開放資料

        Returns:
            各 split 的表格數量 {"train": N, "dev": N, "test": N}
        """
        crawler = GovDataCrawler(self.cfg)
        return crawler.crawl()

    def merge_data(self) -> Dict[str, int]:
        """合併 train/dev/test 為 'all' split，供檢索服務使用全部資料

        Returns:
            {"tables": N, "queries": N}
        """
        loader = DataLoader(self.cfg)
        return loader.merge_all_splits()

    def data_summary(self) -> Dict[str, Dict[str, int]]:
        """查看各 split 的資料統計"""
        loader = DataLoader(self.cfg)
        return loader.summary()

    # ==================================================================
    # 圖建構
    # ==================================================================

    def build_graphs(self, splits: List[str] = None):
        """建構異構圖

        Args:
            splits: 要建構的 split 列表，預設 ["train", "dev", "test"]
        """
        splits = splits or ["train", "dev", "test"]
        builder = GraphBuilder(self.cfg)
        for split in splits:
            table_path = self.cfg.table_path(split)
            if not table_path.exists():
                print(f"跳過 {split}: 找不到 {table_path}")
                continue
            builder.build(split)
        builder.release()

    # ==================================================================
    # 訓練
    # ==================================================================

    def train_model(self) -> Optional[str]:
        """訓練 TWIG 模型

        Returns:
            儲存的模型路徑
        """
        trainer = Trainer(self.cfg)
        return trainer.train()

    # ==================================================================
    # 評估
    # ==================================================================

    def evaluate(self, split: str = "test") -> Dict:
        """評估模型效能

        Args:
            split: 評估用的資料分割

        Returns:
            評估指標字典
        """
        evaluator = Evaluator(self.cfg)
        return evaluator.evaluate(split=split)

    # ==================================================================
    # 即時檢索 (Web 服務)
    # ==================================================================

    def start(self, split: str = "all"):
        """啟動檢索服務，載入模型到記憶體

        Args:
            split: 使用哪個 split 的圖作為檢索索引 (預設 "all" = 全部資料)
        """
        if self._retriever is not None and self._retriever.is_loaded:
            print("檢索服務已在運行中")
            return
        self._retriever = Retriever(self.cfg)
        self._retriever.load(split=split)
        self._rag_pipeline = RAGPipeline(self.cfg)

    def stop(self):
        """停止檢索服務，釋放資源"""
        if self._retriever is not None:
            self._retriever.release()
            self._retriever = None
        self._rag_pipeline = None

    @property
    def is_running(self) -> bool:
        """檢索服務是否正在運行"""
        return self._retriever is not None and self._retriever.is_loaded

    def query(self, question: str, top_k: int = None) -> List[Dict]:
        """查詢最相關的政府表格

        Args:
            question: 自然語言查詢 (中文或英文)
            top_k: 返回前 K 個結果

        Returns:
            排序後的表格列表，每項包含 rank, score, table_id, header, preview_rows 等
        """
        if not self.is_running:
            raise RuntimeError("檢索服務未啟動，請先呼叫 start()")
        return self._retriever.query(question, top_k)

    def answer_question(self, question: str, top_k: int = None) -> Dict:
        """完整 RAG 問答流程"""
        if not self.is_running:
            raise RuntimeError("檢索服務未啟動，請先呼叫 start()")
        effective_top_k = top_k or self.cfg.rag_retrieve_top_k
        retrieved = self._retriever.query(question, top_k=effective_top_k)
        if self._rag_pipeline is None:
            self._rag_pipeline = RAGPipeline(self.cfg)
        return self._rag_pipeline.answer(question, retrieved_tables=retrieved, top_k=effective_top_k)

    def batch_query(self, questions: List[str], top_k: int = None) -> List[List[Dict]]:
        """批次查詢多個問題

        Args:
            questions: 查詢列表
            top_k: 每個查詢返回前 K 個結果

        Returns:
            外層對應每個查詢的結果列表
        """
        if not self.is_running:
            raise RuntimeError("檢索服務未啟動，請先呼叫 start()")
        return self._retriever.batch_query(questions, top_k)
